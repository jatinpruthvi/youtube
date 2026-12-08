# What must be true before the architecture is final

> **The short answer.** Three things block a *final* architecture, and only one of them is a document.
>
> 1. **The OAuth credential is not durable yet.** A Google client whose consent screen sits in `Testing` is issued a refresh token that
>    **expires in seven days**. Every document in this repo assumes the token lives on the control plane indefinitely (`A7`, `R22`).
>    That assumption is false until the app is published, and it fails *weekly*, silently, on the one credential that cannot be
>    re-derived.
> 2. **One number has never been measured**: the GPU worker's real dollars per hour and cold-start minutes. `D-13`'s metered claim is
>    built on a list price.
> 3. **The eleven boundary contracts exist only as prose.** Architecture is final when its boundaries are versioned artifacts that a
>    test can fail, not when its prose stops changing (`D-08`).
>
> Two candidates are **not** blockers, and one of them was on my list this morning: uploads are no longer locked to private for
> unverified API projects (reversed **2 Nov 2026**), and the upload quota is now **1 call from a 100/day bucket** rather than 1,600
> units. Both beliefs were still current in most write-ups. Correcting them (§4) removed a phantom blocker and turned the publish path's
> real limit into a derived number (§5) — the quota is **3,050 units per episode against 10,000/day**, which is 76% used at the plan's
> own cadence.

## 1. What "final" means here

Not "no more edits". Final means five things are true simultaneously, and four of them are checkable:

| # | Condition | Checkable by |
| :---: | :--- | :--- |
| 1 | every boundary is a versioned schema in `contracts/`, not a paragraph | a schema fixture test (`INF-06`) |
| 2 | the credential path is durable without human intervention | a startup assertion on `refresh_token_expires_in` + a canary |
| 3 | every external limit is a derived number with a headroom figure | `scripts/check_gate.py` (§5) |
| 4 | the deployment ledger and the topology each have exactly one home | `scripts/check_arch.py` (round 11) |
| 5 | one episode has run end-to-end at the launch preset | `VAL-01` |

Condition 5 is why no document can declare the architecture final on its own: `D-02` says the first episode uses the real factory, so the
first episode *is* the acceptance test. Everything above it is a gate that must be closed **before** the expensive build, not after.

## 2. The gate

| Gate | Question | Status | Blocks |
| :---: | :--- | :--- | :--- |
| **G1** | is the YouTube credential durable? | **OPEN — one console action, design settled** (`OAUTH_DESIGN.md`, `D-22`) | any unattended publish (`PUB-01`) |
| **G2** | are unverified-project uploads locked to private? | **CLOSED — belief was stale** | nothing; it never did |
| **G3** | how many episodes will the publish quota carry? | **CLOSED — derived** (§5) | an 8th caption language, or a retry loop |
| **G4** | what does a GPU hour actually cost? | **OPEN — needs one provisioning run** | `D-13`, the meter, `L3` |
| **G5** | are the contracts frozen as schemas? | **CLOSED — specification frozen** (`ARCHITECTURE_FREEZE.md`); enforcement is `INF-06` | `REN-01`, `SCR-01`, `ORC-01` |
| **G6** | do the remaining cost lines point at the ledger? | **CLOSED** (§8) | nothing |
| **G7** | when do we move to Postgres? | **DEFERRED — by design** | nothing (§9) |

## 3. G1 — the credential expires weekly, and nothing notices

Google's own documentation is unambiguous: *"A Google Cloud Platform project with an OAuth consent screen configured for an external
user type and a publishing status of 'Testing' is issued a refresh token expiring in 7 days"* (`developers.google.com/identity/protocols/oauth2`,
updated 2026-11-19), and the audience help page adds that a test user's authorization *"will expire seven days from the time of
consent"*, refresh token included.

Read against this architecture, that is not a footnote. `A7` puts the refresh token on the control plane precisely because it must never
be on the worker; `R22` forbids it being the only copy on disposable hardware. Both rules assume the token **persists**. In `Testing`
status it persists for a week, then fails at upload time — and the failure looks like an auth error, not like an expiry, because nobody
wrote down that there was an expiry.

| Reading | Value |
| :--- | :---: |
| Refresh-token lifetime in `Testing` status | **7 days** |
| Uploads lost before the operator notices | 1–2 (a 403 at `videos.insert`) |
| Detectable before it fires? | **yes** — the token response carries `refresh_token_expires_in: 604800` |
| Canary threshold | alert at **5 days** of token age, fail the startup assertion at any expiry field |

**Fix, and it is an account action, not code.** The **user type** determines the token's life, and verification is a *separate*
question from publishing: choose **`Personal`** when the project is created — it is exempt from the 7-day expiry *and* from the
verification warning, and it cannot be entered later, so the choice exists exactly once. If an `External` project already exists,
publish it to `In production` (unverified is fine for one operator, but the button needs a homepage and a privacy-policy URL). Either
way: mint fresh, assert that `refresh_token_expires_in` is **absent**, canary daily, and never re-consent from code. The full
procedure, the failure taxonomy and the recovery are in [`OAUTH_DESIGN.md`](OAUTH_DESIGN.md) (`D-22`, `R25`).

**Rejected.** A cron job that re-authorises weekly by hand. It converts a defect into a standing obligation on the operator, and the
first week he is ill, the channel misses its slot — the exact failure `R21` is meant to price, one layer down.

## 4. G2 — the blocker that isn't: unverified uploads are no longer private

