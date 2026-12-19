from datetime import datetime, timedelta

from src.tools.list_sessions import format_session
from src.utils.datetime_utils import get_now, to_local
from src.utils.responses import error_response

# Current programme rules, from FAQ F017 (replaces F002) and F016
MIN_NOTICE = timedelta(hours=12)
MAX_PER_MONTH = 3


def in_winter_break(day):
    """30 December to 3 January, inclusive."""
    return (day.month == 12 and day.day >= 30) or (day.month == 1 and day.day <= 3)


def overlaps(start, duration, other_start, other_duration):
    if start <= other_start:
        return other_start - start < timedelta(minutes=duration)
    return start - other_start < timedelta(minutes=other_duration)


def reschedule_session(session_id, new_datetime, caller_id, role,
                       data_service, authorization_service, action_service):
    if not isinstance(session_id, str) or not session_id.strip():
        return error_response("invalid_request", "Missing required parameter: session_id")
    if not isinstance(new_datetime, str) or not new_datetime.strip():
        return error_response("invalid_request", "Missing required parameter: new_datetime")

    with action_service.lock:
        session = next(
            (s for s in data_service.sessions if s["session_id"] == session_id), None
        )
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

        this_month = now.strftime("%Y-%m")
        used = sum(
            a["student_id"] == student_id and a["timestamp"].startswith(this_month)
            for a in action_service.read_actions("reschedule_session")
        )
        if used >= MAX_PER_MONTH:
            return error_response("invalid_request", "This student has already rescheduled 3 sessions this month.")

        for other in data_service.sessions:
            if other["session_id"] == session_id or other["status"] != "scheduled":
                continue
            if not overlaps(new_start, session["duration_min"],
                            to_local(other["start"], data_service), other["duration_min"]):
                continue
            if other["student_id"] == student_id:
                return error_response("invalid_request", "The student already has a session at that time.")
            if other["mentor_id"] == session["mentor_id"]:
                return error_response("invalid_request", "The mentor is not available at that time.")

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
