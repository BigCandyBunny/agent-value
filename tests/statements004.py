"""Helpers building app-004 statement payloads from live signals.

Author: Leif Naess
"""

import copy
from typing import Any

from apps.m004_transparency.risk import RiskSignal


def valid_statement(signals: list[RiskSignal]) -> dict[str, Any]:
    """A statement covering every flagged supplier with resolvable refs.

    Author: Leif Naess
    """
    flagged = sorted({s.supplier_id for s in signals})
    findings = [
        {
            "text": f"Elevated supply-chain risk identified for {sid}.",
            "source_refs": sorted(
                {r for s in signals if s.supplier_id == sid for r in s.source_refs}
            ),
        }
        for sid in flagged
    ]
    return {
        "sections": [
            {
                "section": "organisation",
                "title": "Organisasjon og leverandørkjede",
                "claims": [
                    {
                        "text": "The portfolio spans tier-1 and tier-2 suppliers.",
                        "source_refs": ["supplier:port-jylland"],
                    }
                ],
            },
            {
                "section": "risk_findings",
                "title": "Vesentlige risikoforhold",
                "claims": findings,
            },
            {
                "section": "measures",
                "title": "Tiltak",
                "claims": [
                    {
                        "text": "Commission an independent social audit of the "
                        "highest-risk supplier.",
                        "source_refs": ["supplier:port-textil"],
                    }
                ],
            },
        ]
    }


def with_bad_ref(statement: dict[str, Any]) -> dict[str, Any]:
    """The same statement with an unresolvable ref planted in section one.

    Author: Leif Naess
    """
    bad = copy.deepcopy(statement)
    bad["sections"][0]["claims"][0]["source_refs"] = ["supplier:port-ghost"]
    return bad
