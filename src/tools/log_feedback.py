from src.services.action_service import ActionService
from src.utils.responses import error_response
from src.utils.validation import is_non_empty_string


def log_feedback(
    student_id: str, text: str, caller_id: str, role: str, action_service: ActionService
) -> dict:
    if not is_non_empty_string(text):
        return error_response("invalid_request", "text must be a non-empty string.")

    with action_service.lock:
        feedback = {
            "feedback_id": action_service.next_id("log_feedback", "FB"),
            "student_id": student_id,
        }
        action_service.log_action(
            "log_feedback", caller_id, role, student_id,
            {**feedback, "text": text.strip()},
        )
    return {"feedback": feedback}
