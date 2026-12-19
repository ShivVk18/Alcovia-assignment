import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.main import app


def read_log(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def move(call, caller, role, session_id, new):
    return call("reschedule_session", caller, role, session_id=session_id, new_datetime=new)


@pytest.mark.parametrize("caller,session_id,new,expected", [
    ("C01", "S999", "2026-12-28T17:30:00+05:30", "not_found"),
    ("C01", "S001", None, "invalid_request"),
    ("C01", "S001", "next Tuesday", "invalid_request"),
    ("C01", "S001", "9999-12-31T23:59:00-12:00", "invalid_request"),
    ("C01", "S001", "2026-12-28", "needs_clarification"),
    ("C01", "S001", "2026-12-28T17:30:00", "needs_clarification"),
    ("C01", "S001", "2026-12-20T17:30:00+05:30", "invalid_request"),  # past
    ("C01", "S001", "2026-12-22T12:30:00Z", "invalid_request"),       # unchanged
    ("C01", "S001", "2026-12-30T10:00:00+05:30", "invalid_request"),  # winter break
    ("C01", "S001", "2026-12-29T19:00:00Z", "invalid_request"),       # 30 Dec in IST
    ("C01", "S001", "2027-01-03T18:00:00+05:30", "invalid_request"),  # last break day
    ("C01", "S001", "2026-12-26T16:30:00+05:30", "invalid_request"),  # mentor M01 busy (S002)
    ("C01", "S001", "2027-01-05T17:00:00+05:30", "invalid_request"),  # student busy (S016)
    ("C01", "S006", "2026-12-28T10:00:00+05:30", "invalid_request"),  # already happened
    ("C03", "S007", "2026-12-28T10:00:00+05:30", "invalid_request"),  # under 12h notice
    ("C03", "S008", "2026-12-28T10:00:00+05:30", "invalid_request"),  # completed
    ("C03", "S009", "2026-12-28T10:00:00+05:30", "invalid_request"),  # cancelled
])
def test_reschedule_rejections(call, log_path, caller, session_id, new, expected):
    assert move(call, caller, "coach", session_id, new)["error"]["code"] == expected
    assert read_log(log_path) == []


def test_reschedule_updates_state_and_log_then_reset(call, log_path):
    result = move(call, "P001", "parent", "S001", "2026-12-28T05:00:00Z")
    assert result["data"]["session"]["start"] == "2026-12-28T10:30:00+05:30"

    def start():
        sessions = call("list_sessions", "ST001", "teen", student_id="ST001")["data"]["sessions"]
        return next(s["start"] for s in sessions if s["session_id"] == "S001")

    assert start() == "2026-12-28T10:30:00+05:30"
    assert read_log(log_path) == [{
        "timestamp": "2026-12-21T10:00:00+05:30", "tool": "reschedule_session",
        "caller_id": "P001", "role": "parent", "student_id": "ST001",
        "details": {"session_id": "S001", "old_start": "2026-12-22T18:00:00+05:30",
                    "new_start": "2026-12-28T10:30:00+05:30"},
    }]

    assert call.client.post("/reset").json()["ok"] is True
    assert start() == "2026-12-22T18:00:00+05:30"
    assert read_log(log_path) == []


def test_three_reschedules_a_month_per_student(call):
    for hour in (9, 10, 11):
        assert move(call, "ST001", "teen", "S001", f"2026-12-28T{hour:02d}:00:00+05:30")["ok"]
    fourth = "2026-12-28T12:00:00+05:30"
    assert move(call, "C01", "coach", "S001", fourth)["error"]["code"] == "invalid_request"
    assert move(call, "C01", "coach", "S002", fourth)["ok"]  # other students unaffected
    call.client.post("/reset")
    assert move(call, "ST001", "teen", "S001", fourth)["ok"]


def test_escalation_and_feedback_are_logged(call, log_path):
    call("escalate_to_coach", "P009", "parent", student_id="ST009", reason="mentor_change", summary="Clash")
    call("log_feedback", "ST010", "teen", student_id="ST010", text="Too fast – धन्यवाद")
    escalation, feedback = read_log(log_path)
    assert escalation["details"] == {"task_id": "T-0001", "student_id": "ST009", "coach_id": "C02",
                                     "reason": "mentor_change", "summary": "Clash"}
    assert feedback["details"]["text"] == "Too fast – धन्यवाद"


@pytest.mark.parametrize("tool,args", [
    ("escalate_to_coach", {"reason": "x"}), ("escalate_to_coach", {"reason": " ", "summary": "x"}),
    ("log_feedback", {}), ("log_feedback", {"text": ["x"]}),
])
def test_action_validation(call, log_path, tool, args):
    assert call(tool, "ST001", "teen", student_id="ST001", **args)["error"]["code"] == "invalid_request"
    assert read_log(log_path) == []


def test_ids_are_unique_under_concurrency(call, log_path):
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(
            lambda i: call("log_feedback", "ST001", "teen", student_id="ST001", text=str(i)), range(40)))
    assert len({r["data"]["feedback"]["feedback_id"] for r in results}) == 40
    assert len(read_log(log_path)) == 40


