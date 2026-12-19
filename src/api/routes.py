

from fastapi import APIRouter,Request
from src.schemas.requests import ToolRequest
from src.tools.escalate_to_coach import escalate_to_coach
from src.tools.get_progress import get_progress
from src.tools.get_roadmap import get_roadmap
from src.tools.list_sessions import list_sessions
from src.tools.list_students import list_students
from src.tools.log_feedback import log_feedback
from src.tools.reschedule_session import reschedule_session
from src.tools.search_faqs import search_faqs
router = APIRouter()


STUDENT_ID = {
    "type": "string",
    "description": "Student id such as ST001. Take it from list_students; never guess it or pass a name."
}

# Written for the model that decides which tool to call
TOOLS = [
    {
        "name": "list_students",
        "description": (
            "List the students this caller can act for: a teen gets themselves, a parent their children, "
            "a coach their assigned students. Call this first to turn a name into a student_id. If several "
            "students match, ask the user which one they mean. An empty list means no student this caller "
            "can access matches; do not suggest that such a student exists."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Full or partial name, case-insensitive. Omit to list everyone."
                }
            },
            "required": []
        }
    },
    {
        "name": "get_roadmap",
        "description": (
            "Get a student's goals and milestones, each with a status (done, in_progress, not_started) and "
            "due date. Use for what is left, finished or overdue. updated_at shows how fresh it is: recent "
            "get_progress entries may disagree, and if so report both. not_found means the student has no "
            "roadmap yet."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"student_id": STUDENT_ID},
            "required": ["student_id"]
        }
    },
    {
        "name": "list_sessions",
        "description": (
            "List a student's mentor sessions, earliest first, with mentor, start time (IST), status and "
            "summary. Use to answer when a session is, or to find the session_id for reschedule_session. "
            "An empty list means there are none. A null summary means none was written; do not invent one."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "student_id": STUDENT_ID,
                "status": {
                    "type": "string",
                    "enum": ["upcoming", "past"],
                    "description": (
                        "upcoming: scheduled and not started. past: start time has passed. "
                        "Omit for all sessions, including cancelled future ones."
                    )
                }
            },
            "required": ["student_id"]
        }
    },
    {
        "name": "get_progress",
        "description": (
            "Get a student's dated progress entries written by their coach, earliest first. Use for how a "
            "student has been doing over a period; use get_roadmap for goals and due dates. An empty list "
            "means nothing was logged in that range, which does not mean no progress was made."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "student_id": STUDENT_ID,
                "from": {
                    "type": "string",
                    "format": "date",
                    "description": "First day to include, YYYY-MM-DD. Omit for no lower limit."
                },
                "to": {
                    "type": "string",
                    "format": "date",
                    "description": "Last day to include, YYYY-MM-DD. Omit for no upper limit."
                }
            },
            "required": ["student_id"]
        }
    },
    {
        "name": "search_faqs",
        "description": (
            "Search programme policies and general information, such as refunds, rescheduling rules, payments, "
            "workshops, breaks and the app. Not for facts about one student. Best match first. An empty list "
            "means the FAQs do not answer this: say so instead of guessing."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "One short question or a few keywords, e.g. 'refund policy'."
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "reschedule_session",
        "description": (
            "Move one upcoming session to a new time. This changes a real booking, so confirm the session and "
            "exact new time with the user first. Refused with invalid_request if the session is cancelled, "
            "completed, already started or starts within 12 hours; if the new time is in the past, between "
            "30 December and 3 January, or clashes for the student or mentor; or if the student has already "
            "made 3 moves this month. The message gives the reason: tell the user, do not retry the same call. "
            "needs_clarification means the date, time or UTC offset is missing: ask the user."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "session_id": {
                    "type": "string",
                    "description": "Session id such as S001, from list_sessions."
                },
                "new_datetime": {
                    "type": "string",
                    "format": "date-time",
                    "description": "New start in ISO 8601 with UTC offset, e.g. 2026-12-28T17:30:00+05:30 (IST)."
                }
            },
            "required": ["session_id", "new_datetime"]
        }
    },
    {
        "name": "escalate_to_coach",
        "description": (
            "Create a task for the student's assigned coach. Use when a person must act or decide, such as a "
            "mentor change, a worry about the student, or a request the other tools refuse. To only record an "
            "opinion or complaint, use log_feedback. Each call creates a new task, so do not repeat a "
            "successful call."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "student_id": STUDENT_ID,
                "reason": {
                    "type": "string",
                    "description": "Short label for the issue, e.g. mentor_change."
                },
                "summary": {
                    "type": "string",
                    "description": "What the coach needs to know to act, using only what the user said."
                }
            },
            "required": ["student_id", "reason", "summary"]
        }
    },
    {
        "name": "log_feedback",
        "description": (
            "Record feedback or a complaint about the programme for a student. It is only stored and nobody is "
            "asked to act; if the user needs a response, use escalate_to_coach. Each call adds a new record, "
            "so do not repeat a successful call."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "student_id": STUDENT_ID,
                "text": {
                    "type": "string",
                    "description": "The feedback, in the user's own words."
                }
            },
            "required": ["student_id", "text"]
        }
    }
]

