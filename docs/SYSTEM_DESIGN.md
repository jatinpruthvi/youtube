# System Design — the factory at architect level

> **Status:** design only. No `src/` exists and none is written here. This document is the bridge between
> [`ARCHITECTURE.md`](ARCHITECTURE.md) (what the factory does) and [`IMPLEMENTATION_READINESS.md`](IMPLEMENTATION_READINESS.md)
> (how it is proven correct). Where those two disagree about structure, this document is the tie-break; where they disagree about
> a number, [`BASELINE.md`](BASELINE.md) is.
>
> `scripts/check_design.py` re-derives every figure and asserts every structural claim in this file.

## 1. The constraints that decide the architecture

Architecture is the art of being constrained correctly. Six constraints do almost all the work here:

| # | Constraint | Source | Architectural consequence |
| :---: | :--- | :--- | :--- |
| C1 | **One operator, 2–4h of review per episode** | `BASELINE.md` §8 | the human gate is serial, so **one episode in flight**; no multi-episode concurrency to tune |
| C2 | **~$100/month of infra** | `ARCHITECTURE.md` §4 | no managed queue, no managed database, no Kubernetes, no always-on GPU |
| C3 | **0% fabricated numbers** | `DECISIONS.md` D-14 | facts are *computed* and *hashed*; the LLM only writes prose around Fact IDs |
| C4 | **Replayable and resumable** | readiness §6 | content-addressed artifacts and an append-only stage record, not mutable files |
| C5 | **1440p60 at launch, 4K60 post-YPP** | `D-12` | the renderer is preset-driven from day one; 4K is a preset, never a rewrite |
| C6 | **30 → 75 episodes/month, gated** | `D-17`, `R20` | single-worker throughput must cover 2.5 episodes/day; the queue must survive a 3× cadence change without redesign |

## 2. The architectural style, and what was rejected

**Decision: a modular monolith with ports and adapters, a single-writer SQLite state store, a content-addressed artifact store,
and a stateless GPU compute plane.**

| # | Decision | Rejected alternative | Why the rejection is arithmetic, not taste |
| :---: | :--- | :--- | :--- |
| A1 | Modular monolith, one deployable | Microservices per stage | 9 services on one operator is 9 health checks, 9 deploys and 9 failure modes for a workload of 2.5 episodes a day; the review gate (C1) is the bottleneck, not the process model |
| A2 | Ports and adapters; `contracts/` imports no provider SDK | Controllers calling SDKs directly | a provider swap must cost one adapter file, not a redesign; enforced by a test in `INF-06`, not by review |
| A3 | SQLite with WAL, single writer | Postgres | a managed database is $15–25/month cost for a workload of hundreds of rows a day, and a second service to secure; single-writer is a *feature* here — it serialises state transitions |
| A4 | The stage table **is** the queue; claim with a conditional UPDATE | Redis / SQS / RabbitMQ | C2 rules out another $10–20/month and another credential; at one worker and ~12 stage runs a day, a `SELECT … UPDATE … RETURNING` claim is the whole broker |
| A5 | Content-addressed artifacts; path is descriptive | Mutable working directories | C4: a rerun must create a new artifact instead of destroying the evidence of the last one; hashes are also the idempotency keys |
| A6 | Stateless GPU worker: job spec in, artifacts out, **no database access** | Worker writes to the warehouse | the compute plane holds no state and no credentials, so a compromised or crashed worker loses nothing and can be destroyed at will |
| A7 | **OAuth tokens never leave the control plane**; masters travel via R2 | Worker uploads to YouTube directly | egress from R2 is free, so the transfer costs $0; a YouTube refresh token on a rented GPU box is the single worst credential to expose |
| A8 | Fixtures first: every adapter ships a recorded cassette | Live calls in tests | a test that needs the network is not a test of your code; makes `VAL-01` replayable offline (readiness §6.3) |
| A9 | Determinism by pinning: model IDs, TTS voice, font files, template version, seed, `TZ=UTC` clock | Best-effort reproducibility | a re-render that differs is indistinguishable from a fact change; content hashes must exclude only declared metadata |
| A10 | **Retention tiers**: masters 90 days, the fact record forever | Keep every master forever | keeping 2,430 masters costs **$32.80–$61.24/month of storage cost** by month 36 versus **$3.21–$5.90/month** for a 90-day window; the register that permits replay is **$0.04–$0.15/month** (§8) |
| A11 | One episode in flight; scene-level parallelism inside it | Several episodes in parallel | C1: the operator can only review one; parallelism belongs inside the episode where there is no human |
| A12 | Degrade loudly: 1080p30, alternate TTS, alternate model provider | Fail the episode | a preset fallback keeps the library growing; every downgrade is recorded as a cost event and a `QCReport` note, never silent |

