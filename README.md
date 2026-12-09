# Automated Data Documentary Network

> **Mission:** Build an AI-powered, automated data documentary factory generating **$1,500–$2,000/day ($45,000–$60,000/month) of profit** from pure platform ad revenue (YouTube AdSense + Facebook In-Stream) within 24–36 months — operated by a solo developer on a **~$100/month** pipeline (Hetzner CPU control plane + on-demand RTX 4090).

---

## Repository Navigation

| Document / Tool | Purpose |
| :--- | :--- |
| **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)** | Full technical architecture blueprint: end-to-end DAG, resolution-independent rendering, fact-grounded data, ~$100/mo unit economics, policy guardrails, and measured scaling model. |
| **[`docs/ARCHITECTURE_IMPROVEMENTS.md`](docs/ARCHITECTURE_IMPROVEMENTS.md)** | 20 architecture improvements with AI/automation implementation rules, contracts, state, provenance, replay, publishing, observability, recovery, and plugin isolation. |
| **[`docs/SYSTEM_DESIGN.md`](docs/SYSTEM_DESIGN.md)** | **Architect-level system design** — the twelve decisions and what they reject (microservices, Postgres, a queue broker, worker DB access), the layer rule, eleven contracts, runtime topology, state/recovery table, the per-episode GPU budget, storage tiering arithmetic, determinism, failure modes, security, observability, and the A–G build sequence mapped to tracker IDs. Enforced by `scripts/check_design.py`. |
| **[`docs/IMPLEMENTATION_READINESS.md`](docs/IMPLEMENTATION_READINESS.md)** | AI execution playbook: corrected build dependencies, typed contracts, immutable artifacts, state transitions, replay, cost gates, compliance, and the `VAL-01` completion gate. |
| **[`docs/AI_AUTOMATION_PLAYBOOK.md`](docs/AI_AUTOMATION_PLAYBOOK.md)** | 20 view/profit improvements plus the AI proposal and deterministic automation boundaries for each stage. |
| **[`docs/COST_OPTIMIZATION.md`](docs/COST_OPTIMIZATION.md)** | 20 cost reductions with AI/automation controls, cost telemetry, acceptance gates, and rollback rules. |
| **[`docs/PROFIT_MULTIPLIERS.md`](docs/PROFIT_MULTIPLIERS.md)** | Deep implementation guide for the 7 profit multipliers: mid-roll ad pacing, commercial CPM keyword seeding, thumbnail contrast detection, 60s hook Shorts funnel, ancillary revenue, capacity-led throughput as a hypothesis rather than a promise, and W-8BEN tax optimization. |
| **[`docs/VIEW_OPTIMIZATION.md`](docs/VIEW_OPTIMIZATION.md)** | View-optimization specification: topic selection and the stale-result test, query-shaped packaging, per-surface playbooks, localized audio, Shorts as both funnel and topic probe, back-catalogue repackaging, measurement and its noise, and every lever priced in $/day against the plan's own baseline. |
| **[`docs/DECISIONS.md`](docs/DECISIONS.md)** | **Decision record (D-01…D-22)** — operating calls covering capacity-led cadence, first launch inventory, editorial concentration, tracker completeness, captions-before-metadata, Facebook eligibility, provider-neutral LLMs, contracts and fixtures, provenance, views-per-video levers, 1440p60 launch, audio fact-audit, monetization constraints, derived thresholds, and the seven readiness controls that were required but unscheduled. |
| **[`docs/ARCHITECTURE_AUDIT.md`](docs/ARCHITECTURE_AUDIT.md)** | **Does the architecture still need changes?** Twelve findings from a full cross-document pass — including two the audit then found in itself — the ledger with three totals, the CPX41 that the cost review had already downsized, the always-on GPU box rejected on its duty cycle, the raster and localisation drift — and the one question deliberately left open. Enforced by `scripts/check_arch.py`. |
| **[`docs/ARCHITECTURE_FREEZE.md`](docs/ARCHITECTURE_FREEZE.md)** | **Architecture Freeze v1.0** — what is frozen (22 decisions, 25 rules, one topology, eleven boundaries, three presets), what stays open without being able to move the shape, the version rule for contracts, and the change-control clause that makes a post-freeze edit cost evidence. Enforced by `scripts/check_freeze.py`. |
| **[`docs/OAUTH_DESIGN.md`](docs/OAUTH_DESIGN.md)** | **The YouTube credential, in depth** — why a `Testing` client's refresh token dies in seven days, why the `Personal` user type is the fix that cannot regress, the headless mint procedure, the daily canary, the failure taxonomy and the ten-minute recovery. Enforced by `scripts/check_oauth.py`. |
| **[`docs/PRE_FREEZE_GATE.md`](docs/PRE_FREEZE_GATE.md)** | **What must be true before the architecture is final** — the seven-day OAuth refresh-token trap the design assumed away, the two 2026 beliefs that no longer hold (unverified uploads are *not* private-locked; an upload is 1 call, not 1,600 units), the derived 3,050-unit publish quota, and the one measurement still missing. Enforced by `scripts/check_gate.py`. |
| **[`docs/FREE_TIER_REVIEW.md`](docs/FREE_TIER_REVIEW.md)** | **Oracle Cloud Always Free, priced** — the 2026 reduction to 2 OCPU/12 GB, why this control plane's 1.5–3.8% duty cycle is idle by Oracle's own 95th-percentile test, what the free tier can safely hold, and rule `R22`. Enforced by `scripts/check_freetier.py`. |
| **[`docs/OSS_REVIEW.md`](docs/OSS_REVIEW.md)** | **Open source, priced** — what is already free (and what it has already saved), the one paid line left and the quality-safe split, why self-hosting the script model is cheaper and still wrong, why open-source storage is $12.97/month more expensive here, and the licence obligations that make "free" expensive. Enforced by `scripts/check_oss.py`. |
| **[`docs/COST_REVIEW.md`](docs/COST_REVIEW.md)** | **Can we still cut cost?** — the cap versus the meter at both cadences, the four performance-neutral levers and what each saves, the six savings that are refused with their price, the model line that breaches its own budget at full cadence, and the labour multiple that makes the exercise small. Enforced by `scripts/check_cost.py`. |
| **[`docs/EARNINGS_MODEL.md`](docs/EARNINGS_MODEL.md)** | How the money actually arrives: the one revenue identity, the four streams priced honestly, the month-by-month ladder, the arrival month for all nine `v` x `RPM` combinations, and when cash lands versus when revenue is booked. Enforced by `scripts/check_earnings.py`. |
| **[`docs/BASELINE.md`](docs/BASELINE.md)** | **The baseline register** — every input tiered as measured / derived-with-band / unmeasured, the three data corrections (ad-side RPM naming, metered GPU, σ retired), the `v × RPM` library grid, the YPP and limited-ads findings, and **25 pre-registered decision rules** locked before any data arrives. Enforced by `scripts/check_baseline.py`. |
| **[`docs/DECISION_AUDIT.md`](docs/DECISION_AUDIT.md)** | **Audit of every number in the decision record** — each claim re-derived from first principles, the five defects it found and fixed, and the nine inputs that remain unmeasured. Enforced by `scripts/check_decisions.py` (155 assertions). |
| **[`docs/TRACKER.md`](docs/TRACKER.md)** | Complete **69-item Master Track List** organized across **12 architectural tracks** and **4 execution phases** with dependencies, effort estimates, and acceptance criteria. |
| **[`docs/SPRINT_30_DAYS.md`](docs/SPRINT_30_DAYS.md)** | Capacity-led launch sequence + concentrated API-verifiable episode slate with stage checklists. |
| **[`tracker/items.json`](tracker/items.json)** | Machine-readable single source of truth for all 69 architecture tracker items. |
| **[`scripts/track.py`](scripts/track.py)** | Zero-dependency Python CLI to track progress, list unblocked tasks, update statuses, and auto-sync `docs/TRACKER.md`. |

