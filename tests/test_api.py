"""Integration tests for the FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from app import app
from db.store import store


@pytest.fixture(autouse=True)
def clear_store():
    """Clear the in-memory store before each test."""
    store._collections.clear()
    yield
    store._collections.clear()


@pytest.fixture
def client():
    return TestClient(app)


class TestHealth:
    def test_health_check(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "contract-engine"


class TestContractCRUD:
    def test_create_contract(self, client):
        resp = client.post("/contracts", json={
            "title": "Test Contract",
            "contract_type": "sales",
            "description": "A test contract",
            "party_ids": ["PTY-001"],
            "total_value": 50000,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Test Contract"
        assert data["status"] == "draft"
        assert data["id"].startswith("CTR-")

    def test_list_contracts(self, client):
        client.post("/contracts", json={"title": "C1", "contract_type": "sales"})
        client.post("/contracts", json={"title": "C2", "contract_type": "purchase"})

        resp = client.get("/contracts")
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_get_contract(self, client):
        create_resp = client.post("/contracts", json={"title": "C1", "contract_type": "sales"})
        cid = create_resp.json()["id"]

        resp = client.get(f"/contracts/{cid}")
        assert resp.status_code == 200
        assert resp.json()["id"] == cid

    def test_get_contract_not_found(self, client):
        resp = client.get("/contracts/CTR-NONEXISTENT")
        assert resp.status_code == 404

    def test_update_contract(self, client):
        create_resp = client.post("/contracts", json={"title": "C1", "contract_type": "sales"})
        cid = create_resp.json()["id"]

        resp = client.patch(f"/contracts/{cid}", json={"title": "Updated Title"})
        assert resp.status_code == 200
        assert resp.json()["title"] == "Updated Title"

    def test_delete_draft_contract(self, client):
        create_resp = client.post("/contracts", json={"title": "C1", "contract_type": "sales"})
        cid = create_resp.json()["id"]

        resp = client.delete(f"/contracts/{cid}")
        assert resp.status_code == 204


class TestContractLifecycle:
    def test_transition_to_review(self, client):
        create_resp = client.post("/contracts", json={
            "title": "Test",
            "contract_type": "sales",
            "description": "Has a description",
        })
        cid = create_resp.json()["id"]

        resp = client.post(f"/contracts/{cid}/transition?new_status=under_review")
        assert resp.status_code == 200
        assert resp.json()["status"] == "under_review"

    def test_invalid_transition(self, client):
        create_resp = client.post("/contracts", json={"title": "Test", "contract_type": "sales"})
        cid = create_resp.json()["id"]

        resp = client.post(f"/contracts/{cid}/transition?new_status=active")
        # 422 from validation (missing effective_date/parties) or 409 from lifecycle check
        assert resp.status_code in (409, 422)

    def test_valid_transitions(self, client):
        create_resp = client.post("/contracts", json={"title": "Test", "contract_type": "sales"})
        cid = create_resp.json()["id"]

        resp = client.get(f"/contracts/{cid}/transitions")
        assert resp.status_code == 200
        transitions = resp.json()
        assert "under_review" in transitions
        assert "terminated" in transitions

    def test_validate_contract(self, client):
        create_resp = client.post("/contracts", json={"title": "Test", "contract_type": "sales"})
        cid = create_resp.json()["id"]

        resp = client.post(f"/contracts/{cid}/validate")
        assert resp.status_code == 200
        assert "valid" in resp.json()


class TestParties:
    def test_create_and_list_parties(self, client):
        client.post("/parties", json={"name": "Acme Corp", "role": "buyer"})
        client.post("/parties", json={"name": "WidgetCo", "role": "supplier"})

        resp = client.get("/parties")
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_filter_by_role(self, client):
        client.post("/parties", json={"name": "Acme", "role": "buyer"})
        client.post("/parties", json={"name": "Widget", "role": "supplier"})

        resp = client.get("/parties?role=buyer")
        assert len(resp.json()) == 1


class TestClauses:
    def test_create_clause(self, client):
        resp = client.post("/clauses", json={
            "title": "Payment Clause",
            "clause_type": "payment",
            "body": "Payment is due within {{days}} days of invoice date.",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert "days" in data["variables"]

    def test_create_and_render_template(self, client):
        # Create clauses
        c1 = client.post("/clauses", json={
            "title": "Payment",
            "clause_type": "payment",
            "body": "{{buyer_name}} shall pay {{seller_name}} within {{days}} days.",
        }).json()

        c2 = client.post("/clauses", json={
            "title": "Termination",
            "clause_type": "termination",
            "body": "Either party may terminate with {{notice_days}} days written notice.",
        }).json()

        # Create template
        tpl = client.post("/clauses/templates", json={
            "name": "Sales Template",
            "contract_type": "sales",
            "clause_ids": [c1["id"], c2["id"]],
        }).json()

        # Render
        resp = client.post(f"/clauses/templates/{tpl['id']}/render", json={
            "buyer_name": "Acme Corp",
            "seller_name": "WidgetCo",
            "days": "30",
            "notice_days": "60",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["complete"] is True
        assert len(data["rendered_clauses"]) == 2
        assert "Acme Corp" in data["rendered_clauses"][0]["body"]


class TestReports:
    def test_dashboard(self, client):
        client.post("/contracts", json={"title": "C1", "contract_type": "sales", "total_value": 10000})
        client.post("/contracts", json={"title": "C2", "contract_type": "purchase", "total_value": 20000})

        resp = client.get("/reports/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_contracts"] == 2
        assert data["total_value"] == 30000.0

    def test_search(self, client):
        client.post("/contracts", json={"title": "Widget Supply Agreement", "contract_type": "purchase"})
        client.post("/contracts", json={"title": "Consulting Services", "contract_type": "service"})

        resp = client.get("/reports/search?q=widget")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1

    def test_events(self, client):
        client.post("/contracts", json={"title": "Test", "contract_type": "sales"})

        resp = client.get("/reports/events")
        assert resp.status_code == 200
        assert resp.json()["count"] >= 1


class TestFabricStatus:
    def test_fabric_status(self, client):
        resp = client.get("/fabric/status")
        assert resp.status_code == 200
        assert "enabled" in resp.json()