## 3. Layers and the one dependency rule

```text
interfaces/      cli, cron entry points, approval bot            (may import everything)
    │
app/             orchestrator: state machine, scheduler, cost reservation
    │
domain/          facts, statistics, audits, pacing rules          (pure; no I/O, no SDKs)
    │
contracts/       the eleven typed boundary models + versions      (pure; imports nothing but pydantic)
    ▲
adapters/        worldbank, fred, oecd, llm, tts, asr, youtube, r2, telegram
storage/         sqlite repositories, content-addressed store      (imports contracts, never adapters)
```

**The rule: dependencies point inward. `contracts/` and `domain/` may not import `adapters/`, `storage/` or any provider SDK.**
This is the difference between "provider-neutral" as a claim in a document and provider-neutral as a property a test can fail.
`INF-06` asserts it.

| Module | Responsibility | Contracts in → out | Tracker |
| :--- | :--- | :--- | :--- |
| `contracts` | eleven typed boundary models, schema versions, goldens | — → all | `INF-06` |
| `storage` | repositories, migrations, CAS, restore | all → artifacts | `INF-07` |
| `topics` | demand gate, queue, scoring | `TopicBrief` | `TOP-01`, `TOP-04` |
| `facts` | connectors, normalize, statistics, Fact IDs, MCP | provider payload → `FactRecord`, `DataBrief` | `DAT-02`, `DAT-06`, `DAT-07`, `DAT-08` |
| `script` | prompt build, SceneGraph, text fact-audit, repair | `DataBrief` → `SceneGraph` | `SCR-01`, `SCR-02`, `SCR-03` |
| `audio` | TTS, lexicon, alignment, spoken-number back-check, mix | `SceneGraph` → `AudioSpec` | `AUD-01`, `AUD-02`, `AUD-03`, `AUD-05`, `AUD-06` |
| `render` | preset engine, 8 templates, scene parallelism, NVENC master | `SceneGraph` + `AudioSpec` → `RenderSpec`, master | `REN-02` … `REN-09` |
| `packaging` | thumbnails, metadata, localization | master + `QCReport` → `PublishReceipt` | `THM-01`, `THM-02`, `PUB-02` |
| `qa` | validators, approval bot, publish gate | all → `QCReport`, `ApprovalRecord` | `QAG-01`, `QAG-02`, `CMP-06` |
| `publish` | YouTube/Facebook upload, idempotent receipts | `ApprovalRecord` → `PublishReceipt` | `PUB-01`, `PUB-03`, `PUB-04` |
| `analytics` | ETL, retention diagnostics, review telemetry | platform CSVs/API → metrics | `ANA-01`, `ANA-02`, `ANA-07` |
| `orchestrator` | state machine, claim/retry/quarantine, cost caps, replay | `StageResult` → `StageResult` | `ORC-01`, `ORC-03`, `INF-08` |

## 4. The eleven contracts

One model per boundary, versioned, with a valid and an invalid golden fixture each (`INF-06`):

| Contract | Carries | Never carries |
| :--- | :--- | :--- |
| `TopicBrief` | query shape, demand evidence, score, slate position | an unverified claim about competitors |
| `FactRecord` | value, unit, period, source, license, `snapshot_hash` | a value without a unit or a period |
| `DataBrief` | ranked facts, derived statistics, Fact IDs | prose the LLM wrote |
| `SceneGraph` | acts, scenes, overlays, narration text, Fact ID refs | a number not present in the DataBrief |
| `AudioSpec` | voice id, lexicon version, loudness target, per-scene wav hashes | an unaligned waveform |
| `RenderSpec` | preset, resolution, fps, template versions, asset versions | a "default" that silently differs from the config |
| `QCReport` | every validator, verdict, measured value, threshold | a pass without the measured number |
| `ApprovalRecord` | reviewer, timestamp, artifact hash, decision | a blanket "approved" for future episodes |
| `PublishReceipt` | platform id, payload hash, visibility, response | a visibility change made after the fact |
| `CostEvent` | stage, provider, estimated vs actual, resource minutes | a cost that excludes failed attempts |
| `StageResult` | episode, run, stage, version, in/out hashes, verdicts, replay ref | a success with no artifact |

