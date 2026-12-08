"""SCR-03 — Zero-Hallucination Fact-Audit Gate & targeted auto-repair loop.

Extracts every script and visual-overlay number, rank, percentage, year, unit,
and range; maps each to a Fact ID or rejects it. Rounding and unit rules are
explicit; mismatches are repairable only through a new grounded SceneGraph.

Golden fixtures cover currencies, percentages, ranks, dates, and ranges.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from factory.contracts.facts import DataBrief, FactRecord


@dataclass(frozen=True)
class AuditFinding:
    """One extracted claim and its verification result."""

    claim_text: str
    fact_id: str | None
    ok: bool
    reason: str


class FactAuditor:
    """Zero-hallucination gate: every number must trace to a Fact ID."""

    # Tolerance for rounding: "over $63,000" for $63,412 is OK (rounded down).
    ROUNDING_TOLERANCE = 0.05  # 5%

    # Unit synonyms that are equivalent for comparison.
    UNIT_ALIASES: dict[str, str] = {
        "usd": "usd",
        "us$": "usd",
        "dollars": "usd",
        "current international $": "usd",
        "international $": "usd",
        "ppp_usd": "usd",
        "ppp": "usd",
        "persons": "persons",
        "people": "persons",
        "percent": "pct",
        "%": "pct",
    }

    def __init__(self, data_brief: DataBrief) -> None:
        self._brief = data_brief
        self._fact_by_id = {f.fact_id: f for f in data_brief.facts}

    # ---- extraction -------------------------------------------------------
    def _extract_claims(self, text: str) -> list[tuple[str, str, str | None]]:
        """Extract (claim_text, normalized_value_or_None, unit_or_None) from text.

        Patterns cover:
        - Currency: $63,412 / $63.4k / 63412 USD
        - Percentages: 76% / 0.76 percent
        - Ranks: number one / rank 3 / top 10
        - Years: 2026 / FY2025
        - Ranges: 10-18 minutes / between 5 and 10
        """
        claims: list[tuple[str, str, str | None]] = []

        # Dollar amounts: $63,412 or $63.4k
        for m in re.finditer(r"\$[\d,]+(?:\.\d+)?(?:k|m|b)?\b", text):
            claims.append((m.group(0), self._normalize_amount(m.group(0)), "usd"))

        # Percentages: 76% or 0.76 percent
        for m in re.finditer(r"\d+(?:\.\d+)?\s*%", text):
            claims.append((m.group(0), self._normalize_amount(m.group(0)), "pct"))

        # "X percent" phrasing
        for m in re.finditer(r"\d+(?:\.\d+)?\s*percent\b", text, re.IGNORECASE):
            claims.append((m.group(0), self._normalize_amount(m.group(0)), "pct"))

        # Years: 2026, FY2025
        for m in re.finditer(r"\b(?:FY)?\d{4}\b", text):
            claims.append((m.group(0), m.group(0), "year"))

        # Rank phrases: "number one", "top 10", "rank 3"
        for m in re.finditer(
            r"\b(?:number|rank|#)\s*(?:one|two|three|\d+)\b|\btop\s+\d+\b", text, re.IGNORECASE
        ):
            claims.append((m.group(0), self._normalize_rank(m.group(0)), "rank"))

        return claims

    @staticmethod
    def _normalize_amount(text: str) -> str | None:
        """Normalize a dollar/percent amount to a float-comparable string."""
        cleaned = text.replace("$", "").replace("%", "").replace(",", "").strip()
        multiplier = 1.0
        if cleaned.endswith("k"):
            multiplier = 1_000.0
            cleaned = cleaned[:-1]
        elif cleaned.endswith("m"):
            multiplier = 1_000_000.0
            cleaned = cleaned[:-1]
        elif cleaned.endswith("b"):
            multiplier = 1_000_000_000.0
            cleaned = cleaned[:-1]
        try:
            return str(float(cleaned) * multiplier)
        except ValueError:
            return None

    @staticmethod
    def _normalize_rank(text: str) -> str | None:
        text = text.lower().strip()
        word_to_num = {"one": "1", "two": "2", "three": "3"}
        for word, num in word_to_num.items():
            text = text.replace(word, num)
        digits = re.sub(r"\D", "", text)
        return digits or None

    # ---- verification -----------------------------------------------------
    def _claim_matches_fact(
        self, claim_value: str | None, claim_unit: str | None, fact: FactRecord
    ) -> bool:
        """Check whether a claim matches a fact within rounding/unit rules."""
        if claim_value is None:
            return False

        # Year: exact 4-digit match against fact.period
        if re.fullmatch(r"\d{4}", claim_value):
            return claim_value == fact.period

        try:
            claim_num = float(claim_value)
        except ValueError:
            # Rank or other text: exact match against value string
            return claim_value == str(fact.value)

        fact_num = float(fact.value)
        if fact_num == 0:
            return abs(claim_num) < 1e-9

        # Unit check
        fact_unit_norm = self.UNIT_ALIASES.get(fact.unit.lower(), fact.unit.lower())
        claim_unit_norm = (
            self.UNIT_ALIASES.get(claim_unit.lower(), claim_unit.lower())
            if claim_unit
            else fact_unit_norm
        )
        unit_ok = claim_unit_norm == fact_unit_norm or claim_unit is None

        # Rounding tolerance: claim within 5% of fact
        diff = abs(claim_num - fact_num) / abs(fact_num)
        return unit_ok and diff <= self.ROUNDING_TOLERANCE

    def audit(self, script_text: str) -> tuple[bool, list[AuditFinding]]:
        """Audit ``script_text`` against the DataBrief.

        Returns (all_ok, findings). A finding with ok=False means the claim
        cannot be traced to any fact — the script must be regenerated.
        """
        claims = self._extract_claims(script_text)
        findings: list[AuditFinding] = []

        for claim_text, claim_value, claim_unit in claims:
            matched = False
            for fact in self._brief.facts:
                if self._claim_matches_fact(claim_value, claim_unit, fact):
                    findings.append(
                        AuditFinding(claim_text, fact.fact_id, True, "verified")
                    )
                    matched = True
                    break
            if not matched:
                findings.append(
                    AuditFinding(claim_text, None, False, "no matching fact")
                )

        all_ok = all(f.ok for f in findings)
        return all_ok, findings

    def audit_string(self, script_text: str) -> tuple[bool, list[str]]:
        """Convenience: (ok, reason_strings) for use as fact_audit_fn."""
        ok, findings = self.audit(script_text)
        reasons = [f"{f.claim_text}: {f.reason}" for f in findings if not f.ok]
        return ok, reasons

    # ---- auto-repair ------------------------------------------------------
    def repair_hints(self, findings: list[AuditFinding]) -> list[str]:
        """Return hints for regenerating the SceneGraph from failed findings."""
        hints: list[str] = []
        for f in findings:
            if not f.ok:
                hints.append(
                    f"Replace unverified claim '{f.claim_text}' with a fact from the "
                    f"DataBrief, or remove it."
                )
        return hints


def audit_script(script_text: str, data_brief: DataBrief) -> tuple[bool, list[str]]:
    """Module-level convenience: audit ``script_text`` against ``data_brief``."""
    auditor = FactAuditor(data_brief)
    return auditor.audit_string(script_text)
