"""Tests for the template engine."""

import pytest

from engine.template_engine import TemplateEngine
from models.clause import Clause, ClauseType, ContractTemplate


@pytest.fixture
def engine():
    return TemplateEngine()


@pytest.fixture
def payment_clause():
    return Clause(
        id="CLS-PAY",
        title="Payment Terms",
        clause_type=ClauseType.PAYMENT,
        body="{{buyer_name}} shall pay {{seller_name}} the amount of ${{amount}} within {{days}} days of invoice.",
        variables=["buyer_name", "seller_name", "amount", "days"],
    )


@pytest.fixture
def termination_clause():
    return Clause(
        id="CLS-TERM",
        title="Termination",
        clause_type=ClauseType.TERMINATION,
        body="Either party may terminate this agreement with {{notice_days}} days written notice.",
        variables=["notice_days"],
    )


class TestRenderClause:
    def test_render_with_all_variables(self, engine, payment_clause):
        rendered = engine.render_clause(payment_clause, {
            "buyer_name": "Acme Corp",
            "seller_name": "WidgetCo",
            "amount": "50,000",
            "days": "30",
        })
        assert "Acme Corp" in rendered
        assert "WidgetCo" in rendered
        assert "$50,000" in rendered
        assert "30 days" in rendered

    def test_render_with_missing_variables(self, engine, payment_clause):
        rendered = engine.render_clause(payment_clause, {"buyer_name": "Acme"})
        assert "Acme" in rendered
        assert "{{seller_name}}" in rendered  # unresolved


class TestExtractVariables:
    def test_extract(self, engine, payment_clause):
        variables = engine.extract_variables(payment_clause)
        assert set(variables) == {"buyer_name", "seller_name", "amount", "days"}


class TestValidateVariables:
    def test_all_present(self, engine, payment_clause):
        missing = engine.validate_variables(payment_clause, {
            "buyer_name": "X", "seller_name": "Y", "amount": "1", "days": "30",
        })
        assert missing == []

    def test_some_missing(self, engine, payment_clause):
        missing = engine.validate_variables(payment_clause, {"buyer_name": "X"})
        assert "seller_name" in missing
        assert "amount" in missing


class TestRenderTemplate:
    def test_full_template(self, engine, payment_clause, termination_clause):
        template = ContractTemplate(
            id="TPL-001",
            name="Sales",
            contract_type="sales",
            clause_ids=["CLS-PAY", "CLS-TERM"],
        )

        rendered = engine.render_template(
            template,
            [payment_clause, termination_clause],
            {"buyer_name": "Acme", "seller_name": "Widget", "amount": "10000", "days": "30", "notice_days": "60"},
        )

        assert len(rendered) == 2
        assert "Acme" in rendered[0]["body"]
        assert "60 days" in rendered[1]["body"]

    def test_missing_clause_skipped(self, engine, payment_clause):
        template = ContractTemplate(
            id="TPL-002",
            name="Partial",
            contract_type="sales",
            clause_ids=["CLS-PAY", "CLS-MISSING"],
        )

        rendered = engine.render_template(template, [payment_clause], {})
        assert len(rendered) == 1
