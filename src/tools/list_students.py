from src.services.data_service import DataService
from src.utils.responses import error_response


def clean_name(name: str) -> str:
    name = " ".join(name.split())
    # Some names were entered in all lowercase
    return name.title() if name.islower() else name


def list_students(
    student_ids: list[str], data_service: DataService, name: str | None = None
) -> dict:
    """student_ids are the ids the caller may access (from AuthorizationService)."""
    if name is not None and not isinstance(name, str):
        return error_response("invalid_request", "name must be a string.")

    search = " ".join((name or "").split()).lower()

    students = [
        {
            "student_id": student["student_id"],
            "name": clean_name(student["name"]),
            "grade": student["grade"],
            "coach_id": student["coach_id"],
            "status": student["status"],
        }
        for student in data_service.students
        if student["student_id"] in student_ids
    ]

    return {"students": [s for s in students if search in s["name"].lower()]}
