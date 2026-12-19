"""Tool descriptions and input schemas served by GET /tools."""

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
