import os
import uuid

import pytest
from fastapi.testclient import TestClient

from featureflow.database.session import get_db
from featureflow.main import app

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL", "").startswith(("postgresql://", "postgresql+psycopg://")),
    reason="PostgreSQL integration smoke test requires DATABASE_URL pointing to PostgreSQL.",
)


def test_postgres_readiness_and_environment_transaction():
    name = f"ci-{uuid.uuid4().hex[:12]}"

    def database_dependency():
        from featureflow.database.session import SessionLocal

        with SessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = database_dependency
    try:
        with TestClient(app) as client:
            assert client.get("/ready").status_code == 200
            response = client.post(
                "/api/environments",
                headers={
                    "X-Admin-API-Key": os.environ.get("ADMIN_API_KEY", "development-only-change-me")
                },
                json={"name": name, "description": "PostgreSQL integration verification"},
            )
            assert response.status_code == 201
            assert response.json()["name"] == name
    finally:
        app.dependency_overrides.clear()
