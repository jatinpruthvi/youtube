# Task — Automated Data Documentary Factory

Single source of truth for what has been built, what is blocked, and what remains.

## Current state

- **Branch:** `arena/a8f36015-youtube` (branched from `main` @ `2458d30`)
- **Latest commit:** `a9be073` Add blocker.md and task.md project tracking files
- **Tests:** all pass (`PYTHONPATH=src .venv/bin/python -m pytest`, 358 test functions)
- **Doc checks:** ALL PASS (18 checks via `scripts/check_docs.py`)
- **Consistency:** OK (`scripts/check_consistency.py`, 69 items / 186.5h)
- **Working tree:** clean

## What is done (32 / 69 tracker items)

### Data layer (DAT-01 … DAT-09)
11-table warehouse schema, World Bank / FRED / OECD / secondary connectors with cassette harness, normalizer, statistical analyzer, MCP server (4 tools: get_indicator, rank_countries, get_series, search_datasets), topic scoring, YouTube miner, demand gate.

### Infrastructure (INF-03, INF-05, INF-06, INF-07, INF-08, INF-04 partial)
Python project skeleton (pyproject.toml, .env template, logging), provider spend/operating-cost telemetry, typed contract package with schema versions and golden fixtures, content-addressed artifact store with restore/backup smoke tests, cost reservation and hard caps before GPU/paid-model calls, archive sync with a SigV4 S3 client and a 7-day scratch prune that refuses to touch artifacts. (These are code-complete; external acceptance blockers remain for INF-01/04 — INF-04 still needs a live bucket before it counts as done.)

### Narration, alignment and audio master (AUD-01, AUD-03, AUD-05, AUD-06)
`src/factory/audio/tts.py`: the engine protocol, the locked voice with its licence and asset-hash check, a router that falls back only to a priced engine and blocks instead of switching narrator, and a deterministic offline engine. `src/factory/audio/piper.py` adds the CPU engine: Piper writes 22.05 kHz speech, the engine resamples it to the 48 kHz the `AudioSpec` contract needs, and it refuses a model whose hash differs from the pinned one. `factory narrate` turns one scene from the recorded script into a real WAV. The voice is `en_US-libritts_r-medium`, speaker 1, trained on LibriTTS-R (CC BY 4.0). The model is 79 MB, so it is not in the repo: put it at `data/models/piper/` (the engine names the download URL when it is absent).

`src/factory/audio/align.py` (AUD-03) times every script word against the scene WAV with `faster-whisper` on the CPU. The transcript is used as a clock, not as text: its words are matched to the script with a longest common subsequence, numbers compare as values, and an alignment below 55% word coverage raises instead of writing a guess. `factory align` writes `alignment/<scene>.json`.

`src/factory/audio/numbers.py` (AUD-06) reads numbers in both forms — figures and speech (`82,000`, `eighty-two thousand`, `1.2 billion`) — and diffs the script, the transcript and the scene's fact values. A number spoken and not heard, heard and not written, or outside 5% of a fact fails the episode. `factory check-audio` runs the ASR and writes `audio_check/<scene>.json`.

`src/factory/audio/mix.py` (AUD-05) mixes the scenes with FFmpeg: the music ducks under the voice through `sidechaincompress`, SFX land on their timestamps, and a measured gain with a peak limiter masters to -14 LUFS. Six passes maximum, and the master is measured after it is written; a miss raises. `factory mix` writes `master.wav` and `mix_report.json`. FFmpeg is found on PATH, through `FACTORY_FFMPEG`, or from the static binary in `imageio-ffmpeg`.


### Scripting layer (SCR-01 … SCR-04)
- SCR-01 SceneGraph contract with `sfx_cues`
- SCR-02 Script generator with versioned prompts, model registry, prompt caching, provider fallback
- SCR-03 Fact-audit gate (currency/percent/rank/year/range claims, 5% tolerance, Fact ID mapping, repair hints)
- SCR-04 Retention pacing linter (hook 0–35s, pattern interrupts ≤55s, mid-video inversion, end-screen bridge)

### Render & assets (REN-01, THM-01, THM-02)
- REN-01 Style guide + font/flag/geo asset packs + RenderSpec contract (1440p60, safe zones, source footer)
- THM-01 Thumbnail factory — 3 CTR variants (Map Contrast, Flag Showdown, Outlier Spike) at 1920×1080, ≤10s, Playwright with stdlib PNG fallback
- THM-02 Mobile contact sheet (168×94 px panels) + WCAG AA contrast checker

### Audio & compliance (AUD-02, AUD-04, CMP-02)
- AUD-02 Pronunciation lexicon + preprocessor: `config/audio/lexicon.json` (200+ terms) and `src/factory/audio/lexicon.py`; respells for TTS, emits SSML with explicit pauses, and reports a term with no verified pronunciation instead of guessing
- AUD-04 6 BGM tracks + 15 SFX in `assets/audio/{bgm,sfx}` with `assets/licenses.json`
- CMP-02 Anti-demonetization policy checklist + citation/license audit manifest (`src/factory/compliance/policy_gate.py`)

