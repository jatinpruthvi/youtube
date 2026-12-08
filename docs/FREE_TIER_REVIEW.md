# Oracle Cloud Always Free: does it help?

> **The short answer.** On *compute* it would be enough, and on *money* it would save $15/month of cost. On **durability** it fails for
> a reason that is arithmetic rather than opinion: this control plane's duty cycle is **1.5–3.8% of wall-clock time**, and Oracle
> reclaims Always Free instances that sit below the 20% CPU threshold at the **95th percentile** over seven days. A p95 reading can
> only leave zero if the box is busy for more than 5% of the time. **Ours never is.** The instance is idle by Oracle's own definition,
> every week, at every cadence in this plan.
>
> It is still worth using — for the two jobs that survive being deleted: a **second copy of the T1 record**, and a **clean room for
> the replay/drill**. That is worth about $0 and one failure domain, which is more than the alternative is worth.
>
> **Provenance note.** Every Oracle allowance below is an **external claim, quoted and not measured** — the same discipline
> `BASELINE.md` applies to platform inputs. They are cited, dated, and marked **U**; `scripts/check_freetier.py` asserts that none of
> them is dressed up as a measurement, and that the arithmetic drawn from them is consistent.

## 1. What the free tier actually gives — as of the sources below

| Resource | Always Free allowance | Source state |
| :--- | :--- | :--- |
| Ampere A1 (Arm) compute | **1,500 OCPU-hours and 9,000 GB-hours per month = 2 OCPU + 12 GB** | **reduced** from 4 OCPU/24 GB; instances above the new limit are terminated from **18 Aug 2026** |
| AMD micro instances | 2 × `VM.Standard.E2.1.Micro` (1/8 OCPU, 1 GB each) | unchanged |
| Block storage | 200 GB total, boot + block combined, 5 volume backups; min boot 47–50 GB | unchanged |
| Object storage | **20 GB** combined across tiers, 50,000 API requests/month | unchanged |
| Egress | 10 TB/month outbound | unchanged |
| GPU | **none** | none, ever, in Always Free |
| Idle reclamation | instance reclaimed if, over 7 days, p95 CPU < 20% **and** network < 20% **and** (A1 only) memory < 20% | the decisive clause |
| Idle account | an account idle for 30 days may be suspended or terminated | applies to the account, not just the instance |

Sources: Oracle's *Always Free Resources* documentation; and two independent 2026 write-ups recording the reduction to 2 OCPU/12 GB and
the 18 Aug 2026 deadline (`fullmetalbrackets.com`, `klymentiev.com`). One source also notes the practical requirement of moving to a
Pay-As-You-Go account with a temporary card hold to obtain A1 capacity at all — which is no longer "free tier", it is a billing
relationship with a free allowance on top.

**Read that table as a warning, not a menu.** Oracle has already cut this allowance once, by half, with a termination deadline. A
provider that has demonstrated it will shrink a free allowance is a poor custodian of the only copy of your state.

## 2. Compute: would it even perform?

Yes, and that is the least interesting part.

| Box | vCPU | RAM | Disk | Fits this control plane? |
| :--- | :---: | :---: | :---: | :--- |
| Hetzner CPX31 (the `COST_REVIEW.md` §2 recommendation) | 4 | 8 GB | 160 GB NVMe | yes — $15/month of cost |
| Oracle A1, Always Free | 2 (Arm) | 12 GB | ≤200 GB (network-attached) | **yes on capacity** — a batch control plane needs little CPU |
| Oracle E2.1.Micro ×2 | 0.25 total | 2 GB | 100 GB | no — Playwright and ffprobe would crawl |

The blockers are not throughput. They are: **aarch64** images for everything (`INF-02`'s toolchain, Playwright's Chromium build,
FFmpeg — all exist, so this is work, not a wall), **network-attached block storage** under a SQLite WAL (1–5 ms instead of 0.1 ms,
irrelevant at our row count), and **single home region** with no snapshot-to-another-region story.

## 3. The decisive arithmetic: this workload *is* idle

Oracle's test is a **95th-percentile** reading over seven days. That means the reported value is above the 20% threshold only if the
instance is busy for **more than 5% of the week**. Our control plane's actual work per episode:

| Activity | Minutes |
| :--- | :---: |
| Resumable upload of a 1.7 GB master at ~20 Mbps | 11 |
| QC on the master (ffprobe, blackdetect, loudness) | 7 |
| Thumbnail renders (Playwright, 3 variants) | 3 |
| Cron, ETL, reports | 1 |
| **Per episode** | **≈22** |

