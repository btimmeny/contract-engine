"""Compliance and validation rules engine for contracts."""

from __future__ import annotations

from datetime import date

from models.contract import Contract, ContractStatus, ContractType


class ValidationError:
    """A single validation error."""

    def __init__(self, field: str, message: str, severity: str = "error") -> None:
        self.field = field
        self.message = message
        self.severity = severity  # "error", "warning", "info"

    def to_dict(self) -> dict[str, str]:
        return {"field": self.field, "message": self.message, "severity": self.severity}


class RulesEngine:
    """Validates contracts against business rules and policies."""

    def validate_contract(self, contract: Contract) -> list[ValidationError]:
        """Run all validation rules against a contract. Returns list of errors/warnings."""
        errors: list[ValidationError] = []

        errors.extend(self._validate_required_fields(contract))
        errors.extend(self._validate_dates(contract))
        errors.extend(self._validate_parties(contract))
        errors.extend(self._validate_value(contract))
        errors.extend(self._validate_type_specific(contract))

        return errors

    def validate_for_activation(self, contract: Contract) -> list[ValidationError]:
        """Validate that a contract is ready to become ACTIVE."""
        errors = self.validate_contract(contract)

        if not contract.effective_date:
            errors.append(ValidationError("effective_date", "Effective date is required before activation."))
        if not contract.party_ids:
            errors.append(ValidationError("party_ids", "At least one party must be assigned before activation."))
        if contract.total_value is None:
            errors.append(
                ValidationError("total_value", "Total value should be set before activation.", severity="warning")
            )

        return errors

    def validate_for_review(self, contract: Contract) -> list[ValidationError]:
        """Validate that a contract is ready for review."""
        errors: list[ValidationError] = []

        if not contract.title.strip():
            errors.append(ValidationError("title", "Contract must have a title."))
        if not contract.description.strip():
            errors.append(
                ValidationError("description", "Contract should have a description before review.", severity="warning")
            )

        return errors

    def check_conflicts(self, contract: Contract, existing_contracts: list[Contract]) -> list[ValidationError]:
        """Check for conflicts with existing contracts (overlapping parties, dates, types)."""
        errors: list[ValidationError] = []

        for existing in existing_contracts:
            if existing.id == contract.id:
                continue
            if existing.status in (ContractStatus.TERMINATED, ContractStatus.EXPIRED):
                continue

            # Check for overlapping parties and types
            overlapping_parties = set(contract.party_ids) & set(existing.party_ids)
            if overlapping_parties and contract.contract_type == existing.contract_type:
                # Check date overlap
                if self._dates_overlap(contract, existing):
                    errors.append(
                        ValidationError(
                            "party_ids",
                            f"Potential conflict with contract {existing.id}: "
                            f"same type ({contract.contract_type}) with overlapping parties "
                            f"({', '.join(overlapping_parties)}) and dates.",
                            severity="warning",
                        )
                    )

        return errors

    # ── Private validation methods ────────────────────────────────────

    def _validate_required_fields(self, contract: Contract) -> list[ValidationError]:
        errors: list[ValidationError] = []
        if not contract.title.strip():
            errors.append(ValidationError("title", "Title is required."))
        if not contract.contract_type:
            errors.append(ValidationError("contract_type", "Contract type is required."))
        return errors

    def _validate_dates(self, contract: Contract) -> list[ValidationError]:
        errors: list[ValidationError] = []
        if contract.effective_date and contract.expiration_date:
            if contract.expiration_date <= contract.effective_date:
                errors.append(
                    ValidationError("expiration_date", "Expiration date must be after effective date.")
                )
        if contract.expiration_date and contract.expiration_date < date.today():
            errors.append(
                ValidationError(
                    "expiration_date", "Expiration date is in the past.", severity="warning"
                )
            )
        return errors

    def _validate_parties(self, contract: Contract) -> list[ValidationError]:
        errors: list[ValidationError] = []
        if contract.contract_type != ContractType.NDA and not contract.party_ids:
            errors.append(
                ValidationError(
                    "party_ids", "At least one party should be assigned.", severity="warning"
                )
            )
        return errors

    def _validate_value(self, contract: Contract) -> list[ValidationError]:
        errors: list[ValidationError] = []
        if contract.total_value is not None and contract.total_value < 0:
            errors.append(ValidationError("total_value", "Total value cannot be negative."))
        if contract.total_value is not None and contract.total_value > 100_000_000:
            errors.append(
                ValidationError(
                    "total_value",
                    "Contract value exceeds $100M threshold — requires executive approval.",
                    severity="warning",
                )
            )
        return errors

    def _validate_type_specific(self, contract: Contract) -> list[ValidationError]:
        """Type-specific validation rules."""
        errors: list[ValidationError] = []

        if contract.contract_type == ContractType.MASTER_AGREEMENT:
            if contract.expiration_date is None:
                errors.append(
                    ValidationError(
                        "expiration_date",
                        "Master agreements should have an expiration date.",
                        severity="warning",
                    )
                )

        if contract.contract_type == ContractType.SLA:
            if not contract.description:
                errors.append(
                    ValidationError(
                        "description",
                        "SLA contracts must include a description of service level targets.",
                        severity="warning",
                    )
                )

        return errors

    def _dates_overlap(self, a: Contract, b: Contract) -> bool:
        """Check if two contracts have overlapping date ranges."""
        if not a.effective_date or not b.effective_date:
            return True  # Conservative — treat missing dates as potential overlap

        a_end = a.expiration_date or date(9999, 12, 31)
        b_end = b.expiration_date or date(9999, 12, 31)

        return a.effective_date <= b_end and b.effective_date <= a_end
