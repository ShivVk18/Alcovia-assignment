from src.services.data_service import DataService
from src.utils.responses import error_response


def get_roadmap(student_id: str, data_service: DataService) -> dict:
    roadmap = data_service.find_roadmap(student_id)
    if roadmap is None:
        return error_response("not_found", f"No roadmap found for student_id: {student_id}")

    return {
        "student_id": roadmap["student_id"],
        "updated_at": roadmap["updated_at"],
        "goals": roadmap["goals"],
    }
