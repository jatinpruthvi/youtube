# Blockers

This file tracks every item that cannot proceed in the current sandbox, why it is blocked, and what is needed to unblock it. It is updated as the project evolves.

## 1. Cloud-gated items (explicitly excluded per user constraints)

These three items require cloud accounts/infrastructure that is not available in this sandbox. Per standing instruction, they are **not attempted**.

| ID | Title | What it needs | Why blocked | Downstream impact |
|----|-------|---------------|-------------|-------------------|
| INF-01 | Provision the control plane and a provision-on-demand GPU worker within the monthly cost budget | Hetzner cloud account + GPU worker | No cloud app connected; sandbox has no outbound access to Hetzner | Blocks INF-02, AUD-01/02/03, REN-02+, ORC-01/02/03, CMP-03/05/06 |
| INF-04 | Configure Cloudflare R2 (or Backblaze B2) archive sync & NVMe auto-pruning policy | R2/B2 bucket + credentials | No cloud app connected. The sync, the SigV4 client and the 7-day prune exist in `src/factory/app/archive.py` and run against a local directory; only a live bucket is missing | Blocks INF-09 |
| CMP-01 | Create the flagship YouTube channel and baseline channel identity | YouTube/Google account + OAuth | No cloud app connected | Blocks CMP-02 (done via local manifest only), CMP-03/04/05/06, PUB-01+, VAL-01 |

**Consequence:** The actual video rendering pipeline (REN-02…REN-09 — ManimGL/ModernGL GPU rasterizer, NVENC ffmpeg master, scene parallelism, R2 upload) exists only as design in `docs/ARCHITECTURE.md §5`. There is no renderer code in `src/factory/render/` beyond the thumbnail factory. An MP4 cannot be produced today.

---

## 2. Technical sandbox limitations

### 2.1 Python version mismatch
- `pyproject.toml` requires `python >=3.12`
- The sandbox `.venv` (when created) is Python 3.11.2
- `pip install -e .` fails because of the version requirement

**Workaround used:** `PYTHONPATH=src .venv/bin/python -m factory.interfaces.cli` instead of installing the package. Tests run with `.venv/bin/python -m pytest`.

### 2.2 Playwright Chromium cannot be downloaded
- `playwright install chromium` fails: `ECONNRESET` from `cdn.playwright.dev` (not an allowed host — only `github.com`, `registry.npmjs.org`, `pypi.org`, `files.pythonhosted.org` are reachable)
- No Chromium binary exists in `~/.cache/ms-playwright` or on PATH

**Workaround used:** `ThumbnailFactory` has a pluggable `render_fn`. When Chromium is absent, a deterministic stdlib `zlib` PNG fallback renders the thumbnails. Tests use this fallback and pass. Production rendering still needs Playwright + Chromium (ARCHITECTURE.md §5).

### 2.3 Missing dev dependencies in fresh `.venv`
- A newly created `.venv` lacks `pytest`, `pyyaml`, `httpx`, `fastmcp`, `pydantic`
- These had to be installed manually via `.venv/bin/pip install`

---

## 3. Items blocked by the cloud items (transitive)

These cannot start until INF-01 / INF-04 / CMP-01 are resolved:

| ID | Title | Blocked by |
|----|-------|------------|
| INF-02 | GPU worker provisioning | INF-01 |
| REN-02 | Parallel scene render workers | INF-02, REN-01 |
| REN-03…REN-08 | Template renderers | REN-02 |
| REN-09 | Render to R2 + NVMe pruning | REN-09, CMP-03 |
| ORC-01 | Resumable Episode DAG Orchestrator | AUD-05, REN-09, PUB-01 |
| ORC-02 | Capacity-based batch scheduling | ORC-01, QAG-02 |
| ORC-03 | Deterministic replay + retry/quarantine | ORC-01 |
| CMP-02 | Anti-demonetization policy checklist | Done locally (manifest only; full gate needs YouTube) |
| CMP-03…CMP-06 | Campaign/identity items | CMP-01, CMP-02 |
| PUB-01…PUB-04 | Publishing workflow | QAG-02, AUD-03 |
| VAL-01 | End-to-end validation | AUD-05, AUD-06, REN-09, THM-02, QAG-02, PUB-03, ORC-02 |

---

## 4. What IS unblocked and done

All pure-code, non-cloud items are complete:

| ID | Title | Status |
|----|-------|--------|
| DAT-01…DAT-09 | Data layer (schema, connectors, normalizer, analyzer, MCP server) | Done |
| TOP-01…TOP-04 | Topic mining, scoring, demand gate | Done |
| SCR-01 | SceneGraph schema with sfx_cues | Done |
| SCR-02 | Script generator + model registry + prompt caching + fallback | Done |
| SCR-03 | Fact-audit gate + auto-repair hints | Done |
| SCR-04 | Retention pacing linter | Done |
| REN-01 | Visual design system + RenderSpec contract | Done |
| THM-01 | Thumbnail factory (3 variants, 1920×1080) | Done |
| THM-02 | Mobile contact sheet + WCAG AA contrast checker | Done |
| AUD-01 | CPU Piper narration behind the engine seam (`src/factory/audio/piper.py`) | Done |
| AUD-02 | Pronunciation lexicon + SSML/pause preprocessor (`config/audio/lexicon.json`, `src/factory/audio/lexicon.py`) | Done |
| AUD-03 | Forced word alignment with faster-whisper (`src/factory/audio/align.py`) | Done |
| AUD-04 | BGM + SFX asset library with license manifest | Done |
| AUD-05 | FFmpeg mixer, ducking and -14 LUFS master (`src/factory/audio/mix.py`) | Done |
| AUD-06 | Spoken-number back-check against the fact ledger (`src/factory/audio/numbers.py`) | Done |
| CMP-02 | Anti-demonetization policy checklist + citation/license manifest | Done (local manifest; YouTube gate needs CMP-01) |

**Verification:** Full test suite (358 test functions) passes; all 18 doc checks pass; `check_consistency.py` OK. Tracker: 32 done / 37 todo (of 69 total).

---

## 5. What is needed to unblock the rest

1. **Cloud access:** Connect Hetzner (INF-01), R2/B2 (INF-04), and YouTube/Google OAuth (CMP-01) in the connected-apps panel.
2. **Renderer code:** Once INF-01 exists, implement REN-02…REN-09 (GPU render workers, template rasterizers, NVENC master, R2 upload).
3. **Orchestration:** Once the renderer exists, implement ORC-01 (DAG orchestrator), ORC-02 (batch scheduler), ORC-03 (deterministic replay + retry/quarantine taxonomy).
4. **Audio:** done (AUD-01…AUD-06), but no MP4 carries it until the renderer exists.

Until then, the pipeline stops at: **validated SceneGraph + thumbnails + policy gate report**. No MP4 can be produced.
