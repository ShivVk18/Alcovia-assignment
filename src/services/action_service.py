import json
from pathlib import Path
from threading import RLock

from src.services.data_service import DataService
from src.utils.datetime_utils import get_now

LOG_PATH = Path(__file__).resolve().parents[2] / "actions_log.jsonl"


class ActionService:
    """Appends every successful write action to a JSONL file."""

    def __init__(self, data_service: DataService, log_path: Path = LOG_PATH):
        self.data_service = data_service
        self.log_path = log_path
        # FastAPI runs sync routes in threads, so checks + writes must not interleave
        self.lock = RLock()

    def read_actions(self, tool: str) -> list[dict]:
        if not self.log_path.exists():
            return []
        with open(self.log_path, "r", encoding="utf-8") as f:
            actions = [json.loads(line) for line in f if line.strip()]
        return [a for a in actions if a["tool"] == tool]

    def next_id(self, tool: str, prefix: str) -> str:
        """Next id for a tool. Hold the lock until the action is logged, or ids can repeat."""
        return f"{prefix}-{len(self.read_actions(tool)) + 1:04d}"

    def log_action(
        self, tool: str, caller_id: str, role: str, student_id: str, details: dict
    ) -> None:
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

    def reset(self) -> None:
        with self.lock:
            self.log_path.write_text("", encoding="utf-8")
