# PRD-00 — Product Requirements Overview

**Project:** Automated Data Documentary Network  
**Version:** 1.0.0  
**Status:** Draft  
**Owner:** Product / Engineering  
**Last Updated:** 2026-11-24

---

## 1. Vision

Build a solo-operated, AI-powered automated data documentary network generating **$1,500–$2,000/day ($45,000–$60,000/month) of profit** from pure platform ad revenue (YouTube AdSense + Facebook In-Stream) within 24–36 months, powered by a **~$100/month** single-GPU automated pipeline.

Every number in every video must trace to a verifiable data source. No fabricated statistics. No hallucinated claims.

---

## 2. Problem Statement

Data documentaries require:
- Researching economic data across multiple APIs (World Bank, FRED, OECD, IMF, OWID)
- Writing compelling narration grounded in facts
- Creating animated charts and maps
- Recording voiceovers and syncing audio
- Rendering video at 1440p60
- Designing thumbnails
- Publishing to YouTube and Facebook

This is a 10+ hour manual process per video. Automation reduces it to ~30 minutes of human review per episode.

---

## 3. Goals & Non-Goals

### Goals
| # | Goal | Success Metric |
|---|------|---------------|
| G1 | Fully automated episode pipeline from data to published video | < 30 min human review per episode |
| G2 | 100% fact-grounded content — zero fabricated statistics | 0 unverified claims in published videos |
| G3 | ~$100/month infrastructure budget | Monthly cloud bill ≤ $100 |
| G4 | 2.5 episodes/day throughput (30–75/month) | Publish cadence sustained |
| G5 | Anti-demonetization compliant | No "repetitious content" strikes |
| G6 | Deterministic replay — same inputs produce same outputs | Re-run produces identical artifact hashes |

### Non-Goals
| # | Non-Goal | Reason |
|---|----------|--------|
| NG1 | Multi-episode concurrency | Single operator bottleneck (C1) |
| NG2 | Managed services (K8s, Postgres, SQS) | Cost constraint (C2) |
| NG3 | Live data calls in tests | Offline replayability (C4) |
| NG4 | Worker-side database access | Security constraint (A6) |

---

## 4. Core Constraints

| ID | Constraint | Implication |
|----|-----------|-------------|
| C1 | One operator, 2–4h review per episode | One episode in flight; no multi-episode concurrency |
| C2 | ~$100/month infra budget | No managed queue, no managed DB, no always-on GPU |
| C3 | 0% fabricated numbers | Facts are computed and hashed; LLM only writes prose |
| C4 | Replayable and resumable | Content-addressed artifacts, append-only stage records |
| C5 | 1440p60 launch, 4K60 post-YPP | Renderer is preset-driven; 4K is a preset, never a rewrite |
| C6 | 30→75 episodes/month | Single-worker throughput must cover 2.5 episodes/day |

---

## 5. Product Tracks

| Track | ID | Name | Description | Status |
|-------|----|------|-------------|--------|
| Infrastructure | T01 | Infrastructure, Compute & Cost Guardrails | Hetzner control plane, GPU worker, ~$100/mo budget | Blocked (cloud) |
| Data Layer | T02 | Fact-Grounded Economic Data Layer | SQLite warehouse, FastMCP server, DataBrief generator | Done |
| Topic Intelligence | T03 | Topic Intelligence & Editorial Queue | CPM scoring, YouTube outlier research, packaging queue | Done |
| Script Engine | T04 | Claude Narrative Script & Fact-Audit Engine | Prompt-cached storyboard, retention pacing, zero-hallucination audit | Done |
| Audio | T05 | Voiceover, Alignment & Audio Mastering | GPU TTS, WhisperX timestamps, BGM ducking, SFX sync | Blocked (cloud) |
| Rendering | T06 | 4K 60FPS GPU Rendering & Visual Template Library | Design system, 8 chart templates, NVENC encoding | Blocked (cloud) |
| Thumbnails | T07 | Thumbnail Factory & A/B Packaging | 3-variant 1080p PNG, mobile legibility checks | Done |
| QA Gate | T08 | Automated QA Gate & Mobile Approval Bot | ffprobe/blackdetect/loudness/overlap linting, Telegram approval | Blocked |
| Publishing | T09 | Localization & Multi-Platform Publishing | YouTube API, localized metadata, Facebook In-Stream | Blocked (cloud) |

---

## 6. Pipeline Stages

