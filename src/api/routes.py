from typing import Any

from fastapi import APIRouter, Request

from src.schemas.requests import ToolRequest
from src.tools.definitions import TOOLS
from src.tools.escalate_to_coach import escalate_to_coach
from src.tools.get_progress import get_progress
from src.tools.get_roadmap import get_roadmap
from src.tools.list_sessions import list_sessions
from src.tools.list_students import list_students
from src.tools.log_feedback import log_feedback
from src.tools.reschedule_session import reschedule_session
from src.tools.search_faqs import search_faqs
from src.utils.responses import error_response, success_response

router = APIRouter()

TOOL_NAMES = {tool["name"] for tool in TOOLS}

# reschedule_session is absent: it takes a session_id and authorizes via that session
STUDENT_TOOLS = {"get_roadmap", "list_sessions", "get_progress", "escalate_to_coach", "log_feedback"}


@router.get("/tools")
def get_tools():
    return {"tools": TOOLS}


@router.post("/tools/{tool_name}")
def call_tool(tool_name: str, request: ToolRequest, http_request: Request):
    if tool_name not in TOOL_NAMES:
        return error_response("not_found", "Tool not found")

    state = http_request.app.state
    student_id = request.args.get("student_id")

    # Unknown callers get nothing, including from tools without a student_id
    accessible_ids = state.authorization_service.get_accessible_student_ids(
        request.caller_id, request.role
    )
    if accessible_ids is None:
        return error_response("forbidden", "Unknown caller for the given role.")

    if tool_name in STUDENT_TOOLS and not student_id:
        return error_response("invalid_request", "Missing required parameter: student_id")

    if student_id and student_id not in accessible_ids:
        return error_response("forbidden", "Caller is not authorized to access the specified student.")

    result = run_tool(tool_name, request, accessible_ids, state)

    # Tools return either their data or a ready-made error response
    if result.get("ok") is False:
        return result
    return success_response(result)


def run_tool(tool_name: str, request: ToolRequest, accessible_ids: list[str], state: Any) -> dict:
    """Call the tool with only the arguments and services it needs."""
    args = request.args
    caller_id, role = request.caller_id, request.role
    student_id = args.get("student_id")
    data_service = state.data_service
    action_service = state.action_service

    if tool_name == "list_students":
        return list_students(accessible_ids, data_service, name=args.get("name"))
    if tool_name == "get_roadmap":
        return get_roadmap(student_id, data_service)
    if tool_name == "list_sessions":
        return list_sessions(student_id, data_service, status=args.get("status"))
    if tool_name == "get_progress":
        return get_progress(
            student_id, data_service, from_date=args.get("from"), to_date=args.get("to")
        )
    if tool_name == "search_faqs":
        return search_faqs(args.get("query"), role, data_service)
    if tool_name == "reschedule_session":
        return reschedule_session(
            args.get("session_id"), args.get("new_datetime"), caller_id, role,
            data_service, state.authorization_service, action_service,
        )
    if tool_name == "escalate_to_coach":
        return escalate_to_coach(
            student_id, args.get("reason"), args.get("summary"), caller_id, role,
            data_service, action_service,
        )
    if tool_name == "log_feedback":
        return log_feedback(student_id, args.get("text"), caller_id, role, action_service)
    raise ValueError(f"Tool is defined but not implemented: {tool_name}")


@router.post("/reset")
def reset_tools(http_request: Request):
    state = http_request.app.state
    with state.action_service.lock:
        state.data_service.load_all()
        state.action_service.reset()
    return success_response({"message": "State reset successfully"})
