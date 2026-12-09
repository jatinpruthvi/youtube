# Project Structure — Automated Data Documentary Factory

This document describes the folder architecture so any AI model or new developer can understand where everything lives and how to navigate the codebase.

---

## 1. Top-Level Layout

```
youtube/                          # Project root (git repository)
├── .github/workflows/            # CI/CD (doc invariant checks)
├── .roo/                         # Roo Code configuration
├── .agents/                      # GSD Core multi-agent tooling (model-agnostic)
├── docs/                         # Documentation
│   ├── prd/                      # Product Requirements Documents (PRD-00 to PRD-11)
│   ├── specs/                    # Technical specifications
│   ├── architecture/             # Architecture & design documents
│   │   ├── ARCHITECTURE.md       # System architecture blueprint
│   │   ├── SYSTEM_DESIGN.md      # Architect-level design decisions
│   │   ├── BASELINE.md           # Baseline register
│   │   ├── DECISIONS.md          # Decision record D-01…D-22
│   │   ├── DECISION_AUDIT.md     # Per-decision audit
│   │   ├── ARCHITECTURE_AUDIT.md # Architecture audit findings
│   │   ├── ARCHITECTURE_FREEZE.md # Architecture freeze v1.0
│   │   ├── ARCHITECTURE_IMPROVEMENTS.md # 20 improvements
│   │   └── PRE_FREEZE_GATE.md    # Pre-freeze gate G1–G7
│   ├── ARCHITECTURE.md           → architecture/ARCHITECTURE.md (symlink)
│   ├── SYSTEM_DESIGN.md          → architecture/SYSTEM_DESIGN.md (symlink)
│   ├── DECISIONS.md              → architecture/DECISIONS.md (symlink)
│   ├── ...                       # Other docs at root (COST_REVIEW.md, EARNINGS_MODEL.md, etc.)
│   └── TRACKER.md                # Generated from tracker/items.json
├── src/factory/                  # Python source code (main package)
├── tests/                        # Test suite (358 test functions)
├── config/                       # Configuration (models.yaml, prompts, style guide)
├── assets/                       # Static assets (audio, flags, fonts, geo, licenses)
├── data/                         # Data schema (schema.sql)
├── scripts/                      # Dev scripts, checks, generators
├── tracker/items.json            # Machine-readable task database (source of truth)
├── pyproject.toml                # Python project configuration
├── AGENTS.md                     # Universal AI agent instructions
├── CLAUDE.md                     # Claude-specific context
├── PROJECT_STRUCTURE.md          # This file
├── blocker.md                    # Blocker / dependency matrix
├── task.md                       # Task summary
└── README.md                     # Project overview
```

---

## 2. Source Code: `src/factory/`

```
src/factory/
├── __init__.py                   # Package marker
├── cli.py                        # Command-line interface entry point
├── config.py                     # Application configuration
├── credentials.py                # Credential management
├── logs.py                       # Logging configuration
├── app/                          # Application layer (orchestration, state)
│   ├── __init__.py
│   ├── backup.py                 # Backup operations
│   ├── budget.py                 # Budget tracking
│   ├── migrate.py                # Database migrations
│   ├── store.py                  # Artifact store
│   ├── telemetry.py              # Telemetry/metrics
│   └── warehouse.py              # SQLite warehouse access
├── compliance/                   # Compliance & policy gate
│   ├── __init__.py
│   └── policy_gate.py            # PolicyGate: anti-demonetization checklist
├── contracts/                    # Typed boundary models (Pydantic v2, frozen, closed)
│   ├── __init__.py               # Contract registry (11 contracts)
│   ├── base.py                   # Contract base class, content_hash
│   ├── audio.py                  # AudioSpec, Loudness, WordTiming
│   ├── cost.py                   # CostEvent
│   ├── facts.py                  # DataBrief, FactRecord, Statistic
│   ├── publish.py                # PublishReceipt
│   ├── qa.py                     # ApprovalRecord, QCReport
│   ├── render.py                 # RenderSpec
│   ├── script.py                 # SceneGraph, Act, Scene
│   ├── stage.py                  # StageResult
│   └── topic.py                  # TopicBrief
├── data/                         # Data layer
│   ├── __init__.py
│   ├── analyzer.py               # StatisticalAnalyzer, DataBrief builder
│   ├── normalizer.py             # Data normalization (DAT-06)
│   ├── mcp_server.py             # FastMCP server (DAT-08)
│   ├── topics.py                 # Topic scoring, miners, DemandGate
│   └── connectors/               # Data connectors
│       ├── __init__.py
│       ├── base.py               # Connector base + cassette harness
│       ├── worldbank.py          # World Bank API (DAT-02)
│       ├── fred.py               # FRED API (DAT-03)
│       ├── oecd.py               # OECD API (DAT-04)
│       └── secondary.py          # Secondary sources (DAT-05)
├── script/                       # Scripting layer
│   ├── __init__.py
│   ├── generator.py              # ScriptGenerator (SCR-02)
│   ├── fact_auditor.py           # FactAuditor zero-hallucination gate (SCR-03)
│   └── retention_linter.py       # Retention pacing linter (SCR-04)
├── render/                       # Rendering layer
│   ├── __init__.py
│   └── thumbnails.py             # ThumbnailFactory + WCAG AA checker (THM-01, THM-02)
├── interfaces/                   # External interfaces
│   ├── __init__.py
│   └── cli.py                    # CLI entry point
├── storage/                      # (planned) content-addressed artifact store
└── domain/                       # (planned) pure business logic, no I/O
```

