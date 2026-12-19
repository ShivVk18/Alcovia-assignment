import json
from pathlib import Path
from threading import RLock

from src.utils.datetime_utils import get_now

LOG_PATH = Path(__file__).resolve().parents[2] / "actions_log.jsonl"


class ActionService:
    """Appends every successful write action to a JSONL file."""

    def __init__(self, data_service, log_path=LOG_PATH):
        self.data_service = data_service
        self.log_path = Path(log_path)
        # FastAPI runs sync routes in threads, so checks + writes must not interleave
        self.lock = RLock()

    def read_actions(self, tool):
        if not self.log_path.exists():
            return []
        with open(self.log_path, "r", encoding="utf-8") as f:
            actions = [json.loads(line) for line in f if line.strip()]
        return [a for a in actions if a["tool"] == tool]

    def next_id(self, tool, prefix):
        return f"{prefix}-{len(self.read_actions(tool)) + 1:04d}"

    def log_action(self, tool, caller_id, role, student_id, details):
        action = {
            "timestamp": get_now(self.data_service).isoformat(),
            "tool": tool,
            "caller_id": caller_id,
            "role": role,
            "student_id": student_id,
            "details": details,
        }
        with self.lock, open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(action, ensure_ascii=False) + "\n")

    def reset(self):
        with self.lock:
            self.log_path.write_text("", encoding="utf-8")