---

## Code

The build started at `INF-06`. Layout follows the frozen layer rule (`SYSTEM_DESIGN.md` §3): dependencies point inward, and
`factory/contracts/` imports nothing but `pydantic`.

```text
src/factory/
├── contracts/     the eleven boundary models + golden fixtures (INF-06, done)
├── config.py      typed settings that fail by naming the variable (INF-03)
├── logs.py        one JSON object per line, secret fields masked (INF-03)
├── credentials.py mint assertion, refresh, daily canary — no consent path exists (R25)
├── app/budget.py  the money gate: reserve before spending, day cap ≠ month slack (INF-08)
├── app/telemetry.py daily source/LLM/GPU/storage/transfer costs to SQLite, alerted once a day (INF-05)
├── app/store.py    hash-addressed, write-once artifacts; no delete (INF-07)
├── app/migrate.py  numbered migrations, WAL, foreign keys
├── app/backup.py   backup with manifest, restore verified against it
├── app/archive.py  archive sync with a SigV4 S3 client, and the 7-day scratch prune (INF-04, code only)
├── audio/lexicon.py pronunciation lexicon + SSML/pause preprocessor, 200+ terms (AUD-02)
├── audio/tts.py     narration seam, locked voice, priced fallback, deterministic offline engine
├── audio/piper.py   CPU Piper engine: real 48 kHz narration with a pinned model hash (AUD-01)
├── audio/align.py   Whisper word times mapped onto the script words, on the CPU (AUD-03)
├── audio/numbers.py spoken-number normaliser and the fact-ledger diff (AUD-06)
├── audio/mix.py     FFmpeg mix, BGM ducking, SFX cues, -14 LUFS master (AUD-05)
├── app/warehouse.py fixture warehouse for the restore smoke test
├── data/schema.sql  production warehouse schema: 11 tables, WAL, FK, idempotent (DAT-01)
└── data/            SQLite warehouse (production.db), schema.sql, episode artifacts
└── interfaces/    `factory doctor`, `factory budget` — the checks a cron job runs
tests/             358 test functions: fixtures, the dependency rule, the seven-day clock, the ledger, telemetry, the store, the warehouse schema, connectors, editorial queue, normalizer, miner, demand gate, analyzer, MCP server, topic scorer, lexicon, narration, Piper, alignment, numbers, mix, archive
```