### Domain Boundaries (Dependency Rule)

```
interfaces/      (CLI, cron, approval bot)   → may import everything
    │
app/             (orchestrator, state machine)
    │
script/          (domain: facts, audits, pacing rules)   → pure; no I/O, no SDKs
    │
contracts/       (11 typed boundary models)              → pure; imports only pydantic
    ▲
adapters/        (World Bank, FRED, OECD, LLM, TTS, etc.)
storage/         (SQLite repositories, content-addressed store)
```

**Rule:** Dependencies point inward. `contracts/` and domain modules may not import `adapters/`, `storage/`, or any provider SDK.

---

## 3. Tests: `tests/`

```
tests/
├── fixtures/
│   └── contracts/
│       ├── valid/         # Valid JSON fixtures for all 11 contracts
│       └── invalid/       # Invalid fixtures with expected error messages
│       └── index.json     # Expected error descriptions per contract
├── test_align.py              # AUD-03 forced word alignment
├── test_analyzer.py           # DAT-07 statistical analyzer
├── test_audio_assets.py       # AUD-04 BGM/SFX library
├── test_budget.py             # Budget tracking
├── test_cassette.py           # Connector cassette harness
├── test_cli.py                # CLI interface
├── test_config.py             # Configuration loading
├── test_connectors.py         # Data connectors
├── test_contracts.py          # 11 contract boundary tests (INF-06)
├── test_credentials.py        # Credential management
├── test_dependency_rule.py    # Import dependency rule
├── test_fact_auditor.py       # SCR-03 fact-audit gate
├── test_logs.py               # Logging
├── test_mcp_server.py         # DAT-08 MCP server
├── test_mix.py                # AUD-05 mixer and -14 LUFS mastering
├── test_normalizer.py         # DAT-06 normalizer
├── test_numbers.py            # AUD-06 spoken-number gate
├── test_policy_gate.py        # CMP-02 compliance gate
├── test_ren01.py              # REN-01 design system
├── test_retention_linter.py   # SCR-04 pacing linter
├── test_script_generator.py   # SCR-02 script generator
├── test_store.py              # Artifact store
├── test_telemetry.py          # Telemetry
├── test_thumbnails.py         # THM-01/02 thumbnail factory
├── test_topic_scorer.py       # TOP-03 topic scorer
├── test_topics.py             # TOP-01/02 topics & miners
├── test_topics_miner.py       # TOP-02 miners
└── test_warehouse_schema.py   # DAT-01 warehouse schema
```

---

## 4. Configuration: `config/`

```
config/
├── models.yaml               # LLM model registry (primary + alternate)
├── prompts/
│   ├── __init__.py           # PromptRegistry (versioned prompt store)
│   └── documentary_script.json  # v1 script prompt template
└── style_guide.yaml          # 1440p60 visual design system (REN-01)
```

---

## 5. Assets: `assets/`

```
assets/
├── audio/
│   ├── bgm/                  # 6 loopable BGM tracks (AUD-04)
│   │   ├── manifest.json
│   │   └── *.wav             # gitignored binaries, manifests preserved
│   ├── sfx/                  # 15 micro-SFX (AUD-04)
│   │   ├── manifest.json
│   │   └── *.wav             # gitignored binaries, manifests preserved
│   └── licenses.json         # Commercial license manifest
├── flags/                    # Country flag SVG/PNG atlas
│   ├── manifest.json
│   ├── usa.svg
│   └── ind.svg
├── fonts/                    # Documentary fonts (Inter, JetBrains Mono)
│   └── manifest.json
└── geo/                      # Natural Earth boundaries
    ├── manifest.json
    └── world.stub.json
```

---

## 6. Data: `data/`

```
data/
└── schema.sql                # 11-table warehouse schema (DAT-01)
```

---

## 7. Scripts: `scripts/`

```
scripts/
├── check_*.py                # 18 doc invariant checks
├── track.py                  # Tracker CLI (manage, validate, sync-md)
├── gen_contract_fixtures.py  # Contract fixture generator
├── selftest_goal.py          # Goal self-test
├── selftest_track.py         # Tracker self-test
├── doccheck.py               # Shared doc check helpers
└── ralph/                    # Ralph autonomous loop (prd.json, prompt.sh)
```

---

## 8. Tracker: `tracker/`

```
tracker/
└── items.json                # 69 items, machine-readable, validated acyclic DAG
```

`docs/TRACKER.md` is generated from `tracker/items.json` via `python3 scripts/track.py sync-md`.

---

## 9. Adding New Code

When adding a new module:

1. **Choose the right directory** based on the dependency rule above
2. **Add contracts** in `src/factory/contracts/` if it crosses a pipeline boundary
3. **Add tests** in `tests/test_<module>.py` using local fixtures (no live network)
4. **Add tracker item** in `tracker/items.json`
5. **Run checks:** `pytest`, `python3 scripts/check_docs.py`, `python3 scripts/check_consistency.py`
6. **Mark done:** `python3 scripts/track.py set <ID> done`

---

## 10. Python Environment

| Setting | Value |
|---------|-------|
| pyproject.toml requires | Python >=3.12 |
| .venv actual | Python 3.11.2 |
| Workaround | `PYTHONPATH=src .venv/bin/python -m pytest` |
| Test runner | pytest (stdlib-only doc checks) |
| Linting | None configured (recommend ruff) |
