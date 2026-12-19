import pytest
from fastapi.testclient import TestClient

from src.main import app
from src.services.action_service import ActionService


@pytest.fixture
def log_path(tmp_path):
    return tmp_path / "actions_log.jsonl"


@pytest.fixture
def call(log_path):
    """Call a tool with fresh data and a temporary log (never the real one)."""
    data_service = app.state.data_service
    data_service.load_all()
    original = app.state.action_service
    app.state.action_service = ActionService(data_service, log_path)
    client = TestClient(app)

    def _call(tool, caller_id, role, **args):
        body = {"caller_id": caller_id, "role": role, "args": args}
        return client.post(f"/tools/{tool}", json=body).json()

    _call.client = client
    yield _call
    app.state.action_service = original
    data_service.load_all()
