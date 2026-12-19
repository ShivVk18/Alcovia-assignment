"""Call every tool 4 times and count what was inserted into actions_log.jsonl.

Run from the project root (the service does not need to be running):

    uv run python seed.py

It resets first, so any existing entries in actions_log.jsonl are cleared.
The entries it inserts are left there for you to inspect.
"""
import sys

from fastapi.testclient import TestClient

from src.main import app
from src.services.action_service import LOG_PATH

ACTION_TOOLS = ("reschedule_session", "escalate_to_coach", "log_feedback")

# unique call id, tool, caller_id, role, args, expected result ("ok" or an error code)
CALLS = [
    ("LS-1", "list_students", "P001", "parent", {}, "ok"),
    ("LS-2", "list_students", "C02", "coach", {"name": "aarav"}, "ok"),
    ("LS-3", "list_students", "P999", "parent", {}, "forbidden"),
    ("LS-4", "list_students", "ST001", "teen", {"name": 5}, "invalid_request"),

    ("RM-1", "get_roadmap", "ST001", "teen", {"student_id": "ST001"}, "ok"),
    ("RM-2", "get_roadmap", "P002", "parent", {"student_id": "ST002"}, "ok"),
    ("RM-3", "get_roadmap", "P002", "parent", {"student_id": "ST001"}, "forbidden"),
    ("RM-4", "get_roadmap", "ST015", "teen", {"student_id": "ST015"}, "not_found"),

    ("SE-1", "list_sessions", "ST001", "teen", {"student_id": "ST001", "status": "upcoming"}, "ok"),
    ("SE-2", "list_sessions", "C03", "coach", {"student_id": "ST004"}, "ok"),
    ("SE-3", "list_sessions", "P001", "parent", {"student_id": "ST002"}, "forbidden"),
    ("SE-4", "list_sessions", "ST001", "teen", {"student_id": "ST001", "status": "soon"}, "invalid_request"),

    ("PR-1", "get_progress", "P012", "parent",
     {"student_id": "ST012", "from": "2026-11-01", "to": "2026-12-21"}, "ok"),
    ("PR-2", "get_progress", "ST003", "teen", {"student_id": "ST003"}, "ok"),
    ("PR-3", "get_progress", "C01", "coach", {"student_id": "ST003"}, "forbidden"),
    ("PR-4", "get_progress", "ST001", "teen", {"student_id": "ST001", "from": "yesterday"}, "invalid_request"),

    ("FQ-1", "search_faqs", "P001", "parent", {"query": "refund policy"}, "ok"),
    ("FQ-2", "search_faqs", "C01", "coach", {"query": "escalation SLA"}, "ok"),
    ("FQ-3", "search_faqs", "P999", "parent", {"query": "refund policy"}, "forbidden"),
    ("FQ-4", "search_faqs", "ST001", "teen", {}, "invalid_request"),

    ("RS-1", "reschedule_session", "P001", "parent",
     {"session_id": "S001", "new_datetime": "2026-12-28T10:00:00+05:30"}, "ok"),
    ("RS-2", "reschedule_session", "P014", "parent",
     {"session_id": "S005", "new_datetime": "2026-12-28T17:30:00+05:30"}, "ok"),
    ("RS-3", "reschedule_session", "P002", "parent",
     {"session_id": "S001", "new_datetime": "2026-12-28T12:00:00+05:30"}, "forbidden"),
    ("RS-4", "reschedule_session", "C01", "coach",
     {"session_id": "S002", "new_datetime": "2026-12-28T12:00:00"}, "needs_clarification"),

    ("ES-1", "escalate_to_coach", "P009", "parent",
     {"student_id": "ST009", "reason": "mentor_change", "summary": "Timings clash with football."}, "ok"),
    ("ES-2", "escalate_to_coach", "ST002", "teen",
     {"student_id": "ST002", "reason": "workload", "summary": "Needs help planning before exams."}, "ok"),
    ("ES-3", "escalate_to_coach", "P001", "parent",
     {"student_id": "ST009", "reason": "mentor_change", "summary": "Not my child."}, "forbidden"),
    ("ES-4", "escalate_to_coach", "P009", "parent",
     {"student_id": "ST009", "reason": "mentor_change"}, "invalid_request"),

    ("FB-1", "log_feedback", "ST010", "teen",
     {"student_id": "ST010", "text": "The last workshop was too fast."}, "ok"),
    ("FB-2", "log_feedback", "P001", "parent",
     {"student_id": "ST001", "text": "Ishaan enjoys his mentor sessions."}, "ok"),
    ("FB-3", "log_feedback", "P002", "parent", {"student_id": "ST010", "text": "Not my child."}, "forbidden"),
    ("FB-4", "log_feedback", "ST010", "teen", {"student_id": "ST010", "text": "  "}, "invalid_request"),
]


def log_count() -> int:
    """Entries really in the file, so the totals do not rely on what the API claims."""
    if not LOG_PATH.exists():
        return 0
    return sum(bool(line.strip()) for line in LOG_PATH.read_text(encoding="utf-8").splitlines())


def print_table(title: str, tools: list[str], results: dict, yes: str, no: str) -> None:
    print(f"\n{title}\n{'tool':<20}{'calls':>7}{yes:>18}{no:>22}")
    rows = [(tool, results[tool]) for tool in tools]
    rows.append(("TOTAL", [value for _, values in rows for value in values]))
    for name, values in rows:
        print(f"{name:<20}{len(values):>7}{values.count(True):>18}{values.count(False):>22}")


def main() -> int:
    client = TestClient(app)
    client.post("/reset")

    ok_results, inserted_results, problems = {}, {}, []
    print(f"{'id':<6}{'tool':<20}{'caller':<8}{'ok':<7}{'inserted':<10}result")
    for call_id, tool, caller, role, args, expected in CALLS:
        before = log_count()
        response = client.post(
            f"/tools/{tool}", json={"caller_id": caller, "role": role, "args": args}
        ).json()
        added = log_count() - before

        ok = response["ok"]
        result = "ok" if ok else response["error"]["code"]
        is_action = tool in ACTION_TOOLS
        ok_results.setdefault(tool, []).append(ok)
        if is_action:
            inserted_results.setdefault(tool, []).append(added == 1)
        if result != expected or added != int(is_action and ok):
            problems.append(f"{call_id}: expected {expected}, got {result}; {added} log entries added")

        inserted = str(added == 1) if is_action else "-"
        print(f"{call_id:<6}{tool:<20}{caller:<8}{str(ok):<7}{inserted:<10}{result}")

    print_table("ALL TOOLS", list(ok_results), ok_results, "ok (true)", "refused (false)")
    print_table("ACTION LOG", list(inserted_results), inserted_results, "inserted (true)", "not inserted (false)")
    print(f"\nEntries now in {LOG_PATH.name}: {log_count()}")

    if problems:
        print("\nUNEXPECTED RESULTS\n" + "\n".join(problems))
        return 1
    print("All calls behaved as expected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
