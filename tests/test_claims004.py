"""Tests for app-004 statement schemas and the claim-source validator.

Author: Leif Naess
"""

import psycopg
import pytest
from pydantic import ValidationError

from apps.m004_transparency.claims import (
    MissingFindingError,
    UnresolvableSourceError,
    validate_statement,
)
from apps.m004_transparency.risk import detect_signals
from apps.m004_transparency.schemas import DueDiligenceStatement
from apps.m004_transparency.store import init_app_schema, seed_portfolio
from tests.statements004 import valid_statement, with_bad_ref


@pytest.fixture
def portfolio(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_portfolio(db_conn)
    return db_conn


def _sourced(text: str, refs: list[str]) -> dict[str, object]:
    return {"text": text, "source_refs": refs}


def _minimal(sections: list[dict[str, object]]) -> dict[str, object]:
    return {"sections": sections}


def _section(key: str, claims: list[dict[str, object]]) -> dict[str, object]:
    return {"section": key, "title": key.title(), "claims": claims}


def test_claim_without_source_is_malformed() -> None:
    with pytest.raises(ValidationError):
        DueDiligenceStatement.model_validate(
            _minimal(
                [
                    _section("organisation", [_sourced("An orphan claim.", [])]),
                    _section("risk_findings", [_sourced("x", ["supplier:a"])]),
                    _section("measures", [_sourced("x", ["supplier:a"])]),
                ]
            )
        )


def test_extra_fields_forbidden() -> None:
    claim = {"text": "x", "source_refs": ["supplier:a"], "confidence": 0.9}
    with pytest.raises(ValidationError):
        DueDiligenceStatement.model_validate(
            _minimal(
                [
                    _section("organisation", [claim]),
                    _section("risk_findings", [_sourced("x", ["supplier:a"])]),
                    _section("measures", [_sourced("x", ["supplier:a"])]),
                ]
            )
        )


def test_all_three_sections_required_in_order() -> None:
    two = [
        _section("organisation", [_sourced("x", ["supplier:a"])]),
        _section("measures", [_sourced("x", ["supplier:a"])]),
    ]
    with pytest.raises(ValidationError):
        DueDiligenceStatement.model_validate(_minimal(two))
    shuffled = [
        _section("risk_findings", [_sourced("x", ["supplier:a"])]),
        _section("organisation", [_sourced("x", ["supplier:a"])]),
        _section("measures", [_sourced("x", ["supplier:a"])]),
    ]
    with pytest.raises(ValidationError):
        DueDiligenceStatement.model_validate(_minimal(shuffled))


def test_valid_statement_passes(portfolio: psycopg.Connection) -> None:
    signals = detect_signals(portfolio)
    statement = DueDiligenceStatement.model_validate(valid_statement(signals))
    validate_statement(portfolio, statement, signals)


def test_unresolvable_ref_rejected(portfolio: psycopg.Connection) -> None:
    signals = detect_signals(portfolio)
    statement = DueDiligenceStatement.model_validate(
        with_bad_ref(valid_statement(signals))
    )
    with pytest.raises(UnresolvableSourceError) as exc_info:
        validate_statement(portfolio, statement, signals)
    assert "supplier:port-ghost" in str(exc_info.value)


def test_missing_flagged_supplier_rejected(portfolio: psycopg.Connection) -> None:
    signals = detect_signals(portfolio)
    payload = valid_statement(signals)
    findings = payload["sections"][1]
    findings["claims"] = [
        c for c in findings["claims"] if "supplier:port-weld" not in c["source_refs"]
    ]
    statement = DueDiligenceStatement.model_validate(payload)
    with pytest.raises(MissingFindingError) as exc_info:
        validate_statement(portfolio, statement, signals)
    assert "port-weld" in str(exc_info.value)
