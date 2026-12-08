# Architecture Freeze — version 1.0

> **The answer.** Yes — **the architecture is frozen as of this commit**, and the honest form of that sentence matters: what is frozen is
> the *shape* (topology, boundaries, decisions, rules, presets, storage, credential contract, money vocabulary). What is **not** frozen,
> because it does not exist yet, is the build: the contracts are specified here and enforced in `INF-06`, the credential needs one console
> action, and the first episode has never run.
>
> So: **the architecture is final; the project is not released.** Those are different claims, and collapsing them is how a plan spends
> eight months discovering that its first episode cannot publish. The build has since started: `INF-06` implemented all eleven contracts
> with golden fixtures (34 tests), so condition 1 below moved from *specified* to *met* without touching the shape — which is exactly
> what a freeze is supposed to make possible.
>
> From this commit, the burden of proof flips. A change to the shape is no longer free: it needs a decision ID, a re-derived figure and a
> checker in the same commit (§5). That is what "final" buys — not that nothing changes, but that nothing changes *quietly*.

## 1. What is frozen

| Class | Frozen as | Home | Count |
| :--- | :--- | :--- | :---: |
| Operating decisions | `D-01`–`D-22` | `DECISIONS.md` | **22** |
| Pre-registered rules | `R1`–`R25` | `BASELINE.md` §8–§9 | **25** |
| Topology | **one** — CPX31 control plane + metered RTX 4090 + tiered R2; no fallback topology (`D-21`) | `ARCHITECTURE.md` §4 | 1 |
| Boundaries | eleven typed contracts, one per boundary — **implemented** in `src/factory/contracts/` with golden fixtures | `SYSTEM_DESIGN.md` §4, `INF-06` | **11** |
| Layers | six, dependencies point inward; `contracts/` imports nothing but pydantic | `SYSTEM_DESIGN.md` §3 | 6 |
| Output preset | **1440p60** launch, 1080p30 degrade, 4K60 only behind `REN-10` (`D-12`) | `ARCHITECTURE.md` §3, §5 | 3 tiers |
| Storage | masters 90 days, the fact record forever; **393 GB** at month 36 on R2 | `SYSTEM_DESIGN.md` §8 | 2 tiers |
| Localisation | `de`/`fr`/`ja` metadata with same-commit captions; `es-419`/`pt-BR`/`hi` captions only; `ar` dropped (`D-05`) | `ARCHITECTURE.md` Module 8 | 7 languages |
| Publish quota | **3,050** general units per episode; **3.27** episodes/day; **76%** used at 75/month (`R24`) | `PRE_FREEZE_GATE.md` §5 | derived |
| Credential | `Personal` user type; asserted at mint; daily canary; human-only re-consent (`D-22`, `R25`) | `OAUTH_DESIGN.md` | 1 contract |
| Money vocabulary | envelope / reservation / meter; the ledger has one home (`D-20`, `R23`) | `COST_REVIEW.md` §1 | 3 words |
| Cadence | capacity-led, 75/month only after `R20`; review capped by `R14` | `BASELINE.md` §8, `D-01` | 1 policy |

Everything above is now load-bearing: the eleven contracts are the only channel between stages, the six layers are the only permitted
dependency direction, and the one topology is the only deployment that will be built.

## 2. What is open — and why none of it can move the shape

| Open item | Gate | What changes when it closes | Can it change the shape? |
| :--- | :--- | :--- | :--- |
| Console action on the OAuth user type | `G1` | the token stops expiring; `PUB-01` becomes unattended | **no** — a project property, not a boundary |
| One provisioning run: $/hour + cold start | `G4` | the GPU line is re-priced; `L3` may move; the 2 h/day window may shrink | **no** — `D-21` already priced the alternative at 22–30× |
| Contract schemas + fixtures | `G5` → `INF-06` | the boundaries become executable; the build can start | **no** — the specification is below |
| First episode end to end | `VAL-01` | voice, template mix, pacing and the TTS choice get decided on evidence | **parameters only.** If it invalidates a boundary, that is a v1.1 (§5) |
| Postgres trigger | none yet | a migration behind the same repository interface | **no** — `A2` keeps it behind an interface |

## 3. The five conditions of "final", scored honestly

