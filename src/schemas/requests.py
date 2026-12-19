from typing import Any, Literal

from pydantic import BaseModel


class ToolRequest(BaseModel):
    caller_id: str
    role: Literal["teen", "parent", "coach"]
    args: dict[str, Any]