**The state and artifact model is not restated here** — `IMPLEMENTATION_READINESS.md` §5.1 and §5.2 are the authority, and
`check_design.py` asserts this document and that one agree on both, line for line. A design that quietly invents a fourth state
handler is how replay stops being true.

## 5. Runtime topology

```text
        ┌───────────────────── control plane (Hetzner CPX41, always on, $27/month cost) ─────────────────────┐
        │  orchestrator · sqlite+WAL · CAS index · YouTube OAuth · R2 client · cron · approval bot · reports │
        └───────┬──────────────────────────┬───────────────────────────┬─────────────────────────────────────┘
                │ job spec (signed)        │ master via R2            │ HTTPS webhook
                ▼                          ▼                          ▼
   ┌────────────────────────┐   ┌────────────────────┐   ┌──────────────────────────┐
   │ GPU worker (on demand) │   │ R2 / B2 archive    │   │ operator phone (Telegram)│
   │ RTX 4090, stateless    │   │ free egress, tiers │   │ approve / reject / note  │
   │ tts · align · render   │   └─────────┬──────────┘   └──────────────────────────┘
   │ NO database, NO OAuth  │             │ download master (free egress)
   └───────────┬────────────┘             ▼
               │ artifacts by hash →  control plane uploader → YouTube Data API v3
               └──────────────────────────────────────────────────────────────────►
```

**The two-plane split is the load-bearing decision.** State, money and credentials live on a $27/month box that never touches a
GPU; the expensive, failure-prone, rented compute holds nothing worth stealing and nothing worth losing. A crashed worker is
replaced; a corrupted control plane is restored from `INF-07`'s verified backup.

**One episode, sequenced** (every arrow crosses a boundary that has a contract and a hash):

1. `topics` → `TopicBrief`, demand evidence attached (`TOP-04`).
2. `facts` → connector cassette → normalized rows → frozen snapshot → `DataBrief` with Fact IDs (`DAT-06`, `DAT-07`).
3. `script` → `SceneGraph`, text fact-audit, bounded repair creating a **new** hash (`SCR-03`).
4. `audio` → TTS → alignment → spoken-number back-check → `AudioSpec` (`AUD-06` blocks here, `R16`).
5. `render` → scene-parallel 1440p60 → NVENC master; artifacts upload to R2 (`REN-09`).
6. `qa` → `QCReport` → approval bot → `ApprovalRecord` (`QAG-01`, `QAG-02`).
7. `publish` → **private by default**, receipt recorded; going public is a separate approved transition (`CMP-06`).
8. `analytics` → the day-1 metrics that `R2`–`R20` read (`ANA-01`, `ANA-07`).

## 6. State, idempotency and recovery

Transitions are owned by the orchestrator alone; workers return `StageResult` and may not mutate episode state (readiness §5.1).
The write model is **append-only**: `stage_result` rows accumulate, and `episode_state` is a projection that can be rebuilt by
replaying them. That is what makes "resume" cheap and "audit" possible.

| Crash during | Recovery | Idempotency key |
| :--- | :--- | :--- |
| facts | re-run the stage; the snapshot hash is unchanged, so the work is a cache hit | `episode + snapshot_hash` |
| script | regenerate; a repair always creates a new `SceneGraph` hash | `episode + brief_hash + prompt_v` |
| audio | re-TTS per scene, not per episode | `scene + narration_hash + voice_v` |
| render | re-render only missing scenes; completed scene hashes are reused | `scene + spec_hash + audio_dur` |
| mux | re-mux from scene hashes | `episode + all_scene_hashes` |
| publish | **look up the receipt first**, then retry; a blind retry double-uploads | `episode + platform + master_hash` |
| anywhere | hash mismatch or partial artifact → `QUARANTINED`, never a retry loop | — |

**No stage may return a success-shaped empty artifact** (readiness §5.3), and the taxonomy — transient / repairable / permanent /
suspected-corruption — lives in `ORC-03`, not in each module's `except:` block.

## 7. Capacity: the per-episode budget

At the launch preset, one episode's **GPU minutes**, reconciled with `BASELINE.md` §3's metered envelope (5.4–9.8 GPU-hours per
month at 30 episodes = 10.8–19.6 minutes per episode):

