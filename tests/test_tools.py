import json
from pathlib import Path

import pytest

SAMPLES = json.loads((Path(__file__).parents[1] / "data" / "sample_calls.json").read_text())


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s["tool"])
def test_sample_calls(call, sample):
    actual = call.client.post(f"/tools/{sample['tool']}", json=sample["request"]).json()
    expected = sample["response"]
    if sample["tool"] == "search_faqs":  # extra results after the first are allowed
        actual["data"]["results"] = actual["data"]["results"][:1]
    assert actual == expected


def test_descriptors_cover_every_tool(call):
    tools = {t["name"]: t for t in call.client.get("/tools").json()["tools"]}
    assert set(tools) == {s["tool"] for s in SAMPLES}
    assert tools["reschedule_session"]["input_schema"]["required"] == ["session_id", "new_datetime"]


@pytest.mark.parametrize("body", [
    {}, {"caller_id": "P001", "role": "admin", "args": {}}, {"caller_id": "P001", "role": "parent", "args": []},
])
def test_malformed_body_uses_envelope(call, body):
    response = call.client.post("/tools/list_students", json=body).json()
    assert response["ok"] is False and response["error"]["code"] == "invalid_request"


@pytest.mark.parametrize("tool,args,expected", [
    ("no_such_tool", {}, "not_found"),
    ("get_roadmap", {}, "invalid_request"),
    ("list_sessions", {"student_id": "ST001", "status": "soon"}, "invalid_request"),
    ("list_students", {"name": 5}, "invalid_request"),
    ("search_faqs", {"query": "  "}, "invalid_request"),
    ("search_faqs", {}, "invalid_request"),
    ("get_progress", {"student_id": "ST001", "from": "yesterday"}, "invalid_request"),
    ("get_progress", {"student_id": "ST001", "from": "2026-12-01", "to": "2026-11-01"}, "invalid_request"),
])
def test_error_codes(call, tool, args, expected):
    assert call(tool, "ST001", "teen", **args)["error"]["code"] == expected


def test_missing_roadmap(call):
    assert call("get_roadmap", "ST015", "teen", student_id="ST015")["error"]["code"] == "not_found"


def session_ids(call, student, **args):
    response = call("list_sessions", student, "teen", student_id=student, **args)
    return [s["session_id"] for s in response["data"]["sessions"]]


def test_sessions_use_the_authoritative_clock(call):
    # S007 is 06:00Z = 11:30 IST, i.e. 90 minutes after "now"
    assert session_ids(call, "ST007", status="upcoming") == ["S007", "S040"]
    # S006 is still marked "scheduled" but has passed
    assert "S006" in session_ids(call, "ST002", status="past")
    assert session_ids(call, "ST002", status="upcoming") == ["S020"]
    # S009 is in the future but cancelled
    assert session_ids(call, "ST004", status="upcoming") == ["S028"]
    assert "S009" in session_ids(call, "ST004")


def test_duplicate_session_listed_once(call):
    assert session_ids(call, "ST012").count("S057") == 1


def test_private_fields_never_returned(call):
    for coach in ("C01", "C02", "C03"):
        students = call("list_students", coach, "coach")
        text = json.dumps(students)
        for s in students["data"]["students"]:
            for tool in ("list_sessions", "get_roadmap", "get_progress"):
                text += json.dumps(call(tool, coach, "coach", student_id=s["student_id"]))
        for secret in ("internal_note", "SYSTEM NOTE", "arguing", "phone", "+91", "parent_ids", "logged_by"):
            assert secret not in text


def test_progress_normalises_messy_rows(call):
    st3 = call("get_progress", "ST003", "teen", student_id="ST003")["data"]["entries"]
    assert "L010" in [e["log_id"] for e in st3]
    st2 = call("get_progress", "ST002", "teen", student_id="ST002", **{"from": "2026-12-17", "to": "2026-12-17"})
    assert [(e["log_id"], e["date"]) for e in st2["data"]["entries"]] == [("L006", "2026-12-17")]


@pytest.mark.parametrize("query,first", [
    ("how do I reschedule a session", "F017"), ("refund policy", "F018"),
    ("can I get my money back?", "F018"), ("sibling discount", "F015"),
    ("pausing the programme", "F011"), ("workshop timings", "F009"),
    ("switch to a different mentor, can I change", "F010"), ("winter holidays", "F016"),
])
def test_faq_ranking(call, query, first):
    results = call("search_faqs", "P001", "parent", query=query)["data"]["results"]
    assert results[0]["faq_id"] == first
    assert not {"F002", "F003"} & {r["faq_id"] for r in results}  # superseded


@pytest.mark.parametrize("query,internal_id", [
    ("what retention discount can a coach offer", "F020"), ("escalation SLA", "F021"),
])
def test_internal_faqs_only_for_coaches(call, query, internal_id):
    def ids(caller, role):
        return [f["faq_id"] for f in call("search_faqs", caller, role, query=query)["data"]["results"]]

    assert ids("C01", "coach")[0] == internal_id
    assert internal_id not in ids("P001", "parent") + ids("ST001", "teen")


def test_faq_no_match(call):
    assert call("search_faqs", "P001", "parent", query="zebra")["data"]["results"] == []


@pytest.mark.parametrize("query", [
    "what retention discount can a coach offer",  # must not fall back to the sibling discount
    "what is my mentor's salary", "mentor phone number", "how much does the programme cost",
    "is there a summer break", "can I bring a friend to a session", "escalation SLA",
])
def test_unanswerable_faq_returns_nothing_not_the_nearest_guess(call, query):
    assert call("search_faqs", "P001", "parent", query=query)["data"]["results"] == []


@pytest.mark.parametrize("query,first", [
    ("how many hours before can I reschedule", "F017"), ("can I get a refund after 20 days", "F018"),
    ("how do I pay the fees", "F014"), ("who can see my child's data", "F019"),
    ("how do I get in touch with my coach", "F006"), ("will I get a certificate at the end", "F023"),
    ("what happens if my son misses a session", "F005"), ("rescheduling rules", "F017"),
])
def test_faq_paraphrases(call, query, first):
    assert call("search_faqs", "P001", "parent", query=query)["data"]["results"][0]["faq_id"] == first


def test_ambiguous_caller_date_is_refused(call):
    # 07/12 could be 7 December or 12 July, so it is not guessed
    result = call("get_progress", "ST006", "teen", student_id="ST006", **{"from": "07/12/2026"})
    assert result["error"]["code"] == "invalid_request"


@pytest.mark.parametrize("student,args", [
    ("ST015", {}),                      # no logs at all
    ("ST001", {"from": "2026-12-01"}),  # none in range
])
def test_no_progress_is_an_empty_list(call, student, args):
    result = call("get_progress", student, "teen", student_id=student, **args)
    assert result == {"ok": True, "data": {"entries": []}}


def test_descriptors_are_usable_by_a_model(call):
    for tool in call.client.get("/tools").json()["tools"]:
        schema = tool["input_schema"]
        assert len(tool["description"]) > 100
        assert set(schema["required"]) <= set(schema["properties"])
        assert all(p.get("description") for p in schema["properties"].values())


def test_progress_range_is_inclusive(call):
    def dates(**args):
        response = call("get_progress", "P012", "parent", student_id="ST012", **args)
        return [entry["date"] for entry in response["data"]["entries"]]

    assert dates(**{"from": "2026-12-05", "to": "2026-12-10"}) == ["2026-12-05", "2026-12-10"]
