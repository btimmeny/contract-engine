"""Tests for the approval workflow engine."""

import pytest

from engine.workflow_engine import WorkflowEngine, WorkflowError
from models.workflow import ApprovalChainCreate, ApprovalDecision, ApprovalStatus, ApprovalStepCreate


@pytest.fixture
def engine():
    return WorkflowEngine()


@pytest.fixture
def sample_chain_request():
    return ApprovalChainCreate(
        contract_id="CTR-TEST",
        name="Standard Approval",
        steps=[
            ApprovalStepCreate(approver_id="user-mgr", approver_name="Manager", order=1),
            ApprovalStepCreate(approver_id="user-vp", approver_name="VP", order=2),
            ApprovalStepCreate(approver_id="user-legal", approver_name="Legal", order=3),
        ],
    )


class TestCreateChain:
    def test_creates_chain(self, engine, sample_chain_request):
        chain = engine.create_chain(sample_chain_request)
        assert chain.status == ApprovalStatus.PENDING
        assert len(chain.steps) == 3
        assert chain.steps[0].order == 1

    def test_steps_ordered(self, engine, sample_chain_request):
        chain = engine.create_chain(sample_chain_request)
        orders = [s.order for s in chain.steps]
        assert orders == [1, 2, 3]


class TestApprovalDecisions:
    def test_approve_first_step(self, engine, sample_chain_request):
        chain = engine.create_chain(sample_chain_request)
        first_step_id = chain.steps[0].id

        updated, audit = engine.submit_decision(
            chain, first_step_id, ApprovalDecision.APPROVED, actor="user-mgr"
        )
        assert updated.steps[0].decision == ApprovalDecision.APPROVED
        assert updated.status == ApprovalStatus.IN_PROGRESS

    def test_approve_all_steps(self, engine, sample_chain_request):
        chain = engine.create_chain(sample_chain_request)

        for step in chain.steps:
            chain, _ = engine.submit_decision(
                chain, step.id, ApprovalDecision.APPROVED, actor=step.approver_id
            )

        assert chain.status == ApprovalStatus.APPROVED
        assert chain.is_fully_approved

    def test_reject_stops_chain(self, engine, sample_chain_request):
        chain = engine.create_chain(sample_chain_request)
        first_step_id = chain.steps[0].id

        updated, _ = engine.submit_decision(
            chain, first_step_id, ApprovalDecision.REJECTED, actor="user-mgr", comments="Not ready"
        )
        assert updated.status == ApprovalStatus.REJECTED

    def test_cannot_decide_out_of_order(self, engine, sample_chain_request):
        chain = engine.create_chain(sample_chain_request)
        second_step_id = chain.steps[1].id

        with pytest.raises(WorkflowError, match="not the current step"):
            engine.submit_decision(chain, second_step_id, ApprovalDecision.APPROVED, actor="user-vp")

    def test_cannot_decide_twice(self, engine, sample_chain_request):
        chain = engine.create_chain(sample_chain_request)
        first_step_id = chain.steps[0].id

        chain, _ = engine.submit_decision(chain, first_step_id, ApprovalDecision.APPROVED, actor="user-mgr")

        with pytest.raises(WorkflowError, match="already has decision"):
            engine.submit_decision(chain, first_step_id, ApprovalDecision.APPROVED, actor="user-mgr")


class TestCancelChain:
    def test_cancel_pending(self, engine, sample_chain_request):
        chain = engine.create_chain(sample_chain_request)
        cancelled, audit = engine.cancel_chain(chain, actor="admin", reason="No longer needed")

        assert cancelled.status == ApprovalStatus.CANCELLED

    def test_cannot_cancel_approved(self, engine, sample_chain_request):
        chain = engine.create_chain(sample_chain_request)
        for step in chain.steps:
            chain, _ = engine.submit_decision(chain, step.id, ApprovalDecision.APPROVED, actor=step.approver_id)

        with pytest.raises(WorkflowError, match="Cannot cancel"):
            engine.cancel_chain(chain, actor="admin")
