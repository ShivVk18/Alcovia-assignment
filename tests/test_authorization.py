import pytest


def code(response):
    assert response["ok"] is False
    return response["error"]["code"]


@pytest.mark.parametrize("tool,args", [
    ("get_roadmap", {}),
    ("list_sessions", {}),
    ("get_progress", {}),
    ("escalate_to_coach", {"reason": "r", "summary": "s"}),
    ("log_feedback", {"text": "t"}),
])
@pytest.mark.parametrize("caller,role", [
    ("ST002", "teen"), ("P002", "parent"), ("C02", "coach"),
    ("P001", "coach"),  # real id, wrong role
])
def test_other_students_are_forbidden(call, log_path, tool, args, caller, role):
    assert code(call(tool, caller, role, student_id="ST001", **args)) == "forbidden"
    assert not log_path.exists()


def test_reschedule_authorizes_the_sessions_student(call):
    new = "2026-12-28T17:30:00+05:30"
    assert code(call("reschedule_session", "P001", "parent", session_id="S005", new_datetime=new)) == "forbidden"
    # Supplying your own student_id must not help
    assert code(call("reschedule_session", "P001", "parent", student_id="ST001",
                     session_id="S005", new_datetime=new)) == "forbidden"


@pytest.mark.parametrize("tool,args", [
    ("list_students", {}), ("search_faqs", {"query": "retention discount"}),
    ("log_feedback", {"student_id": "ST999", "text": "x"}),
])
@pytest.mark.parametrize("role", ["teen", "parent", "coach"])
def test_unknown_caller_is_forbidden(call, tool, args, role):
    assert code(call(tool, "ST999", role, **args)) == "forbidden"


def test_list_students_scope(call):
    def ids(caller, role, **args):
        return [s["student_id"] for s in call("list_students", caller, role, **args)["data"]["students"]]

    assert ids("ST001", "teen") == ["ST001"]
    assert ids("P004", "parent") == ["ST005", "ST006"]
    assert ids("C02", "coach") == ["ST003", "ST006", "ST009", "ST011", "ST014"]
    assert ids("C02", "coach", name=" AARAV ") == ["ST003", "ST011"]
    assert ids("P001", "parent", name="Diya") == []


def test_identity_cannot_be_overridden_through_args(call):
    def call_spoofed(tool, **args):
        args |= {"caller_id": "C01", "role": "coach"}
        body = {"caller_id": "P001", "role": "parent", "args": args}
        return call.client.post(f"/tools/{tool}", json=body).json()

    students = call_spoofed("list_students")
    assert [s["student_id"] for s in students["data"]["students"]] == ["ST001"]
    faqs = call_spoofed("search_faqs", query="escalation SLA")
    assert faqs["data"]["results"] == []


@pytest.mark.parametrize("student_id", ["st001", "ST001 ", "*", ["ST001"], {"$ne": None}, 1])
def test_odd_student_ids_never_grant_access(call, student_id):
    assert code(call("get_roadmap", "P002", "parent", student_id=student_id)) == "forbidden"
