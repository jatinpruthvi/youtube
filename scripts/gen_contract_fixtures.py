#!/usr/bin/env python3
"""Generate the golden fixtures for the eleven contracts (``INF-06``).

Each contract gets a **valid** payload and an **invalid** payload that violates
one of the "never carries" clauses in ``SYSTEM_DESIGN.md`` §4. The invalid case
records the error fragment the test must see, so a fixture cannot quietly stop
testing anything: if the mutation stops raising, the suite fails.

Run: ``python3 scripts/gen_contract_fixtures.py`` (rewrites ``tests/fixtures/contracts``).
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Callable

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from factory.contracts import CONTRACTS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tests", "fixtures", "contracts")
H1 = "a" * 64
H2 = "b" * 64
EP = "fixture-ep01"


def fact(fid: str = "F001") -> dict[str, Any]:
    return {
        "fact_id": fid,
        "indicator": "NY.GDP.PCAP.PP.CD",
        "iso3": "CHE",
        "value": 82400.0,
        "unit": "USD_PPP",
        "period": "2024",
        "source": "worldbank",
        "license": "CC-BY-4.0",
        "snapshot_hash": H1,
    }


def valid_payloads() -> dict[str, dict[str, Any]]:
    def scene(sid: str, tmpl: str, narration: str = (
        "Switzerland looks ordinary — but it reaches the top of the table."
    )) -> dict[str, Any]:
        return {
            "scene_id": sid,
            "template": tmpl,
            "narration": narration,
            "facts": ["F001"],
            "duration_s": 20.0,
        }

    acts = [
        {
            "index": 1,
            "title": "The top of the table",
            "scenes": [
                scene("s01", "BarChartRace"),
                scene("s02", "WorldChoroplethMap"),
                scene("s03", "SpotlightCountryCard"),
            ],
        }
    ]
    # 10–18 min total: pad with distinct-template scenes at 30 s each
    templates = ["DualSplitComparison", "HistoricalLineRace", "DistributionHistogram",
                 "AnimatedBubbleScatter", "ChapterTitleCard", "BarChartRace",
                 "WorldChoroplethMap", "SpotlightCountryCard", "DualSplitComparison",
                 "HistoricalLineRace", "DistributionHistogram", "AnimatedBubbleScatter",
                 "ChapterTitleCard", "BarChartRace", "WorldChoroplethMap",
                 "SpotlightCountryCard", "DualSplitComparison", "HistoricalLineRace",
                 "DistributionHistogram", "AnimatedBubbleScatter", "ChapterTitleCard",
                 "BarChartRace", "WorldChoroplethMap", "SpotlightCountryCard",
                 "DualSplitComparison", "HistoricalLineRace", "DistributionHistogram"]
    # s17 sits at the 450s midpoint; s30 is the final scene. The pacing linter
    # needs an inversion near the middle and a bridge in the last 10 seconds.
    mid_narration = "The ranking reverses — but actually the middle hides it."
    bridge_narration = "Next episode: the same money in a colder country."
    for i, tmpl in enumerate(templates, start=4):
        narration = "Every act ends on a comparison the viewer can argue with."
        if i == 17:
            narration = mid_narration
        elif i == 30:
            narration = bridge_narration
        acts[0]["scenes"].append(
            {"scene_id": f"s{i:02d}", "template": tmpl,
             "narration": narration,
             "facts": ["F001"], "duration_s": 30.0}
        )

    return {
        "TopicBrief": {
            "episode_id": EP,
            "query": "average salary switzerland take home 2026",
            "evidence": {"metric": "views_per_day", "value": 1840.0,
                         "source": "competitor outlier sample, 2026-11",
                         "measured_at": "2026-11-20"},
            "components": {"search_demand": 0.72, "niche_cpm": 0.80, "angle_novelty": 0.55},
            "score": 69.75,
            "slate_position": 1,
            "cluster": "salary-take-home",
        },
        "FactRecord": fact(),
        "DataBrief": {
            "episode_id": EP,
            "facts": [fact("F001"), fact("F002") | {"iso3": "NOR", "value": 74200.0}],
            "statistics": [
                {"name": "top-N spread", "value": 8200.0, "unit": "USD_PPP", "fact_ids": ["F001", "F002"]}
            ],
        },
        "SceneGraph": {"episode_id": EP, "prompt_version": "p3", "acts": acts},
        "AudioSpec": {
            "episode_id": EP,
            "voice_id": "melotts-en-authoritative",
            "lexicon_version": "2026.11",
            "loudness": {"integrated_lufs": -14.0, "true_peak_dbtp": -1.2},
            "scenes": [
                {"scene_id": "s01", "wav_sha256": H1,
                 "words": [{"word": "Switzerland", "start_ms": 0, "end_ms": 620},
                           {"word": "reaches", "start_ms": 620, "end_ms": 980}]}
            ],
        },
        "RenderSpec": {
            "episode_id": EP, "preset": "1440p60", "width": 2560, "height": 1440, "fps": 60,
            "template_versions": {t: "1.0" for t in
                                  ("BarChartRace", "WorldChoroplethMap", "AnimatedBubbleScatter",
                                   "SpotlightCountryCard", "DualSplitComparison", "HistoricalLineRace",
                                   "DistributionHistogram", "ChapterTitleCard")},
            "asset_versions": {"flags": "2026.10", "geo": "ne-50m", "fonts": "inter-4.0"},
            "safe_zone_px": 96,
            "source_footer": "Source: World Bank · 2026 · CC-BY-4.0",
        },
        "QCReport": {
            "episode_id": EP, "preset": "1440p60", "width": 2560, "height": 1440, "verdict": "pass",
            "checks": [
                {"name": "raster", "measured": "2560x1440", "threshold": "== preset", "verdict": "pass"},
                {"name": "loudness_lufs", "measured": -14.0, "threshold": "-14.0 ± 0.5", "verdict": "pass"},
                {"name": "black_frames_s", "measured": 0.0, "threshold": "<= 0.3", "verdict": "pass"},
            ],
        },
        "ApprovalRecord": {
            "episode_id": EP, "reviewer": "operator", "decided_at": "2026-11-24T09:30:00+00:00",
            "artifact_hash": H1, "decision": "approve",
        },
        "PublishReceipt": {
            "episode_id": EP, "platform": "youtube", "platform_id": "dQw4w9WgXcQ",
            "payload_hash": H2, "visibility": "private",
            "published_at": "2026-11-24T14:10:00+00:00", "http_status": 200, "quota_units": 3050,
        },
        "CostEvent": {
            "episode_id": EP, "stage": "render", "provider": "runpod-4090", "estimated_usd": 0.31,
            "charges": [
                {"attempt_no": 1, "succeeded": False, "usd": 0.04, "resource_minutes": 3.0},
                {"attempt_no": 2, "succeeded": True, "usd": 0.27, "resource_minutes": 11.0},
            ],
        },
        "StageResult": {
            "episode_id": EP, "run_id": "run-0001", "stage": "render", "stage_version": "1.0",
            "input_hash": H1, "output_hashes": [H2], "verdict": "ok",
            "replay_ref": "python -m factory.replay --episode fixture-ep01 --stage render",
            "started_at": "2026-11-24T13:00:00+00:00", "ended_at": "2026-11-24T13:20:00+00:00",
        },
    }


def mutations() -> dict[str, tuple[str, Callable[[dict[str, Any]], None]]]:
    """name -> (expected error fragment, mutation that must be refused)."""

    def no_unit(p: dict[str, Any]) -> None:
        del p["unit"]

    def bad_score(p: dict[str, Any]) -> None:
        p["score"] = 99.0

    def unknown_fact(p: dict[str, Any]) -> None:
        p["statistics"][0]["fact_ids"] = ["F999"]

    def repeat_template(p: dict[str, Any]) -> None:
        p["acts"][0]["scenes"][1]["template"] = p["acts"][0]["scenes"][0]["template"]

    def unaligned(p: dict[str, Any]) -> None:
        p["scenes"][0]["words"] = []

    def wrong_raster(p: dict[str, Any]) -> None:
        p["width"], p["height"] = 3840, 2160

    def pass_with_failure(p: dict[str, Any]) -> None:
        p["checks"][1]["verdict"] = "fail"

    def blanket_approval(p: dict[str, Any]) -> None:
        p["episode_id"] = "*"

    def impossible_status(p: dict[str, Any]) -> None:
        p["http_status"] = 500

    def drop_failed_attempt(p: dict[str, Any]) -> None:
        p["charges"] = [c for c in p["charges"] if c["succeeded"]]

    def success_without_artifact(p: dict[str, Any]) -> None:
        p["output_hashes"] = []

    return {
        "TopicBrief": ("does not follow from its components", bad_score),
        "FactRecord": ("unit", no_unit),
        "DataBrief": ("unknown facts", unknown_fact),
        "SceneGraph": ("repeats back-to-back", repeat_template),
        "AudioSpec": ("at least 1 item", unaligned),
        "RenderSpec": ("preset 1440p60 means 2560x1440@60", wrong_raster),
        "QCReport": ("contradicts its checks", pass_with_failure),
        "ApprovalRecord": ("exactly one episode", blanket_approval),
        "PublishReceipt": ("http_status", impossible_status),
        "CostEvent": ("attempts 1..n in order", drop_failed_attempt),
        "StageResult": ("no output artifact", success_without_artifact),
    }


def main() -> int:
    payloads = valid_payloads()
    muts = mutations()
    assert set(payloads) == set(CONTRACTS) == set(muts), (
        f"registry/fixtures disagree: {sorted(set(payloads) ^ set(CONTRACTS))}"
    )
    os.makedirs(os.path.join(OUT, "valid"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "invalid"), exist_ok=True)
    index: dict[str, dict[str, str]] = {}

    for name, payload in payloads.items():
        model = CONTRACTS[name].model_validate(payload)  # the valid fixture must parse
        assert model.schema_version == "1.0"
        with open(os.path.join(OUT, "valid", f"{name}.json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True, ensure_ascii=False)
            fh.write("\n")

        expect, mutate = muts[name]
        broken = json.loads(json.dumps(payload))
        mutate(broken)
        with open(os.path.join(OUT, "invalid", f"{name}.json"), "w", encoding="utf-8") as fh:
            json.dump(broken, fh, indent=2, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
        index[name] = {"expect": expect}

    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")

    # one payload from the future, which must be refused on version alone
    future = dict(payloads["TopicBrief"], schema_version="2.0")
    with open(os.path.join(OUT, "invalid", "SchemaV2.json"), "w", encoding="utf-8") as fh:
        json.dump(future, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")

    print(f"wrote {len(payloads)} valid + {len(payloads)} invalid fixtures + 1 version case to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
