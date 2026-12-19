import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class DataService:
    """Holds the JSON datasets in memory. Changes last until load_all() or a restart."""

    def __init__(self):
        self.load_all()

    def load_all(self) -> None:
        """(Re)load every dataset, discarding in-memory changes."""
        self.meta = self._load_json("meta.json")
        self.students = self._load_json("students.json")
        self.parents = self._load_json("parents.json")
        self.coaches = self._load_json("coaches.json")
        self.sessions = self._load_json("sessions.json")
        self.roadmaps = self._load_json("roadmaps.json")
        self.progress_logs = self._load_json("progress_logs.json")
        self.faqs = self._load_json("faqs.json")

    def find_student(self, student_id: str) -> dict | None:
        return self._find(self.students, "student_id", student_id)

    def find_parent(self, parent_id: str) -> dict | None:
        return self._find(self.parents, "parent_id", parent_id)

    def find_coach(self, coach_id: str) -> dict | None:
        return self._find(self.coaches, "coach_id", coach_id)

    def find_session(self, session_id: str) -> dict | None:
        return self._find(self.sessions, "session_id", session_id)

    def find_roadmap(self, student_id: str) -> dict | None:
        return self._find(self.roadmaps, "student_id", student_id)

    @staticmethod
    def _find(records: list[dict], id_field: str, value: str) -> dict | None:
        return next((record for record in records if record[id_field] == value), None)

    @staticmethod
    def _load_json(filename: str):
        with open(DATA_DIR / filename, encoding="utf-8") as f:
            return json.load(f)