## The pipeline as it stands today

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
```

**Output today:** validated SceneGraph + thumbnails + policy gate report.

**Missing (blocked):** the actual video renderer — ManimGL/ModernGL GPU rasterizer, NVENC ffmpeg master, scene parallelism, R2 upload. Tracked as REN-02 … REN-09.

## What is blocked (42 / 69 tracker items)

### Root cause: cloud-gated items (not attempted per constraints)
| Item | What it needs | Blocks |
|------|---------------|--------|
| INF-01 | Hetzner cloud account + GPU worker | INF-02, REN-02+, ORC-01/02/03, CMP-03/05/06 |
| INF-04 | R2 / B2 bucket + credentials | INF-09 |
| CMP-01 | YouTube / Google OAuth account | CMP-02 (local manifest only), CMP-03/04/05/06, PUB-01+, VAL-01 |

### Transitive block
REN-02 … REN-09 (renderer), ORC-01 … ORC-03 (orchestrator + deterministic replay), PUB-01 … PUB-04 (publishing), VAL-01 (end-to-end validation). The audio track (AUD-01 to AUD-06) is complete.

See `blocker.md` for the full dependency matrix and sandbox limitations (Python 3.11 vs 3.12 requirement, Chromium unavailable, missing dev deps).

## What is needed to unblock everything

1. Connect cloud accounts: Hetzner (INF-01), R2/B2 (INF-04), YouTube/Google OAuth (CMP-01).
2. Implement REN-02 … REN-09 (GPU render workers, template rasterizers, NVENC master, R2 upload).
3. Implement ORC-01 (DAG orchestrator), ORC-02 (batch scheduler), ORC-03 (deterministic replay + retry/quarantine).
4. Audio is complete (AUD-01 … AUD-06); it still needs the renderer to carry it into an MP4.

## Recommended next steps (in order)

1. **If cloud access becomes available:** start with INF-01 (Hetzner GPU worker), then REN-02 (parallel scene render workers).
2. **If staying local-only:** the pipeline is feature-complete through SceneGraph + thumbnails + policy gate. `factory render-episode` now runs ScriptGenerator (over a recorded model response) → FactAuditor → RetentionLinter → ThumbnailFactory → PolicyGate in one command; a live model still needs a key.

## Key files

| Path | Purpose |
|------|---------|
| `src/factory/contracts/script.py` | SceneGraph / Act / Scene contracts (SCR-01) |
| `src/factory/contracts/render.py` | RenderSpec preset/safe-zone/footer contract (REN-01) |
| `src/factory/script/generator.py` | ScriptGenerator + LLMClient protocol + fallback (SCR-02) |
| `src/factory/script/fact_auditor.py` | FactAuditor zero-hallucination gate (SCR-03) |
| `src/factory/script/retention_linter.py` | RetentionLinter pacing checks (SCR-04) |
| `src/factory/render/thumbnails.py` | ThumbnailFactory + WCAG AA checker (THM-01, THM-02) |
| `src/factory/compliance/policy_gate.py` | PolicyGate + citation/license manifest (CMP-02) |
| `config/models.yaml` | Model registry, cost budget, fact-audit retry policy |
| `config/prompts/documentary_script.json` | Versioned v1 prompt template |
| `config/style_guide.yaml` | 1440p60 style guide (REN-01) |
| `assets/licenses.json` | Commercial license manifest for all asset packs |
| `tests/test_script_generator.py` | SCR-02 tests (generation, cache, cost, fallback, fact-audit integration) |
| `tests/test_retention_linter.py` | SCR-04 tests |
| `tests/test_thumbnails.py` | THM-01/02 tests |
| `tests/test_policy_gate.py` | CMP-02 tests |
| `tests/test_fact_auditor.py` | SCR-03 tests |
| `tests/test_audio_assets.py` | AUD-04 tests |
| `tests/test_ren01.py` | REN-01 tests |
| `tests/test_contracts.py` | INF-06 contract fixture tests (11 boundary contracts) |
| `blocker.md` | Full blocker / dependency matrix |
| `task.md` | This file — project task summary |
| `tracker/items.json` | Source of truth for 69 tracker items |
| `CLAUDE.md` | Claude-specific AI context |
| `PROJECT_STRUCTURE.md` | Folder architecture reference |
| `docs/prd/` | Product Requirements Documents (PRD-00 to PRD-11) |
| `docs/specs/` | Technical specifications (data schema, contracts, pipeline) |
| `docs/architecture/` | Architecture & design documents (symlinked at docs/ root) |

## Documentation Structure

```
docs/
├── prd/              # Product Requirements (11 PRDs, PRD-00 to PRD-11)
├── specs/            # Technical specs (data schema, contracts, pipeline)
├── architecture/     # Architecture & design docs (9 files)
│   ├── ARCHITECTURE.md        # System architecture blueprint
│   ├── SYSTEM_DESIGN.md       # Design decisions & rejected alternatives
│   ├── BASELINE.md            # Baseline register
│   ├── DECISIONS.md           # Decision record D-01…D-22
│   ├── DECISION_AUDIT.md      # Per-decision audit
│   ├── ARCHITECTURE_AUDIT.md  # Architecture audit findings
│   ├── ARCHITECTURE_FREEZE.md # Architecture freeze v1.0
│   ├── ARCHITECTURE_IMPROVEMENTS.md  # 20 improvements
│   └── PRE_FREEZE_GATE.md     # Pre-freeze gate G1–G7
├── ARCHITECTURE.md     → architecture/ARCHITECTURE.md (symlink)
├── SYSTEM_DESIGN.md    → architecture/SYSTEM_DESIGN.md (symlink)
├── DECISIONS.md        → architecture/DECISIONS.md (symlink)
├── COST_REVIEW.md      # Deployment ledger of record (R23)
├── EARNINGS_MODEL.md   # Revenue identity & month-by-month ladder
├── COST_OPTIMIZATION.md # 20 cost reductions
├── ...                 # Other docs at root level
└── TRACKER.md          # Generated from tracker/items.json
```

