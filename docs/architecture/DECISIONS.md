# Decision Record — What We Changed Before Writing Pipeline Code

> **Mission (unchanged):** $1,500–$2,000/day of profit from pure platform ad revenue, solo-operated, ~$100/month infrastructure budget.
> **Status: decided and applied.** Every decision below is either already reflected in `tracker/items.json`, in an acceptance criterion, or in a sibling doc named on the row. Nothing here is pending owner input.

The blueprint arrived with an unusually honest financial model — inputs labelled MEASURED vs ASSUMED, one pinned baseline, and doc invariants in `scripts/` that fail CI when a figure drifts. What it did **not** have was a set of operating decisions. Ten ambiguities each had more than one defensible answer, and each one silently changes what gets built first. They are decided
here, once, with the arithmetic that decided them.

---

## Summary of the twenty-two decisions

| ID | Decision | Consequence in the repo | Evidence class |
| :--- | :--- | :--- | :--- |
| **D-01** | Cadence is capacity-led, not calendar-led | `SPRINT_30_DAYS.md` rhythm + build/review telemetry | derived from measured operator capacity |
| **D-02** | The first episode uses the real end-to-end factory; there is no throwaway proof gate | `VAL-01` is part of the normal launch pipeline | 0 episodes published today |
| **D-03** | Titles become queries; the topic scorer stops paying for production convenience. **Its 6-pillar spread is superseded by D-11** | `TOP-01` reseeded, `ARCHITECTURE.md` Module 1 reweighted | measured: 21/30 format-label titles, 24 pillars, 4 near-duplicate pairs |
| **D-04** | Tracker grows 51 → 56 items; every priced lever gets an item | `VAL-01`, `DAT-09`, `SHR-01`, `ANC-01`, `CMP-05` added | two of seven multipliers had no item |
| **D-05** | Localized metadata ships only for markets that ship captions in the same commit | `PUB-02` acceptance criterion; localization uplift held as ceiling | `VIEW_OPTIMIZATION.md` §7 |
| **D-06** | Facebook In-Stream is an experiment with an eligibility gate and a kill date, not a revenue line | `PUB-03` gated on confirming eligibility first | eligibility is not under our control |
| **D-07** | The LLM layer is provider-agnostic; docs stop naming retired models | `SCR-02` builds against an adapter + `config/models.yaml` | named models age in weeks |
| **D-08** | Contracts and fixtures land before templates: `RenderSpec`, `schema_version`, artifact layout, record/replay cassettes | `REN-01`, `SCR-01`, `ORC-01`, `DAT-09` acceptance criteria | 8 templates x 7 providers otherwise diverge |
| **D-09** | Anti-demonetization is bought with topical concentration and visible provenance, not with more templates | `D-03` + `ANC-01` dataset page; TTS-vs-human voice decided on `VAL-01` data | the risk is a policy judgement, not a render quality problem |
| **D-10** | Views per video is bought with **queries, concentration and refresh rates**, never with output volume | `TOP-04`, `PUB-04`, `ANA-05` added; the video-30 gate re-scaled to trend | v is a ratio: adding 30 videos to 900 cuts it 3.3% unless demand grows |
| **D-11** | **One cluster, 30 deep** — not six pillars of five | `SPRINT_30_DAYS.md` slate rebuilt (20 salary + 10 cost-of-living); concentration from Day 1, not Day 90 | a 5-video pillar reads 32–118 at 90% confidence: unmeasurable |
| **D-12** | **1440p60 is the launch preset; 4K60 is a post-YPP upgrade.** No Facebook, no dubbing, no 4K engine before Day 45 | `REN-02` rescoped, `REN-10` added (2h deferred), sprint rhythm re-cut | 4K60 is 2.25x the pixels for ~6–10 GPU-hours a month; zero evidence it lifts CTR for static charts on mobile |
| **D-13** | **Every input is tiered in a register, and the decisions are pre-registered** | `BASELINE.md` added; `RPM_ad` named; GPU metered; σ retired; rules R1–R12 locked | nine inputs were guesses, and a guess plus a late decision is how a plan rationalises itself |
| **D-14** | **The 0% hallucination claim covers the audio, not just the script** | `AUD-06` added: ASR back-check of every spoken numeral against the Fact IDs | `SCR-03` audits text; a TTS engine can still say the wrong number on screen |
| **D-15** | **Monetization and the operator's calendar are the real constraints; the back catalogue is free inventory** | `ANA-06` added; rules R13–R18 locked | YPP needs **v ≈ 111** at a 1% sub conversion — 1.8x the plan's 61 — and a 40% limited-ad rate needs 1.7x the library |
| **D-16** | **Publishing capacity is measured and subscriber conversion is P0** | `SPRINT_30_DAYS.md` is replaced by a capacity-led execution sequence; `PUB-04` remains P0 | build, review, policy, demand, and platform throughput determine the safe cadence |
| **D-17** | **Cadence is measurement-gated, and the commodity-versus-editorial bet is chosen explicitly** | `D-01`'s time-based ramp becomes conditional on R9/R10/R15/R20 | the plan assumes mass-production cost *and* editorial RPM; that pair cannot both be true |
| **D-18** | **Every threshold in the rule set must be derived and machine-checked — twelve of them were not** | R2–R5, R8–R10, R13–R17, R20 corrected; `check_baseline.py` re-derives each | round 3 audited the arithmetic and left the thresholds unaudited; two of them were harmful |
| **D-19** | **Every control the readiness contract requires is now scheduled work, not a paragraph** | seven items added (`INF-06`–`INF-09`, `ORC-03`, `CMP-06`, `ANA-07`); 62 → 69 items, 170.5h → 186.5h | `IMPLEMENTATION_READINESS.md` §9 named thirteen controls and only four had a tracker ID, which by its own rule meant nine of them were not work |
| **D-20** | **The deployment ledger has one home, and its three ceilings are named** | `ARCHITECTURE.md` §4 keeps the topology and drops the dollar table; `COST_REVIEW.md` §1 is the ledger; `R23` makes a restated figure a defect | six documents quoted three different totals, and "the cap" meant $100, $77 and $65 on the same page |
| **D-21** | **The always-on GPU box is rejected, not kept as a fallback** | Topology B struck from `ARCHITECTURE.md` §4 with its arithmetic; `INF-01` procures the metered worker only | 720 GPU-hours bought to use 5.4–9.8: 98.6–99.3% idle, 22–30× the metered cost per GPU-hour |
| **D-22** | **The Google Cloud project is created in `Personal` mode; a `Testing` client is never used** | `OAUTH_DESIGN.md`; `INF-03` asserts the mint response and canaries daily; `R25` | a `Testing` client is issued a refresh token that expires in 7 days, and the user type is a one-time choice that cannot be entered later |

