# Can we still cut cost? — an in-depth pass, priced

> **The short answer.** Yes: **$15–26 a month**, all of it performance-neutral. And it does not matter, because infra is
> **0.15–0.18% of the revenue it enables** and the operator's hours are **43–105×** the infrastructure line. The useful work in this
> document is therefore not the saving — it is (a) finding the one budget line that *silently breaches at scale*, and (b) writing
> down where optimisation stops so nobody later trades the channel for $5.
>
> Every figure is re-derived by `scripts/check_cost.py` from the same constants as `BASELINE.md` and `SYSTEM_DESIGN.md`.

## 1. The stack: what the cap says, what the meter says

| Line | Reservation | Metered at 30 episodes/month | Metered at 75 episodes/month |
| :--- | :---: | :---: | :---: |
| Control plane (Hetzner CPX41) | $27/month of cost | $27/month of cost | $27/month of cost |
| GPU worker (RTX 4090, metered 5.4–9.8 h at 30 episodes) | $35/month of cost | $2.18–$3.91/month of cost | $5.40–$9.80/month of cost |
| Storage (R2, tiered, `SYSTEM_DESIGN.md` §8) | $5/month of cost | $1.29–$2.40/month of cost | $3.21–$5.90/month of cost |
| LLM API (`D-07`: $0.30 per episode) | $10/month of cost | $9.00/month of cost | **$22.50/month of cost** |
| **Total** | **$77/month of cost** | **$39.5–$42.3/month of cost** | **$58.1–$65.2/month of cost** |

**Vocabulary (`D-20`).** The column above is the **reservation**: the sum of the four line caps for the box in the plan at the time
of writing (CPX41, $27). `L1` takes it to **$65/month of cost** with CPX31 ($15 + $35 + $5 + $10). Neither is the **envelope**
($100/month of cost, the pre-revenue ceiling in `R21`), and neither is the **meter**. "The cap" is retired as a word: it was doing
all three jobs, which is how a $54.28 headroom figure ended up under a $77 ceiling (`R23`).

Two things fall out of that table before any optimisation.

1. **The reservation is already 1.8–2.0× the meter at 30 episodes.** The plan is not spending $100/month; it is spending about $40 and has
   reserved the rest. `D-13` (metered GPU) and `SYSTEM_DESIGN.md` §8 (tiered storage) did most of this work already.
2. **The gap closes at full cadence**, and one line closes it badly — see §4. At 75 episodes/month the meter reaches
   $58.1–$65.2/month of cost against the $77 reservation (CPX41, i.e. before `L1`), so the slack falls from $35 to $11.80.

## 2. What is actually left to cut

Four levers, each with the trade priced. **None of them costs quality, throughput or latency that a viewer or the operator can see.**

| # | Lever | Saves | Why it is neutral | Residual risk |
| :---: | :--- | :---: | :--- | :--- |
| L1 | **Downsize the control plane** CPX41 → CPX31 (8 vCPU/16 GB → 4 vCPU/8 GB) | **$12/month of cost** | the control plane runs orchestration, SQLite, uploads (network-bound) and a burst of Playwright for thumbnails; 4 vCPU/8 GB carries all of it. The heavy CPU job is QC on a 1.7 GB master, and it moves to the GPU worker, which is already paid for that minute | QC must finish before the worker is destroyed, or it runs serialised behind the upload. A scheduling rule, not a performance loss |
| L2 | **Batch and cache the non-urgent model calls** (metadata and localization only — never the script) | **$2.25–$4.50/month of cost at 30 episodes**, $5.63–$11.25/month of cost at 75 | metadata is not latency-critical: it can land an hour after the upload. The script, which *is* quality-critical, keeps the interactive tier | **conditional**: the saving exists only if the provider offers a batch tier. If it does not, this lever is $0 and nothing else changes |
| L3 | **Provision the GPU once per day, not once per episode** (a 3–5 minute cold start per provisioning) | **$0.60–$1.00/month of cost at 30 episodes**, $1.50–$2.50 at 75 | cold-start minutes are pure overhead; batching 2–3 episodes into one window removes them. Content-addressed artifacts mean a batch failure loses provisioning, not work | publishing moves to a daily burst rather than per-episode. Invisible at 2.5 episodes/day |
| L4 | **Cut retry prevalence, not retry capability** (fix the three most common scene-render failures) | $0.14–$0.18/month of cost | retries are 2.3–3.1 of the 10.8–19.6 GPU minutes per episode — the third-largest GPU line | worth doing for **wall-clock**, not money: 21–27 minutes a month of render time |

**Total: $14.99–$17.68/month of cost at 30 episodes, $19.48–$26.20 at 75.** Combining each lever at its own best and worst case with
the line ranges in §1, that takes the meter to **$21.79–$27.32/month of cost** at 30 episodes and **$31.90–$45.72/month of cost** at
75 — leaving **$54.28** of headroom under the **$100/month envelope** in the worst case at full cadence, and **$19.28/month of cost** under
> the $65 reservation once L1 is applied (`D-20`, `ARCHITECTURE.md` §4).

## 3. What cannot be cut without a performance cost

Each of these is a plausible "saving" that a cost review would reach for. Each one is refused with its number.

