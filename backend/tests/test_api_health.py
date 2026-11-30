from fastapi.testclient import TestClient

from darwin.api.app import app


def test_health() -> None:
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_every_response_carries_the_security_headers() -> None:
    response = TestClient(app).get("/api/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    csp = response.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in csp
    # Umami: its script and its collect endpoint, nothing else from outside.
    assert "script-src 'self' https://analytics.esse.dev;" in csp
    assert "connect-src 'self' https://analytics.esse.dev;" in csp
