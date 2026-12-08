# Technical Spec — Boundary Contracts

**Source:** `src/factory/contracts/` (INF-06)  
**Status:** Done  
**Tracks:** T02, T04

---

## 11 Frozen Pydantic Contracts

All contracts are **frozen** (immutable) and **closed to unknown fields** (Pydantic v2 `extra="forbid"`). Each carries `schema_version = "1.0"` and is validated via `from_payload()` which checks schema version before field validation.

| Contract | File | Key Fields |
|----------|------|------------|
| TopicBrief | `topic.py` | episode_id, cluster, query, score, demand, cpm, novelty, requires_approval |
| FactRecord | `facts.py` | fact_id, indicator, iso3, value, unit, period, source, license, snapshot_hash, is_ppp |
| DataBrief | `facts.py` | episode_id, facts[], statistics[] |
| SceneGraph | `script.py` | episode_id, prompt_version, acts[] (acts → scenes) |
| Scene | `script.py` | scene_id, template, narration, facts[], duration_s, sfx_cues[] |
| Act | `script.py` | index, title, scenes[] |
| AudioSpec | `audio.py` | episode_id, voice_id, lexicon_version, loudness, scenes[] |
| Loudness | `audio.py` | integrated_lufs, true_peak_dbtp |
| WordTiming | `audio.py` | word, start_ms, end_ms |
| RenderSpec | `render.py` | episode_id, preset, width, height, fps, template_versions[], asset_versions[], safe_zone_px, source_footer |
| QCReport | `qa.py` | episode_id, width, height, fps, checks[] |
| ApprovalRecord | `qa.py` | episode_id, decided_at (timezone-aware), decision, reviewer |
| PublishReceipt | `publish.py` | episode_id, platform, video_id, http_status |
| CostEvent | `cost.py` | episode_id, stage, actual_usd, resource_minutes, failed_attempts |
| StageResult | `stage.py` | episode_id, run_id, stage, stage_version, input_hash, output_hashes[], verdict, replay_ref, timestamps |

---

## Contract Registry (`__init__.py`)

`CONTRACTS` dict maps name → model class. Used by:
- `tests/test_contracts.py` — fixture-based validation
- `content_hash()` — SHA-256 of model JSON (excluding schema_version) for idempotency keys

---

## Validation Rules

- **Schema version:** `from_payload()` rejects foreign schemas before field validation
- **SceneGraph:** No duplicate scene_ids; total duration 600–1080s; no back-to-back identical templates; act indexes 1..n in order
- **SceneGraph.validate_against():** Every scene's `facts` must exist in the DataBrief
- **RenderSpec:** preset cross-checked against width/height/fps; every template must be versioned
- **StageResult:** verdict "ok" requires non-empty output_hashes; ended_at >= started_at
- **AudioSpec:** word timings non-overlapping and ordered; sample rate 48000
- **QCReport:** width/height must match preset (2560×1440 for 1440p60)
