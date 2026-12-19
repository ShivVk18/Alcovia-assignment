import json
from pathlib import Path 

DATA_DIR = Path(__file__).resolve().parents[2] / "data" 

class DataService:
    def __init__(self):
        self.load_all()

    def load_all(self):
        """(Re)load every dataset, discarding in-memory changes."""
        self.meta = self.load_json("meta.json")
        self.students = self.load_json("students.json")
        self.parents = self.load_json("parents.json")
        self.coaches = self.load_json("coaches.json")
        self.sessions = self.load_json("sessions.json")
        self.roadmaps = self.load_json("roadmaps.json")
        self.progress_logs = self.load_json("progress_logs.json")
        self.faqs = self.load_json("faqs.json")
    def load_json(self,filename):
        file_path = DATA_DIR / filename
        with open(file_path, "r") as f:
            data = json.load(f)
        return data
    
