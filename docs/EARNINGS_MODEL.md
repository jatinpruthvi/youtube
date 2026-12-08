# How the money arrives, month by month

> **The question.** Not "what is the target" — that is `$1,500–$2,000` of profit per day and it has not changed. The question is
> **what the channel actually earns in a given month, from which stream, and what has to be true for that number to arrive.**
> Everything below is derived from the constants in [`BASELINE.md`](BASELINE.md), and `scripts/check_earnings.py` re-derives every
> figure in this document.

## 1. One identity, three inputs

```text
revenue/month = library videos × views per video per day × 30 × RPM_total / 1000
profit/month  = revenue/month - fixed cost/month
```

| Input | Base | Band | Status |
| :--- | :---: | :--- | :--- |
| `library` | 30 then 75 videos added per month | `D-17` gates the 75 step behind `R20` | **M** — the operator's own cadence |
| `v` (views per video per day) | 61 | 40 – 94 | **U** — unmeasured; retired by `VAL-01` Day 17 (`R2`–`R4`) and the Day-45 reading (`R7`) |
| `RPM_total` (revenue per 1,000 views) | $13.46 | $8.00 – $16.00 | **U** — unmeasured; retired at YPP approval (`R9`/`R10`) |
| fixed cost/month | $85/month of infra | $72 – $105 | **D** — list prices, not an invoice (`ARCHITECTURE.md` §5) |

`RPM_total` is the ad-side figure divided back: `$10.50 / 0.78 = $13.46`, so the band is `$6.24–$12.48` ad-side over `0.78` = **$8.00 –
$16.00** per 1,000 views. That is the same $8–16 band the architecture has always quoted, expressed per view rather than per
monetised view.

**Two of the three inputs are unmeasured, and both are the platform's to decide, not ours.** The only lever in the operator's hand
is `library`. That is why the ladder below is a schedule question rather than a marketing question.

## 2. The four streams, priced honestly

| Stream | Mechanism | Base-case share of revenue | Status |
| :--- | :--- | :---: | :--- |
| **YouTube long-form ads (AdSense)** | mid-roll pacing + Tier-1 finance RPM on 10–14 min episodes | **~100%** | the only stream in the identity; **U** until YPP approval |
| **Shorts** | 60s hook extractor (`SHR-01`) as funnel and topic probe | **≤ 0.6%** | Shorts views are cheap: at 50% of long-form views and a $0.15 RPM, Shorts add under **$251/month ($8/day)** at the base case — **0.56% of total**. They exist to feed long-form, not to earn |
| **Facebook in-stream** | gated on Page eligibility (`D-06`, `PUB-03`) | **$0 modelled** | unmeasured and eligibility-gated; counted at zero rather than at an invented share |
| **Ancillary** | provenance pages, embeddable data assets (`ANC-01`) | **$0 modelled** | the plan's 22% assumption is *tested*, not used: `R11` kills it if it is under 5% of total after 60 episodes |

**The answer to "how can we earn" is one line long: YouTube long-form AdSense.** Every other stream is either noise (Shorts), gated
(Facebook) or on trial (ancillary). A plan that budgets 22% of revenue from ancillary is budgeting from a stream that has never
been measured; this one counts it at zero and lets `R11` promote it if it earns the promotion.

## 3. The monthly ladder (base case: `v` = 61, `RPM_total` = $13.46)

Cadence is 30 videos/month through month 6, then 75/month **only if** `R20` passes at YPP approval. Library, views and revenue are
cumulative because every video keeps earning.

| Month | Library | Views/day | Revenue/day | Revenue/month | Profit/month |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | 30 | 1,830 | $25/day | $739/month | $654/month |
| 2 | 60 | 3,660 | $49/day | $1,478/month | $1,393/month |
| 3 | 90 | 5,490 | $74/day | $2,217/month | $2,132/month |
| 6 | 180 | 10,980 | $148/day | $4,434/month | $4,349/month |
| 9 | 405 | 24,705 | $333/day | $9,977/month | $9,892/month |
| 12 | 630 | 38,430 | $517/day | $15,520/month | $15,435/month |
| 18 | 1,080 | 65,880 | $887/day | $26,605/month | $26,520/month |
| 24 | 1,530 | 93,330 | $1,256/day | $37,691/month | $37,606/month |
| 28 | 1,830 | 111,630 | $1,503/day | $45,081/month | $44,996/month |
| 36 | 2,430 | 148,230 | $1,995/day | $59,862/month | $59,777/month |

Three things this table says that the plan does not:

1. **Months 1 and 2 earn exactly $0**, not the $739/month ($25/day) and $1,478/month ($49/day) the ladder arithmetic implies. YPP approval has not happened, so no ads run regardless of
   how good the episodes are. The schedule's first revenue month is month 3 at the earliest, and the first *cash* is later (§6).
