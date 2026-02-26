"""Tests for the compliance and validation rules engine."""

from datetime import date

import pytest

from engine.rules import RulesEngine
from models.contract import Contract, ContractType


@pytest.fixture
def engine():
    return RulesEngine()


@pytest.fixture
def valid_contract():
    return Contract(
        title="Test Contract",
        contract_type=ContractType.SALES,
        description="A valid contract.",
        party_ids=["PTY-001"],
        effective_date=date(2026, 1, 1),
        expiration_date=date(2027, 1, 1),
        total_value=50000.00,
    )


class TestValidation:
    def test_valid_contract_passes(self, engine, valid_contract):
        errors = engine.validate_contract(valid_contract)
        # Should have no errors (may have warnings)
        actual_errors = [e for e in errors if e.severity == "error"]
        assert len(actual_errors) == 0

    def test_missing_title_fails(self, engine):
        contract = Contract(
            title="",
            contract_type=ContractType.SALES,
        )
        errors = engine.validate_contract(contract)
        error_fields = [e.field for e in errors if e.severity == "error"]
        assert "title" in error_fields

    def test_expiration_before_effective(self, engine):
        contract = Contract(
            title="Bad Dates",
            contract_type=ContractType.SALES,
            effective_date=date(2027, 1, 1),
            expiration_date=date(2026, 1, 1),
        )
        errors = engine.validate_contract(contract)
        error_fields = [e.field for e in errors if e.severity == "error"]
        assert "expiration_date" in error_fields

    def test_high_value_warning(self, engine):
        contract = Contract(
            title="Big Deal",
            contract_type=ContractType.SALES,
            total_value=200_000_000,
        )
        errors = engine.validate_contract(contract)
        warnings = [e for e in errors if e.severity == "warning" and e.field == "total_value"]
        assert len(warnings) > 0


class TestActivationValidation:
    def test_missing_effective_date(self, engine, valid_contract):
        valid_contract.effective_date = None
        errors = engine.validate_for_activation(valid_contract)
        error_fields = [e.field for e in errors if e.severity == "error"]
        assert "effective_date" in error_fields

    def test_missing_parties(self, engine, valid_contract):
        valid_contract.party_ids = []
        errors = engine.validate_for_activation(valid_contract)
        error_fields = [e.field for e in errors if e.severity == "error"]
        assert "party_ids" in error_fields


class TestConflictDetection:
    def test_detects_overlap(self, engine):
        contract_a = Contract(
            title="Contract A",
            contract_type=ContractType.SALES,
            party_ids=["PTY-001"],
            effective_date=date(2026, 1, 1),
            expiration_date=date(2026, 12, 31),
        )
        contract_b = Contract(
            title="Contract B",
            contract_type=ContractType.SALES,
            party_ids=["PTY-001"],
            effective_date=date(2026, 6, 1),
            expiration_date=date(2027, 6, 1),
        )

        errors = engine.check_conflicts(contract_a, [contract_b])
        assert len(errors) > 0
        assert "conflict" in errors[0].message.lower() or "overlap" in errors[0].message.lower()

    def test_no_conflict_different_types(self, engine):
        contract_a = Contract(
            title="Contract A",
            contract_type=ContractType.SALES,
            party_ids=["PTY-001"],
            effective_date=date(2026, 1, 1),
            expiration_date=date(2026, 12, 31),
        )
        contract_b = Contract(
            title="Contract B",
            contract_type=ContractType.NDA,
            party_ids=["PTY-001"],
            effective_date=date(2026, 6, 1),
            expiration_date=date(2027, 6, 1),
        )

        errors = engine.check_conflicts(contract_a, [contract_b])
        assert len(errors) == 0
