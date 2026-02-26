"""Tests for the contract lifecycle state machine."""

from datetime import date

import pytest

from engine.lifecycle import LifecycleEngine, LifecycleError
from models.contract import AmendmentCreate, ContractCreate, ContractStatus, ContractType, ContractUpdate


@pytest.fixture
def engine():
    return LifecycleEngine()


@pytest.fixture
def sample_create():
    return ContractCreate(
        title="Test Sales Contract",
        contract_type=ContractType.SALES,
        description="A test sales contract.",
        party_ids=["PTY-001"],
        effective_date=date(2026, 1, 1),
        expiration_date=date(2027, 1, 1),
        total_value=50000.00,
    )


class TestCreateContract:
    def test_creates_in_draft(self, engine, sample_create):
        contract, audit = engine.create_contract(sample_create, created_by="test_user")

        assert contract.status == ContractStatus.DRAFT
        assert contract.title == "Test Sales Contract"
        assert contract.contract_type == ContractType.SALES
        assert contract.version == 1
        assert contract.created_by == "test_user"
        assert audit.action.value == "created"

    def test_generates_unique_ids(self, engine, sample_create):
        c1, _ = engine.create_contract(sample_create)
        c2, _ = engine.create_contract(sample_create)
        assert c1.id != c2.id


class TestUpdateContract:
    def test_update_draft(self, engine, sample_create):
        contract, _ = engine.create_contract(sample_create)
        updates = ContractUpdate(title="Updated Title", total_value=75000)

        updated, audit = engine.update_contract(contract, updates)
        assert updated.title == "Updated Title"
        assert updated.total_value == 75000
        assert audit.action.value == "updated"

    def test_cannot_update_active(self, engine, sample_create):
        contract, _ = engine.create_contract(sample_create)
        # Force status to active
        contract, _ = engine.transition_status(contract, ContractStatus.UNDER_REVIEW)
        contract, _ = engine.transition_status(contract, ContractStatus.APPROVED)
        contract, _ = engine.transition_status(contract, ContractStatus.ACTIVE)

        with pytest.raises(LifecycleError, match="Cannot update"):
            engine.update_contract(contract, ContractUpdate(title="Nope"))


class TestTransitions:
    def test_draft_to_under_review(self, engine, sample_create):
        contract, _ = engine.create_contract(sample_create)
        updated, audit = engine.transition_status(contract, ContractStatus.UNDER_REVIEW)

        assert updated.status == ContractStatus.UNDER_REVIEW
        assert audit.action.value == "status_changed"

    def test_full_lifecycle(self, engine, sample_create):
        contract, _ = engine.create_contract(sample_create)
        contract, _ = engine.transition_status(contract, ContractStatus.UNDER_REVIEW)
        contract, _ = engine.transition_status(contract, ContractStatus.APPROVED)
        contract, _ = engine.transition_status(contract, ContractStatus.ACTIVE)
        contract, _ = engine.transition_status(contract, ContractStatus.EXPIRED)
        contract, _ = engine.transition_status(contract, ContractStatus.TERMINATED)

        assert contract.status == ContractStatus.TERMINATED

    def test_invalid_transition_raises(self, engine, sample_create):
        contract, _ = engine.create_contract(sample_create)

        with pytest.raises(LifecycleError, match="Cannot transition"):
            engine.transition_status(contract, ContractStatus.ACTIVE)

    def test_terminated_is_terminal(self, engine, sample_create):
        contract, _ = engine.create_contract(sample_create)
        contract, _ = engine.transition_status(contract, ContractStatus.TERMINATED)

        with pytest.raises(LifecycleError, match="none"):
            engine.transition_status(contract, ContractStatus.DRAFT)

    def test_get_valid_transitions(self, engine):
        transitions = engine.get_valid_transitions(ContractStatus.DRAFT)
        assert "under_review" in transitions
        assert "terminated" in transitions
        assert "active" not in transitions


class TestAmendment:
    def test_amend_active_contract(self, engine, sample_create):
        contract, _ = engine.create_contract(sample_create)
        contract, _ = engine.transition_status(contract, ContractStatus.UNDER_REVIEW)
        contract, _ = engine.transition_status(contract, ContractStatus.APPROVED)
        contract, _ = engine.transition_status(contract, ContractStatus.ACTIVE)

        amendment_req = AmendmentCreate(
            reason="Increase contract value",
            changes={"total_value": 75000},
            amended_by="manager",
        )
        updated, amendment, audit = engine.create_amendment(contract, amendment_req)

        assert updated.status == ContractStatus.AMENDED
        assert updated.version == 2
        assert updated.total_value == 75000
        assert amendment.version_before == 1
        assert amendment.version_after == 2
        assert audit.action.value == "amended"

    def test_cannot_amend_draft(self, engine, sample_create):
        contract, _ = engine.create_contract(sample_create)

        with pytest.raises(LifecycleError, match="Cannot amend"):
            engine.create_amendment(
                contract,
                AmendmentCreate(reason="Test", changes={"title": "New"}),
            )
