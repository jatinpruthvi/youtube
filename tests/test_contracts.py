"""INF-06 — the eleven boundary contracts, and the fixtures that police them.

The names are checked against ``SYSTEM_DESIGN.md`` §4 rather than against the
package: a contract that exists only in code, or only in the document, is the
drift the freeze exists to prevent.
"""

from __future__ import annotations

import json
import pathlib
import re

import pytest
from pydantic import ValidationError

from factory.contracts import (
    CONTRACTS,
    ApprovalRecord,
    Contract,
    ContractVersionMismatch,
    CostEvent,
    DataBrief,
    QCReport,
    SceneGraph,
    content_hash,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "contracts"
SPEC = (ROOT / "docs" / "SYSTEM_DESIGN.md").read_text(encoding="utf-8")
SPEC_NAMES = re.findall(r"^\| `([A-Z][A-Za-z]+)` \|", SPEC.split("## 4.")[1].split("## 5.")[0], re.M)


def load(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_registry_matches_the_frozen_specification() -> None:
    assert len(SPEC_NAMES) == 11, SPEC_NAMES
    assert set(CONTRACTS) == set(SPEC_NAMES)


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_valid_fixture_parses(name: str) -> None:
    model = CONTRACTS[name].from_payload(load(FIX / "valid" / f"{name}.json"))
    assert model.schema_version == "1.0"
    assert model.contract_name == name


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_invalid_fixture_is_refused_for_the_stated_reason(name: str) -> None:
    expect = load(FIX / "index.json")[name]["expect"]
    with pytest.raises(ValidationError) as exc:
        CONTRACTS[name].from_payload(load(FIX / "invalid" / f"{name}.json"))
    assert expect in str(exc.value), f"{name}: expected {expect!r} in the error"


def test_future_schema_is_refused_before_field_validation() -> None:
    payload = load(FIX / "invalid" / "SchemaV2.json")
    with pytest.raises(ContractVersionMismatch) as exc:
        CONTRACTS["TopicBrief"].from_payload(payload)
    assert "2.0" in str(exc.value)


def test_contracts_are_frozen() -> None:
    model = CONTRACTS["RenderSpec"].from_payload(load(FIX / "valid" / "RenderSpec.json"))
    with pytest.raises(ValidationError):
        model.fps = 30  # type: ignore[misc]


def test_unknown_fields_are_refused() -> None:
    payload = load(FIX / "valid" / "FactRecord.json") | {"commentary": "the LLM wrote this"}
    with pytest.raises(ValidationError):
        CONTRACTS["FactRecord"].from_payload(payload)


def test_content_hash_is_stable_and_sensitive() -> None:
    payload = load(FIX / "valid" / "DataBrief.json")
    a = CONTRACTS["DataBrief"].from_payload(payload)
    b = CONTRACTS["DataBrief"].from_payload(json.loads(json.dumps(payload)))
    assert content_hash(a) == content_hash(b)
    changed = json.loads(json.dumps(payload)) | {"episode_id": "fixture-ep02"}
    assert content_hash(CONTRACTS["DataBrief"].from_payload(changed)) != content_hash(a)


def test_qc_checks_the_raster_the_preset_produces() -> None:
    """The round-11 finding: launch QC must not pin a 4K raster."""
    report = QCReport.from_payload(load(FIX / "valid" / "QCReport.json"))
    assert (report.width, report.height) == (2560, 1440)
    with pytest.raises(ValidationError):
        QCReport.from_payload(load(FIX / "invalid" / "RenderSpec.json") | {"checks": []})


def test_scene_graph_refuses_a_fact_the_brief_does_not_have() -> None:
    brief = DataBrief.from_payload(load(FIX / "valid" / "DataBrief.json"))
    graph = SceneGraph.from_payload(load(FIX / "valid" / "SceneGraph.json"))
    graph.validate_against(brief)  # fixtures agree

    payload = load(FIX / "valid" / "SceneGraph.json")
    payload["acts"][0]["scenes"][0]["facts"] = ["F250"]
    stray = SceneGraph.from_payload(payload)
    with pytest.raises(ValueError, match="absent from the brief"):
        stray.validate_against(brief)


def test_cost_includes_failed_attempts() -> None:
    event = CostEvent.from_payload(load(FIX / "valid" / "CostEvent.json"))
    assert event.failed_attempts == 1
    assert event.actual_usd == pytest.approx(0.31)
    assert event.resource_minutes == pytest.approx(14.0)


def test_approval_requires_a_timezone() -> None:
    payload = load(FIX / "valid" / "ApprovalRecord.json")
    payload["decided_at"] = "2026-11-24T09:30:00"
    with pytest.raises(ValidationError, match="timezone-aware"):
        ApprovalRecord.from_payload(payload)


def test_every_contract_forbids_extra_and_is_versioned() -> None:
    for name, model in CONTRACTS.items():
        assert model.model_config.get("frozen") is True, name
        assert model.model_config.get("extra") == "forbid", name
        assert "schema_version" in model.model_fields, name
        assert issubclass(model, Contract)
