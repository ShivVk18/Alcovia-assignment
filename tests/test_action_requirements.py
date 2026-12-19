"""End-to-end guarantees of the three action tools: logging, persistence, reset and isolation."""
import copy
import json
import socket
import subprocess

import pytest
from fastapi.testclient import TestClient

from src.main import app
from src.services.action_service import LOG_PATH
from src.services.data_service import DATA_DIR

NEW_START = "2026-12-28T17:30:00+05:30"
DATASETS = ("meta", "students", "parents", "coaches", "sessions", "roadmaps", "progress_logs", "faqs")

# tool, caller_id, role, the student affected, valid args
ACTIONS = [
    ("reschedule_session", "P001", "parent", "ST001", {"session_id": "S001", "new_datetime": NEW_START}),
    ("escalate_to_coach", "P009", "parent", "ST009",
     {"student_id": "ST009", "reason": "mentor_change", "summary": "Timings clash with football"}),
    ("log_feedback", "ST010", "teen", "ST010", {"student_id": "ST010", "text": "The workshop was too fast"}),
]
LOGGED_DETAILS = {
    "reschedule_session": {"session_id": "S001", "new_start": NEW_START},
    "escalate_to_coach": {"reason": "mentor_change", "summary": "Timings clash with football", "coach_id": "C02"},
    "log_feedback": {"text": "The workshop was too fast"},
}
# A coach who exists but is not assigned to the student
OTHER_COACH = {"ST001": "C02", "ST009": "C03", "ST010": "C01"}
each_action = pytest.mark.parametrize("tool,caller,role,student,args", ACTIONS, ids=[a[0] for a in ACTIONS])


