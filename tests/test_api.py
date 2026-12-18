import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    with TestingSession() as db:
        from app.models import Plan
        db.add_all([Plan(id=1, name="Разовое", sessions=1, duration_days=7, price=1000),
                    Plan(id=2, name="8 занятий", sessions=8, duration_days=30, price=6000),
                    Plan(id=3, name="Безлимит", sessions=None, duration_days=30, price=9000)])
        db.commit()
    def override_db():
        with TestingSession() as db:
            yield db
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register(client, phone="+79991234567"):
    return client.post("/clients", json={"name": "Анна", "phone": phone})


def test_duplicate_phone_returns_conflict(client):
    assert register(client).status_code == 201
    assert register(client).status_code == 409


def test_finite_membership_runs_out(client):
    cid = register(client).json()["id"]
    assert client.post(f"/clients/{cid}/memberships", json={"plan_id": 1}).status_code == 201
    response = client.post(f"/clients/{cid}/visits")
    assert response.status_code == 201 and response.json()["remaining_sessions"] == 0
    response = client.post(f"/clients/{cid}/visits")
    assert response.status_code == 400
    assert response.json()["detail"] == "Нет активного абонемента"


def test_unlimited_membership_does_not_decrement(client):
    cid = register(client).json()["id"]
    client.post(f"/clients/{cid}/memberships", json={"plan_id": 3})
    assert client.post(f"/clients/{cid}/visits").json()["remaining_sessions"] is None
    assert client.post(f"/clients/{cid}/visits").json()["remaining_sessions"] is None


def test_second_active_membership_returns_conflict(client):
    cid = register(client).json()["id"]
    assert client.post(f"/clients/{cid}/memberships", json={"plan_id": 2}).status_code == 201
    assert client.post(f"/clients/{cid}/memberships", json={"plan_id": 3}).status_code == 409


def test_lookup_by_phone(client):
    register(client)
    response = client.get("/clients", params={"phone": "+79991234567"})
    assert response.status_code == 200 and len(response.json()) == 1