def test_notice_boundary_uses_the_moved_time(call):
    # Exactly 12 hours away may still be moved; one minute less may not
    assert move(call, "P001", "parent", "S001", "2026-12-21T22:00:00+05:30")["ok"]
    assert move(call, "P001", "parent", "S001", "2026-12-21T21:59:00+05:30")["ok"]
    late = move(call, "P001", "parent", "S001", "2026-12-28T10:00:00+05:30")
    assert late["error"]["code"] == "invalid_request"


@pytest.mark.parametrize("new", [
    "2026-12-29T23:00:00+05:30", "2027-01-04T10:00:00+05:30",  # either side of the break
    "2026-12-26T16:45:00+05:30",  # starts as the mentor's 16:00 session ends
])
def test_allowed_edge_times(call, new):
    assert move(call, "P001", "parent", "S001", new)["ok"]


def test_refused_moves_do_not_use_the_monthly_limit(call):
    for _ in range(4):
        assert not move(call, "P001", "parent", "S001", "2026-12-31T10:00:00+05:30")["ok"]
    assert move(call, "P001", "parent", "S001", "2026-12-28T10:00:00+05:30")["ok"]


def test_moved_session_frees_old_slot_and_blocks_new_one(call):
    # S001 and S002 share mentor M01
    assert move(call, "C01", "coach", "S001", "2026-12-28T10:00:00+05:30")["ok"]
    assert not move(call, "C01", "coach", "S002", "2026-12-28T10:30:00+05:30")["ok"]
    assert move(call, "C01", "coach", "S002", "2026-12-22T18:00:00+05:30")["ok"]


def test_reschedule_response_hides_the_internal_note(call):
    app.state.data_service.find_session("S001")["internal_note"] = "private remark"
    result = move(call, "C01", "coach", "S001", "2026-12-28T10:00:00+05:30")
    assert result["ok"]
    assert "internal_note" not in result["data"]["session"]
    assert "private remark" not in str(result)


def test_failed_log_write_leaves_the_session_unchanged(call, monkeypatch):
    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(app.state.action_service, "log_action", fail)
    with pytest.raises(OSError):
        move(call, "P001", "parent", "S001", "2026-12-28T10:00:00+05:30")
    assert app.state.data_service.find_session("S001")["start"] == "2026-12-22T18:00:00+05:30"


def test_ids_restart_after_reset(call):
    def feedback_id():
        result = call("log_feedback", "ST001", "teen", student_id="ST001", text="x")
        return result["data"]["feedback"]["feedback_id"]

    assert [feedback_id(), feedback_id()] == ["FB-0001", "FB-0002"]
    call.client.post("/reset")
    assert feedback_id() == "FB-0001"
