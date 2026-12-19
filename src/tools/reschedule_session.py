from datetime import datetime, timedelta

from src.services.action_service import ActionService
from src.services.authorization_service import AuthorizationService
from src.services.data_service import DataService
from src.tools.list_sessions import format_session
from src.utils.datetime_utils import get_now, to_local
from src.utils.responses import error_response
from src.utils.validation import is_non_empty_string

# Current programme rules, from FAQ F017 (replaces F002) and F016
MIN_NOTICE = timedelta(hours=12)
MAX_PER_MONTH = 3


def in_winter_break(day: datetime) -> bool:
    """30 December to 3 January, inclusive."""
    return (day.month == 12 and day.day >= 30) or (day.month == 1 and day.day <= 3)


def overlaps(start: datetime, duration: int, other_start: datetime, other_duration: int) -> bool:
    """Whether two sessions overlap. Durations are in minutes; back-to-back is allowed."""
    if start <= other_start:
        return other_start - start < timedelta(minutes=duration)
    return start - other_start < timedelta(minutes=other_duration)


def count_moves_this_month(
    student_id: str, now: datetime, action_service: ActionService
) -> int:
    this_month = now.strftime("%Y-%m")
    return sum(
        action["student_id"] == student_id and action["timestamp"].startswith(this_month)
        for action in action_service.read_actions("reschedule_session")
    )


def find_conflict(session: dict, new_start: datetime, data_service: DataService) -> str | None:
    """Why the student or mentor cannot make new_start, or None if both are free."""
    for other in data_service.sessions:
        if other["session_id"] == session["session_id"] or other["status"] != "scheduled":
            continue
        other_start = to_local(other["start"], data_service)
        if not overlaps(new_start, session["duration_min"], other_start, other["duration_min"]):
            continue
        if other["student_id"] == session["student_id"]:
            return "The student already has a session at that time."
        if other["mentor_id"] == session["mentor_id"]:
            return "The mentor is not available at that time."
    return None


def reschedule_session(
    session_id: str,
    new_datetime: str,
    caller_id: str,
    role: str,
    data_service: DataService,
    authorization_service: AuthorizationService,
    action_service: ActionService,
) -> dict:
    if not is_non_empty_string(session_id):
        return error_response("invalid_request", "Missing required parameter: session_id")
    if not is_non_empty_string(new_datetime):
        return error_response("invalid_request", "Missing required parameter: new_datetime")

    with action_service.lock:
        session = data_service.find_session(session_id)
        if session is None:
            return error_response("not_found", f"Session not found: {session_id}")

        # The request carries no student_id, so authorize against the session's student
        student_id = session["student_id"]
        if not authorization_service.can_access_student(caller_id, role, student_id):
            return error_response("forbidden", "Caller is not authorized to access this session.")

        now = get_now(data_service)
        try:
            new_start = datetime.fromisoformat(new_datetime.strip())
            if new_start.tzinfo is None:
                return error_response(
                    "needs_clarification",
                    "new_datetime must include a date, a time and a UTC offset, "
                    "e.g. 2026-12-28T17:30:00+05:30.",
                )
            new_start = new_start.astimezone(now.tzinfo)
        except (ValueError, OverflowError):
            return error_response("invalid_request", "new_datetime must be a valid ISO 8601 datetime.")

        old_start = to_local(session["start"], data_service)

        if session["status"] != "scheduled":
            return error_response("invalid_request", f"A {session['status']} session cannot be rescheduled.")
        if old_start <= now:
            return error_response("invalid_request", "This session has already started or taken place.")
        if old_start - now < MIN_NOTICE:
            return error_response("invalid_request", "Sessions need at least 12 hours' notice to be rescheduled.")
        if new_start <= now:
            return error_response("invalid_request", "new_datetime must be in the future.")
        if new_start == old_start:
            return error_response("invalid_request", "The session is already scheduled for that time.")
        if in_winter_break(new_start):
            return error_response("invalid_request", "There are no sessions from 30 December to 3 January.")

        if count_moves_this_month(student_id, now, action_service) >= MAX_PER_MONTH:
            return error_response("invalid_request", "This student has already rescheduled 3 sessions this month.")

        conflict = find_conflict(session, new_start, data_service)
        if conflict:
            return error_response("invalid_request", conflict)

        # Log first: if the write fails, the session is left unchanged
        action_service.log_action(
            "reschedule_session", caller_id, role, student_id,
            {
                "session_id": session_id,
                "old_start": old_start.isoformat(),
                "new_start": new_start.isoformat(),
            },
        )
        session["start"] = new_start.isoformat()
        return {"session": format_session(session, data_service)}