Total plan effort moves from 142.0h to **186.5h** (0/69 items). The 44.5h increase buys the first real launch episode, one test harness,
three levers that were priced but never scheduled, the three views-per-video levers in D-10, the audio back-check and back-catalogue
pass in D-14/D-15, and — in D-19 — the nine controls the readiness contract required but nobody had scheduled.

---

## D-01 — Cadence is capacity-led

**Decision.** Set publishing cadence from measured build capacity, review capacity, audience demand, policy health, effective RPM, and limited-ad coverage. No fixed monthly ramp is an engineering dependency. Add reviewers or workers only after a measured bottleneck exists.

**Why.** `SPRINT_30_DAYS.md` already derives the gate honestly: holding $1,500/day of profit at 1/day you must sustain **155** views/video/day for a 24-month path or **103** for a 36-month path, against the plan's own assumption of **61**. Believing you will beat the plan's per-video view rate by 1.7–2.5x is not a plan; it is a hope. Cadence is the variable the operator controls, and the memo already prices it: 1,827 videos is 61 months at 30/month and 24 months at 75/month.

**Consequence.** Simulating the ramp (`30/mo` months 1–3, `45` 4–6, `60` 7–9, `75` thereafter) against the plan's own
`revenue = library x v x RPM / 1000` at a 78% ad share, $10.50 RPM and $2.64/day of cost, $1,500/day of profit arrives at **month 28
when v = 61**, month 25 at v = 70, month 23 at v = 80 — and **not until month 34 at v = 50 and month 41 at v = 40**. So the honest
band is **month 23–41, centre 28**, not a point estimate; every 10 views/video/day is worth about six months of calendar. That is
also why the sprint's first job is measuring v rather than assuming it. The first hire is the **approval and QA** role, not a
renderer, because the human review gate — 4–6 hours of judgement per episode — is the throughput bottleneck once rendering is
automated, at roughly $700 of labour cost per month (an assumption, not a quote).

**Rejected.** Staying at 30/month and assuming the view rate doubles. That converts an engineering risk into a market risk and moves the arrival past five years.

---

## D-02 — The first episode uses the real factory

**Decision.** `VAL-01` is the first launch episode, not a throwaway thin slice or a separate wait-to-build gate. It uses the real warehouse, frozen `DataBrief`, SceneGraph, narration, 1440p60 rendering, QC, approval, publishing, and analytics paths.

**Why.** A separate proof implementation duplicates work and can create two pipeline architectures. The first episode should produce a launch asset while measuring the complete factory's correctness, cost, and operating time.

**Consequence.** `VAL-01` is a terminal integration item with dependencies on the production components it exercises,
including the renderer, orchestration, data, script audit, audio, QC, thumbnail, and publishing paths. It is not a separate
proof gate, and no production component is implemented only for a throwaway episode.

**Rejected.** Maintaining a hand-built 1080p30 side pipeline followed by a later rewrite at 1440p60.

---

## D-03 — Query-shaped titles, and the scorer stops paying for convenience

**Decision.** Every title is rewritten as a query a person would type, ≤60 characters, with no format label, and the topic scorer stops paying for production convenience. *(The 6-pillars-x-5 spread this decision originally carried is superseded by D-11 — the title rules below are what survived.)* The topic scorer becomes **50% proven demand + 25% auction value + 25% angle novelty**, with data verifiability demoted from a 25% weight to a **hard filter**.

**Why.** `VIEW_OPTIMIZATION.md` §1 already measured the failure: **21 of 30 titles carried the "Every Country Ranked by …" label** (20 began with it; `EP18` used it mid-title), spread across **24 distinct pillars**, containing **4 near-duplicate thesis pairs**. A format label is not a query, and 24 pillars for 30 videos gives the recommender ~1.25 videos of evidence per topic, which makes every 28-day reading unreadable as a measurement. Paying 25% of the score for "can I make this easily?" is the same error in the ranking layer.

**Consequence.** `TOP-01` seeds the slate; `ARCHITECTURE.md` Module 1 carries the new weights; `SPRINT_30_DAYS.md` carries the rewritten titles. Nothing in the pipeline code changes — this is a text and scoring decision.

**Rejected.** Keeping the slate as written and relying on visual diversity to dodge the repetition signal. Topical concentration is the lever the platform actually rewards.

---

