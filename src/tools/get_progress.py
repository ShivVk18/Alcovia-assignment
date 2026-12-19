from src.services.data_service import DataService
from src.utils.datetime_utils import parse_iso_date, parse_stored_date
from src.utils.responses import error_response


def get_progress(
    student_id: str,
    data_service: DataService,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    try:
        start = parse_iso_date(from_date) if from_date is not None else None
        end = parse_iso_date(to_date) if to_date is not None else None
    except (ValueError, TypeError):
        return error_response("invalid_request", "'from' and 'to' must be dates in YYYY-MM-DD format.")

    if start and end and start > end:
        return error_response("invalid_request", "'from' must not be after 'to'.")

    entries = []
    for record in data_service.progress_logs:
        # Some logs have a lowercase student_id or a DD/MM/YYYY date, so normalise both
        if record["student_id"].upper() != student_id:
            continue
        logged_on = parse_stored_date(record["date"])
        if (start and logged_on < start) or (end and logged_on > end):
            continue
        entries.append({
            "log_id": record["log_id"],
            "student_id": student_id,
            "date": logged_on.isoformat(),
            "text": record["text"],
        })

    return {"entries": sorted(entries, key=lambda entry: entry["date"])}
