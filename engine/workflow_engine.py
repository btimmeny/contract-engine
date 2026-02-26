"""Approval workflow engine — manages approval chains for contracts."""

from __future__ import annotations

from datetime import datetime

from models.audit import AuditAction, AuditEntry
from models.workflow import (
    ApprovalChain,
    ApprovalChainCreate,
    ApprovalDecision,
    ApprovalStatus,
    ApprovalStep,
)


class WorkflowError(Exception):
    """Raised when an approval workflow operation is invalid."""


class WorkflowEngine:
    """Manages approval chains — creation, decisions, and status tracking."""

    def create_chain(self, request: ApprovalChainCreate) -> ApprovalChain:
        """Create an approval chain with ordered steps."""
        steps: list[ApprovalStep] = []
        for step_req in sorted(request.steps, key=lambda s: s.order):
            step = ApprovalStep(
                approver_id=step_req.approver_id,
                approver_name=step_req.approver_name,
                order=step_req.order,
                required=step_req.required,
                threshold_min=step_req.threshold_min,
                threshold_max=step_req.threshold_max,
            )
            steps.append(step)

        chain = ApprovalChain(
            contract_id=request.contract_id,
            name=request.name,
            steps=steps,
        )
        return chain

    def submit_decision(
        self,
        chain: ApprovalChain,
        step_id: str,
        decision: ApprovalDecision,
        actor: str,
        comments: str = "",
    ) -> tuple[ApprovalChain, AuditEntry]:
        """Submit an approval or rejection for a specific step."""
        if chain.status in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED, ApprovalStatus.CANCELLED):
            raise WorkflowError(f"Approval chain is already in terminal status: {chain.status}")

        # Find the step
        target_step: ApprovalStep | None = None
        for step in chain.steps:
            if step.id == step_id:
                target_step = step
                break

        if target_step is None:
            raise WorkflowError(f"Approval step {step_id} not found in chain {chain.id}")

        if target_step.decision != ApprovalDecision.PENDING:
            raise WorkflowError(f"Step {step_id} already has decision: {target_step.decision}")

        # Verify this is the current step (enforce order)
        current = chain.current_step
        if current is not None and current.id != step_id:
            raise WorkflowError(
                f"Step {step_id} is not the current step. Current step is {current.id} (order {current.order})."
            )

        # Apply the decision
        target_step.decision = decision
        target_step.decided_at = datetime.utcnow()
        target_step.comments = comments

        # Update chain status
        if decision == ApprovalDecision.REJECTED:
            chain.status = ApprovalStatus.REJECTED
        elif chain.is_fully_approved:
            chain.status = ApprovalStatus.APPROVED
        else:
            chain.status = ApprovalStatus.IN_PROGRESS

        chain.updated_at = datetime.utcnow()

        audit_action = AuditAction.APPROVED if decision == ApprovalDecision.APPROVED else AuditAction.REJECTED
        audit = AuditEntry(
            entity_type="approval_chain",
            entity_id=chain.id,
            action=audit_action,
            actor=actor,
            details={
                "step_id": step_id,
                "decision": decision.value,
                "comments": comments,
                "chain_status": chain.status.value,
                "contract_id": chain.contract_id,
            },
        )

        return chain, audit

    def cancel_chain(self, chain: ApprovalChain, actor: str, reason: str = "") -> tuple[ApprovalChain, AuditEntry]:
        """Cancel an approval chain."""
        if chain.status in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED):
            raise WorkflowError(f"Cannot cancel chain in {chain.status} status.")

        chain.status = ApprovalStatus.CANCELLED
        chain.updated_at = datetime.utcnow()

        audit = AuditEntry(
            entity_type="approval_chain",
            entity_id=chain.id,
            action=AuditAction.STATUS_CHANGED,
            actor=actor,
            details={"status": "cancelled", "reason": reason, "contract_id": chain.contract_id},
        )

        return chain, audit

    def get_applicable_steps(self, chain: ApprovalChain, contract_value: float | None) -> list[ApprovalStep]:
        """Return only the steps that apply based on contract value thresholds."""
        if contract_value is None:
            return chain.steps

        applicable: list[ApprovalStep] = []
        for step in chain.steps:
            if step.threshold_min is not None and contract_value < step.threshold_min:
                continue
            if step.threshold_max is not None and contract_value > step.threshold_max:
                continue
            applicable.append(step)

        return applicable