## D-04 — Every priced lever gets an item (51 → 56)

**Decision.** Add five items: `VAL-01` (first launch episode), `DAT-09` (record/replay fixture harness), `SHR-01` (60s Shorts extractor), `ANC-01` (dataset page, SVG exports, syndication feed), `CMP-05` (the `W8BEN_CHECKLIST.md` artifact).

**Why.** `PROFIT_MULTIPLIERS.md` prices seven levers, and **two of them had no tracker item at all**: multiplier 4 (Shorts funnel, worth $4.20–$10.50 per episode at $10.50 RPM) and multiplier 5 (the $330–$440/day ancillary line at the goal). Multiplier 7 depends on a compliance file that no item produced. `AGENTS.md` §5 mandates offline deterministic tests while four connectors talk to seven live APIs, and no item funded the harness. A tracker that presents 51 items as the complete plan while three priced levers sit outside it is not the source of truth.

**Consequence.** 142.0h → 157.5h, 51 → 56 items, `docs/TRACKER.md` regenerated, `PPM_REVIEW.md` extended to 56 rows. The five new items are all `todo` and carry no claimed revenue of their own.

---

## D-05 — No localized metadata without captions in that market

**Decision.** `PUB-02` may only ship a localized title and description for a market that ships captions in the same commit. `de`, `fr` and `ja` keep their revenue-set status; `es-419`, `pt-BR` and `hi` remain captions-only; `ar` stays dropped. The localization uplift priced in `PPM_REVIEW.md` at +$202 / $307 / $474 per month (PPM arithmetic) is treated as a **ceiling, never as a plan input**.

**Why.** `VIEW_OPTIMIZATION.md` §7 is right: a German title over English narration delivers a German click into an English video, and the bounce feeds the satisfaction signal that decides future impressions. That is negative expected value, and the plan's own doc says so — the metadata line then contradicted it.

**Consequence.** The revenue model keeps no localization credit until captions ship, which is nearly free and nearly immediate. Adding a market stays a config edit (`config/languages.json`) plus a margin test.

**Rejected.** Shipping metadata first because it is cheaper and shows up in search. Cheap and negative is still negative.

---

## D-06 — Facebook In-Stream is an experiment with a kill date

**Decision.** `PUB-03` begins with an **eligibility check on the actual Page**. If In-Stream monetization is not open to it, the item is closed as not-applicable and the Facebook line leaves the model. Until approval exists, Facebook contributes **$0** and the base case is YouTube-only; the plan's +15% Facebook lift is upside, not baseline.

**Why.** The plan leaned roughly 15% of revenue on a program whose eligibility requirements are set by a third party and have changed more than once. Building a burned-caption render path before the gate is confirmed is spending engineering on a business-development unknown.

**Consequence.** `PUB-03`'s acceptance criterion now starts with the eligibility check. Nothing else in the plan changes, because the model was already built at 78% ad / 22% ancillary on the YouTube side.

---

## D-07 — Provider-agnostic LLM layer, current pricing

**Decision.** `SCR-02` builds against a thin adapter with a `config/models.yaml` registry (capability flags, context window, cost per 1M tokens, fallback order). Primary is whatever the current Sonnet-class model is at build time; one alternate provider is the fallback. Documentation stops naming specific retired models. Script generation is budgeted at **$0.15–$0.30 of cost per episode** rather than $0.05, which is what the fact-audit retry loop actually costs at a 2,000-word script.

**Why.** Named models age in weeks — "Claude 3.5 Sonnet / GPT-4o" was already stale on arrival, and a doc that names a retired model invites a build against one. The retry loop is the point of the fact-audit gate: `SCR-03` explicitly regenerates on failure, sometimes twice.

**Consequence.** Changing model is a config edit, not a release. The ~$100/month budget still holds: 30 episodes at $0.30 of cost each is still inside the plan's own LLM line.

---

## D-08 — Contracts and fixtures before templates

**Decision.** Four contracts land before the eight templates do: the `RenderSpec` Pydantic model plus one golden fixture (in `REN-01`), a `schema_version` and `prompt_version` on the `SceneGraph` (`SCR-01`), one artifact layout — `data/episodes/<episode_id>/<stage>/<content_hash>.<ext>` — that defines resume and retry (`ORC-01`), and a record/replay cassette layer so every connector test runs offline (`DAT-09`).

**Why.** Eight templates and seven providers will each invent their own binding logic unless one contract exists to bind against, and retrofitting a contract after 56 items is the classic rewrite. The artifact layout is also the mechanism that makes `ORC-01`'s "resume from any crash" cheap: a stage is skipped when its key file exists.

**Consequence.** No new items — this is written into four acceptance criteria, so `track.py validate` and the acceptance review keep it visible.

---

## D-09 — Anti-demonetization is concentration and provenance, not more templates

**Decision.** The mitigation for "inauthentic / mass-produced content" is (a) topical concentration from D-03, (b) a per-episode public dataset and methodology page from `ANC-01`, and (c) an explicit human-voice decision after `VAL-01`: if the 14-day read shows the synthetic narrator costs retention or satisfaction, `AUD-01` gains a hired-voice path. Cost it from the script length rather than by feel: 10–18 minutes at ~155 words per minute is **1,550–2,790 words**, so **$31–$140 of cost per episode** at $0.02–$0.05 per word — the low end is the affordable-hire case, not the expected one.

**Why.** The genuine threat to this business is a policy judgement about whether the channel is a person making things or a machine extruding them — not render speed. Visible provenance (dataset, sources, methodology, a real page per episode) is the cheapest credible signal of intentionality, and it doubles as the external-traffic surface from `VIEW_OPTIMIZATION.md` §6.

