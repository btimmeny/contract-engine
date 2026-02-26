"""Template engine — assembles contracts from clause templates with variable substitution."""

from __future__ import annotations

import re
from typing import Any

from models.clause import Clause, ContractTemplate


class TemplateEngine:
    """Assembles contract text from templates and performs variable substitution."""

    VARIABLE_PATTERN = re.compile(r"\{\{(\w+)\}\}")

    def render_clause(self, clause: Clause, variables: dict[str, Any]) -> str:
        """Render a single clause with variable substitution.

        Variables in the clause body use {{variable_name}} syntax.
        """
        rendered = clause.body
        for match in self.VARIABLE_PATTERN.finditer(clause.body):
            var_name = match.group(1)
            if var_name in variables:
                rendered = rendered.replace(match.group(0), str(variables[var_name]))
        return rendered

    def render_template(
        self,
        template: ContractTemplate,
        clauses: list[Clause],
        variables: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Render all clauses in a template with variable substitution.

        Args:
            template: The contract template defining clause order.
            clauses: All available clauses (will be filtered to template's clause_ids).
            variables: Variable values for substitution.

        Returns:
            Ordered list of rendered clause dicts with id, title, type, and rendered body.
        """
        clause_map = {c.id: c for c in clauses}
        rendered_clauses: list[dict[str, Any]] = []

        for clause_id in template.clause_ids:
            clause = clause_map.get(clause_id)
            if clause is None:
                continue

            rendered_body = self.render_clause(clause, variables)
            rendered_clauses.append({
                "clause_id": clause.id,
                "title": clause.title,
                "clause_type": clause.clause_type.value,
                "body": rendered_body,
                "mandatory": clause.mandatory,
            })

        return rendered_clauses

    def extract_variables(self, clause: Clause) -> list[str]:
        """Extract all variable names from a clause body."""
        return list(set(self.VARIABLE_PATTERN.findall(clause.body)))

    def validate_variables(self, clause: Clause, variables: dict[str, Any]) -> list[str]:
        """Return list of required variables that are missing from the provided values."""
        required = self.extract_variables(clause)
        return [v for v in required if v not in variables]

    def get_missing_variables(
        self, template: ContractTemplate, clauses: list[Clause], variables: dict[str, Any]
    ) -> dict[str, list[str]]:
        """For a full template, return a mapping of clause_id -> missing variable names."""
        clause_map = {c.id: c for c in clauses}
        missing: dict[str, list[str]] = {}

        for clause_id in template.clause_ids:
            clause = clause_map.get(clause_id)
            if clause is None:
                continue
            clause_missing = self.validate_variables(clause, variables)
            if clause_missing:
                missing[clause_id] = clause_missing

        return missing