```bash
python -m pytest                          # the full suite (358 test functions)
PYTHONPATH=src python -m factory doctor   # exit 2 + the name of every missing variable
PYTHONPATH=src python -m factory budget   # caps, today's spend, open holds
PYTHONPATH=src python -m factory telemetry # today's costs by category
PYTHONPATH=src python -m factory restore-smoke   # migrate, back up, delete, restore, verify (INF-07)
PYTHONPATH=src python -m factory render-episode  # script, audit, pacing, thumbnails, gate (no MP4 yet)
PYTHONPATH=src python -m factory render-episode --script tests/fixtures/recorded_script.json
PYTHONPATH=src python -m factory narrate         # one real 48 kHz WAV from one scene, on the CPU (AUD-01)
PYTHONPATH=src python -m factory align --scene s01      # word timings for a scene WAV (AUD-03)
PYTHONPATH=src python -m factory check-audio --scene s01 # ASR the scene, diff the numbers (AUD-06)
PYTHONPATH=src python -m factory mix --out master.wav --narration s01.wav --bgm bgm.wav  # -14 LUFS (AUD-05)
PYTHONPATH=src python -m factory archive-sync    # copy artifacts + snapshots to the archive (INF-04)
PYTHONPATH=src python -m factory prune-scratch   # dry run; add --apply to delete old scratch (INF-04)
python3 scripts/gen_contract_fixtures.py  # regenerate the golden fixtures
python3 scripts/gen_audio_assets.py       # write the placeholder BGM/SFX WAVs (gitignored)
python3 scripts/check_docs.py             # 18 documentation checks
python3 scripts/check_test_counts.py      # every stated test count matches the suite
ruff check . && mypy                      # lint and types (the quality workflow)
```

Requires Python 3.12 (CI: `.github/workflows/contracts.yml`).

## Core Architecture At A Glance