**Consequence.** `ANC-01` is classified as risk mitigation as well as revenue, so it does not get dropped when the sprint runs late. The voice decision stays open exactly until evidence exists, which is the only honest place for it.

---

## What these decisions deliberately do not change

| Untouched | Why it stays |
| :--- | :--- |
| The $1,500–$2,000/day of profit target | It is the mission in every doc and it is reachable inside the window once cadence ramps (D-01) |
| The ~$100/month infrastructure budget | No decision above needs new infrastructure; D-07 and D-05 reduce spend risk |
| Zero-hallucination grounding (`F001..Fxxx`) | The one non-negotiable that protects the channel asset |
| 4K60 · -14 LUFS · de/fr/ja revenue set | Output standard is a retention and RPM decision, not a scope one |
| The doc invariants in `scripts/` | Every figure changed above was re-checked by `python3 scripts/check_docs.py` |

---

## How each decision is enforced

| Enforced by | Applies to |
| :--- | :--- |
| `tracker/items.json` dependencies (`REN-02`, `ORC-02` → `VAL-01`) | D-02 |
| Acceptance criteria on `TOP-01`, `REN-01`, `SCR-01`, `ORC-01`, `DAT-02`, `PUB-02`, `PUB-03` | D-03, D-05, D-06, D-08 |
| `docs/SPRINT_30_DAYS.md` rhythm table and slate | D-01, D-03 |
| `TOP-04`'s refusal rule in the editorial queue; the cohort-trend gate in `SPRINT_30_DAYS.md` | D-10 |
| `scripts/check_baseline.py` — tiers, bands, retirement instruments and rules R1–R18 | D-13 |
| `AUD-06` blocking every publish; `ANA-06` on the monthly cron; rules R13–R18 in `BASELINE.md` | D-14, D-15 |
| The capacity table in `SPRINT_30_DAYS.md`; `PUB-04` at P0; rules R19–R20 | D-16, D-17 |
| Every derived threshold re-computed in `check_baseline.py` §10; the conversion identity and the coverage ratio | D-18 |
| The §9 control map in `IMPLEMENTATION_READINESS.md`, verified by `check_readiness.py`; the seven scheduled controls | D-19 |
| `python3 scripts/track.py validate` and `python3 scripts/check_docs.py` | D-04 and every figure in this file |

---

## D-10 — Views per video is bought with queries, concentration and refresh rates, not with volume

**Decision.** Three additions and one rule. `TOP-04` (2h) makes a **demand verdict mandatory before production**: top-3 competitor
results, their age, and their views/day, recorded per episode, with the queue *refusing* an episode that has no query volume or
whose top results are recent. `PUB-04` (2.5h) builds **session bridging** — pillar playlists, an end screen naming one next episode
instead of asking for a subscribe, a pinned comment with chapters and the dataset link. `ANA-05` (2.5h) runs the **first refresh
wave**: the ten best episodes re-mastered and re-released when their datasets update. The rule: **after Day 90, 80% of output goes
to the two best-performing pillars**, because browse and suggested recommend inside a cluster.

**Why.** `v = views / videos` is a **ratio**, and the plan treated cadence as if it raised it. It does the opposite:

```
hold v=61 while adding 30 videos to a 900-video library
    -> total views must rise by 1,830/day every month = +3.3%/month
    -> at 30 videos, one month of publishing doubles the denominator
```

So publishing is not a v lever, it is a **v tax** unless demand grows with it. The mechanisms that do move v are ranked in
`VIEW_OPTIMIZATION.md` §17: query selection first (at zero subscribers, search is the only surface a new channel ranks on), then
topical concentration, then packaging, then satisfaction, then surfaces, then refresh waves. Three of those six were missing from
the tracker, and the two cheapest are research work rather than code.

**A second finding, fixed in the same change.** The video-30 gate applied the **library-scale** requirement (155 views/video/day
for 720 videos, i.e. 111,600 views/day) to a **30-video launch cohort**, where a realistic outcome reads 0.6–17.9. That gate would
have failed every honest launch and passed only a viral outlier. It now reads the **cohort trend** (latest five uploads' day-28
views against the previous five) as the pass/fail, and the level only as an extrapolation.

**Consequence.** 56 → 59 items, 157.5h → 164.5h. `TOP-04` costs ten minutes per episode and is the only mechanism in the plan that
prevents a no-demand video from being produced at all — which raises the measured ratio by removing the denominator.

**Rejected.** Publishing more to "give the algorithm more to work with". At this library size that lowers the metric the whole
revenue model is built on, and it spends the scarcest resource — the operator's review time — on the lowest-yield work.

---

## D-11 — One cluster, 30 deep (supersedes D-03's six-pillar spread)

**Decision.** The 30-episode sprint is **one cluster**: 20 episodes in salary and take-home pay, 10 in the adjacent
cost-of-living band. Concentration starts Day 1, not Day 90 (which is what D-10 originally said). A second pillar is only
considered after the Day-45 read, and then as a *second channel*, not as a wider slate.

**Why.** Two numbers decide it.

```
a 5-video pillar, log-normal view spread (sigma 0.9 - a modelling assumption, not measured), true 61 v/day
    -> 90% interval = 32 .. 118       (a 3.7x span)
    -> the plan's whole 61 -> 94 argument fits inside one pillar's error bar
```

