# CLAUDE.md — Claude Context for Automated Data Documentary Factory

This file gives Claude (and any AI model) the essential context to work effectively in this repository. Read this first before writing code.

---

## 1. Project at a Glance

**Mission:** AI-powered automated data documentary factory generating $1,500–$2,000/day from YouTube/Facebook ad revenue within 24–36 months, on a ~$100/month infrastructure budget.

**Current state:** 29/69 tracker items done. All pure-code, non-cloud items complete. Remaining 41 items are blocked on cloud infrastructure (Hetzner GPU worker, R2/B2 storage, YouTube OAuth).

**Pipeline (working today):**
```
DataBrief → ScriptGenerator → SceneGraph → FactAuditor → RetentionLinter
    → ThumbnailFactory → PolicyGate
```
Output: validated SceneGraph + thumbnails + policy gate report (no MP4 yet — renderer is blocked on cloud).

---

## 2. Essential Commands

```bash
# Run all tests (must pass before committing)
PYTHONPATH=src .venv/bin/python -m pytest

# Run doc invariant checks (must pass after editing any .md)
python3 scripts/check_docs.py

# Check tracker consistency
python3 scripts/check_consistency.py

# Tracker CLI
python3 scripts/track.py next          # Show unblocked items
python3 scripts/track.py set <ID> done # Mark item done (syncs docs/TRACKER.md)
python3 scripts/track.py validate      # Validate dependency DAG

# Smoke-test CLI (pyproject.toml requires >=3.12 but .venv is 3.11)
PYTHONPATH=src .venv/bin/python -m factory.interfaces.cli
```

---

## 3. Folder Architecture

```
youtube/                          # Project root
├── docs/
│   ├── prd/                      # Product Requirements (PRD-00 to PRD-11)
│   ├── specs/                    # Technical specifications
│   ├── architecture/             # Architecture & design (moved here, symlinked at root)
│   ├── tracker/                  # (items.json lives at root for script compatibility)
│   ├── ARCHITECTURE.md           → architecture/ARCHITECTURE.md (symlink)
│   ├── SYSTEM_DESIGN.md          → architecture/SYSTEM_DESIGN.md (symlink)
│   ├── DECISIONS.md              → architecture/DECISIONS.md (symlink)
│   └── ...                       # Other docs at root level
├── src/factory/                  # Python source code
│   ├── contracts/                # Typed boundary models (Pydantic v2, frozen, closed)
│   ├── data/                     # Data connectors, normalizer, analyzer, MCP server
│   ├── script/                   # Script generation, fact audit, pacing linter
│   ├── render/                   # Thumbnail factory (video renderer blocked on cloud)
│   ├── compliance/               # Policy gate, license audit manifest
│   ├── app/                      # Orchestrator, store, budget, telemetry
│   ├── interfaces/               # CLI entry point
│   ├── config.py, credentials.py, logs.py
│   └── domain/                   # (planned) pure business logic, no I/O
├── tests/
│   ├── fixtures/contracts/       # Valid/invalid JSON fixtures for 11 contracts
│   ├── test_*.py                 # 358 test functions, all pass
│   └── conftest.py               # (planned) shared pytest fixtures
├── config/                       # models.yaml, prompts/, style_guide.yaml
├── assets/                       # audio/, flags/, fonts/, geo/, licenses.json
├── data/                         # schema.sql
├── scripts/                      # check_*.py, track.py, gen_contract_fixtures.py
├── tracker/items.json            # Machine-readable task database (source of truth)
├── docs/TRACKER.md               # Generated from tracker/items.json
├── AGENTS.md                     # Universal AI agent instructions
├── CLAUDE.md                     # This file
├── PROJECT_STRUCTURE.md          # Folder architecture reference
├── blocker.md                    # Blocker / dependency matrix
├── task.md                       # Task summary
├── pyproject.toml                # Python project (requires >=3.12)
└── README.md                     # Project overview
```

---

## 4. Critical Rules (Never Break These)

| Rule | Why | Enforced By |
|------|-----|-------------|
| Contracts are frozen + closed to unknown fields | Pydantic v2 boundary integrity | `tests/test_contracts.py` |
| Every number traces to a Fact ID | Zero hallucination | `FactAuditor`, `SceneGraph.validate_against()` |
| Tests run offline (no live API) | Offline replayability | Cassettes + fixtures |
| `RESERVATION_CAP_USD` = `min(65, SPEND_CAP_USD)` | Never hardcode cost cap | Standing instruction |
| Tracker progress from `tracker/items.json` | No hardcoded `0/N` or `69/69` | `check_consistency.py` |
| Mermaid nodes with commas/em-dashes quoted | Rendering correctness | `check_render.py` |
| Tracker key is `acceptance_criteria` | Consistency | `check_consistency.py` |

---

## 5. Python Environment Gotcha

`pyproject.toml` requires Python >=3.12, but `.venv` is Python 3.11.2. **Never** run `pip install -e .` — it will fail. Use:

```bash
PYTHONPATH=src .venv/bin/python -m pytest
PYTHONPATH=src .venv/bin/python -m factory.interfaces.cli
```

---

## 6. Adding a New Track / Item

1. Add the item to `tracker/items.json` with `id`, `title`, `status`, `dependencies`, `effort_hours`, `acceptance_criteria`
2. Write the code in `src/factory/<domain>/`
3. Write tests in `tests/test_*.py`
4. Run `python3 scripts/track.py set <ID> done` (updates status + syncs `docs/TRACKER.md`)
5. Run `python3 scripts/check_docs.py` + `python3 scripts/check_consistency.py`
6. Commit

---

## 7. Key Source Files by Domain

| Domain | File | Purpose |
|--------|------|---------|
| Contracts | `src/factory/contracts/` | 11 frozen Pydantic models (SceneGraph, RenderSpec, DataBrief, FactRecord, etc.) |
| Data | `src/factory/data/` | Connectors (World Bank, FRED, OECD, secondary), normalizer, analyzer, MCP server |
| Script | `src/factory/script/` | ScriptGenerator, FactAuditor, RetentionLinter |
| Render | `src/factory/render/` | ThumbnailFactory (video renderer blocked on cloud) |
| Compliance | `src/factory/compliance/policy_gate.py` | PolicyGate + citation/license manifest |
| Config | `config/models.yaml` | Model registry, cost budget, fallback |
| Config | `config/prompts/documentary_script.json` | Versioned v1 prompt template |
| Config | `config/style_guide.yaml` | 1440p60 style guide |

---

## 8. Blocked Items (Cloud-Gated)

These cannot be started without cloud accounts:

| Item | Blocker |
|------|---------|
| INF-01 | Hetzner cloud account (GPU worker) |
| INF-04 | R2/B2 bucket credentials |
| CMP-01 | YouTube/Google OAuth account |

All 42 remaining todo items are transitively blocked by these three.

---

## 9. Writing PRDs

PRD documents live in `docs/prd/`. Each PRD follows the template:
- Overview, status, dependencies, blocks
- Requirements (functional + non-functional)
- Architecture diagram (text)
- Data model (if applicable)
- Blockers
- Acceptance criteria (checkbox list)

Existing PRDs: PRD-00 (overview) through PRD-11 (analytics).