| # | Condition (`PRE_FREEZE_GATE.md` §1) | Status today |
| :---: | :--- | :--- |
| 1 | every boundary is a versioned schema, not a paragraph | **met** — eleven pydantic models in `src/factory/contracts/`, one valid and one invalid golden fixture each, a version check that refuses a foreign schema, and a test that compares the registry to `SYSTEM_DESIGN.md` §4 |
| 2 | the credential path is durable without human intervention | **designed** — `D-22`, `R25`, `OAUTH_DESIGN.md`; one console action remains |
| 3 | every external limit is a derived number with headroom | **met** — publish quota 76% used, GPU 5.4–9.8 h metered against a 60 h window, storage tiered to 393 GB |
| 4 | the ledger and the topology each have one home | **met** — `R23`, `D-20`, enforced by `check_arch.py` |
| 5 | one episode has run at the launch preset | **pending** — `VAL-01`; this is the build, not the architecture |

Three are met outright, one is settled in specification, and one is by definition what the build has to prove. **That is what a frozen
architecture looks like one increment into the build** — the gate was never going to be five green ticks, because two of its conditions are
about work that has not started.

## 4. The boundaries, restated only as a freeze

The eleven contracts and their contents are in `SYSTEM_DESIGN.md` §4, which is authoritative and is asserted line-for-line against
`IMPLEMENTATION_READINESS.md`. This document adds only what a freeze requires: **a version rule**.

- Every contract carries an explicit `schema_version`. A stored `DataBrief` from month 3 must be readable in month 30, or the replay
  guarantee is a slogan.
- **Additive** fields bump the minor version; **meaning** changes (a unit, a default, a rounding rule) bump the major version and require
  a migration note on the artifact store.
- A contract may never carry a field whose absence would make a silent default possible — that is the `RenderSpec` rule ("never a default
  that silently differs from the config") applied to all eleven.
- `contracts/` imports nothing but `pydantic`. `check_design.py` already fails if that rule is stated differently in either document; the
  build's `INF-06` makes it fail on code.

## 5. Change control after the freeze

A proposed change to the shape must arrive with all four, in one commit:

1. **A decision ID** (`D-23`+) that names what it replaces.
2. **The figure it moves**, re-derived from constants — not restated. If it moves no figure, say so.
3. **A checker update**, so the change is enforceable the day after it is made.
4. **A contract version bump** if a boundary moved, plus a migration note for artifacts already stored.

And a constraint on *why*: a change is admissible when it is triggered by **a measurement, a dated platform change, or a failure**. It is
not admissible because a review prefers it. Every finding in rounds 1–14 that changed the plan came with one of those three; the ones
that would not have, were rejected (`ARCHITECTURE_AUDIT.md` §3).

## 6. What will not be revisited

Recorded so that the next round argues about something new:

| Rejected | By | The number that closed it |
| :--- | :--- | :--- |
| An always-on GPU box as a "cheap fallback" | `D-21` | 98.6–99.3% idle, 22–30× the metered cost per GPU-hour |
| The Oracle free tier as the control plane | `R22` | 1.5–3.8% duty cycle against a 95th-percentile idle test |
| Self-hosted MinIO instead of R2 | `OSS_REVIEW.md` §6 | $18.86 against $5.89 for the same 393 GB |
| 4K60 at launch | `D-12`, `REN-10` | 2.25× the pixels, 6–10 GPU-hours, no evidence of a CTR effect |
| Six pillars of five | `D-11` | a 5-video cell reads 32–118 at 90% confidence |
| A cost table inside `ARCHITECTURE.md` §4 | `D-20` | four totals for one stack, one of them wrong in a sentence |
| A `Testing`-status OAuth client | `D-22` | `refresh_token_expires_in: 604800` |
| A synthetic load to keep a free instance alive | `FREE_TIER_REVIEW.md` §3 | it burns CPU to protect a $15/month saving it does not earn |
| Postgres before a measured contention signal | `ARCHITECTURE_AUDIT.md` §4 | no reading exists; the threshold would be the twelfth undrived rule |

## 7. Versioning this document

`v1.0` is this commit. A **v1.1** is any accepted §5 change that moves a boundary or a preset; a **v2.0** is a topology change, which at
these numbers means the business model changed first. The next thing that happens to this file is either a `v1.1` line with a decision ID
behind it, or nothing — and "nothing" is the expected outcome for a long time, because the plan's next four gates are all *execution*:
one console page, one provisioning run, eleven schemas, one episode.

**Status at the first increment.** `INF-06` closed condition 1 without editing a single decision: the eleven contracts the specification named
became code with the same names, the same "never carries" clauses and the same boundary. That is the freeze doing its job — an increment
of work that required no architectural argument, only typing.
