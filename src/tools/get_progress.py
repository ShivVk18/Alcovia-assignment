from src.utils.datetime_utils import parse_iso_date, parse_stored_date
from src.utils.responses import error_response


def get_progress(student_id:str,data_service,from_date:str=None,to_date:str=None):
    try:
        start = parse_iso_date(from_date) if from_date is not None else None
        end = parse_iso_date(to_date) if to_date is not None else None
    except (ValueError, TypeError):
        return error_response("invalid_request", "'from' and 'to' must be dates in YYYY-MM-DD format.")

    if start and end and start > end:
        return error_response("invalid_request", "'from' must not be after 'to'.")

    # Some logs have a lowercase student_id or a DD/MM/YYYY date, so normalise both
    entries = [
        {
            "log_id": record["log_id"],
            "student_id": student_id,
            "date": parse_stored_date(record["date"]).isoformat(),
            "text": record["text"],
        }
        for record in data_service.progress_logs
        if record["student_id"].upper() == student_id
    ]

    entries = [
        entry for entry in entries
        if (start is None or parse_iso_date(entry["date"]) >= start)
        and (end is None or parse_iso_date(entry["date"]) <= end)
    ]

    return {"entries": sorted(entries, key=lambda x: x["date"])}