Six pillars of five therefore produces **six unreadable numbers**, and it spends the only asset that compounds: cluster
authority. Browse and suggested — the surfaces that carry the volume above search — recommend *within* a cluster, so 30 episodes
on salary data is a channel the recommender can classify, while five videos on taxes is a channel it cannot.

**Consequence.** The slate is concentrated and uses query-shaped titles. Production volume is set by measured capacity, not a fixed episode count.
seeds the single-cluster queue with all 30 query candidates. `TOP-04`'s demand verdict now runs on 30 queries inside one cluster,
which makes the research cumulative instead of scattered across six unrelated subjects.

**Rejected.** Keeping six pillars "for learning". You cannot learn from a five-sample cell, and the leasing cost of that
non-learning is the cluster depth you did not build.

---

## D-12 — 1440p60 at launch; 4K60 is a post-YPP upgrade, and the deferred spend is real

**Decision.** The launch preset is **1440p60** (`3840x2160` stays the standard from the first post-YPP refresh). The 4K60 NVENC
preset becomes `REN-10`, scheduled **after** YouTube Partner Program approval (`CMP-03`). Three further deferrals sit behind the
same Day-45 gate: **no Facebook build** (`PUB-03` eligibility first, D-06), **no multi-language audio dubbing** (`ANA-04` stays in
Phase 3), and **no 4K render engine work** before the cohort trend exists.

**Why.** 4K60 is **8.29M pixels/frame against 3.69M at 1440p — 2.25x the render time, 2.25x the NVENC bitrate budget and 2.25x the
upload**, for a difference the majority of the audience cannot see: mobile viewers are the majority of watch time, and phone
displays are below 1080p. For *static and semi-animated data charts* the visible gain of 4K over 1440p is close to nil, while the
cost — 31.5h of T06 plus GPU hours — is the largest single block in the plan. There is no evidence in this repository that
resolution affects CTR or retention; the claim that "4K clarity" earns views is an assumption, and it is an expensive one.

**Consequence, stated precisely.** `REN-02` is rescoped to a 1440p60-first engine — the pipeline, the templates and the NVENC
pipe are identical, only the preset changes — so the **engineering actually deferred is 2h** (`REN-10`), not the whole of T06: 34
of T06's 36.0h are needed at 1440p as well. The saving is a **running** one, and it is small but real: 4K60 rendering takes 20–35
min per episode, the same engine at 1440p 9–16 min, so **5.6–9.7 fewer GPU-hours per month** at 30 episodes — $1.8–$5.6 of cost
per month at the plan's own GPU rate — plus ~2.5x fewer upload bytes per episode.

The larger point is not hours or dollars: 4K60 work does not start before the cohort trend exists, and the sprint gains a
**Days 34–45 gate** in which nothing new is built. An earlier draft of this decision claimed "~30h of T06 spend" and "episodes
ship three weeks earlier"; **both were wrong**, and they are recorded here because an inflated saving is how a decision record
stops being trustworthy.

**Rejected.** Rendering 4K60 from episode one because the mission line says so. The mission's own economics are views x RPM; a
resolution the viewer cannot resolve is a cost, not a feature. The standard is not abandoned — it is scheduled.

---

## D-13 — Foundation data is a register, and its decisions are pre-registered

**Decision.** Every input the plan depends on now lives in `docs/BASELINE.md` in one of three tiers — **M** measured in this
repository, **D** derived here with a band and a formula, **U** unmeasured with a named retirement instrument. No naked point
estimate is allowed. Three specific corrections follow, and twelve decision rules are locked **before** any data arrives.

**Why.** `DECISION_AUDIT.md` proved the arithmetic and left nine inputs as guesses. A guess is only dangerous when a decision is
allowed to be rationalised against it afterwards; the fix is not better guessing, it is (a) banding every input, and (b) writing
the decision rule down in advance. The three corrections found while doing it:

| Correction | What was wrong | What it changes |
| :--- | :--- | :--- |
| **"RPM" meant two things** | the memo's $10.50 is **ad-side**, `ARCHITECTURE.md`'s "$8–$16" reads as **total** — a 28% difference hidden inside one word | $10.50 is registered as `RPM_ad` at the **68th percentile** of the band, so the base case is mid-band, not conservative |
| **The GPU line paid for a window the pipeline does not use** | $20–35 of cost per month provisioned 60 GPU-hours; the SLA implies **5.4–9.8h** at 1440p60 | the worker is **metered per episode**: $2.20–$3.88 of cost per month, $6.60–$11.64 even at 3x retries. The saving funds the approval/QA hire at the cadence ramp instead |
| **σ = 0.9 was itself an assumption** | `D-11`'s "5 videos cannot be read" rested on an assumed log-normal spread | replaced by the **exact Mann-Whitney** bound: significance needs **23 of 25** cross-pairs ordered correctly. Same conclusion, no distributional assumption |

**Consequence.** Twelve rules (R1–R12) now cover Day 3, Day 17, Day 45, YPP approval and two standing checks, each with the action
fixed in advance — including R4 (under 10 v/day: stop the sprint, one retry permitted) and R7 (replace the assumed 61 with the
measured value in every table rather than debating it). Four conditions that would abandon the plan are written down too. The
register is checked by `scripts/check_baseline.py`, so a band cannot quietly become a point estimate again.

**Rejected.** Collecting "better estimates" first. There is no better estimate available without publishing, and the register makes
that fact operational instead of hidden.

---

## D-14 — The fact-audit has to cover the spoken audio

**Decision.** `AUD-06` (2h) decodes each scene's synthesised narration with a local ASR model, normalises every spoken numeral to a
value, and diffs it against that scene's `DataBrief` Fact IDs. Any mismatch, missing number or invented number is a blocker
(rule **R16**).