# reschedule_session is absent: it takes a session_id and authorizes via that session
STUDENT_TOOLS  = ["get_roadmap", "list_sessions", "get_progress", "escalate_to_coach", "log_feedback"]
@router.get("/tools")
def get_tools():
    return {"tools": TOOLS}


@router.post("/tools/{tool_name}")
def call_tool(
    tool_name: str,
    request: ToolRequest,
    http_request: Request
):
    # Step 1: Check whether the tool exists
    tool_exists = any(
        tool["name"] == tool_name
        for tool in TOOLS
    )

    if not tool_exists:
        return {
            "ok": False,
            "error": {
                "code": "not_found",
                "message": "Tool not found"
            }
        }

    # Step 2: Extract request details
    student_id = request.args.get("student_id")
    caller_id = request.caller_id
    role = request.role

    # Unknown callers get nothing, including from tools without a student_id
    accessible_ids = (
        http_request.app.state.authorization_service
        .get_accessible_student_ids(caller_id, role)
    )
    if accessible_ids is None:
        return {
            "ok": False,
            "error": {
                "code": "forbidden",
                "message": "Unknown caller for the given role."
            }
        }

    # Step 3: Check required student_id
    if tool_name in STUDENT_TOOLS and not student_id:
        return {
            "ok": False,
            "error": {
                "code": "invalid_request",
                "message": "Missing required parameter: student_id"
            }
        }

    # Step 4: Check authorization
    if student_id:
        is_valid = (
            http_request.app.state.authorization_service
            .can_access_student(caller_id, role, student_id)
        )

        if not is_valid:
            return {
                "ok": False,
                "error": {
                    "code": "forbidden",
                    "message": "Caller is not authorized to access the specified student."
                }
            }

    # Step 5: Execute the requested tool
    args = request.args
    data_service = http_request.app.state.data_service
    authorization_service = http_request.app.state.authorization_service
    action_service = http_request.app.state.action_service

    if tool_name == "list_students":
        result = list_students(accessible_ids, data_service, name=args.get("name"))
    elif tool_name == "get_roadmap":
        result = get_roadmap(student_id, data_service)
    elif tool_name == "list_sessions":
        result = list_sessions(student_id, data_service, status=args.get("status"))
    elif tool_name == "get_progress":
        result = get_progress(
            student_id,
            data_service,
            from_date=args.get("from"),
            to_date=args.get("to")
        )
    elif tool_name == "search_faqs":
        result = search_faqs(args.get("query"), role, data_service)
    elif tool_name == "reschedule_session":
        result = reschedule_session(
            args.get("session_id"), args.get("new_datetime"), caller_id, role,
            data_service, authorization_service, action_service
        )
    elif tool_name == "escalate_to_coach":
        result = escalate_to_coach(
            student_id, args.get("reason"), args.get("summary"), caller_id, role,
            data_service, action_service
        )
    else:
        result = log_feedback(student_id, args.get("text"), caller_id, role, action_service)

    # Tools return either their data or a ready-made error response
    if result.get("ok") is False:
        return result

    return {
        "ok": True,
        "data": result
    }


@router.post("/reset")
def reset_tools(http_request: Request):
    action_service = http_request.app.state.action_service
    with action_service.lock:
        http_request.app.state.data_service.load_all()
        action_service.reset()
    return {"ok": True, "data": {"message": "State reset successfully"}}
