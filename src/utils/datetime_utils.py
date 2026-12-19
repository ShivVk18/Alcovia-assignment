from datetime import date, datetime

from src.services.data_service import DataService


def get_now(data_service: DataService) -> datetime:
    """Current time according to data/meta.json (never the system clock)."""
    return datetime.fromisoformat(data_service.meta["now"])


def to_local(value: str, data_service: DataService) -> datetime:
    """Parse a stored timestamp (+05:30 or Z) and express it in programme time."""
    return datetime.fromisoformat(value).astimezone(get_now(data_service).tzinfo)


def parse_iso_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def parse_stored_date(value: str) -> date:
    """Parse a date from the dataset, where some progress logs use DD/MM/YYYY."""
    try:
        return parse_iso_date(value)
    except ValueError:
        return datetime.strptime(value, "%d/%m/%Y").date()