| Stage | GPU min | Note |
| :--- | :---: | :--- |
| TTS, 10–14 min of narration | 1.5 – 2.5 | local MeloTTS/Kokoro, RTF ≈ 0.15–0.25 |
| Forced alignment (WhisperX) | 0.5 – 1.0 | word timestamps for every scene |
| Scene render, 25–45 scenes at 1440p60, 6 workers | 4.5 – 9.0 | includes one re-render wave for the common failure |
| Master mux + NVENC | 1.0 – 2.0 | concat + loudness + true peak |
| QC (ffprobe, black/freeze, loudness, VT) | 1.0 – 2.0 | mostly CPU; GPU for scene sanity |
| **Retries and slack** | 2.3 – 3.1 | measured discipline beats optimism |
| **Per episode** | **10.8 – 19.6** | × 30 episodes / 60 = **5.4–9.8 h per month** → **$2.18–$3.91 of compute cost** at $0.40/h |

The render row is the only one with a cross-check: at the 2.25× pixel ratio of 1440p60 to 4K60, **4.5–9.0 minutes of 1440p60 render
implies 10–20 minutes at 4K60**, so the register's unmeasured "20–35 min" 4K60 target is a conservative ceiling rather than a second
guess. `REN-02` measures both.

**Scene parallelism** is bounded three ways: `min(6 workers, floor(free VRAM / 3.5 GB), vCPU − 2)` — 6 by default on a 24 GB 4090
with 8 vCPU, which turns 45 scenes into 8 waves. At 2.5 episodes/day the worker is needed for roughly **30–50 minutes a day**,
which is why `D-13` meters it per episode rather than provisioning 60 hours.

## 8. Storage and retention: the tiering that pays for itself

| Tier | Contents | Size per episode | Retention | At month 36 |
| :--- | :--- | :---: | :--- | :--- |
| **T0 cache** | scene mp4s, temp wavs, intermediate frames | 2 – 4 GB | deleted after the master is muxed | 0 — worker NVMe only |
| **T1 record** | snapshot, DataBrief, SceneGraph, alignment, `QCReport`, receipt, cost events | 1 – 4 MB | **forever** | 2,430 episodes → **2.4–9.7 GB** → **$0.04–$0.15/month of storage cost** |
| **T2 media** | master mp4 and FLAC audio | 0.90 – 1.68 GB + 47–67 MB | **90 days** | 225 episodes retained → **214–393 GB** → **$3.21–$5.90/month of storage cost** |

**What the tiers buy.** Keeping every master forever is the intuitive choice and it costs **$32.81–$61.24/month of storage cost** at
month 36 — 6.6× to 12.2× the $5 storage line in `ARCHITECTURE.md` §4. Keeping 90 days of media and the full T1 record forever costs
**$3.25–$6.05/month** and still satisfies `INF-09`, because the drill rebuilds the episode from the record and regenerates the media.
YouTube is the CDN; R2 is the archive of *evidence*, not of pixels.

`INF-07` owns the CAS and the prune job; `INF-09` is the drill that proves a T1-only record is sufficient. Neither is optional: a
retention policy that has never been restored is a deletion policy.

## 9. Determinism and the replay contract

| Pinned input | Where it lives | Why it must be pinned |
| :--- | :--- | :--- |
| LLM model id and prompt version | `config/models.yaml`, `prompts/vN` | a silent model upgrade changes the prose and therefore the hashes |
| TTS voice, engine build, lexicon version | `config/pronunciation.json` + `AudioSpec` | pronunciation drift changes the spoken numbers (`R16`) |
| Fonts, flag atlas, geo boundaries, BGM/SFX | `assets/`, content-hashed into `RenderSpec` | a font swap reflows every chart |
| Template versions | `render/templates/` | template edits are a new artifact, never a hot patch |
| Seed and clock | injected; `TZ=UTC` | nondeterministic metadata must not enter a content hash |

**Replay is a product feature, not a test technique.** `python -m factory.replay --episode fixture-ep01` must reproduce the same
logical hashes with the network disabled (`ORC-03`), and `VAL-01` cannot pass without it. Timestamps, worker ids and durations are
stored outside the hash boundary and declared in the schema, so "reproducible" has a definition rather than a vibe.

## 10. Failure modes and degraded operation

| Failure | Detection | Behaviour |
| :--- | :--- | :--- |
| provider API changed shape | cassette mismatch, contract validation | permanent → block the episode, never a silent coercion |
| LLM returns an ungrounded number | text fact-audit (`SCR-03`) | repairable → new SceneGraph hash; second failure blocks |
| TTS mispronounces a numeral | ASR back-check (`AUD-06`), second pass (`R16`) | repairable via lexicon; unresolved mismatch blocks |
| render slower than budget | per-stage timing vs §7 | downgrade to 1080p30 with a recorded `QCReport` note, or pause |
| budget reservation fails | `INF-08` | stop before spending; never borrow from tomorrow's cap silently |
| YouTube API rejects the upload | receipt absent, typed error | transient retries with backoff, then block and alert |
| operator does not answer the bot | approval timeout | episode stays `APPROVAL_PENDING`; cadence, not quality, gives way |
| hash mismatch | CAS verification | `QUARANTINED`; requires restore or inspection, no automatic repair |