| Rejected saving | Nominal saving | What it actually costs |
| :--- | :---: | :--- |
| **CPU-only rendering** (drop the rented GPU) | $2.18–$9.80/month of cost | the blueprint's own measurement: naive CPU rendering is **10–20 hours per 4K60 video** against 20–35 minutes on NVENC. A 10–20× wall-clock loss to save a few dollars |
| **1080p30 everywhere** (drop the 1440p60 launch preset) | ≈$0.10/month of cost | contradicts `D-12`, gives up a placement/quality lever the RPM band depends on, and buys a dime. The pixel cut is real (2.25× fewer pixels); the bill is already trivial because the GPU is metered |
| **Interruptible / spot GPU** | $0.50–$1.00/month of cost | preemption mid-render forces a re-render wave (≈7 minutes each) and operator attention. The saving is smaller than one failed attempt |
| **A cheaper model tier for the script** | ≈$4–6/month of cost | the RPM band the whole model rests on is an editorial-quality claim (`BASELINE.md` §8, finding 3). Saving $5 against a $10.50 RPM bet is the worst trade in the document |
| **Remove the human approval gate** | **$1,200–$6,000/month of value** — the largest line in the stack | this is the only real cost in the business, and cutting it is how a strike happens. `R14`, `R16` and `QAG-02` exist to make it survivable, not skippable |
| **Switch R2 → Backblaze B2** | $0.60–$2.40/month of cost | a second storage provider, a second credential and $0.01/GB of egress to re-download masters. Not worth the operational surface for the price of a coffee |

**The pattern:** every saving above is smaller than the variance it introduces. The stack is small enough that optimisation has
stopped paying for itself — which is exactly the signal to stop.

## 4. The line that is wrong at scale (this is the real finding)

`D-07` proves the model budget fits: **30 episodes × $0.30 = $9.00 against a $10 line.** But the plan's cadence is not 30 episodes —
it is **75 by month 10** (`D-01`, gated by `R20`). At 75 episodes the same $0.30/episode is **$22.50/month of cost: a 125% breach of
its own budget line**, and the total against the reservation reaches $58.1–$65.2/month of cost.

**Fix: the model line is a unit cost, not a monthly allowance.** $0.30 per episode, forecast at whatever `R20` permits, is the honest
form — and L2 (batching metadata and localization) is what keeps the unit falling as volume rises. This is the one cost defect the
reduction pass found, and it is an under-statement, not an over-spend.

## 5. The cost that is not on the invoice

| Cost | Size | Comparison |
| :--- | :--- | :--- |
| Build (the tracker) | **186.5 hours** | at $20/h that is **$3,730**, or 11–14× a whole year of infrastructure |
| Review (2–4h per episode) | **60–120 hours/month at 30 episodes**, 150–300 at 75 | **$1,200–$2,400/month of value at 30 episodes**, $3,000–$6,000 at 75 |
| **Infra after reductions** | **$21.79–$27.32/month of cost** | **0.14–0.18% of month-12 revenue** (`EARNINGS_MODEL.md`: $15,520/month at $517/day) |
| Infra per approved episode | **$0.73–$0.91 at 30 episodes**, $0.43–$0.61 at 75 | the only non-per-episode line is the control plane, so unit cost *falls* with cadence |

**Review labour is 44–110× the infrastructure line.** A cost review that spends its attention on $5 of storage while the operator's
evening is the actual expenditure has the ratio exactly backwards. The reductions in §2 are worth taking because they are free, not
because they are material.

## 6. Where optimisation stops — rule `R21`

Pre-registered so that it cannot be negotiated at the moment it matters:

> **R21** — at YPP approval, cost optimisation stops being a project. Infra is 0.14–0.18% of the revenue it enables, so the next
> **$50/month of cost** goes to *quality* — a better voice, more thumbnail variants, a faster control plane, a bigger GPU — and not
> to saving $5. Before approval the **envelope** stands at $100/month of cost, because pre-revenue spend is risk capital with no offsetting
> revenue; the four line caps that make up the deployed **reservation** are $65 after L1 (`D-20`).

The two halves matter equally. Before monetization every dollar is a bet with no return yet, so the discipline that produced `D-13`
and the storage tiers is correct. After monetization, $50/month of cost is **0.3%** of the revenue at month 12, and a voice upgrade that
lifts retention by a fraction of a percent pays for it hundreds of times over.

## 7. The floor: what must never be cut

| Item | Cost | Why it is not negotiable |
| :--- | :---: | :--- |
| `AUD-06` spoken-number back-check | 2h, $0/month | the 0% hallucination claim is the product |
| `CMP-06` licence ledger and private-by-default | 2h, $0/month | one unlicensed stem is a strike, not a refund |
| `CMP-02` anti-demonetisation checklist | 1.5h, $0/month | `R15` measures the damage after it happens; this is the thing that prevents it |
| `QAG-02` approval gate | 2.5h | the only control that has ever stopped a bad episode |
| `INF-08` cost reservation | 2h, $0/month | the reason a runaway retry loop cannot turn $100 into $500 overnight |

Every one of them costs **zero monthly dollars and single-digit hours**, and every one protects a six-figure asset at maturity. A
cost optimisation that touches this list is not optimisation; it is buying lottery tickets with the channel.

## 8. Verdict

- **Performance-neutral savings available: $14.99–$17.68/month of cost** at 30 episodes, $19.48–$26.20 at 75 — roughly a 40% cut of
  the metered bill, and about **$180–$315 a year**.
- **The stack is already right-sized** by `D-13` (metered GPU) and the storage tiers; the two remaining structural wins are the
  control-plane downsize (L1, $12) and batching non-urgent model calls (L2, conditional).
- **The defect worth fixing is not a cost, it is a budget line**: `D-07`'s $10 model allowance understates 75-episode operation by
  125%.
- **The cost that dominates is the operator**, at 44–110× infra; the answer to "we need to cut cost" is therefore automation of
  *review*, not of hosting — which is what `D-16`'s capacity calendar and `ANA-07`'s review telemetry are for.
- **After `R21`, stop.** The next dollar should buy views, not savings.