The widely-repeated claim is that uploads from an unverified API project are locked to private until an API compliance audit passes.
That was true from **28 July 2020**. Google reversed it on **2 November 2026**: the current `videos.insert` reference states that
*"videos uploaded from unverified API projects are not restricted to private viewing mode"*, and the revision history records the
reversal. The audit is now needed only for **quota above the default**.

Recording this here is the point. It is the same class of error as the Oracle 4 OCPU/24 GB figure: a true statement about 2020–2025
that would have added a blocker — a verification project, weeks of waiting, a demo video — to the critical path of a launch that does
not need one. **Do not add this blocker.** What *is* real is the consent-screen warning (an unverified app shows one) and the
100-test-user cap, neither of which applies to a single-operator channel.

## 5. G3 — the publish quota, derived

The 2026 rule is three buckets, not one: **100 `videos.insert` calls a day**, **100 `search.list` calls a day**, and **10,000 units a
day** shared by everything else, resetting at **midnight Pacific**. An upload is 1 call from the upload bucket; the metadata work
around it is what costs.

| Call | Units | Per episode | Why |
| :--- | :---: | :---: | :--- |
| `videos.insert` | 1 (upload bucket) | 1 call | the upload itself |
| `captions.insert` × 7 | 400 each | **2,800** | `en`, `de`, `fr`, `ja` + `es-419`, `pt-BR`, `hi` (`D-05`); `captions.update` after a fix is **450** |
| `thumbnails.set` × 3 | 50 each | 150 | the three A/B variants are set sequentially |
| `playlistItems.insert` | 50 | 50 | series ordering |
| `videos.update` | 50 | 50 | localized title/description (`localizations`) |
| **Total, general bucket** | — | **3,050** | of a 10,000/day allowance |

| Reading | Value |
| :--- | :---: |
| Episodes per day before the general bucket empties | **3.27** (`10,000 / 3,050`) |
| Plan cadence at 75 episodes/month | **2.5/day** → **76%** of the bucket |
| Headroom | **0.77 episodes/day** — an eighth caption language (400) or a retry storm eats it |
| Upload bucket headroom | 100/day against 2.5 → 40×; the upload is not the constraint, the metadata is |
| Quota day | **midnight Pacific**, not UTC — `A9` pins `TZ=UTC`, so the counter must key on the Pacific date |

That 76% is the number that matters: the publish path is **not** quota-constrained at the plan's cadence, but it is close enough that
a retry loop or one more language breaks it, and the failure mode is a 403 that looks like a bug. `R24` pre-registers the behaviour.

## 6. G4 — the one number nobody has measured

`D-13` moved the GPU from a $35 reservation to a metered line, and every cost figure since — $2.18–$3.91 at 30 episodes, $0.40 per
GPU-hour, the `L3` batching lever — is a **list price** times an **assumed** hour count. Neither has been observed. A single
provisioning run closes both, and it is the cheapest measurement in the plan:

| To measure | How | Feeds |
| :--- | :--- | :--- |
| cold-start minutes (image pull, CUDA init, model load) | timestamp the run from request to first rendered frame | `L3` ($0.60–$1.00/month of cost), the 2 h/day window |
| dollars per GPU-hour, all-in | the provider's invoice line for that run, not the headline rate | `D-13`, the meter, every `$/episode` figure |
| reliability | does the same provider deliver a 4090 twice in a row | the "no fallback topology" decision (`D-21`) |

Until this exists, the honest label on every GPU cost in the repo is **assumed**, and `BASELINE.md` should read that way — it currently
does, which is why this is a gate and not a defect.

## 7. G5 — freezing the boundaries

The architecture is final when its boundaries are artifacts. `SYSTEM_DESIGN.md` §4 names eleven typed contracts; `D-08` says they land
before the first template, because a `RenderSpec` change after eight templates exist costs eight rewrites. The gate is therefore
mechanical: `contracts/` holds a versioned model per boundary, a fixture per model, and `INF-06` fails when a dependency rule is broken.
No new decision is needed — this is the existing decision, waiting to be executed.

## 8. G6 — the reconciliations closed today

| Item | Was | Now |
| :--- | :--- | :--- |
| `SPRINT_30_DAYS.md` operating-spend gate | "≤ **$100–$115/month**" as an operating band | points at the ledger; the envelope is $100/month of cost and the meter is $21.79–$27.32 (`COST_REVIEW.md` §5) |
| publish-path quota | unstated anywhere | derived in §5 and asserted by `check_gate.py` |
| quota accounting day | implicit UTC (`A9`) | midnight Pacific, stated, so the counter cannot reset at the wrong time |

## 9. G7 — deliberately deferred

The SQLite → Postgres trigger stays undefined until a measurement exists (`ARCHITECTURE_AUDIT.md` §4). Deferring it is not a gap in the
gate: a threshold invented now would be the twelfth undrived rule, and there is no reading to derive it from.

## 10. Verdict — the order

1. **G1 before any publish code is written.** It is one console action and one assertion, and it decides whether `PUB-01` can be
   unattended at all.
2. **G4 at `INF-01`, before the first episode**, because it re-prices the only line that scales with cadence.
3. **G5 is the freeze.** When the contracts are schemas, the architecture is final and the build starts (`IMPLEMENTATION_READINESS.md`).
4. **G2 and G3 are recorded so that nobody re-adds a blocker that Google removed in 2026** — and so the publish path's real ceiling is
   a number in a checker rather than a worry in a review.
