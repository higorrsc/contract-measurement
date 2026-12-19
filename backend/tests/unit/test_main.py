"""Unit tests for FastAPI composition root, health probes, and exception mapping."""

from fastapi.testclient import TestClient

from src._shared.domain.exceptions import ConflictError
from src._shared.infrastructure.config import Settings
from src.main import create_app


def test_should_expose_health_live_and_request_id_and_map_domain_errors() -> None:
    app = create_app(Settings(_env_file=None))  # type: ignore[call-arg]

    @app.get("/_test-conflict")
    async def _raise_conflict() -> None:
        raise ConflictError("Conflict occurred.")

    client = TestClient(app)

    live_resp = client.get("/health/live", headers={"X-Request-ID": "req-123"})
    assert live_resp.status_code == 200
    assert live_resp.json() == {"status": "alive"}
    assert live_resp.headers["X-Request-ID"] == "req-123"

    conflict_resp = client.get("/_test-conflict")
    assert conflict_resp.status_code == 409
    assert conflict_resp.json() == {"detail": "Conflict occurred."}
    assert "X-Request-ID" in conflict_resp.headers
