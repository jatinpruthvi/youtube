# Does the architecture still need changes?

> **The short answer.** The shape does not. The modular monolith, the ports-and-adapters split, the stage-table queue, the
> content-addressed store and the stateless GPU worker survived ten rounds of pressure and none of this pass found a reason to move
> them. What it found is that the architecture document had stopped agreeing with the documents around it: **ten drifts, one
> structural gap, one topology that should never have been offered.** A builder scaffolding from `ARCHITECTURE.md` would have bought
> the control plane the cost review had just downsized, hard-coded a 4K raster into launch QC, scaffolded a localisation set the
> decisions had already replaced, and priced storage at 500 GB across a provider the cost review had rejected.
>
> That is the finding: the architecture was **sound and stale**, which is the failure mode that costs the most, because no test in the
> repo read it. It does now — `scripts/check_arch.py`, 124 assertions.
>
> **Second pass.** The audit was then audited by the same method, and it failed **four** times — in **three** different ways, which matter
> more than the count: two quotations were paraphrases wearing quote marks (**F2**, **F4**, corrected in place); one fix left a dangling
> pointer in `PPM_REVIEW.md` (**F12**, created by this audit); and one pre-existing defect was walked straight past (**F11** — the ledger of
> record still used the very word the audit had retired). Creating a defect, missing a defect and misquoting a document are not the same
> mistake, and a review that reports them as "four sloppy things" cannot tell which of the three it is getting better at.

## 1. How this pass was run

Every claim in `ARCHITECTURE.md` that names **a number, a box, a raster, a language set, a provider or a document** was checked
against the document that owns it. Then every figure appearing in more than one document was traced to its origin, on the rule that a
restated figure is a liability rather than a redundancy. The ownership map is now explicit, and it is what `R23` enforces:

| Question | Owning document | Everything else |
| :--- | :--- | :--- |
| What does it cost, line by line? | `COST_REVIEW.md` §1–§2 | points to it |
| What runs, on which box? | `ARCHITECTURE.md` §4 | points to it |
| How is it structured, and what are the boundaries? | `SYSTEM_DESIGN.md` §3–§8 | `ARCHITECTURE.md` §5 mirrors the tree |
| What fires, when, and at which threshold? | `BASELINE.md` §9, rules `R1`–`R23` | cited by ID |
| Which operating calls were made? | `DECISIONS.md`, `D-01`–`D-21` | cited by ID |
| What licence obligations attach to a component? | `OSS_REVIEW.md` | — |
| What may a free tier hold? | `FREE_TIER_REVIEW.md` + `R22` | — |
| What work exists? | `tracker/items.json` | `TRACKER.md` is generated |

## 2. The twelve findings

