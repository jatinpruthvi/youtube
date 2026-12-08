# Baseline Register — the inputs every decision rests on

> **Purpose.** `DECISION_AUDIT.md` proved the arithmetic is sound. This register fixes the *other* half: which inputs are
> measured, which are derived with a band, and which are still guesses — and what decision each one triggers. No number in this
> repository is allowed to be a naked point estimate any more.
>
> **Tier key:** **M** = measured in this repository · **D** = derived here, with a band and a formula · **U** = unmeasured, with a
> retirement instrument and a pre-registered rule.

Checked by `python3 scripts/check_baseline.py` (wired into `scripts/check_docs.py`).

---

## 1. The register

| Input | Symbol | Used as | Band | Tier | Derivation or retirement |
| :--- | :--- | :--- | :--- | :---: | :--- |
| Published episodes | — | 0 | 0 | **M** | `tracker/items.json`: no publish-stage item is `done` |
| Revenue earned | — | $0 | $0 | **M** | no channel exists (`CMP-01` todo) |
| Plan effort | — | 186.5h | 186.5h | **M** | sum of `effort_hours` over 69 items |
| Docs arithmetic | — | all checks green | 7 check scripts | **M** | `check_docs.py` runs the band and decision checks on every push (the count is deliberately not written here: it drifts) |
| Views per video per day | v | 61 | 22–94 | **D** | the plan's own projection rows: 10,000/450 = 22 … 170,000/1,800 = 94; projected, not measured. Retired by `ANA-01` |
| Ad-side RPM | **RPM_ad** | $10.50 | $6.24–$12.48 | **D** | the plan's stated total-RPM band is $8–$16; at a 78% ad share the ad-side band is 0.78 × that. $10.50 sits at the **68th percentile**, so the base is *not* conservative. Retired by the AdSense report |
| Total RPM (the same word, other meaning) | RPM_total | $13.46 | $8–$16 | **D** | `RPM_ad / 0.78`. Naming fixed by this register — see §2 |
| Ad share of revenue | a | 78% | 78–100% | **D** | the plan's own Month 25–28 row: $510 of $2,295 = 22.2% ancillary. If ancillary never ships, ad revenue rises 1.28x |
| US-origin share | — | 40% | 25–55% | **U** | appears nowhere in the repo as a measured value. Retired by Analytics geography |
| Withholding rate | — | 15% under DTAA | 15–30% | **U** | statutory, conditional on `CMP-05` filing. Retired by the first payout statement |
| Facebook lift | — | 0 (base) | 0–30% | **U** | removed from the base by `D-06`. Retired by the `PUB-03` eligibility answer |
| GPU hours per month | — | 5.4–9.8h at 1440p | 5.4–29h | **D** | 30 episodes × 11–20 GPU-min (render 9–16 + TTS/alignment 2–4). See §3 |
| GPU rate | — | $0.40/h | $0.33–$0.58 | **D** | the plan's own GPU line: $20–35 for ~60h |
| Script cost per episode | — | $0.15–$0.30 | $0.15–$0.30 | **D** | `D-07`; 30 episodes = $9 of cost against the plan's $10 line |
| Word rate for hired voice | — | $0.02–$0.05 | $0.02–$0.10 | **U** | market band, no quote. Retired by one quote |
| Approval/QA hire | — | $700 of cost per month | $400–$1,000 | **U** | India part-time VA band, no offer. Retired by one offer |
| Log-normal view spread | σ | **retired** | — | — | replaced by the distribution-free bound in §4 |
| 4K60 render minutes | — | 20–35 min | 20–35 min | **U** | architecture target, no benchmark. Retired by `REN-02` |
| CTR lift from packaging | — | 0 (base) | 0–20% | **U** | `PPM_REVIEW` calls it the weakest claim. Retired by Test & Compare |

**Nothing in the revenue line is Tier M.** That is the honest state of the business, and it is why `VAL-01` begins a real production pipeline rather than a throwaway experiment.

---

## 2. Correction 1 — "RPM" was doing two jobs

`IMPROVEMENT_VALUE_AT_2K.md` computes `ad revenue = views × RPM / 1000` and then divides by 0.78 to reach total revenue, so its
$10.50 is an **ad-side** RPM. `ARCHITECTURE.md` Module 1 advertises **"$8–$16 RPM"** for Tier-1 finance, which reads as a **total**
RPM. Same word, two meanings, and the difference is 28%.

