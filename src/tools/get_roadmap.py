from src.utils.responses import error_response


def get_roadmap(student_id: str, data_service):
    roadmap = next(
        (r for r in data_service.roadmaps if r["student_id"] == student_id), None
    )

    if roadmap is None:
        return error_response(
            "not_found", f"No roadmap found for student_id: {student_id}"
        )

    return {
        "student_id": roadmap["student_id"],
        "updated_at": roadmap["updated_at"],
        "goals": roadmap["goals"],
    }