| Cadence | Minutes a day | Duty cycle | p95 CPU |
| :--- | :---: | :---: | :---: |
| Launch, 1 episode/day | 22 | **1.53%** | 0% — below the 5% needed to move the percentile |
| Full cadence, 2.5 episodes/day | 55 | **3.82%** | 0% |
| Memory floor for the A1 test (12 GB × 20%) | — | 2.4 GB | our idle stack is 0.3–0.8 GB |

**So the instance is idle on all three axes, at every cadence in the plan.** It would be flagged inside seven days, and it would be
flagged *first* during the launch period — when the OAuth refresh token is new and the ledger has no second copy. That is the worst
possible failure timing, and it is not bad luck; it is what a batch control plane looks like to a platform trying to detect idle
hobby servers.

**Gaming it is not architecture.** A synthetic load loop could hold CPU above 20% to dodge the test. It would burn CPU to protect a
$15/month saving, violate the spirit of the offer, and still leave the account exposed to the 30-day idle-account clause and to the
next allowance reduction. Rejected.

## 4. So what is it actually good for?

Two jobs that survive being deleted, because the box is disposable in both:

| Use | Why it is safe | Value |
| :--- | :--- | :--- |
| **Second copy of the T1 record** — 20 GB object storage (S3-compatible), written by `rclone`/`restic`; the record is 2.4–9.7 GB at month 36, so it fits with room | the rule is *copies, not custody*: Oracle would hold a third copy of a record that also lives in R2 and in git. If the tenancy dies, nothing is lost | **$0.04–$0.15/month of storage cost** substituted, plus a genuinely independent failure domain for the thing `INF-09` needs |
| **Clean room for replay and the recovery drill** — an ARM box with no credentials, running `factory.replay` and the `INF-09` rebuild from R2 | a reclamation mid-drill costs a re-run, because the drill is reproducible by design. Being deleted is not a failure here, it is the point | proves the design is not secretly dependent on the primary host |
| **What it cannot host** | 20 GB of object storage against a **393 GB** media tier; no GPU; and the primary control plane (§3) | — |
| **Hot standby of the control plane** | a standby that is idle is a standby that gets reclaimed — the mechanism defeats the purpose | — |

## 5. The money

| Option | Monthly effect | Risk |
| :--- | :---: | :--- |
| Oracle as the **primary** control plane | **−$15/month of cost** = **0.10%** of month-12 revenue (`EARNINGS_MODEL.md`) | the only copy of the OAuth token, the ledger and the state machine sits on a reclaimable, no-SLA, single-region host whose allowance has already been halved once |
| Oracle as a **second copy + clean room** | **$0** — a few cents of storage | negligible; both workloads are reproducible |
| A synthetic load to defeat the idle test | $0 saved (still need the primary) | burning CPU to keep a free box alive, and still exposed to the account clause |

Fifteen dollars is **0.1% of the revenue at month 12** and **0.55% of the meter** after `COST_REVIEW.md`'s reductions. The exposure it
would buy is the entire credential set. This is the same trade as `COST_REVIEW.md` §3's rejected savings, one order of magnitude
larger: the cheapest-looking option in the stack is the one that risks everything, and the price of refusing it is a rounding error.

## 6. The rule this produces — `R22`

> **R22** — no single-copy state on a free tier. The control plane's state (SQLite), credentials (OAuth refresh token) and the licence
> ledger live on a paid host with a support relationship. A free tier may hold a **copy** — of the T1 record, of the database backup,
> of a reproducible build — but never the only copy, and never a credential that cannot be rotated in a minute.

This is the general form of the Oracle finding, and it applies to every free host that will follow it: the question is never "is it
fast enough" but "what happens if it disappears at 3 a.m. on a Sunday".

## 7. What this changes in the plan

Nothing, and that is the finding. The plan's control plane stays on Hetzner at $15/month of cost; the worker stays metered; the media
tier stays on R2. Two additions are free and worth taking:

1. **`restic` + `rclone` already appear in `OSS_REVIEW.md` §4** — point one of their two repositories at Oracle's 20 GB bucket, so the
   T1 record has a third copy in a third failure domain at $0.
2. **`INF-09`'s drill gets a second venue**: run it once on Hetzner and once in the Oracle clean room, with no credentials present.
   That is a stronger proof of reproducibility than running it twice on the same box, and it is what "clean environment" in
   `IMPLEMENTATION_READINESS.md` §11.1 was always asking for.

Everything else about Oracle is a discount on a service you cannot afford to depend on.