**Why.** The channel's central promise is **0% hallucination**, and `SCR-03` audits the **script**. It cannot audit the voice. A TTS
engine reading `82,000` as "eighty-two hundred", or `1.2%` as "one point two" with the percent dropped, leaves a false claim on
screen with a green audit result — and the failure is invisible to every check in this repository. The same class of error covers
ordinals in rankings ("fourth" vs "fourteenth"), which is exactly what a ranking documentary is made of.

**Consequence.** Two hours of work, one local ASR pass per episode (~seconds of GPU), and the pipeline's one non-negotiable claim
becomes true of the artefact rather than of the intermediate file. The golden fixture in the acceptance criterion means the
normaliser is tested offline like every other component.

**Rejected.** Proof-listening the rendered audio. That is 14 minutes of human attention per episode to find a defect a diff finds in
seconds, and it breaks the first time the operator is tired.

---

## D-15 — Monetization gate, operator calendar, and the free inventory nobody used

**Decision.** Three findings from the domain review enter the register as numbers and rules, not prose:

1. **YPP is the revenue switch and subscribers are the gate.** At a 40% AVD on a 14-minute video, 4,000 watch hours needs only
   **1,429 views per video** across 30 videos. 1,000 subscribers at a **1% conversion** needs **3,333** — i.e. **v ≈ 111**, which
   is **1.8x** the v = 61 the whole model is written against. Rule **R13**: if subscribers per view is under 0.5% after 15 episodes,
   fix packaging and series order before adding an episode, because conversion is the one term we control.
2. **The operator is the constraint.** 30 episodes a month at 2–4h of review each is 60–120h of labour, on top of 170.5h of build
   across 45 days — **5.8–7.8 hours a day sustained**. Every other resource in this plan was modelled to the minute. Rule **R14**:
   above 3h of review a day, cut to 60 videos a month; never skip the approval gate to buy time.
3. **Limited ads is the silent failure.** Views keep arriving and revenue does not. A 20% limited-ad share takes effective
   `RPM_ad` to $8.40 (2,287 videos needed) and 40% takes it to $6.30 (**3,050 videos**). Rule **R15** measures the share at YPP,
   before any scaling decision.

`ANA-06` (2h) adds the one **free** lever this review found: a monthly pass that repackages high-impression, low-CTR videos with new
titles and thumbnails. Title and thumbnail edits are permitted at any time, they need no new production, and they add no library —
the only v mechanism in this repository with no dilution at all. Rules **R17** and **R18** bound it: stop the pass if 28-day CTR
does not improve 5% relative, and seed a second channel by month 6 so the whole business is not one strike away from zero.

**Why this is one decision and not three.** They share a single cause: the plan modelled the *pipeline* exhaustively and the
*business* not at all. The pipeline has five arithmetic checks; the business had none until this register.

**Consequence.** 60 → 62 items, 166.5h → 170.5h. Six new pre-registered rules. The next decision the operator faces — scale or
stop at Day 45 — is unchanged, but the readings that drive it now include subscribers per view and the limited-ad share rather
than views alone.

---

## D-16 — The calendar is a function of the operator's hours

**Decision.** The sprint is no longer "30 episodes in 33 days". It is 30 episodes on a calendar derived from available hours, using
one of three profiles, recorded on Day 1 (rule **R19**):

| Capacity | 30 episodes in | Episodes per week |
| :--- | :---: | :---: |
| 3h/day (side project) | **82–102 days** | 2–3 |
| 5h/day (part-time) | **49–61 days** | 4–5 |
| 8h/day (full-time) | **31–38 days** | 6–7 |

Subscriber conversion is simultaneously promoted to **P0**: `PUB-04` moves from the Days 18–25 window to Day 4 work, and `ANA-01`
now records subscribers per 1,000 views per episode.

**Why.** The build is 186.5h and review is 2–4h per episode, so 30 episodes cost **246.5–306.5h**. The old 33-day window implied
7–8.8h/day *before* anything goes wrong, and it was only ever true for a full-time operator who also happened to have no review
overruns. Meanwhile the finding that forced the second change: at a 1% subscribe rate the YPP subscriber gate needs ~3,333
views/video, i.e. the same v ≈ 111 as the 36-month path. Conversion is the gate, and it is the one term the operator controls —
so the session bridge, the series order and the "start here" pointer stop being polish and become P0 infrastructure.

**Consequence.** Every later date in `SPRINT_30_DAYS.md` is now derived rather than asserted. The `PUB-04` promotion costs nothing —
2.5h, moved earlier — and it is the only item that can move subscribers per view.

**Rejected.** Publishing the 33-day plan and quietly slipping. A calendar that cannot be met teaches the operator to skip the
approval gate, which is the one gate protecting the channel asset.

---

## D-17 — Cadence is measurement-gated, and the strategy bet is named

**Decision.** Two changes that belong together.

1. **No time-based cadence ramp.** 30 videos/month is a **ceiling** until the YPP readings exist. Above that, the numbers come from
   R20: `RPM_ad` ≥ $8.24 and limited-ad exposure ≤ 20% unlocks 60–75/month; below $6.24 or above 30% exposure freezes cadence at 30
   and redirects the marginal hour to editorial quality.
2. **The strategy is named, not assumed.** The plan currently buys the **cost base of commodity production** ($1.17–1.67 of cost per
   episode, templated visuals, TTS) and the **RPM of editorial finance content** (`RPM_ad` $10.50). Those are different businesses.
   The register now forces the choice at the YPP reading rather than leaving it implicit for 24 months.