## 11. Security and secrets

- **OAuth scope minimum**: `youtube.upload` plus the narrowest analytics read needed — never a master token on the worker (A7).
- **Secrets** live in the control plane's environment, validated at startup by typed settings that fail loudly (`INF-03`), never
  in artifacts, logs or fixtures; `.env.example` carries names only.
- **The worker holds one short-lived job credential** scoped to a single episode's artifact prefix, revoked when the job ends.
- **Publishing is private by default** and the public transition requires an `ApprovalRecord` naming the artifact hash (`CMP-06`).
- **The licence ledger is a gate, not a report**: an unlicensed asset or a missing attribution blocks publish (`CMP-06`).

## 12. Observability: what an operator can actually see

Every log line carries `episode_id`, `stage`, `run_id`, `trace_id`, `attempt`, `artifact_hash` (readiness §4A). On top of that, three
surfaces the decisions already depend on:

1. **The run report** per episode: stage wall-clock, GPU minutes, retries, cost, review minutes, every artifact hash, every manual
   intervention. This is what `VAL-01`'s acceptance criteria demand and what `ANA-07` aggregates.
2. **The capacity report**: review minutes per day against the `R19` profile, so `R14` (45% of available hours) can fire on
   evidence rather than on fatigue.
3. **The money report**: `RPM_ad`, ad coverage `playbackBasedCpm / cpm` (`R15`), library size, and measured `v` — the four numbers
   that decide `R9`, `R10`, `R13` and `R20`. `EARNINGS_MODEL.md` is the document these update.

## 13. Build sequence: what gets built, in what order

| Phase | Builds | Tracker | Blocking property it adds |
| :---: | :--- | :--- | :--- |
| A | repo, runtime, settings, logging, local fallback | `INF-01`–`INF-03`, `INF-06` | nothing runs without a validated config and typed contracts |
| B | schema, migrations, CAS, stage records, restore | `INF-07`, `DAT-01`, `INF-04` | artifacts become immutable and recoverable |
| C | one indicator, one country path, one derived ranking | `DAT-02`, `DAT-06`–`DAT-09` | facts become a `DataBrief` with resolvable Fact IDs |
| D | topic gate, SceneGraph, text audit, repair | `TOP-01`, `TOP-04`, `SCR-01`–`SCR-03` | the LLM can only describe numbers that already exist |
| E | TTS, lexicon, alignment, back-check, renderer, mixer | `AUD-01`–`AUD-06`, `REN-01`–`REN-06`, `REN-09` | the episode exists as audio and pixels, audited |
| F | QC, thumbnails, approval, private publish, licence ledger | `QAG-01`, `QAG-02`, `THM-01`, `THM-02`, `PUB-01`, `CMP-06` | a human can stop it, and the platform can accept it |
| G | orchestrator, replay, cost caps, `VAL-01` | `ORC-01`, `ORC-03`, `INF-08`, `VAL-01` | the whole thing is repeatable, capped and evidenced |

**The critical path is A → B → C → D → E → F → G, and it is serial by design** (C1). Parallelism inside the build is real but
narrow: `AUD-*` can proceed while `SCR-*` is being finished, and `REN-*` can proceed while `AUD-*` is being finished, because both
consume `SceneGraph` and produce independent artifacts. Anything that requires the operator's judgement is on the path.

## 14. Deliberately undecided

| Question | Why it is not decided here | The measurement that decides it |
| :--- | :--- | :--- |
| exact scene count per episode (25 vs 45) | pacing is empirical | `SCR-04` retention linter + Day-17 AVD |
| whether templates 7–8 are built at all | they are `P1`, not required for `VAL-01` | `R5`/`R6` cohort trend |
| Facebook distribution | eligibility is unmeasured | `D-06` gate at 10 published episodes |
| second channel | focus and cost | `R18` and the month-6 restore drill (`INF-09`) |
| multi-language audio | dubbing is a view lever, not a launch need | `R10` if the RPM band lands high |

Every one of them has a rule and a date. That is the difference between "not decided" and "undecided".
