# Open source: what is already free, what is not, and what "free" costs

> **The short answer.** The stack is already almost entirely open source — the storage, the database, the renderer, the voice, the
> alignment, the thumbnails, the data and the orchestration all are. **The only paid line that open source can still touch is the
> model API**, and $1.35–$1.80/month of cost is safely replaceable at 30 episodes. Self-hosting the *script* model is technically
> possible and even cheaper in dollars, and it is still the wrong trade at launch, for a reason this document prices.
>
> `scripts/check_oss.py` re-derives every figure and every licence claim below.

## 1. What is already open source (and what it already saved)

| Layer | Tool | Licence | Paid alternative it replaced | Already banked |
| :--- | :--- | :--- | :--- | :--- |
| Voice synthesis | MeloTTS / Kokoro-82M | MIT / Apache-2.0 | Azure Neural TTS ≈ $5.20/month of cost at 30 episodes | yes — `COST_OPTIMIZATION.md` §5 |
| Forced alignment | WhisperX / faster-whisper | BSD-2 / MIT | a paid ASR alignment API | yes |
| ASR number check | Whisper (local) | MIT | paid speech-to-text (`AUD-06`) | yes |
| Rendering | FFmpeg + NVENC, ManimGL / ModernGL | LGPL-2.1+ / MIT | a hosted render service | yes |
| Thumbnails | Playwright + Chromium | Apache-2.0 / BSD-3 | a design tool seat | yes |
| Warehouse | SQLite | public domain | Postgres/managed DB $15–25/month of cost | yes — `SYSTEM_DESIGN.md` A3 |
| Queue | the stage table itself | public domain (SQLite) | Redis/SQS $10–20/month of cost | yes — `SYSTEM_DESIGN.md` A4 |
| Data | World Bank, FRED, OECD, OWID, DBnomics, IMF | CC-BY-4.0 / free tier | a paid economic data vendor | yes |
| Orchestration | Python + cron | PSF-2.0 | a managed workflow engine | yes |
| Backup tooling | **restic + rclone** | BSD-2 / MIT | a paid backup service | **new — adopt** (§4) |
| Fonts | Inter, JetBrains Mono | OFL-1.1 | a font licence | yes |
| Geo data | Natural Earth | public domain | a commercial boundary set | yes |
| Publish target | YouTube Data API + OAuth | platform terms (free quota) | — | yes |

The paid stack after `COST_REVIEW.md` is $21.79–$27.32/month of cost: a control plane, a metered GPU, tiered object storage, and the
model API. **Only the last of those four has an open-source substitute left.**

## 2. The one line left: the model API

$9.00/month of cost at 30 episodes, $22.50 at 75 (the line that `COST_REVIEW.md` §4 shows breaching its own budget). Its spend splits
like this — **an allocation assumption, not a measurement**, which is why it is written down rather than relied on:

| Call class | Share of the model line | At 30 episodes | At 75 episodes | Open-source candidate | Quality risk |
| :--- | :---: | :---: | :---: | :--- | :--- |
| Script + text fact-audit | 65% | $5.85/month of cost | $14.62/month of cost | 32B class, self-hosted | **high** — this is the product |
| de/fr/ja metadata and titles (the revenue set) | 20% | $1.80/month of cost | $4.50/month of cost | 8B class, self-hosted | medium — measurable per locale |
| es-419/pt-BR/hi captions (reach set) | 15% | $1.35/month of cost | $3.38/month of cost | 8B class, self-hosted | **low** — reach, not revenue |

**Recommendation: move the reach set to a local 8B model on the GPU worker that is already rented, and leave the other two classes
alone for now.**

- The saving is **$1.35/month of cost at 30 episodes, $3.38 at 75** — small in dollars, and free at the margin because the worker is
  up for 30–50 minutes a day anyway and the extra inference is seconds.
- It also removes a network dependency from the publish path and keeps captions off a third-party quota.
- The de/fr/ja set stays on the frontier model until `ANA-04` measures per-locale CTR. If the local model holds up there, the saving
  rises to **$3.15/month of cost at 30 episodes and $7.87 at 75** — still small, and worth taking only on evidence.

## 3. Self-hosting the script model: the trade, priced

This is the tempting one — it is 65% of the line — so it gets the full arithmetic.

| Model class | Weights at 4-bit | Fits a 24 GB 4090? | Time per episode (10k in / 3.5k out) | Cost at this volume |
| :--- | :---: | :---: | :---: | :--- |
| 70B dense | 35–40 GB | **no** — needs ≥48 GB of VRAM | ≈2.4 min | **$1.82–$2.42/month of cost** on an A100 80 GB at $1.50–2.00/h |
| 32B dense | 18–20 GB | yes, at ≈8k context | ≈3.2 min | **$0.64/month of cost** marginal, on the already-rented 4090 |

Both are *cheaper in dollars* than the $5.85/month of cost the frontier model costs for this class. **And both are still the wrong call
at launch, for a reason that is not cost:**

1. **The fact gate protects correctness, not quality.** `SCR-03` catches a fabricated number; nothing catches prose that is correct
   and boring. Retention — which is what `v` actually is — would pay the bill for a worse script.