**Why.** This is the deepest flaw the audit found and the hardest to see: every individual number is defensible, and the *pair* is
not. Commodity content earns commodity RPM; editorial finance content earns $8–$16 *because* it carries editorial labour the model
does not budget. Rule R20 makes the pair falsifiable within one quarter of monetization instead of at month 24.

**Consequence.** `D-01`'s 45/60/75 ramp, `D-12`'s 4K60 upgrade and the hire schedule are all now conditional on a reading rather
than a date. That is deliberate: a plan that cannot be wrong early costs three years to discover it was wrong.

**Rejected.** Choosing the strategy now, on paper. There is no evidence in this repository for either side of it — the choice belongs
to the first month of AdSense data, and R20 is the smallest possible test of it.

---

## D-18 — Thresholds are derived quantities; twelve of mine were not

**Decision.** Every threshold in R1–R20 is now computed from the same constants the forecast uses, and `check_baseline.py` §10
re-derives each one. A rule whose number does not reproduce is a **test failure**, not a matter of judgement. Twelve rules were
corrected (`BASELINE.md` §9); two of the corrections change what the operator does:

- **R13** now measures subscriber conversion against the break-even **c\* = 1.111 / v** rather than a fixed 0.5%. At the plan's own
  v=61 the YPP gate needs **1.82%**, not the 1% round 3 used — so the plan's subscriber requirement was understated by 82%.
- **R14** now cuts to **20/month** at 45% of the recorded capacity, where it previously said "drop to 60" — an *increase* from a
  30/month sprint, i.e. a remedy that doubled the load it existed to relieve.

**Why.** Rounds 2 and 3 audited the *arithmetic* — the band, the p-values, the grid, the GPU multiple, the cost line. Nobody
audited the *thresholds*, which were written in the same sitting as the numbers they refer to and were all round numbers: 0.5%, 3h,
$8.24, 5%, 40%, 5 years. Each looked reasonable in a sentence and none was divided by anything. The one that would have done real
damage is R12's own design: the rule wins at the moment of conflict, so a wrong threshold cannot be argued with later — only
pre-empted. That asymmetry is why thresholds now get the same treatment as forecasts.

**Consequence.** The rule set is 20 rules with 20 derivations, and `check_baseline.py` grows from 117 to 141 assertions including
the conversion identity, the $7.11 break-even, the 41-month band-floor horizon, the 15.9% library fall, the 13.1% minimum
detectable CTR effect, and the coverage ratio. The register now says what it can *prove*, not what sounded right.

**Rejected.** Leaving the corrections in prose ("R13 was actually 1.82%") without changing the rule. A rule that is wrong in the
document and right in a paragraph is still wrong where it is read — at the moment it fires.

---

## D-19 — The readiness contract's controls are scheduled, not described

**Decision.** `IMPLEMENTATION_READINESS.md` §9 lists thirteen controls that must exist before the project is implementation-ready,
and states its own rule: *"If a control cannot be pointed to by a tracker ID and acceptance criterion, it is not scheduled
work."* Four of the thirteen were covered by an existing item. The other nine existed only in prose — mentioned inside `VAL-01`'s
acceptance criteria, which is a terminal integration item, not a build task. Seven items now carry them:

| Control (readiness §9) | Now scheduled as | Hours |
| :--- | :--- | ---: |
| typed contract package and schema fixture generation | `INF-06` | 3.0 |
| migration and restore smoke tests | `INF-07` | 3.0 |
| content-addressed artifact store | `INF-07` | — |
| durable stage-event and result records | `ORC-03` | 2.5 |
| deterministic replay command | `ORC-03` | — |
| retry classification and quarantine handling | `ORC-03` | — |
| backup verification and recovery drill | `INF-09` | 2.0 |
| secrets and configuration validation | `INF-03` (AC extended) | — |
| provider and episode cost reservation | `INF-08` | 2.0 |
| operator-review telemetry | `ANA-07` | 1.5 |
| rights and license ledger | `CMP-06` | 2.0 |
| publish-private-by-default policy | `CMP-06` | — |
| reproducibility report for `VAL-01` | `VAL-01` AC + `ORC-03` | — |

**Why.** This is the same class of defect as `D-18`, one level up: the previous rounds audited numbers and thresholds, and never
audited **whether the work that the documents demand is actually in the tracker**. `VAL-01`'s acceptance criteria already claimed
"replay evidence", "artifact hashes" and "operator review time" — but no item built a replay command, an artifact store, or a review
telemetry path, so the gate would have failed on the last item of the plan, after 170h of build, with nothing scheduled to fix it.
`R18` had the same shape: it demands a rehearsed restore drill and no item performed one, which is exactly the failure mode the
readiness doc warns about. `INF-09` is now that drill.

**Consequence.** 62 → **69 items**, 170.5h → **186.5h**, 85 → **105 dependency edges**. The capacity calendar moves with it
(`D-16`): **82–102 days** at 3h/day, **49–61** at 5h/day, **31–38** at 8h/day, and the retired 45-day window would have implied
**5.5–6.8h/day** before a single retry. `check_readiness.py` now fails if any §9 control loses its tracker ID, if `VAL-01` ever
becomes reachable again, or if a document promises 4K60 at launch or a fixed publishing rate.

**Rejected.** Leaving the controls in `VAL-01`'s acceptance criteria and calling them scheduled. An acceptance criterion on the
last item is a wish; an item with dependencies and a testable criterion is work.