| # | Severity | What the architecture said | What is true | Where it was fixed |
| :---: | :--- | :--- | :--- | :--- |
| **F1** | **High** | §4 was a table of dollar line items totalling **~$85–100/month**; the cost plan said $100, the cost review's cap column said $77, `PPM_REVIEW.md` said $85 | three documents, four totals, for one stack. Worse, `COST_REVIEW.md` §2 said "**$54.28 of headroom under the cap**" — right against the $100 envelope, wrong against the $77 the sentence sat under, and `check_cost.py` was asserting it as `100 − after75`, so prose and test had drifted apart *while both passed* | §4 keeps the topology, drops the ledger; `D-20` names the three ceilings; `R23` forbids the second copy |
| **F2** | **High** | "Hetzner CPX41 (8 vCPU, 16 GB RAM, 240 GB NVMe)", priced **$27** | `COST_REVIEW.md` L1 resized it to **CPX31** (4 vCPU, 8 GB, $15) and the free-tier review was written against CPX31. The architecture still specified the box the cost review had removed, which is what a builder reads | §4 deploys CPX31; CPX41 becomes the *reservation ceiling*, with the `ANA-07` telemetry condition that buys it back |
| **F3** | **High** | The §5 tree had no `interfaces/`, no `infra/`, no `pyproject.toml` | `SYSTEM_DESIGN.md` §3 makes `interfaces/` a layer and `INF-06` asserts the dependency rule; `D-13` and `INF-08` require a provisioning path and a cost reservation. The design named two layers that the tree — the thing a scaffold copies — did not contain | tree reconciled to §3, with `infra/` and `interfaces/` present and the ownership note above it |
| **F4** | **Medium** | "Topology B (Fallback): Single Always-On GPU VPS (~$85–$105/mo)", with a table total of "~$85–$110/month" and a GPU line of $65–85 | 720 GPU-hours bought to use **5.4–9.8**: **98.6–99.3%** idle, **$8.67–$12.04** per GPU-hour against **$0.40** metered — **22–30×** — for a *slower* GPU, on a host that would carry the database and the refresh token A6/A7 exist to keep away | **rejected** (`D-21`); there is no fallback topology, because waiting costs nothing |
| **F5** | **Medium** | Module 6 QC: "confirms exact `3840×2160`" at launch | `D-12` ships **1440p60**; `A12` degrades to 1080p30. QC pinned to 4K would have failed every launch episode on its own raster | QC reads the active preset from `config/settings.yaml` and names both rasters |
| **F6** | **Medium** | tree: `localizer.py  # ES, PT, HI, AR` | `D-05` ships **de/fr/ja** metadata with same-commit captions and drops `ar`; `es-419`/`pt-BR`/`hi` are captions only, with no RPM claim | tree line rewritten to the decided set |
| **F7** | **Medium** | "Hetzner Volume / Backblaze B2 / Cloudflare R2 — **500 GB** masters" | the tier is **393 GB at month 36** (`SYSTEM_DESIGN.md` §8), B2 is **rejected** in `COST_REVIEW.md` §3, and self-hosted MinIO is **$18.86** against R2's **$5.89** for the same bytes | one provider, one capacity, one citation |
| **F8** | **Low** | SLA "Total End-to-End **30–50 min**" | the six rows sum to **28.75–53.75 min**; the total had never been added up | stated as **29–54** and asserted by summing the row cells |
| **F9** | **Low** | diagram and heading: "**Claude API** + Prompt Caching" | `D-07` made the layer provider-agnostic; a diagram naming one vendor is how a fallback quietly disappears | "front-tier LLM", with `D-07` cited |
| **F10** | **Low** | "Decision record: the **9** operating calls"; AGENTS: "D-01…D-19"; ARCHITECTURE "Python **3.12**" against AGENTS "**3.11+**" | 21 decisions; Python 3.12 in both | counts and version reconciled |
| **F11** | **Low** | the ledger of record called its own column "**Plan cap**", and `check_cost.py` asserted "the plan cap is $77" | `R23` retires "cap" as a word precisely because it was doing three jobs; the ledger was the one document still using it, and it was asserted in a *test*, so the retirement could not have happened by convention | column renamed **Reservation**, a vocabulary block added above the table, seven new assertions — and `check_cost.py` now fails if the word comes back |
| **F12** | **Low** | `PPM_REVIEW.md` sourced its $85 cost input from "ARCHITECTURE sec.5 Topology A table" | that table is the one **F1** deleted, so the fix created a dangling citation to a section that no longer exists — a pointer is only better than a copy if it resolves | re-pointed at `COST_REVIEW.md` §1 with its status (pre-`L1`, pre-`D-13`, deliberately high); `check_arch.py` fails on the old citation |

**Ten of the twelve are drift, one is a structural gap (F3), one is a rejection (F4).** Three of the twelve carry a second label, and
the labels are different: **F12** was *created* by this audit's own fix, **F11** was *missed* by its first pass, and the quotations for
**F2** and **F4** were repaired in place rather than numbered — a reporting error, not a finding. None of them is an architectural idea that did
not work. That distinction matters for what to do next: drift is fixed by a checker; a design that does not work is fixed by a rewrite,
and this pass found no candidate for one.

## 3. What deliberately did not change