| Reading | Value | Consistent? |
| :--- | :--- | :--- |
| `RPM_ad` $10.50 ÷ 0.78 | $13.46 total | inside $8–$16, at the 68th percentile |
| `RPM_total` $10.50 → `RPM_ad` | $8.19 | inside $6.24–$12.48, at the 33rd percentile |

**Decision taken:** keep $10.50 as `RPM_ad` (the memo's convention, all gates and tables are built on it) and **record it as a
mid-band value, not a conservative one**. The plan's risk is symmetric here; there is no cushion to spend.

---

## 3. Correction 2 — the GPU line pays for a window the pipeline does not use

`ARCHITECTURE.md` provisions **~2h/day = 60 GPU-hours** at $20–35 of cost per month. The pipeline's own SLA implies far less:

| Preset | GPU-min per episode | 30 episodes | Cost at $0.40/h |
| :--- | :---: | :---: | :---: |
| 1440p60 (launch, `D-12`) | 11–20 | **5.4–9.8h** | $2.18–$3.91 |
| 1440p60 with 3x retries | 33–60 | 16.2–29.4h | $6.53–$11.73 |
| 4K60 (post-YPP, `REN-10`) | 22–39 | 11.0–19.5h | $4.40–$7.80 |

**Decision taken:** the GPU line is **metered per episode, not reserved as a daily window**. The provisioned $20–35 was **6–11x**
the implied 1440p need and 3–5x the 4K need, which is what made the on-demand-worker topology look expensive; billed per minute the
launch preset costs $2.18–$3.91 of GPU time per month, and even a 3x retry rate stays under $12. The ~$100/month cap therefore has real headroom — which
should be spent on *(a)* the approval/QA hire at the cadence ramp and *(b)* re-renders after the Day-45 read, not on a bigger GPU
window.

---

## 4. Correction 3 — σ is gone; detectability is now distribution-free

`D-11` argued a five-video pillar cannot be read using a log-normal spread of σ = 0.9, which was itself an assumption. It is not
needed. A Mann-Whitney comparison of 5 videos against 5 videos has an exact null distribution with no distributional assumption at
all:

| Cross-pairs out of order (of 25) | Exact two-sided p | Read at 5%? |
| :---: | :---: | :---: |
| 0 (U ≤ 0) | 0.0079 | yes |
| ≤ 2 (U ≤ 2) | 0.0317 | **yes — the boundary** |
| ≤ 3 (U ≤ 3) | 0.0556 | no |
| ≤ 5 (U ≤ 5) | 0.1508 | no |

**A five-vs-five comparison is only significant when at least 23 of 25 cross-pairs are already ordered correctly** — that is,
when one pillar beats the other almost completely. Any decision that needs to separate two pillars by 20–30% is out of reach at
five episodes each, and that conclusion no longer depends on an assumed view distribution.

---

## 5. The library the goal actually needs — `v` × `RPM_ad` grid

Replacing the single breakeven number with the grid it was hiding. Each cell is the published-video count needed for $1,500/day of
profit at a 78% ad share and $2.64/day of infrastructure cost:

| | v = 40 | v = 61 (plan) | v = 94 |
| :--- | :---: | :---: | :---: |
| **RPM_ad $7** | 4,186 | 2,745 | 1,781 |
| **RPM_ad $10.50** | 2,791 | **1,830** | 1,187 |
| **RPM_ad $14** | 2,093 | 1,372 | 891 |

The plan's **1,827** is correct at exactly one point in this grid — the plan's own (61, $10.50). The reachable cell decides the
calendar, and the corner case (40, $7) needs **2.3x** the library, which at 75 videos a month is 56 months rather than 24.

---

## 6. Pre-registered decision rules

Locked **before** any data arrives, so the reading cannot be rationalised afterwards. Each rule names the input, the threshold,
and the action — including the action that ends the project.

| # | When | Reading | Threshold | Action, fixed in advance |
| :---: | :--- | :--- | :--- | :--- |
| **R1** | First episode | `VAL-01` published | published through the complete pipeline | If publication fails, resolve the first-factory defect before queue expansion |
| **R2** | First 28 days | first episode cohort trend | flat or rising from observed baseline | continue the same measured demand cluster and improve only measured weak stages |
| **R3** | First 28 days | format trend | falls materially relative to the channel median | revise topic, packaging, or narrative; do not add more output to a weak format |
| **R4** | Any cohort | policy, fact, or license violation | any confirmed violation | stop affected publishing, correct the gate/root cause, and re-audit affected episodes |
| **R5** | After 5+ episode cohorts | cohort trend | flat or rising | continue in the measured topic cluster and improve the weakest measured stage |
| **R6** | After 5+ episode cohorts | cohort trend | falling materially | revise topic, packaging, or narrative before expanding cadence |
| **R7** | After 28-day cohort measurement | measured v | any value | replace projections with measured views/video/day and rederive capacity/economics |
| **R8** | After measured v | measured v | below the level required for the current horizon | change the niche, improve the measured demand/conversion layer, or rebase the horizon |
| **R9** | YPP approval | AdSense `RPM_ad` | < $7.11 | **two steps, because the band floor is not the viability line.** Below **$7.11** the 36-month timetable is unreachable at *any* cadence ≤ 75/month (2,698 videos needed): re-derive the horizon before anything else. Below **$6.24** the band itself is broken: also cut the localization set, raise price-tier keywords, and re-price the goal |
| **R10** | YPP approval | AdSense `RPM_ad` | > $12.48 | the band's top is beaten: scale cadence aggressively — the library requirement falls **15.9%** (1,827 → 1,537), not the 40% an earlier version claimed; 40% needs $17.50 |
| **R11** | any time | ancillary revenue share | < 5% of total after 60 episodes | `ANC-01` is not working: drop it to a monthly batch job and delete the 22% assumption from the model |
| **R12** | any time | a decision contradicts a rule | — | the rule wins until the register is edited **and** re-audited; an exception is a document change, not a conversation |

**What is *not* pre-registered, deliberately:** the *content* of the re-cut in `R4`. Demand research is the input to that
decision and inventing its answer now would be the same error as inventing a number.

---

## 7. What would make us abandon the plan

Stated once, so it is not negotiated under pressure:

1. **`VAL-01` reads under 10 views/video/day twice** (the original and the one permitted retry) — the format has no demand.
2. **The cohort trend falls at Day 45** and the top-5 pillars cannot be re-cut to fix it — the slate shape is wrong.
3. **`RPM_ad` lands under $6.24 at YPP** while v is under 61 — both terms of `V × v × RPM` miss their band at once, and no
   cadence closes a 2.3x library gap inside four years.
4. **Ancillary stays under 5%** and v is under 40 — the revenue side is then a pure advertising business at the bottom of its band.

Any one of those is a pivot signal. Two together is a stop signal.

---

## 8. Review round 3 — five findings that change what we watch

The register above bands the inputs the plan already had. This section is the domain review: what the plan never modelled at all.

### Finding 1 — the monetization gate needs *more* views than the revenue gate does

YPP requires **1,000 subscribers + 4,000 public watch hours**. Nobody has priced that, and it is the actual revenue switch.

| Gate | At 40% AVD on a 14-min video | Views needed over 30 videos | Per video |
| :--- | :--- | :---: | :---: |
| 4,000 watch hours | 5.6 min per view | 42,857 | **1,429** |
| 1,000 subs at 0.5% conversion | — | 200,000 | 6,667 |
| 1,000 subs at 1% conversion | — | 100,000 | 3,333 |
| 1,000 subs at 2% conversion | — | 50,000 | 1,667 |
| 1,000 subs at 3% conversion | — | 33,333 | 1,111 (hours bind) |

**Watch hours are easy; subscribers are the gate.** At a normal 1% conversion the subscriber requirement is 3,333 views per video,
i.e. **v ≈ 111 over 30 days — 1.8x the plan's assumed 61.** Read the other way it is worse, not better: at the plan's own v=61 the
gate needs a **1.82%** subscribe rate (§9, R13), so 1% is the optimistic end of this identity, not the middle. The subscriber gate and the v gate (`SPRINT_30_DAYS.md`) are the same
number, and the plan quoted neither. Subscriber *conversion* is also the most controllable variable in the whole model: end
screens, series structure and the `PUB-04` session bridge move it, whereas v is decided by demand we do not control.

### Finding 2 — the binding constraint is the operator's calendar, not the GPU

| Work | Load |
| :--- | :--- |
| Build, every scheduled item (`tracker/items.json`) | **186.5h** |
| Review at 2–4h per episode, 30 episodes | 60–120h |
| **Total to the first 30 episodes** | **246.5–306.5h** |
| Read against the 8h/day profile | 31–38 days, no days off |
| Read against the 5h/day profile | 49–61 days |
| Read against the 3h/day profile | 82–102 days |
| Read against the **retired** 45-day window | **5.5–6.8h per day** before a single retry |

`D-01` put the first hire at the cadence ramp (month 10). The review load starts on **Day 4**. Every other constraint in this plan
— GPU time, LLM tokens, render throughput — was modelled to the minute; the one resource that cannot be bought back is the
operator's evening, and it is the first thing to break.

### Finding 3 — the two core assumptions are anti-correlated, and nothing says so

| Assumption | What it requires |
| :--- | :--- |
| cost per episode of $1.17–$1.67 | near-zero editorial labour: templated visuals, TTS narration, automated assembly |
| `RPM_ad` $10.50 | advertiser-friendly, brand-safe, *original* finance content — the highest editorial bar on the platform |

The plan assumes **the cost base of mass production and the RPM of editorial content at the same time.** Those pull in opposite
directions, and the mechanism that connects them is measurably unfriendly: YouTube's policy on inauthentic and repetitious content
does not reduce views, it reduces *advertising* — which is precisely the term the model scales.

### Finding 4 — "limited ads" is the failure mode that looks like success

If a share of impressions carry limited or no ads, the views still arrive and the revenue does not:

| Limited-ad share of impressions | Effective `RPM_ad` | Library needed for the goal |
| :---: | :---: | :---: |
| 0% | $10.50 | 1,830 |
| 20% | $8.40 | 2,287 |
| 40% | $6.30 | **3,050** |

The 40% case lands at the **bottom edge of the register's own band** and demands 1.7x the library. This is the single most
plausible way the business misses without anyone noticing: every dashboard looks healthy except the one column nobody pulls.

### Finding 5 — one channel is the whole asset

100% of revenue comes from one channel on one AdSense account until Phase 3, which the plan dates to months 7–36. At 75 videos a
month a single policy strike removes the entire business, not one video. The register's job is to say this out loud once, and the
rule is to seed a second channel — even a small one — before the library is large enough to be worth losing.

### The two gaps this round closed in the tracker

| Gap | Why it was a gap | Item |
| :--- | :--- | :--- |
| The fact-audit covered the **text**, not the **audio** | `SCR-03` proves the script is grounded and proves nothing about what the voice says. A TTS engine reading 82,000 as "eighty-two hundred" leaves a false claim on screen with a green audit | `AUD-06` — ASR back-check of every spoken numeral against the Fact IDs |
| Nothing repackaged the **back catalogue** | Title and thumbnail editing is free and permitted at any time; Test & Compare has no API, so it needs a human in the approval bot. This is the only v lever with no production cost and no library dilution | `ANA-06` — monthly refresh on high-impression, low-CTR videos |

### Rules added (continuing R-series)

| # | When | Reading | Threshold | Action, fixed in advance |
| :---: | :--- | :--- | :--- | :--- |
| **R13** | after 15 episodes | subscribers per view `c`, against measured `v` | `c` < **1.111 / v** | YPP needs 1,000 subscribers, and 30 episodes × 30 days × `v` views gives **c\* = 1,000 / (900 v) = 1.111 / v**. Run the trajectory past 1,000: if it misses by more than one quarter, the packaging or the series structure is the problem, not the cadence — fix end screens and series order before adding a single episode. **The earlier fixed 0.5% threshold was wrong in both directions:** at 0.5% the channel needs v=222, which is 2.4x the best cell in the grid, so the rule would only have fired after the plan was already unreachable |
| **R14** | any 5 consecutive days | review hours as a share of the `R19` capacity profile | > 45% of available hours | **cut cadence to 20/month (5 a week), not 60.** Never skip `QAG-02`, and never let `AUD-06` slide to save time. **Two earlier errors fixed here:** an absolute 3h threshold ignored the 8h/day profile where 4h of review is fully affordable, and the action "drop to 60/month" was an *increase* from the 30/month sprint — it would have doubled the load it was written to relieve |
| **R15** | YPP approval + 28 days | ad coverage = `playbackBasedCpm / cpm`, cross-checked against a Studio sample | coverage **< 0.80** (equivalently > 20% of playbacks unmonetised) or Studio sample > 20% | the mass-production/RPM combination is broken: cut cadence, raise editorial quality, and re-derive the library before scaling. **The instrument took three attempts and this is the one that is algebra rather than analogy:** the API returns no limited-ads flag, and comparing revenue-per-1,000-*views* against `playbackBasedCpm` compares views to playbacks — it measures the views-vs-plays gap, not ad coverage. Since `cpm` is revenue per 1,000 **monetised playbacks** and `playbackBasedCpm` is revenue per 1,000 **playbacks**, their ratio *is* the share of playbacks carrying ads. Coverage 1.0 means every playback was monetised; 0.8 means a fifth were not. Cross-check on 20 videos in Studio (`Monetization → limited ads`) |
| **R16** | every episode | spoken-numeral mismatches from `AUD-06` | any **after a second ASR pass confirms it** | blocker. Nothing publishes; fix the pronunciation lexicon or the number formatter first. **The second pass is not a loophole:** ASR on synthetic speech is accurate but not perfect, and `R12` makes this rule win, so an unconfirmed mismatch would stop the channel on a misheard "fifteen". `AUD-06` re-transcribes the scene with a different model or a slower decode, and only an agreed mismatch blocks |
| **R17** | monthly, pooled across the repackaged videos | back-catalogue CTR after `ANA-06` repackage | < **13% relative** gain, or fewer than **10,000 impressions per arm** | the pass is not paying for its hour: batch it to quarterly and revisit at 100 videos. **A 5% relative threshold was undetectable:** at a 4% CTR, 5% relative (0.2pp) needs **153,600 impressions per arm**, and 45,000 pooled impressions only resolve **13.1%**. State the sample before the test, not after |
| **R18** | month 6 | channel-loss recovery drill | never rehearsed | run the restore: rebuild one episode end to end from the R2 archive (`INF-04`) and the frozen snapshots alone. A second channel is the expensive insurance and it competes with focus; a rehearsed restore is the cheap one, and it is the only version that survives a strike |
| **R19** | Day 1 | available hours per day | 3 / 5 / 8 | the sprint calendar is set by the profile table in `SPRINT_30_DAYS.md`; every later date derives from it. Nobody negotiates the calendar again |
| **R20** | YPP approval + 90 days | `RPM_ad` and ad coverage together | `RPM_ad` ≥ **$7.11** and coverage ≥ 0.80 | **scale**: cadence goes to 60–75/month and the hire becomes permanent. $7.11 is the derived break-even, not a round number: the goal needs 2,700 videos in 36 months at 75/month, and the library requirement scales as 1/`RPM_ad` from 1,827 at $10.50, so 1,827 × 10.50 / 2,700 = $7.11. At the band floor ($6.24) the goal needs **3,074 videos = 41 months at 75/month** — the floor is not a viable business on this timetable. Below $7.11 or coverage under 0.70, **switch strategy**: hold at 30/month and spend the marginal hour on editorial quality, not volume — the commodity bet and the $10.50 RPM bet cannot both be true (`D-17`) |
| **R21** | YPP approval | "can we cut cost further" | any time after approval | **stop optimising, start buying views.** Infra is 0.14–0.18% of the revenue it enables (after the neutral cuts in `COST_REVIEW.md` §2: $21.79–$27.32/month of cost), so the next $50/month of cost goes to quality — voice, thumbnail variants, a bigger GPU, a faster control plane — not to saving $5. Before approval the $100/month **envelope** stands, because pre-revenue spend is risk capital with no offsetting revenue |
| **R22** | any time | where the control plane's state lives | a free tier holds the **only** copy of SQLite, the OAuth refresh token or the licence ledger | **move it to a paid host.** A free tier may hold a copy — of the T1 record, of the database backup, of a reproducible build — but never the only copy and never a credential that cannot be rotated in a minute. Oracle Always Free is the worked case (`FREE_TIER_REVIEW.md`): its idle test reclaims an instance whose 95th-percentile CPU stays under 20%, and this control plane's duty cycle is 1.5–3.8%, so it would be reclaimed on schedule |
| **R23** | any time | any document that states a cost figure | the figure appears in more than one document, or "the cap" is used for more than one ceiling | **delete the copy, keep a pointer.** The ledger of record is `COST_REVIEW.md` §1; the topology is `ARCHITECTURE.md` §4; the three ceilings are named there (envelope $100/month of cost, reservation $65/month of cost after L1, meter $21.79–$27.32/month of cost). Six documents previously carried three different totals for the same stack, and `COST_REVIEW.md` §2's "$54.28 of headroom under the cap" was correct against the envelope and wrong against the cap it sat under (`D-20`) |
| **R24** | every publish | publish quota consumed by one episode | **> 3,050 general units per episode**, or any episode that would take the day past **10,000** | **stop — never retry.** `videos.insert` is 1 call from its own 100/day bucket; the cost is the metadata around it — 7 caption tracks at 400 (2,800), 3 thumbnail sets at 50, a playlist add and a localized update at 50 each. That is **3.27 episodes/day** on the general bucket, and the plan's 2.5/day (75 episodes/month) uses **76%** of it, so an eighth language (400 units) or a retry storm takes the day past the ceiling. Key the quota day on **midnight Pacific**, not `A9`'s UTC clock, and treat 403 `quotaExceeded` as a stop signal: a retry spends units and cannot succeed (`PRE_FREEZE_GATE.md` §5) |
| **R25** | at mint, and daily | the YouTube credential's life | `refresh_token_expires_in` present at mint, or any `invalid_grant` on the daily canary | **stop publishing and re-consent by hand.** A present expiry field means the project is on a `Testing` clock (7 days) — fix the user type, not the code (`D-22`, `OAUTH_DESIGN.md`). Never re-consent from code: minting past the 100-live-token cap silently revokes the working token, and `/revoke` on one grant has been observed to kill all of them. Re-consent is a runbook step, and its worst case is one missed slot, not a lost channel |

---

## 9. Round 4 — the rules audited against their own arithmetic

Round 3 added R13–R20 in one sitting. Auditing them the way the *numbers* were audited turned up **twelve defects in the rules
themselves**, including two that would have made a rule actively harmful. The rule that matters here is not any single row: it is
that **a threshold is a derived quantity, not a round number**. Every one below was a round number that nobody derived.

| # | Rule | What it said | What is true | Why it mattered |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **R13** | subscriber rate < **0.5%** is the alarm | YPP needs 1,000 subs, and 30 episodes × 30 days × `v` views gives **c\* = 1.111 / v**. At the plan's own v=61 that is **1.82%**; at 0.5% the channel needs **v=222**, 2.4x the best grid cell | the alarm sat *below the death line* — it would only fire after the plan was already unreachable, and it silently assumed 1% when the plan's own numbers require 1.82% |
| 2 | **R14** | review > **3h/day** ⇒ "drop to **60** videos a month" | at 4h review, 30/month already *is* 4h/day, and 60/month is **8h/day** | the remedy **doubled the load it was written to relieve**, and an absolute threshold ignored the 8h/day capacity profile |
| 3 | **R5** | flat/rising cohort ⇒ "hire, ramp to **45/month**" | `D-17` moved every cadence step behind `R20` | a Day-45 reading with no AdSense data cannot buy cadence: the rule contradicted the decision, and `R12` says the rule wins |
| 4 | **R9** | fires below the band floor, **$6.24** | the timetable's viability line is **$7.11** | the whole **$6.24–$7.11** zone fired nothing, which is exactly where "within the band" hides an unviable business |
| 5 | **R20** | scale if `RPM_ad` ≥ **$8.24** | **$7.11** = 1,827 × 10.50 / 2,700 — the memo's own library figures | an invented threshold by a 16% margin, in the one rule that decides whether to scale |
| 6 | **R10** | top of band cuts the library "**up to 40%**" | 10.50 → 12.48 is **15.9%**; 40% needs $17.50 | overstated the best case by 2.5x in the rule that authorises aggressive scaling |
| 7 | **R8** | reset the horizon to "**5 years**" | v=22 needs 5,066 videos = **67.5 months = 5.6 years** | the escape hatch was itself too optimistic, by seven months |
| 8 | **R15** | revenue per 1,000 *views* vs `playbackBasedCpm` | `cpm` is revenue per 1,000 **monetised playbacks** and `playbackBasedCpm` per 1,000 **playbacks**, so **coverage = playbackBasedCpm / cpm** | the first fix measured the views-vs-playbacks gap, not limited ads — the same class of error as the rule it replaced |
| 9 | **R17** | < **5%** relative CTR gain ⇒ stop | at a 4% CTR, 5% relative needs **153,600 impressions per arm**; 45,000 pooled resolves **13.1%** | the rule would have killed a working pass on noise, every month |
| 10 | **R16** | *any* ASR mismatch is a blocker | ASR on synthetic speech is good, not perfect, and `R12` makes this rule win | one misheard "fifteen" would have stopped the channel permanently, with no appeal |
| 11 | **R3 / R2** | ≥ 20 v/day keeps the format; 10–**20** holds 4K60 | both rows fired at exactly 20 | a boundary with two answers is not a boundary |
| 12 | **R4** | "< 10 v/day ⇒ stop the **33-day** sprint" | `D-16` retired the 33-day sprint the same day | a rule pointing at a schedule that no longer exists |

**What survived the same audit unchanged**, so the pass was not just fault-finding: the exact Mann–Whitney table (all four rows
reproduce, including 23-of-25 at U ≤ 2), the five-vs-five power conclusion, the capacity profiles (76.8–96.8 / 46.1–58.1 /
28.8–36.3 days), the `v` × `RPM_ad` grid identity, the 68th-percentile band read, the 186.5h effort chain, and the GPU
6–11x ceiling. Those are now asserted in `check_baseline.py` alongside the corrections, so a threshold cannot drift back.

**The pattern worth remembering.** Every defect in this section is the same defect: **a number that looked reasonable in a
sentence and was never divided by anything.** The register's arithmetic was audited in rounds 2 and 3; its *thresholds* never
were. Rule `R12` is what makes that dangerous — the rule wins — so a wrong threshold cannot be argued with at the moment it
fires, only pre-empted. That is why the fix is structural: `check_baseline.py` now re-derives each threshold from the same
constants the forecast uses, and a rule whose number does not reproduce is a test failure rather than a matter of opinion.

---

## 10. Round 5 — the documents were demanding work the tracker never scheduled

Rounds 2–4 audited numbers, then thresholds. This round audited the **link between the documents and the schedule**, which is the
only one that had never been checked: a claim in a document is free, an item in the tracker costs hours, and every prior audit
compared documents with documents.

| # | Finding | The number | Correction |
| :---: | :--- | :--- | :--- |
| 1 | `IMPLEMENTATION_READINESS.md` §9 lists **13 controls** and says an unscheduled control "is not scheduled work" — **9 of the 13 had no tracker item**, named only inside `VAL-01`'s acceptance criteria, which is the last item in the plan | 9 controls, **16.0h** of work that did not exist in any estimate | `INF-06`–`INF-09`, `ORC-03`, `CMP-06`, `ANA-07` added (`D-19`); 62 → **69 items**, 170.5h → **186.5h** |
| 2 | `R18` demands a rehearsed channel-loss restore drill and **no item performed one** — a rule with no work behind it, which is the exact failure the readiness contract warns about | 1 rule, 0 items | `INF-09` (2h), acceptance criteria tied to `R18` |
| 3 | The readiness document's headline section claimed `VAL-01` "is currently displayed as unblocked" — it had already been fixed and carries **12 dependencies** | 12 deps, 0 in `track.py next` | §1 corrected to name the tracker as the authority; `check_readiness.py` fails if `VAL-01` becomes reachable again |
| 4 | `README.md` advertised "**2-3 videos/day throughput**" as one of the seven multipliers, contradicting `D-17` and readiness §7.2 ("do not encode two or three videos per day as a promise") — and `D-16`'s capacity table was **not machine-checked**, so it drifted the moment items were added | 3 documents, 1 promise | README corrected to "capacity-led throughput as a hypothesis"; `check_readiness.py` re-derives **82–102 / 49–61 / 31–38 days** from the live 186.5h |

**The consequence, stated plainly.** The plan is now **9.4% more work and no more revenue** than it was this morning. That is the
correct direction: the previous rounds made the forecast harder to be wrong about, and this one makes the *build* harder to be
incomplete about. `VAL-01` can no longer be run against a factory that has no artifact store, no replay command, no cost cap and
no licence ledger — because those are now dependencies with acceptance criteria instead of sentences in a handoff document.

**The pattern, one level up from §9.** Every defect here is a **document that promises something the schedule does not pay for**.
The register caught it the same way as before: by requiring every claim to resolve to an artefact — this time a tracker ID rather
than a hash. `check_readiness.py` (67 assertions) is that requirement, and it is now part of `check_docs.py`.