---

## D-20 — The deployment ledger has one home, and its three ceilings are named

**Decision.** `ARCHITECTURE.md` §4 stops carrying a table of dollar line items. It carries the **topology** — which box, which storage,
where the state lives — and cites `COST_REVIEW.md` §1 for every figure. Three quantities that were all called "the cap" are named
once, in one vocabulary:

| Quantity | Value | What it is |
| :--- | :---: | :--- |
| **Envelope** | $100/month of cost | the pre-revenue risk ceiling (`R21`). It does not move when a box is resized |
| **Reservation** | **$65/month of cost** after L1 ($77 before it) | the sum of the four line caps for the deployed box: CPX31 + GPU + storage + LLM |
| **Meter** | **$21.79–$27.32/month of cost** at 30 episodes, $31.90–$45.72 at 75 | what is actually spent (`COST_REVIEW.md` §5) |

`R23` then makes the general rule: a figure lives in exactly one document, and every other mention is a pointer.

**Why.** The architecture's §4 table totalled **~$85–100/month** while the cost review's cap column totalled **$77**, the cost plan's
envelope said **$100**, and `PPM_REVIEW.md` priced the same stack at **$85**. Worse than a disagreement: `COST_REVIEW.md` §2 said
"**$54.28** of headroom under the cap" — a figure that is correct against the **$100 envelope** and wrong against the $77 the sentence
sits under. `check_cost.py` had been asserting it as `100 − after75`, which proves the prose and the test had drifted apart while both
passed. A restated figure is not redundancy; it is an unpriced liability that fires when a reader trusts the version that did not move.

**Consequence.** `ARCHITECTURE.md` §4 is a topology section whose only numbers are three named ceilings and the worker cap, and
`scripts/check_arch.py` fails if a cost total reappears in it, if the reservation is not $65, or if any document re-introduces a fourth
word for "the money". `COST_OPTIMIZATION.md` carries a supersession banner rather than a second ledger.

**Rejected.** Keeping §4's table because "architects need the numbers in one place". They do — in one place, and that place is the
ledger. Two convenient copies is how the three totals above came to exist.

---

## D-21 — The always-on GPU box is rejected, not demoted to a fallback

**Decision.** Topology B — one persistent GPU box running the whole pipeline — is struck from the architecture. There is no fallback
topology: if the metered worker is unavailable, the pipeline waits, because waiting costs nothing and a permanently idle GPU costs
$65–85/month of cost.

| Reading | Value |
| :--- | :---: |
| GPU hours bought per month by an always-on box | 720 |
| GPU hours used at 30 episodes | 5.4–9.8 |
| Idle share of the paid-for box | **98.6–99.3%** |
| Cost per GPU-hour, always-on at $65–85/month | $8.67–$12.04 |
| Cost per GPU-hour, metered 4090 at $2.18–$3.91 for 5.4–9.8 h | $0.40 |

**Why.** The previous document offered Topology B as "the fallback if one box matters more than render speed" and priced it at
$85–110/month of cost without ever comparing it to the duty cycle it would serve. It is **22–30×** the metered cost per GPU-hour, and
it buys a *slower* GPU. It also contradicts A6/A7 — a persistent host carrying the database and the OAuth refresh token is the
configuration the design exists to avoid, and `R22` now forbids the free version of the same mistake.

**Consequence.** One topology, one provisioning path (`INF-01`), one place the credentials live. The "single box to administer"
advantage is real and it is worth less than 98% idle silicon; if administration ever dominates, the answer is automation of the
control plane, not a GPU on it.

**Rejected.** Keeping B as a "cheap fallback" because it is already written down. A fallback nobody can afford to run is not a
fallback; it is a second plan that quietly contradicts the first.

---

## D-22 — The Google Cloud project is created in `Personal` mode

**Decision.** The OAuth project for the channel is created with the **`Personal`** user type. If one already exists as `External`, it is
published to `In production` and stays unverified. A client whose consent screen sits in `Testing` is never used for the pipeline, and
`INF-03` fails at mint if the token exchange returns `refresh_token_expires_in`.

**Why.** A `Testing`-status client is issued a refresh token that **expires in seven days** (Google identity docs, updated 2026-11-19).
Every rule about the credential — `A7` (token never on the worker), `R22` (never the only copy on disposable hardware) — assumes it
persists, and nobody had asked for how long. Twelve rounds of audits checked the arithmetic of the pipeline and never checked the
lifetime of the thing that lets it publish.

The obvious fix is "publish the app to production", which does stop the timer even while unverified. It is a **setting**, though: it can
be reverted by a re-consent done in a hurry or by a project created from a template, and the only symptom is a token that dies a week
later, weeks after the change. The **user type** is a property of the project with no `Testing` state to fall back into, no warning
screen and no expiry field — so the fix cannot regress. It costs a one-way door that is worthless to a single-operator business, and it
must be chosen **before the project is created**, which is why it is a decision now rather than a task later.

**Consequence.** `OAUTH_DESIGN.md` carries the mint procedure (loopback + PKCE + paste-the-URL-back for a headless host), the daily
canary, the failure taxonomy and the ten-minute recovery. `R25` makes the runtime behaviour a rule rather than an implementation
detail: asserted at mint, canaried daily, re-consented by a human — never by code, because consent is the one step that needs a browser.

**Rejected.** A weekly manual re-auth, and any "self-healing" branch that re-consents automatically. The first converts a defect into a
standing obligation on the operator; the second walks toward Google's 100-live-token cap, where minting the next token **silently kills
the working one**.