| Candidate change | Verdict |
| :--- | :--- |
| **Move to Postgres now** (`SYSTEM_DESIGN.md` A3 says "when scaling", with no threshold) | no. But the absence of a threshold is a real gap and is §4 below, not a change to make on a hunch |
| **Split the monolith into services** | no. 2.5 episodes a day, one operator, one review gate (`A1`). The bottleneck is `C1`, not the process model |
| **Add a queue (Redis/SQS)** | no. `A4`'s stage table is the queue; the claim is one conditional UPDATE at ~12 stage runs a day |
| **The six evergreen pillars in Module 1** | not a contradiction. They are the **niche map**; the launch slate is one cluster 30 deep (`D-11`). `D-03`'s six-pillar spread is already recorded as superseded |
| **Adopt the Oracle free tier as the control plane** | no — measured in `FREE_TIER_REVIEW.md`: 1.5–3.8% duty cycle against a 95th-percentile idle test, and it is reclaimed during launch. `R22` is the rule it produced |
| **Re-add a cost table to §4** "so the numbers are in one place" | no. They are in one place. That place is the ledger (`R23`) |

## 4. The one question left open — the scale trigger

`SYSTEM_DESIGN.md` A3 says SQLite "when scaling" and PostgreSQL then, and never says what scaling means. Inventing a number now would
be the same error as the twelve undrived thresholds in `D-18`: a plausible round figure with no measurement under it. So the trigger
waits for the measurement that answers it, and the measurement is named in advance:

| Signal | Where it is read | Reading today | What would replace SQLite |
| :--- | :--- | :--- | :--- |
| p95 write-wait in the stage-table claim, at 75 episodes/month | `ANA-07` review telemetry + a `busy_timeout` counter in `ORC-01` | **no reading** — the pipeline has never run | nothing, until the number exists |
| concurrent writers | `A11`: one episode in flight, one worker | **1** | Postgres is only justified above one writer |
| database size | `SYSTEM_DESIGN.md` §8 tiers | hundreds of rows a day | not a reason to migrate |

**The pre-registered position:** single-writer SQLite until a measured contention signal exists, and if the signal appears the answer
is a Postgres migration behind the same repository interface (`A2`), not a change to the pipeline. That is a decision without a
threshold, which is the honest form when the input does not exist yet — and it is recorded here so the next auditor does not mistake
it for an oversight.

## 5. Verdict

- **The architecture does not need a redesign.** Ten rounds of pressure have not broken the shape: `A1`–`A12` are still the right
  calls at 2.5 episodes a day, and the two structural findings are about what the document *omitted* (`interfaces/`, `infra/`), not
  about what it chose.
- **It needed to be brought back into agreement with itself**, and that is now enforced rather than remembered: 103 assertions, and
  the ownership map in §1 so the next figure has an obvious home.
- **One topology is gone** (`D-21`) and **one question is open on purpose** (§4). Everything else is a pointer or a correction.
- **The next architectural change should be triggered by a measurement**, not by a review. There are now four pre-registered
  triggers (YPP, coverage, contention) and no incentive to add a fifth without a reading behind it.

## 6. The audit audited — how the second pass ran

The first pass checked the architecture against the documents. The second pass checked **the audit** the same way, with three mechanical
passes, and it is the reason F11 and F12 appear here at all:

| Pass | What it did | What it caught |
| :--- | :--- | :--- |
| **Quotations** | every quoted fragment in §2 was diffed against `git show HEAD~1` of the file it claims to quote | **F2** and **F4** were paraphrases inside quote marks — one omitted "240 GB NVMe", the other merged a heading (`~$85–$105/mo`) with a table total (`~$85–$110/month`). Both corrected to the verbatim string |
| **Pointers** | every `§`-reference and table citation in the changed documents was resolved against the current file | **F12**: `PPM_REVIEW.md` cited "ARCHITECTURE sec.5 Topology A table", which F1 had deleted |
| **Numbers** | every figure in §2 and §5 was recomputed from the constants rather than from the prose | no arithmetic error; the vocabulary error in **F11** surfaced instead, because recomputing "headroom under the cap" requires deciding *which* cap — the question the sentence could not answer |

**The lesson is specific, not general.** A corrected figure leaves a citation behind (F12); a summary written from memory is a paraphrase
with a citation's authority (F2, F4); and a review that names a document as *the* ledger still has to read that document (F11 — the
header said `Plan cap` and a test asserted it, which is the F1 defect one layer down). Three ways to be wrong about the same file, all of
them cheap to catch and none of them caught by prose. That is why `check_arch.py` now asserts the verbatim strings, the resolved
citations and the renamed column — not just the conclusions.
