from src.services.data_service import DataService
from src.utils.datetime_utils import get_now, to_local
from src.utils.responses import error_response


def format_session(session: dict, data_service: DataService) -> dict:
    """Public view of a session. internal_note is deliberately never included."""
    return {
        "session_id": session["session_id"],
        "student_id": session["student_id"],
        "type": session["type"],
        "mentor_name": session["mentor_name"],
        "start": to_local(session["start"], data_service).isoformat(),
        "duration_min": session["duration_min"],
        "status": session["status"],
        "summary": session["summary_for_family"] or None,
    }


def list_sessions(
    student_id: str, data_service: DataService, status: str | None = None
) -> dict:
    if status not in (None, "upcoming", "past"):
        return error_response("invalid_request", "status must be 'upcoming' or 'past'.")

    now = get_now(data_service)

    # Keyed by id because the dataset contains a duplicated session row
    sessions = {
        s["session_id"]: s
        for s in data_service.sessions
        if s["student_id"] == student_id
    }.values()

    # Compare real start times: a stored status can be stale ("scheduled" in the past)
    if status == "upcoming":
        sessions = [
            s for s in sessions
            if to_local(s["start"], data_service) > now and s["status"] == "scheduled"
        ]
    elif status == "past":
        sessions = [s for s in sessions if to_local(s["start"], data_service) <= now]

    sessions = sorted(sessions, key=lambda s: to_local(s["start"], data_service))
    return {"sessions": [format_session(s, data_service) for s in sessions]}
