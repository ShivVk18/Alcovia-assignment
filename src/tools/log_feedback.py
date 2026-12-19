from src.utils.responses import error_response


def log_feedback(student_id, text, caller_id, role, action_service):
    if not isinstance(text, str) or not text.strip():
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
