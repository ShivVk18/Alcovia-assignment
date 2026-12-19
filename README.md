# Alcovia: The Tools Behind the Assistant

A FastAPI service exposing eight tools for an AI assistant, over the JSON files in `data/`.

## Demo video
[**TODO: add video link**](https://www.loom.com/share/d2e66e5bf4a14bcc83eaeedc770aa49f)

## Install and run
You need [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv installs Python 3.12 if you don't have it.

**1. Get the code and install dependencies**
```bash
git clone https://github.com/ShivVk18/Alcovia-assignment.git
cd Alcovia-assignment
uv sync
```

**2. Start the service**
```bash
uv run uvicorn src.main:app --port 8000
```
It runs at http://localhost:8000, with interactive API docs at http://localhost:8000/docs.

**3. Call a tool** (in a second terminal)
```bash
curl -X POST http://localhost:8000/tools/list_students \
  -H "Content-Type: application/json" \
  -d '{"caller_id": "P001", "role": "parent", "args": {}}'
```
```json
{"ok":true,"data":{"students":[{"student_id":"ST001","name":"Ishaan Verma","grade":8,"coach_id":"C01","status":"active"}]}}
```
More example requests and responses are in `data/sample_calls.json`.

**4. Run the tests** (the service doesn't need to be running; they use a temporary action log)
```bash
uv run pytest
```

| Endpoint | Purpose |
|---|---|
| `GET /tools` | List the tools with their descriptions and input schemas |
| `POST /tools/<tool_name>` | Call a tool |
| `POST /reset` | Restore the original data and clear the action log |

## Design
`src/api/routes.py` checks the caller, then student access, then calls one function in `src/tools/`. The descriptions and schemas served by `GET /tools` are in `src/tools/definitions.py`. Access rules live only in `AuthorizationService`; the action log only in `ActionService`. Changes are held in memory, so a restart restores the dataset; `/reset` does that and clears the log.

## What I found in the data
| Finding | Handling |
|---|---|
| S057 appears twice | Listed once |
| Some session times are in UTC (S007, S008) | Compared as instants, returned in IST |
| S006 is in the past but still `scheduled` | Counts as past; its stored status is returned unchanged |
| S009 is in the future but cancelled | Never "upcoming"; shown when status is omitted |
| Progress logs with `DD/MM/YYYY` dates or `st003` | Normalised |
| Name `" aarav khanna"`; two Aaravs under coach C02 | Name cleaned; a search returns both so the model can ask |
| Two versions of the reschedule and refund FAQs | Only the newest is returned |
| Internal FAQs (F020, F021) | Coaches only |
| `internal_note` holds private remarks (S012) and a prompt injection (S010) | Never returned to anyone, coaches included |
| ST015 has no roadmap or progress logs | Roadmap is `not_found`; progress is an empty list |
| ST002's prototype is `done` on the roadmap, but a later log says it is pending | Both returned as stored; the tool descriptions tell the model to report the conflict |
| S068 is booked inside the winter break | Returned as stored; it can be moved out |

## Assumptions and decisions
- **Errors** use HTTP 200 with the error envelope. Another family's student or session is `forbidden`; an id that does not exist is `forbidden` for students and `not_found` for sessions.
- **Rescheduling** follows the current FAQs for every role: 12 hours' notice before the existing start, 3 successful moves per student per calendar month, nothing from 30 December to 3 January. Student and mentor clashes are refused. Breaking a rule is `invalid_request`.
- A new time with no clock time or UTC offset is `needs_clarification`, because guessing could move a real session wrongly.
- The data gives no working hours, so unusual times (such as 3 AM) are **not** refused.
- **FAQ search** is keyword-based. An entry must cover over half of the query's meaning, weighted by word rarity; otherwise the result is empty. It prefers missing an unusual paraphrase to returning a wrong answer.
- A list with no matches (students, sessions, progress, FAQs) is a success with an empty list; a missing roadmap is `not_found`.
- Only successful actions are logged.