```
DataBrief (facts with IDs)
    ↓
ScriptGenerator → SceneGraph (acts → scenes with narration/template/facts/duration/sfx_cues)
    ↓
FactAuditor (every number → Fact ID, 5% tolerance, repair hints)
    ↓
RetentionLinter (hook, interrupts, inversion, bridge → 0–100 score + pass/fail)
    ↓
ThumbnailFactory (3 variants × 1920×1080 + mobile contact sheet)
    ↓
PolicyGate (source overlays, commentary, provenance, no unlicensed assets → GateReport)
    ↓
[BLOCKED] Audio mastering → [BLOCKED] GPU render → [BLOCKED] Publish
```

---

## 7. Acceptance Criteria Summary

| ID | Criteria | Track |
|----|----------|-------|
| DAT-01 | 11-table warehouse schema | T02 |
| DAT-02 | World Bank connector with cassette | T02 |
| DAT-03 | FRED connector | T02 |
| DAT-04 | OECD connector | T02 |
| DAT-05 | Secondary source connector | T02 |
| DAT-06 | Data normalizer | T02 |
| DAT-07 | Statistical analyzer + DataBrief | T02 |
| DAT-08 | MCP server (4 tools) | T02 |
| DAT-09 | Secondary connector harness | T02 |
| TOP-01 | Topic clustering | T03 |
| TOP-02 | YouTube/autocomplete miners | T03 |
| TOP-03 | Topic scorer (0.50×demand + 0.25×cpm + 0.25×novelty) | T03 |
| TOP-04 | DemandGate | T03 |
| SCR-01 | SceneGraph schema with sfx_cues | T04 |
| SCR-02 | Script generator + model registry + prompt caching + fallback | T04 |
| SCR-03 | Fact-audit gate + auto-repair loop | T04 |
| SCR-04 | Retention pacing linter | T04 |
| REN-01 | Visual design system + RenderSpec contract | T06 |
| THM-01 | Thumbnail factory (3 variants, 1920×1080) | T07 |
| THM-02 | Mobile contact sheet + WCAG AA contrast checker | T07 |
| AUD-04 | BGM + SFX library with license manifest | T05 |
| CMP-02 | Anti-demonetization policy checklist + citation manifest | T08 |

---

## 8. Folder Architecture

```
youtube/                          # Project root
├── docs/
│   ├── prd/                      # Product Requirements (this folder)
│   ├── specs/                    # Technical specifications
│   ├── architecture/             # Architecture & design docs
│   ├── tracker/                  # Item tracker (items.json)
│   └── ...                       # Other documentation
├── src/factory/                  # Python source code
│   ├── contracts/                # Typed boundary models (pydantic, frozen)
│   ├── domain/                   # Pure business logic (no I/O, no SDKs)
│   ├── data/                     # Data connectors, normalizer, analyzer, MCP
│   ├── script/                   # Script generation, fact audit, pacing
│   ├── render/                   # Thumbnail factory, (future: video renderer)
│   ├── compliance/               # Policy gate, license audit
│   ├── app/                      # Orchestrator, store, budget, telemetry
│   ├── interfaces/               # CLI, entry points
│   ├── storage/                  # Content-addressed artifact store
│   └── ...                       # config, credentials, logs
├── tests/
│   ├── unit/                     # Unit tests
│   ├── integration/              # Integration tests
│   └── fixtures/                 # Test fixtures
├── config/                       # Configuration (models.yaml, prompts, style guide)
├── assets/                       # Audio, flags, fonts, geo, licenses
├── data/                         # Schema, warehouse files
├── scripts/                      # Dev scripts, checks, generators
├── AGENTS.md                     # AI agent context
├── CLAUDE.md                     # Claude-specific context
├── blocker.md                    # Blocker / dependency matrix
├── task.md                       # Task summary
├── pyproject.toml                # Python project config
└── README.md                     # Project overview
```

---

## 9. AI Agent Guidelines

- Every contract in `src/factory/contracts/` is **frozen** and **closed to unknown fields** (Pydantic v2).
- Every number in a script must trace to a Fact ID via `FactAuditor`.
- Tests must run offline — no live API calls (use cassettes/fixtures).
- `.venv` is Python 3.11.2 but `pyproject.toml` requires >=3.12; use `PYTHONPATH=src .venv/bin/python -m pytest` to run tests.
- Never hardcode `RESERVATION_CAP_USD` — it clamps to `min(65, SPEND_CAP_USD)`.
- `check_decisions.py`/`check_consistency.py` derive progress from `tracker/items.json` — no hardcoded `0/N` or `69/69` literals.
- Mermaid nodes with commas/em-dashes must be quoted.
