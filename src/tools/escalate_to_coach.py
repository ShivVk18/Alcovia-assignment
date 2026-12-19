from src.utils.responses import error_response


def escalate_to_coach(student_id, reason, summary, caller_id, role, data_service, action_service):
    for field, value in (("reason", reason), ("summary", summary)):
        if not isinstance(value, str) or not value.strip():
            return error_response("invalid_request", f"{field} must be a non-empty string.")

    student = next(
        (s for s in data_service.students if s["student_id"] == student_id), None
    )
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