2. **The fixed cost stops mattering almost immediately.** At month 12 the infra line is $85/month against $15,520/month of revenue —
   0.5%. Every argument about saving $20/month of GPU or storage is an argument about 0.13% of the answer. The cost work was
   correct to do; it is not where the outcome lives.
3. **The curve is linear, and the goal is a library size.** There is no growth inflection anywhere in this model. The mission arrives
   when the library reaches **1,827 videos** at the base inputs, and month 28 is simply when 30-then-75 per month gets there.

## 4. When $1,500/day actually arrives

Read off the same identity, holding cadence at 30/month for six months and 75/month after `R20`:

| `v` | `RPM_total` $8.00 | `RPM_total` $13.46 | `RPM_total` $16.00 |
| :---: | :---: | :---: | :---: |
| 40 | month 67 | month 41 | month 35 |
| **61** | month 45 | **month 28** | month 25 |
| 94 | month 31 | month 20 | month 17 |

**Six of the nine combinations land inside the plan's 24–36-month window; three do not** (v=40 at either lower RPM, and v=61 at the
band floor). The window is therefore honest *if* the channel reaches the plan's own v=61 and does better than the bottom of its own
RPM band — which is exactly the pair `R20` exists to test inside one quarter of monetization.

The floor case is the one to internalise: **v=40 with $8.00 RPM takes 67 months.** Nothing about that outcome is a failure of effort;
it is the arithmetic of a low view rate multiplied by a low RPM, and it is why `R9` fires at $7.11 rather than waiting for the target
to be missed in year four.

## 5. What each month has to prove

| Month | Gate | What it measures | Rule |
| :---: | :--- | :--- | :--- |
| 1–2 | YPP eligibility | 1,000 subscribers at 1% conversion needs ~100,000 views = month 2 at v=61; at 0.5% conversion month 4; watch hours clear in month 1 | `R13` |
| 3 | YPP approval → first ads | `RPM_ad` and ad coverage `playbackBasedCpm / cpm` | `R9`, `R10`, `R15` |
| 3–6 | `R20` window | whether 30/month stays a ceiling or 60–75/month unlocks | `R20` |
| 2 | Day-45 cohort read | measured `v` replaces 61 in every table in this document | `R5`–`R8` |
| 3 | 60 episodes | ancillary share of total revenue | `R11` |
| every month | the calendar | review hours against the `R19` capacity profile | `R14`, `ANA-07` |

`R7` is the rule that keeps this document alive: at Day 45 the measured `v` replaces 61 here, and `check_earnings.py` re-derives the
whole ladder from whatever `BASELINE.md` says. The numbers above are a schedule, not a forecast, and the schedule is designed to be
rewritten once a month for the first three.

## 6. When cash lands, as opposed to when revenue is booked

AdSense finalises a month's earnings early in the following month and pays on the **21st**, once the balance clears **$100**. So:

| Month | Booked revenue/month | Cash received |
| :---: | :---: | :--- |
| 1–2 | $0 — pre-YPP, no ads run | $0 |
| 3 | ~$2,217/month ($74/day) at base | $0 (first month of earnings is finalised in month 4) |
| 4 | ~$2,960/month ($99/day) | **first payment**, month 3's earnings, on the 21st |

Nothing here needs financing: the $85/month cost is covered by month 3's revenue and the whole build runs on a laptop plus a
metered GPU. But the two-month zero is real, and it is the point at which most plans quietly assume the first cheque.

## 7. The three levers, ranked by who controls them

| Lever | Multiplies revenue | Controlled by | What moves it |
| :--- | :---: | :--- | :--- |
| `library` | 1:1 | **the operator** | cadence (`D-16` capacity, `D-17` gate), plus `ANA-06` repackaging which lifts `v` on videos that already exist |
| `v` | 1:1 | demand and packaging | topic selection (`TOP-04`), thumbnails (`THM-01`), session bridging (`PUB-04`), the first 30 seconds |
| `RPM_total` | 1:1 | platform policy and audience geography | Tier-1 keyword seeding (`CMP-02`), mid-roll pacing, ad coverage (`R15`) |

All three are linear, so there is no clever combination that beats growing the library with a decent `v` and a defensible RPM. The
only non-linear event in the entire model is **YPP approval**, because before it revenue is zero at every scale.

**What would falsify a row of this table:** `R2`–`R4` (does the format hold at 10+ views/video/day), `R7` (is 61 real), `R9`/`R10`
(is the RPM band real), `R15` (are ads actually running), `R13` (does anyone subscribe), `R20` (does cadence scale). Six readings,
all inside the first quarter of monetization, each one capable of rewriting this document rather than being argued with.
