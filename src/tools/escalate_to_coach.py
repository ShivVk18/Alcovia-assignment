from src.services.action_service import ActionService
from src.services.data_service import DataService
from src.utils.responses import error_response
from src.utils.validation import is_non_empty_string


def escalate_to_coach(
    student_id: str,
    reason: str,
    summary: str,
    caller_id: str,
    role: str,
    data_service: DataService,
    action_service: ActionService,
) -> dict:
    for field, value in (("reason", reason), ("summary", summary)):
        if not is_non_empty_string(value):
            return error_response("invalid_request", f"{field} must be a non-empty string.")

    student = data_service.find_student(student_id)
    if student is None:
        return error_response("not_found", f"Student not found: {student_id}")

    with action_service.lock:
        task = {
            "task_id": action_service.next_id("escalate_to_coach", "T"),
            "student_id": student_id,
            "coach_id": student["coach_id"],
            "reason": reason.strip(),
        }
        action_service.log_action(
            "escalate_to_coach", caller_id, role, student_id,
            {**task, "summary": summary.strip()},
        )
    return {"task": task}
