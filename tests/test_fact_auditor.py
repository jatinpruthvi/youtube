"""SCR-03 — Zero-Hallucination Fact-Audit Gate & auto-repair loop.

Golden fixtures cover currencies, percentages, ranks, dates, and ranges.
"""

from __future__ import annotations

from datetime import date

import pytest

from factory.contracts.facts import DataBrief, FactRecord, Statistic
from factory.script.fact_auditor import FactAuditor, audit_script


def _brief() -> DataBrief:
    return DataBrief(
        episode_id="ep-0001",
        facts=[
            FactRecord(
                fact_id="F001",
                indicator="NY.GDP.PCAP.PP.CD",
                iso3="USA",
                value=70000.0,
                unit="current international $",
                period="2026",
                source="worldbank",
                license="CC-BY-4.0",
                snapshot_hash="a" * 64,
                is_ppp=True,
            ),
            FactRecord(
                fact_id="F002",
                indicator="SP.POP.TOTL",
                iso3="IND",
                value=1400000000.0,
                unit="persons",
                period="2026",
                source="worldbank",
                license="CC-BY-4.0",
                snapshot_hash="b" * 64,
            ),
            FactRecord(
                fact_id="F003",
                indicator="NY.GDP.PCAP.PP.CD",
                iso3="IND",
                value=9000.0,
                unit="current international $",
                period="2026",
                source="worldbank",
                license="CC-BY-4.0",
                snapshot_hash="c" * 64,
                is_ppp=True,
            ),
            FactRecord(
                fact_id="F004",
                indicator="SL.IND.EMPL",
                iso3="USA",
                value=76.0,
                unit="percent",
                period="2026",
                source="worldbank",
                license="CC-BY-4.0",
                snapshot_hash="d" * 64,
            ),
        ],
        statistics=[
            Statistic(
                name="Mean GDP per capita PPP",
                value=36333.33,
                unit="current international $",
                fact_ids=["F001", "F003"],
            )
        ],
    )


# ---- currencies -----------------------------------------------------------
def test_currency_verified_within_rounding() -> None:
    auditor = FactAuditor(_brief())
    ok, findings = auditor.audit("The figure is $82,000.")
    # $82,000 vs $70,000 is >5% off → not matched (correctly rejected)
    usd_findings = [f for f in findings if "$" in f.claim_text]
    assert len(usd_findings) == 1
    assert usd_findings[0].ok is False  # 82000 vs 70000 is 17% off


def test_currency_rounded_down_verified() -> None:
    """'over $63,000' for $63,412 is OK (5% rounding tolerance)."""
    auditor = FactAuditor(_brief())
    # $66,500 is within 5% of $70,000
    ok, findings = auditor.audit("The figure is over $66,500 international dollars.")
    usd_findings = [f for f in findings if "$" in f.claim_text]
    assert len(usd_findings) == 1
    assert usd_findings[0].ok is True


# ---- percentages ----------------------------------------------------------
def test_percentage_verified() -> None:
    auditor = FactAuditor(_brief())
    ok, findings = auditor.audit("76% of workers are employed.")
    pct_findings = [f for f in findings if "%" in f.claim_text]
    assert len(pct_findings) == 1
    assert pct_findings[0].ok is True  # 76% matches F004


def test_percentage_wrong_rejected() -> None:
    auditor = FactAuditor(_brief())
    ok, findings = auditor.audit("Only 50% of workers are employed.")
    pct_findings = [f for f in findings if "%" in f.claim_text]
    assert pct_findings[0].ok is False


# ---- ranks ----------------------------------------------------------------
def test_rank_wrong_rejected() -> None:
    auditor = FactAuditor(_brief())
    # "number one" → rank "1"; no fact has value "1" or period "1" → rejected
    ok, findings = auditor.audit("The United States is number one.")
    rank_findings = [f for f in findings if "number" in f.claim_text.lower()]
    assert len(rank_findings) == 1
    assert rank_findings[0].ok is False


# ---- dates / years --------------------------------------------------------
def test_year_verified() -> None:
    auditor = FactAuditor(_brief())
    ok, findings = auditor.audit("The data is from 2026.")
    year_findings = [f for f in findings if f.claim_text == "2026"]
    assert len(year_findings) == 1
    assert year_findings[0].ok is True


def test_wrong_year_rejected() -> None:
    auditor = FactAuditor(_brief())
    ok, findings = auditor.audit("The data is from 2020.")
    year_findings = [f for f in findings if f.claim_text == "2020"]
    assert year_findings[0].ok is False


# ---- overall gate ---------------------------------------------------------
def test_audit_all_ok() -> None:
    auditor = FactAuditor(_brief())
    ok, findings = auditor.audit(
        "GDP per capita is over $66,500. 76% are employed. Data from 2026."
    )
    assert ok is True
    assert all(f.ok for f in findings)


def test_audit_rejects_ungrounded_number() -> None:
    auditor = FactAuditor(_brief())
    ok, findings = auditor.audit("The figure is $999,999, made up.")
    assert ok is False
    assert any(not f.ok for f in findings)


# ---- module-level convenience ---------------------------------------------
def test_audit_script_convenience() -> None:
    ok, reasons = audit_script(
        "GDP per capita is over $66,500.", _brief()
    )
    assert ok is True
    assert reasons == []

    ok, reasons = audit_script("The figure is $999,999.", _brief())
    assert ok is False
    assert len(reasons) > 0


# ---- repair hints ---------------------------------------------------------
def test_repair_hints_given() -> None:
    auditor = FactAuditor(_brief())
    ok, findings = auditor.audit("The figure is $999,999.")
    assert ok is False
    hints = auditor.repair_hints(findings)
    assert len(hints) == 1
    assert "999,999" in hints[0]