def read_log(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def snapshot():
    return {name: copy.deepcopy(getattr(app.state.data_service, name)) for name in DATASETS}


def run_all_actions(call):
    for tool, caller, role, _, args in ACTIONS:
        assert call(tool, caller, role, **args)["ok"] is True


# 1. Action logging

def test_default_log_is_actions_log_jsonl_in_the_project_root():
    assert LOG_PATH == DATA_DIR.parent / "actions_log.jsonl"


def test_each_success_appends_exactly_one_correct_entry(call, log_path):
    for count, (tool, caller, role, student, args) in enumerate(ACTIONS, start=1):
        before = read_log(log_path)
        assert call(tool, caller, role, **args)["ok"] is True
        entries = read_log(log_path)
        assert len(entries) == count
        assert entries[:-1] == before  # appended, earlier entries untouched
        entry = entries[-1]
        assert (entry["tool"], entry["caller_id"], entry["role"], entry["student_id"]) == (
            tool, caller, role, student)
        assert LOGGED_DETAILS[tool].items() <= entry["details"].items()


# 2. Failed actions

@each_action
@pytest.mark.parametrize("bad_caller,bad_role", [
    ("P002", "parent"), ("ST002", "teen"), ("other_coach", "coach"), ("nobody", "parent"),
])
def test_unauthorized_action_changes_nothing(call, log_path, tool, caller, role, student, args, bad_caller, bad_role):
    if bad_caller == "other_coach":
        bad_caller = OTHER_COACH[student]
    before = snapshot()
    assert call(tool, bad_caller, bad_role, **args)["error"]["code"] == "forbidden"
    assert read_log(log_path) == []
    assert snapshot() == before


@pytest.mark.parametrize("bad", ["missing", None, "", "   ", 5])
@pytest.mark.parametrize("tool,field", [
    ("reschedule_session", "session_id"), ("reschedule_session", "new_datetime"),
    ("escalate_to_coach", "reason"), ("escalate_to_coach", "summary"), ("log_feedback", "text"),
])
def test_invalid_or_missing_argument_changes_nothing(call, log_path, tool, field, bad):
    _, caller, role, _, args = next(a for a in ACTIONS if a[0] == tool)
    args = {k: v for k, v in args.items() if k != field}
    if bad != "missing":
        args[field] = bad
    before = snapshot()
    assert call(tool, caller, role, **args)["error"]["code"] == "invalid_request"
    assert read_log(log_path) == []
    assert snapshot() == before


@pytest.mark.parametrize("tool", ["escalate_to_coach", "log_feedback"])
def test_missing_student_id_is_not_logged(call, log_path, tool):
    _, caller, role, _, args = next(a for a in ACTIONS if a[0] == tool)
    args = {k: v for k, v in args.items() if k != "student_id"}
    assert call(tool, caller, role, **args)["error"]["code"] == "invalid_request"
    assert read_log(log_path) == []


def test_failure_after_successes_leaves_the_log_unchanged(call, log_path):
    run_all_actions(call)
    before = log_path.read_bytes()
    assert call("log_feedback", "ST010", "teen", student_id="ST010")["ok"] is False
    assert call("reschedule_session", "P002", "parent", session_id="S001", new_datetime=NEW_START)["ok"] is False
    assert log_path.read_bytes() == before


# 3. Persistent rescheduling

def test_reschedule_is_visible_to_later_calls_from_other_clients(call):
    def starts(caller, role, **args):
        body = {"caller_id": caller, "role": role, "args": {"student_id": "ST001", **args}}
        sessions = TestClient(app).post("/tools/list_sessions", json=body).json()["data"]["sessions"]
        return {s["session_id"]: s["start"] for s in sessions}

    before = starts("P001", "parent")
    assert before["S001"] == "2026-12-22T18:00:00+05:30"
    assert call("reschedule_session", "P001", "parent", session_id="S001", new_datetime=NEW_START)["ok"]

    expected = {**before, "S001": NEW_START}  # only S001 moved
    for caller, role in [("P001", "parent"), ("ST001", "teen"), ("C01", "coach"), ("P001", "parent")]:
        assert starts(caller, role) == expected
    assert starts("P001", "parent", status="upcoming")["S001"] == NEW_START


# 4. Reset

def test_reset_restores_every_dataset_and_clears_the_log(call, log_path):
    original = {name: json.loads((DATA_DIR / f"{name}.json").read_text(encoding="utf-8")) for name in DATASETS}
    run_all_actions(call)
    app.state.data_service.students[0]["name"] = "Changed"
    app.state.data_service.faqs.clear()
    assert snapshot() != original
    assert len(read_log(log_path)) == 3

    assert call.client.post("/reset").json()["ok"] is True
    assert snapshot() == original
    assert log_path.read_bytes() == b""


# 5. Isolation

@pytest.fixture
def outbound(monkeypatch):
    """Record and block network access and subprocesses, the ways a message could leave the app."""
    attempts = []

    def block(name):
        def blocked(*args, **kwargs):
            attempts.append(name)
            raise AssertionError(f"Unexpected external access: {name}")
        return blocked

    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, block(name))
    monkeypatch.setattr(socket, "getaddrinfo", block("getaddrinfo"))
    monkeypatch.setattr(subprocess, "Popen", block("Popen"))
    return attempts


def test_the_outbound_guard_catches_a_connection(outbound):
    with pytest.raises(AssertionError):
        socket.create_connection(("localhost", 25))
    assert outbound == ["getaddrinfo"]


def test_actions_only_touch_the_session_and_the_log(call, log_path, outbound):
    files_before = {path: path.read_bytes() for path in DATA_DIR.iterdir()}
    real_log_before = LOG_PATH.read_bytes() if LOG_PATH.exists() else None
    expected = snapshot()
    next(s for s in expected["sessions"] if s["session_id"] == "S001")["start"] = NEW_START

    run_all_actions(call)

    assert outbound == []
    assert snapshot() == expected  # the moved session is the only data change
    assert [e["tool"] for e in read_log(log_path)] == [a[0] for a in ACTIONS]
    assert list(log_path.parent.iterdir()) == [log_path]
    # The shipped datasets and the real log are not modified by the tests
    assert {path: path.read_bytes() for path in DATA_DIR.iterdir()} == files_before
    assert (LOG_PATH.read_bytes() if LOG_PATH.exists() else None) == real_log_before