```text
Free Economic APIs (World Bank / FRED / OECD / IMF / OWID)
        │
        ▼
SQLite Warehouse + FastMCP Grounding + Deterministic Stats Analyzer ──► Verified DataBrief JSON (Fact IDs)
        │
        ▼
Front-tier LLM API (Prompt Cached) ──► SceneGraph JSON ──► Automated Fact-Audit Gate (0 Hallucinations)
        │
        ▼
Local GPU TTS (MeloTTS/Kokoro, Azure fallback) + WhisperX Word Timestamps ──► FFmpeg -14 LUFS Master + Ducking/SFX
        │
        ▼
Parallel 1440p60 GPU Renderer (25–45 Atomic Scenes + Direct NVENC Pipe) ──► Master MP4
        │
        ▼
Automated QC + 3-Variant Playwright Thumbnails ──► Telegram 3-Min Mobile Approval Gate
        │
        ├──► YouTube Data API v3 (1440p60 English + de/fr/ja Metadata & SRT + es-419/pt-BR/hi Captions)
        └──► Facebook Graph API (In-Stream Cut + Burned Captions)
                │
                ▼
     YouTube/FB Analytics ETL ──► Retention & RPM Feedback Loop
```

---

## Using the Live Item Tracker CLI

```bash
# 1. View live progress across all 12 tracks and 4 phases
python3 scripts/track.py summary

# 2. See what unblocked items you should build right now
python3 scripts/track.py next

# 3. Filter items by track, phase, or status
python3 scripts/track.py list --track T06
python3 scripts/track.py list --phase P0_MVP_DAYS_1_7 --status todo

# 4. Update an item's status (automatically syncs docs/TRACKER.md)
python3 scripts/track.py set INF-01 in_progress
python3 scripts/track.py set INF-01 done
```

---

## Key Numbers & Guardrails

* **Target Output Spec:** 10–18 min · **1440p60 at launch, 4K (`3840×2160`) 60 FPS from the first post-YPP upgrade** · `-14 LUFS` · `100% API-verified facts` (`docs/DECISIONS.md` D-12)
* **Target Render Time:** measured per launch preset; scene-level 1440p60 output uses direct NVENC piping
* **Monthly Operating Budget:** ~$72–$105/month of cost (GPU compute + prompt-cached front-tier LLM API + Cloudflare R2 + free public APIs + local GPU TTS)
* **Launch Goal:** publish the first episode through the complete factory and continue a concentrated editorial queue at a capacity-safe cadence, replacing assumptions with measured output and operating telemetry.

---

## Installed AI Coding Agent Stack & Skills (Model-Agnostic)

This repository is pre-configured using the open **`.agents/` + `AGENTS.md`** standard so **any AI model or coding agent** (Claude, GPT/Codex, Gemini, Grok, Kimi, Qwen, DeepSeek, Roo Code, OpenCode, Cursor, Windsurf, Copilot, Amp, Cline) can use every workflow and skill without `.claude/` vendor lock-in (see [`AGENTS.md`](AGENTS.md)):

| Framework / Repo | Installed Location | Purpose |
| :--- | :--- | :--- |
| **GSD Core (`@opengsd/gsd-core` v1.22.0)** *(successor to `get-shit-done`)* | `.agents/` (`skills/gsd-*`, `agents/`, `commands/`, `gsd-core/`) | Spec-driven phase loop (`gsd-plan-phase`, `gsd-execute-phase`, `gsd-verify-work`, `gsd-code-review`, etc.) in portable open `SKILL.md` format |
| **Multi-Model Ralph (`snarktank/ralph`)** | `scripts/ralph/` + `.agents/skills/{prd,ralph}/` | Autonomous coding loop supporting `--tool codex\|opencode\|gemini\|claude\|amp` or `--cmd "<cli>"` via `scripts/ralph/prompt.md` |
| **Roo Code (`RooCodeInc/Roo-Code`)** | `.roomodes`, `.roo/rules/`, `.roo/commands/`, `.roo/skills/`, `.rooignore` | Custom specialist modes (`pipeline-architect`, `data-etl-engineer`, `manim-4k-renderer`, `issue-fixer`, `merge-resolver`, `translate`) usable with any model provider |
| **31 Universal Agent Skills (`SKILL.md`)** | `.agents/skills/` (8 core skills also mirrored in `.roo/skills/`) | 23 GSD skills + `prd`, `ralph`, `roo-conflict-resolution`, `economic-data-etl`, `claude-script-fact-auditor`, `audio-tts-lufs-mastering`, `manim-4k60-gpu-renderer`, `youtube-fb-distribution-qa` |

