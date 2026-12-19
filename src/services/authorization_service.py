from src.services.data_service import DataService


class AuthorizationService:
    """The only place that decides which students a caller may access."""

    def __init__(self, data_service: DataService):
        self.data_service = data_service

    def get_accessible_student_ids(self, caller_id: str, role: str) -> list[str] | None:
        """Student ids the caller may access, or None if the caller does not exist."""
        if role == "teen":
            return [caller_id] if self.data_service.find_student(caller_id) else None

        if role == "parent":
            person = self.data_service.find_parent(caller_id)
        elif role == "coach":
            person = self.data_service.find_coach(caller_id)
        else:
            return None
        return person["student_ids"] if person else None

    def can_access_student(self, caller_id: str, role: str, student_id: str) -> bool:
        return student_id in (self.get_accessible_student_ids(caller_id, role) or [])