2. **The RPM band is an editorial claim.** `BASELINE.md` §8 finding 3 is the whole tension: $10.50 of ad-side RPM is bought with
   editorial quality, not with volume. Saving $5/month by degrading the one input that produces it is the worst trade in the project
   (`COST_REVIEW.md` §3 says the same thing about the API tier).
3. **The failure is silent and slow.** A weaker script does not fail a test; it shows up as 20% lower `v` at month 4, after 90
   episodes are already published.

**So: measure it, do not assume it.** The cheap experiment is ten paired episodes at `VAL-01` + 10 — same DataBrief, two scripts, blind
review by the operator, then let the cohort retention decide (`R5`, `R6`). Until that evidence exists, the frontier model stays.
That is not conservatism; it is refusing to spend the product's quality on a $5 line when `R21` says the next $50 should buy views.

## 4. Open-source storage is *more* expensive here

The obvious substitution — self-host MinIO on the server you already pay for — loses on the arithmetic:

| Option | Storage for the 90-day media tier at 75 episodes | Cost |
| :--- | :---: | :---: |
| Cloudflare R2 (current) | 393 GB | **$5.89/month of storage cost**, egress free |
| MinIO on a Hetzner volume | 393 GB | **$18.86/month of storage cost** at $0.048/GB, plus the operational surface |
| MinIO on the control plane's NVMe | 393 GB | does not fit — the CPX31 has 160 GB total |

Open source that saves money has to beat the *provider's* price, not merely avoid a licence. Here it is **$12.97/month of storage cost
more expensive** and adds a service to secure.

**What does pay off, at zero cost:** `restic` (BSD-2) with `rclone` (MIT) for the T1 record and the SQLite backup — encrypted,
deduplicated and append-only, which is what `INF-07`'s restore test and `INF-09`'s drill actually need. The T1 record is 1–4 MB per
episode, so the bill for it does not move; the *recoverability* does.

## 5. Licence hygiene: the place where "free" gets expensive

This is the risk a cost review usually misses. All of these are free to *use*, and one of them is not free to *distribute*:

| Asset | Licence | Constraint that matters |
| :--- | :--- | :--- |
| FFmpeg | LGPL-2.1+ (or GPL if built with `--enable-gpl`) | fine for internal rendering; **do not redistribute the binary** you build |
| NVENC | proprietary driver runtime | free at runtime, cannot be bundled |
| Inter / JetBrains Mono | OFL-1.1 | embedding in video is fine; do not redistribute the font files as fonts |
| Natural Earth | public domain | no attribution required, attribution still cheap |
| MeloTTS MIT / Kokoro Apache-2.0 | permissive | check the **individual voice model** licence, not just the repo |
| Whisper weights | MIT | fine |
| Music and SFX | must be CC0 or owned outright | a "royalty-free" platform licence that forbids Content ID claims is **not** usable |

**Every row above belongs in `CMP-06`'s licence ledger**, with the retrieval date, and publish blocks on a missing row. A licence
problem is the one cost in this document that has no ceiling.

## 6. What not to self-host, even though it is free

| Tempting | Why not at this scale |
| :--- | :--- |
| Prometheus + Grafana | another service, another port, no on-call. The run report plus SQLite queries cover 30 episodes a month (`SYSTEM_DESIGN.md` §12) |
| A self-hosted CI runner | GitHub Actions' free tier runs the fixture suite; a runner is a machine to patch |
| Vault / a secret manager service | typed settings validation at startup (`INF-03`) plus environment variables is the right size for one operator |
| A message broker (RabbitMQ/NATS) | the stage table is the queue (`SYSTEM_DESIGN.md` A4) |
| A local vector database | the topic queue is a table with a score, not a semantic search problem |
| A local 70B model for everything | §3: more VRAM than the worker has, and worse prose |

"Open source" and "no operational cost" are different claims. Five of the six rows above are free of licence fees and expensive in
attention, and attention is the binding constraint (`BASELINE.md` §8, finding 2).

## 7. Net effect

| Item | Effect |
| :--- | :--- |
| Reach-language captions → local 8B | −$1.35/month of cost at 30 episodes, −$3.38 at 75 |
| de/fr/ja → local, *if* `ANA-04` supports it | −$1.80/month of cost at 30 episodes, −$4.50 at 75 (on evidence only) |
| restic + rclone for backup | $0, and it is what makes `INF-09`'s drill real |
| MinIO / local storage | **+$12.97/month of storage cost** — rejected |
| Self-hosted script model | −$5.21/month of cost, and a quality bet the product cannot afford yet |
| Monitoring / CI / Vault / broker | $0 saved, attention spent — rejected |
| Licence ledger | $0, and it prevents the only unbounded cost in the file |

**After the reach-language move the meter is $20.44–$25.97/month of cost** at 30 episodes. That is the floor of this design: 4.5
contributing lines, of which three are infra the app cannot run without and one — the model API — is buying the product.

**The conclusion is uncomfortable and worth stating plainly.** Open source has already done its job here: it is why a documentary
factory costs $25/month instead of $2,500. The remaining paid line is not a technology choice, it is an editorial one, and the next
round of savings is not in licences — it is in **whether the videos are worth watching**, which is the only line that can move `v`,
and which no substitution can buy.
