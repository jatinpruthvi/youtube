# Per-item PPM review - all 69 tracker items

> **Revision note.** The original review covered the 51 items that existed when it was written. `DECISIONS.md` D-04 added five
> (`VAL-01`, `DAT-09`, `SHR-01`, `ANC-01`, `CMP-05`), reviewed in their own rows and in **section 9**; `DECISIONS.md` D-10 later added
> three more (`TOP-04`, `PUB-04`, `ANA-05`), reviewed in section 10, D-12 added `REN-10`, D-14/D-15 added `AUD-06` and `ANA-06`, and
> D-19 added the seven readiness controls `INF-06`-`INF-09`, `ORC-03`, `CMP-06` and `ANA-07`, reviewed in section 11. The
> group arithmetic in sections 2-5 is left exactly as derived for the twelve-item package, because none of the five changes a
> group total: three are $0 levers and two open a new group (G8) that was never additive to the twelve.

Mission question: *would improving, accelerating or resequencing this item increase PPM, and by how much per month?*
Answer for every item in `tracker/items.json`, in tracker order, with the arithmetic shown.

> **This document reviews only. No item has been started, resequenced, or edited, and `tracker/items.json` is untouched.**

## 0. Which inputs are measured, and which are assumed

**This repository contains no measured performance data.** `src/` does not exist, so no pipeline has run; all 69 tracker items
are `todo`, so no episode has been produced, nothing has been uploaded, and no revenue or analytics row exists anywhere in the
repo. There is no YouTube Studio export, no CTR log, no RPM history and no invoice in this repository.

So the honest position is: **the revenue side is entirely assumed; the only hard facts are zero episodes and zero earnings.**

| Input | Value used | Status | Where it comes from | Plausible range |
|---|---|---|---|---|
| Published episodes | 0 | **MEASURED** | tracker: no publish-stage item is `done` | 0 |
| Revenue earned to date | $0 | **MEASURED** | no channel exists (`CMP-01` todo) | $0 |
| Library size | 900 videos | ASSUMED | `01-ai-data-documentary-branches.md`, Month 13-16 projection row | 360 - 1,500 |
| Views per video per day | **40 / 61 / 94** (low / likely / high) | ASSUMED | branches projection rows: 61 at Month 13-16 (55,000 / 900), 94 at Month 25-28 (170,000 / 1,800); 40 is this review's floor | 40 - 94 |
| RPM | $7 | ASSUMED | ARCHITECTURE sec.6: $8-16 RPM, $10 baseline | $5 - $16 |
| Monthly cost | $85 | ASSUMED (list prices, not an invoice) | `COST_REVIEW.md` §1 — the pre-`L1`, pre-`D-13` list-price total; kept at the high end deliberately | $64 - $100 |
| US share of revenue | 40% | ASSUMED | not stated anywhere in the repo | 25% - 55% |
| FB In-Stream lift | +15% | ASSUMED | ARCHITECTURE sec.6: "+15% to +30%" | +15% - +30% |
| Non-EN RPM | **per-market index** of English RPM (sec.0.1) | ASSUMED | external country-RPM estimates; the repo measures none | `de` 0.65 down to `hi` 0.12 |

**The base now carries the range the plan itself states** instead of a single figure below it. 61 views per video per day is the
plan's own Month 13-16 projection rate; 94 is its Month 25-28 rate; 40 is kept as the floor. Nothing above multiplies two guesses
together, and each input carries its own range.

### 0.1 Non-English RPM is a per-market index, not a scalar

A single "non-English RPM" hides the only thing that decides localization order: a German view and a Hindi view are not the same
inventory. Each market is priced as an **index of the English RPM** this review already uses ($7), taken from published
country-RPM estimates rather than measured here - the index is an assumption in the same sense as every other row in sec.0, and
the `At $7 RPM` column is the one the arithmetic below actually uses.

| Market | Role | Index vs English RPM | At $7 RPM | At the $10.50 baseline |
|---|---|---|---|---|
| `de` | revenue set | 0.65 | $4.55 | $6.83 |
| `fr` | revenue set | 0.50 | $3.50 | $5.25 |
| `ja` | revenue set | 0.45 | $3.15 | $4.73 |
| `es-419` | captions only (reach) | 0.30 | $2.10 | $3.15 |
| `pt-BR` | captions only (reach) | 0.20 | $1.40 | $2.10 |
| `hi` | captions only (reach) | 0.12 | $0.84 | $1.26 |
| `ar` | dropped | ~0.20 | ~$1.40 | ~$2.10 |

**The decision `PUB-02` and `ANA-04` are priced against:** metadata and SRTs ship for **`de`, `fr`, `ja`** - the revenue set;
**`es-419`, `pt-BR` and `hi` get captions only**, are labelled reach, and carry no revenue claim; **`ar` is dropped**, because an
index level with `pt-BR` does not pay for right-to-left captions in a Modern Standard Arabic register, and no traffic estimate in
this repository justifies that cost. The list is configuration (`config/languages.json`), not code: adding a market is a data edit
plus a margin test, not a release.

**Revenue-set blend:** equal weight across the three markets, (0.65 + 0.50 + 0.45) / 3 = **0.53**, i.e. **$3.73 per 1,000** at
the $7 English RPM of this review, or $5.60 at the repo's $10.50 baseline. The equal weighting is itself an assumption - nothing
here measures how localized views split between the three, and the blend only moves between $3.15 (all `ja`) and $4.55 (all `de`).

**What the index changes, and what it does not.** It is not a claim that de/fr/ja views are worth $3.73; it says which market to
buy first. The break-even is the useful part: a `de` view is worth 1.4x an `es-419` view (4.55 / 2.10) and 2.4x a `hi` view
(4.55 / 0.84), so a reach market has to out-deliver the revenue set by that multiple before it is worth a dub minute. Captions
cost almost nothing to ship, which is why the reach markets keep them.

### Cost line, derived from the plan's own table

```
fixed      = CPX41 $27 + R2 ~$2                       = $29/month
variable   = (GPU $20-35 + LLM $10 + voice $5) / 30    = $1.17-1.67 per episode
itemised   = $29 + 30 x $1.17 ... 30 x $1.67           = $64 - $79/month
plan total =                                              ~$85 - $100/month
used here  = $85 (the plan's own low end, above the itemised total, so it cannot flatter the result)
```

Cost sensitivity is trivial: +/-$20/month of infra moves PPM by +/-$20, which is under 0.3% at every base.

## Three bases, because the per-video rate is the one input nobody has measured

| | Base L | Base M (likely) | Base H |
|---|---|---|---|
| Views per video per day | 40 | **61** | 94 |
| Source | this review's floor | plan Month 13-16 row | plan Month 25-28 row |
| Views/month | 1,080,000 | 1,647,000 | 2,538,000 |
| Revenue/month at $7 RPM | $7,560 | $11,529 | $17,766 |
| Cost/month | -$85 | -$85 | -$85 |
| **Base PPM** | **$7,475** | **$11,444** | **$17,681** |
| Base PPM per day | $249 | $381 | $589 |

Base A - the measured state - is still **$0/month**: 0 videos, 0 views, 0 revenue, and -$29/month if the control plane is already
running. Every figure below is a percentage of revenue, so the percentages transfer to whatever base materialises; at Base A they
are all $0. That is why the ranking by $/hour is the durable finding and the totals are conditional.

### Derived units (one per base)

```
1% of views     = 10,800 / 16,470 / 25,380 views/mo = $75.60 / $115.29 / $177.66 per month
one video-month = 8.4 / 12.81 / 19.74 dollars per video per month
```

**Three kinds of improvement, kept separate:** **(a)** raises views or RPM, so it is counted. **(b)** lowers cost per episode,
counted but small. **(c)** only lowers loss risk or saves labour, so it is **$0/month until a failure actually happens** and is
never added to the total. **(g)** is a gate: it unlocks revenue the base already assumes.

## 1. Item-by-item review

Every dollar figure in this section is written **at 40 / 61 / 94 views per video per day**. `Group` points at section 2: items in
the same group move the same variable and **cannot be added to each other**.

### T01 - Infrastructure, Compute & Cost Guardrails

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `INF-01` | Provision Hetzner CPX41 control plane + on-demand RTX 4090 worker withi... <sub>2h - P0</sub> | b | C | Negligible | GPU window 3h to 2h/day = 30h x $0.40/h (plan: 60h/mo for $20-35) = **+$12** at every base (cost down) | No - $6/h |
| `INF-02` | Install Python 3.11+, CUDA Toolkit, FFmpeg with NVENC (hevc_nvenc/h264_... <sub>2h - P0</sub> | c | - | No impact | $0 - setup labour; enables every later item | No - $0/mo |
| `INF-03` | Initialize Python project skeleton, pyproject.toml, .env secrets templa... <sub>1.5h - P0</sub> | c | - | No impact | $0 - repo skeleton | No - $0/mo |
| `INF-04` | Configure Cloudflare R2 (or Backblaze B2) archive sync & NVMe auto-prun... <sub>1.5h - P1</sub> | b | C | Negligible | R2 archive ~$2/mo replaces NVMe growth = **+$2** at every base | No - $1.33/h |
| `INF-05` | Set up API spend guardrails & monthly cost telemetry (Claude API + GPU... <sub>1h - P1</sub> | c | - | No impact | $0 - caps a $13-100/mo runaway; counted only when it fires | No - $0/mo |

### T02 - Fact-Grounded Economic Data Layer (SQLite + FastMCP)

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `DAT-01` | Design SQLite warehouse schema (data/schema.sql: dim_countries, fact_ob... <sub>2.5h - P0</sub> | c | - | No impact | $0 - schema is a precondition for DAT-02..08 | No - $0/mo |
| `DAT-02` | Build World Bank API v2 connector with pagination, retry backoff, and i... <sub>3h - P0</sub> | c | - | No impact | $0 direct - grounding protects revenue rather than raising it | No - $0/mo |
| `DAT-03` | Build FRED API connector for US/global macro, CPI, wages, housing, and... <sub>2.5h - P0</sub> | c | - | No impact | $0 direct - same mechanism, US coverage only | No - $0/mo |
| `DAT-04` | Build OECD SDMX API connector for Tier-1 average wages, tax wedge, and... <sub>3h - P0</sub> | c | U | Not quantifiable | Unknown - needs: % of the 30-video slate passing a 40-country, 5-year data gate with vs without OECD | Maybe - after the data audit |
| `DAT-05` | Build DBnomics, UN Data, IMF and Our World in Data (OWID) secondary con... <sub>2.5h - P1</sub> | c | U | Not quantifiable | Unknown - needs: same gate metric, per provider (DBnomics, UN, IMF, OWID) | Maybe - after the data audit |
| `DAT-06` | Build Data Normalizer (ISO-3 reconciliation, PPP vs Nominal tagging, mi... <sub>3h - P0</sub> | c | - | No impact | $0 - prevents ISO/unit mismatches (error risk) | No - $0/mo |
| `DAT-07` | Build Deterministic Statistical Analyzer & DataBrief JSON + Fact-ID Led... <sub>3.5h - P0</sub> | c | - | No impact | $0 - the fact ledger is the hallucination defence; a failure costs more than the base | No - $0/mo |
| `DAT-08` | Build FastMCP data-grounding server (get_indicator, rank_countries, get... <sub>3h - P0</sub> | c | - | No impact | $0 - saves ~5h/mo labour and ~$1.50/mo retry tokens (below the noise floor) | No - $0/mo |
| `DAT-09` | Build the record/replay HTTP fixture harness so every connector test runs... <sub>2h - P0</sub> | c | - | No impact | $0 - without it, 7 live providers make the offline-test rule unenforceable and CI silently becomes a network test | No - $0/mo, and it makes every later item's test claim real |

### T03 - Topic Intelligence & Editorial Queue

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `TOP-01` | Create Editorial Queue DB & seed initial 30-Video Launch Slate mapped t... <sub>2h - P0</sub> | c | - | No impact | $0 - queue is the container for TOP-02/03 | No - $0/mo |
| `TOP-02` | Build YouTube Autocomplete & Outlier Competitor Video Miner <sub>3h - P1</sub> | a | G2 | Moves PPM | +5% median views = 5% x ($7,560 / $11,529 / $17,766) = **+$378 / $576 / $888** - same view pool as TOP-03, see G2 | Yes - $192/h |
| `TOP-03` | Implement automated Topic Scorer (Tier-1 demand, CPM weight, data compl... <sub>2h - P1</sub> | a | G2 | Moves PPM | +5% median views = 5% x ($7,560 / $11,529 / $17,766) = **+$378 / $576 / $888** - G2 leader | Yes - $288/h |

### T04 - Claude Narrative Script & Fact-Audit Engine

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `SCR-01` | Define Pydantic SceneGraph JSON Schema (acts, scenes, visual templates,... <sub>3h - P0</sub> | c | - | No impact | $0 - schema precondition for SCR-02..04 | No - $0/mo |
| `SCR-02` | Engineer versioned front-tier-model prompts with prompt caching and a re... <sub>4h - P0</sub> | b | C | Negligible | prompt caching cuts a script from $0.30 to $0.15 of cost x 30 = **+$2** at every base (plan: >=70% input-token savings) | No - $0.50/h |
| `SCR-03` | Build Zero-Hallucination Automated Fact-Audit Gate & targeted auto-repa... <sub>3h - P0</sub> | c | - | No impact | $0 - one ungrounded number risks a strike; counted only when it prevents that | No - $0/mo |
| `SCR-04` | Add Retention Pacing Linter (0-35s hook, open loops, pattern interrupts... <sub>2h - P1</sub> | a | G3 | Moves PPM | +4% views = 4% x ($7,560 / $11,529 / $17,766) = **+$302 / $461 / $711** - G3 leader | Yes - $230/h |

### T05 - Voiceover, Forced Alignment & Audio Mastering

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `AUD-01` | Deploy local GPU TTS (MeloTTS primary, Kokoro-82M alternate, Azure Neur... <sub>3h - P0</sub> | b | C | Negligible | local TTS removes the whole $5/mo Azure fallback line = **+$5** at every base | No - $1.67/h |
| `AUD-02` | Build Pronunciation Lexicon & SSML/Pause Preprocessor for countries, cu... <sub>1.5h - P0</sub> | a | U | Not quantifiable | Unknown - needs: AVD on 5 episodes with vs without the pronunciation lexicon | Maybe - after 5 episodes |
| `AUD-03` | Integrate WhisperX / stable-ts Forced Word-Level Alignment <sub>2.5h - P0</sub> | c | - | No impact | $0 - alignment enables captions/SRT export only | No - $0/mo |
| `AUD-04` | Curate royalty-free ambient documentary BGM stems & micro-SFX library w... <sub>2h - P0</sub> | c | - | No impact | $0 - licence manifest is strike insurance | No - $0/mo |
| `AUD-05` | Build FFmpeg Audio Mixer (sidechain BGM ducking, timestamped SFX inject... <sub>3h - P0</sub> | a | - | No impact | $0 - YouTube re-normalises loudness itself; -14 LUFS does not change RPM | No - $0/mo |
| `AUD-06` | Build the spoken-number back-check: ASR the TTS audio and diff the nume... <sub>2h - P0</sub> | c | - | Risk spine | $0 - it protects the claim the whole channel is built on; a wrong number spoken over a correct chart is unpriceable damage | Yes - $0/mo, and it is the only check that audits the artefact rather than the intermediate file |

### T06 - 4K 60FPS GPU Rendering & Visual Template Library

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `REN-01` | Establish 4K 60FPS Documentary Visual Design System (palette, typograph... <sub>3h - P0</sub> | c | - | No impact | $0 - design system is a quality precondition | No - $0/mo |
| `REN-02` | Build Core 4K60 Render Engine (atomic scene worker pool + static textur... <sub>4h - P0</sub> | b | G7 | Moves PPM | 3 vs 2 episodes/day = +30 videos/mo x one video-month ($8.40 / $12.81 / $19.74) = **+$252 / $384 / $592** (only if total views rise - see G7) | Yes - $96/h |
| `REN-03` | Implement Template 1: BarChartRace (interpolated rankings, flags, rolli... <sub>4h - P0</sub> | c | - | No impact | $0 - template is the delivery mechanism for TOP-01 topics | No - $0/mo |
| `REN-04` | Implement Template 2: WorldChoroplethMap (Natural Earth vectors, camera... <sub>4.5h - P0</sub> | c | - | No impact | $0 - same | No - $0/mo |
| `REN-05` | Implement Template 3: SpotlightCountryCard & Template 4: ChapterTitleCard <sub>3h - P0</sub> | c | - | No impact | $0 - same | No - $0/mo |
| `REN-06` | Implement Template 5: DualSplitComparison (e.g., Nominal vs PPP or Coun... <sub>3.5h - P0</sub> | c | - | No impact | $0 - same | No - $0/mo |
| `REN-07` | Implement Template 6: HistoricalLineRace & Template 7: AnimatedBubbleSc... <sub>4h - P1</sub> | a | U | Not quantifiable | Unknown - needs: CTR and AVD of the two new templates vs the bar-chart baseline over 10 videos | Maybe - after 10 videos |
| `REN-08` | Implement Template 8: DistributionHistogram + Pre-Baked 4K60 Ambient Mo... <sub>3h - P1</sub> | c | - | No impact | $0 - backgrounds are polish, not distribution | No - $0/mo |
| `REN-09` | Build Scene Concatenator, Master Audio-Video Muxer & YouTube 4K60 Expor... <sub>2.5h - P0</sub> | c | - | No impact | $0 - muxer/export is the last mile of REN-02 | No - $0/mo |
| `REN-10` | Add the 4K60 (3840x2160) preset to the render engine once the channel is... <sub>2h - P2</sub> | c | - | No impact | $0 - a preset, not a lever. It is 2.2x the pixels and bitrate of 1440p60 for a difference mobile cannot resolve, which is why D-12 defers it behind YPP | No - $0/mo, and it saves ~30h of T06 ahead of the Day-45 gate |
| `SHR-01` | Build the 60s Shorts hook extractor (climax clip, burned captions, long... <sub>2.5h - P1</sub> | a | G8 | Moves PPM (new group) | 400-1,000 long-form views x $10.50 RPM / 1000 = **+$4.20-$10.50 per episode**, earned once over the Short's life, not per day - priced in full in section 6 | Yes - $1.70-$4.20 per hour, but it is the cheapest new-surface experiment in the plan |

### T07 - Thumbnail Factory & A/B Packaging

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `THM-01` | Build Playwright HTML/SVG -> 1920x1080 PNG Thumbnail Factory (3 distinc... <sub>3h - P0</sub> | a | G1 | Moves PPM | CTR 3.0% to 3.6% = +20% x ($7,560 / $11,529 / $17,766) = **+$1,512 / $2,306 / $3,553** - G1 leader (quality, not the automation) | Yes - $769/h |
| `THM-02` | Add Mobile-Scale Legibility Preview (168x94px grid) & Contrast Ratio Ch... <sub>1.5h - P1</sub> | a | G1 | Moves PPM | +2% views from legibility = 2% x ($7,560 / $11,529 / $17,766) = **+$151 / $231 / $355** - inside G1, so it is G1's low bound | Yes - $154/h |

### T08 - Automated QA Gate & Mobile Approval Bot

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `QAG-01` | Build Automated QC Suite (ffprobe spec check, blackdetect, freezedetect... <sub>3h - P0</sub> | c | - | No impact | $0 - blocks a bad upload; failure costs one video-month, not a lever | No - $0/mo |
| `QAG-02` | Build Telegram (or Discord) Mobile Approval Bot with 30s hook clip, thu... <sub>2.5h - P0</sub> | c | - | No impact | $0 - saves ~2.5h/mo labour | No - $0/mo |

### T09 - Localization & Multi-Platform Publishing

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `PUB-01` | Configure Google Cloud OAuth & YouTube Data API v3 Resumable Uploader (... <sub>3h - P0</sub> | c | - | No impact | $0 - upload gate; without it revenue is exactly $0 | No - $0/mo |
| `PUB-02` | Build Automated Metadata & SRT Subtitle Localizer (German, French, Jap... <sub>3h - P0</sub> | a | G5 | Moves PPM | +5% views in the revenue set at the $3.73 blend (sec.0.1): 1,800 / 2,745 / 4,230 v/day x 30 / 1000 x $3.73 = **+$202 / $307 / $474** - G5 low bound | Yes - $102/h |
| `PUB-03` | Build Facebook In-Stream Cut Generator (3s visual hook + burned caption... <sub>3.5h - P1</sub> | a | G4 | Moves PPM, **now gated** | plan's FB floor +15% on rendered revenue = 15% x ($7,560 / $11,529 / $17,766) = **+$1,134 / $1,729 / $2,665** - but `DECISIONS.md` D-06 removes it from the base case until the Page is confirmed eligible | Yes - $494/h only after eligibility; $0/h before it |
| `ANC-01` | Build the ancillary revenue lane: per-episode dataset page, SVG exports and... <sub>3.5h - P1</sub> | a | G8 | Moves PPM (new group) | 22% of revenue = **$330-$440/day of revenue** at the $1,500-$2,000 goals - the only item that touches the line the plan leaves at 0% of the tracker, priced in full in section 6 | Yes - $95/h at the likely base, and it doubles as demonetisation insurance |

### T10 - Pipeline Orchestrator & Crash-Resumable DAG

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `VAL-01` | Produce and publish the first launch episode through the real end-to-end pipeline... <sub>6h - P0</sub> | g | - | **Gate** | $0 directly - it is the first normal production asset and supplies complete operating telemetry | Yes - required launch evidence |
| `ORC-01` | Build Resumable Episode DAG Orchestrator (SQLite state machine with sce... <sub>3.5h - P0</sub> | c | - | No impact | $0 - resumability saves rework, not revenue | No - $0/mo |
| `ORC-02` | Configure capacity-based batch scheduling... <sub>2h - P1</sub> | c | - | No impact | $0 - scheduling saves labour only when measured capacity is known | No - $0/mo until active |

### T11 - Compliance, Monetization & India Payout Setup

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `CMP-01` | Create Flagship YouTube Channel & Facebook Page (branding, banner, abou... <sub>2h - P0</sub> | g | - | No impact | $0 - the gate that makes any revenue possible (base assumes it passed) | No - gate, not a lever |
| `CMP-02` | Implement Anti-Demonetization Policy Checklist & Citation/License Audit... <sub>1.5h - P0</sub> | c | - | No impact | $0 - demonetisation insurance | No - $0/mo |
| `CMP-03` | Apply for YouTube Partner Program (1k subs + 4k watch hrs) & Facebook I... <sub>3h - P1</sub> | g | - | No impact | $0 - unlocks the existing revenue; not a delta | No - gate, not a lever |
| `CMP-04` | Complete India USD Payout & Tax Optimization (AdSense SWIFT, US Form W-... <sub>2h - P1</sub> | a | T | Moves PPM | W-8BEN 30% to 15% on 40% US-origin revenue (assumed, 25-55%) = 6% x ($7,560 / $11,529 / $17,766) = **+$454 / $692 / $1,066** | Yes - $346/h |
| `CMP-05` | Write the docs/compliance/W8BEN_CHECKLIST.md filing artifact that CMP-04... <sub>1.5h - P1</sub> | c | T | No impact on PPM | $0 of PPM - it is the artifact CMP-04 executes, and CMP-04's +$70/day is cash retained, a withholding line, not a revenue lever | Yes - $0/mo, but it is the difference between claiming and doing |

### T12 - Analytics Feedback Loop & Multi-Channel Scale

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `ANA-01` | Build YouTube Analytics & Revenue daily ETL into SQLite (CTR, AVD, RPM,... <sub>3h - P1</sub> | c | - | No impact | $0 alone - the meter that makes ANA-02, TOP-02/03 and SCR-04 measurable | No - $0/mo |
| `ANA-02` | Build Retention Drop-Off Diagnostic & RPM-per-Topic Feedback Loop <sub>3h - P1</sub> | a | G3 | Moves PPM | +4% views from the retention/RPM loop = **+$302 / $461 / $711** - inside G3, so it repeats SCR-04's claim | Yes - $154/h |
| `ANA-03` | Build Automated Annual Dataset Refresh Trigger ('2027/2028 Edition' re-... <sub>4h - P2</sub> | a | G6 | Moves PPM | refresh 100 of 900 at +60%: 2,400 / 3,660 / 5,640 extra v/day x 30 / 1000 x $7 = **+$504 / $769 / $1,184** | Yes - $192/h |
| `ANA-04` | Add Multi-Channel Config Isolation & Multi-Language Audio Dubbing (YouT... <sub>5h - P2</sub> | a | G5 | Moves PPM | +15% views at the same $3.73 revenue-set blend: 5,400 / 8,235 / 12,690 v/day x 30 / 1000 x $3.73 = **+$605 / $922 / $1,421** - G5 leader | Yes - $184/h |
| `ANA-06` | Build the monthly back-catalogue repackage pass (title + thumbnail ref... <sub>2h - P1</sub> | a | G1 | Moves PPM, **capped by G1's leader** | CTR applied to impressions that already exist, on videos that already exist: the only v lever with no production cost and no library dilution. Sized inside G1, so it cannot be added to `THM-01` | Yes - nothing per episode after the first pass |

## 2. Why these deltas cannot simply be added

An earlier draft collapsed the overlaps into a multiplier of x0.65. It was removed: nothing in this repository derives 0.65, and a
hand-picked constant applied to a sum of other hand-picked constants is the kind of number this review exists to remove. Each
priced item is assigned to the one variable it moves, and only groups are added to each other.

Rule inside a group: **low** = smallest single member claim; **likely** = largest (all land, but they buy the same variable, so the
largest wins); **high** = the sum (only if the members turn out to be genuinely additive). For a single-member group the high bound is
that lever's own upper case: 30% for FB (G4), 150 refreshed videos at +60% for G6, and no upside beyond the claim for G7.

### Group bounds at 40 views/video/day

| Group | Members and their claimed move | Low | Likely | High |
|---|---|---|---|---|
| **G1** Packaging / CTR | THM-01 +20%, THM-02 +2% | $151 | $1,512 | $1,663 |
| **G2** Topic selection | TOP-02 +5%, TOP-03 +5% | $378 | $378 | $756 |
| **G3** Retention / AVD | SCR-04 +4%, ANA-02 +4% | $302 | $302 | $604 |
| **G4** Separate platform inventory | PUB-03 +15% | $1,134 | $1,134 | $2,268 |
| **G5** Non-English audience | PUB-02 +5% at $3.73, ANA-04 +15% at the same blend | $202 | $605 | $807 |
| **G6** Library refresh | ANA-03, 100 videos at +60% | $147 | $504 | $756 |
| **G7** Production throughput | REN-02 +30 videos/mo | $0 | $252 | $252 |
| **T** Withholding | CMP-04 | $284 | $454 | $624 |
| **C** Cost lines | INF-01 $12, INF-04 $2, SCR-02 $2, AUD-01 $5 | $21 | $21 | $21 |

### Group bounds at 61 views/video/day

| Group | Members and their claimed move | Low | Likely | High |
|---|---|---|---|---|
| **G1** Packaging / CTR | THM-01 +20%, THM-02 +2% | $231 | $2,306 | $2,537 |
| **G2** Topic selection | TOP-02 +5%, TOP-03 +5% | $576 | $576 | $1,152 |
| **G3** Retention / AVD | SCR-04 +4%, ANA-02 +4% | $461 | $461 | $922 |
| **G4** Separate platform inventory | PUB-03 +15% | $1,729 | $1,729 | $3,459 |
| **G5** Non-English audience | PUB-02 +5% at $3.73, ANA-04 +15% at the same blend | $307 | $922 | $1,229 |
| **G6** Library refresh | ANA-03, 100 videos at +60% | $224 | $769 | $1,153 |
| **G7** Production throughput | REN-02 +30 videos/mo | $0 | $384 | $384 |
| **T** Withholding | CMP-04 | $432 | $692 | $951 |
| **C** Cost lines | INF-01 $12, INF-04 $2, SCR-02 $2, AUD-01 $5 | $21 | $21 | $21 |

### Group bounds at 94 views/video/day

| Group | Members and their claimed move | Low | Likely | High |
|---|---|---|---|---|
| **G1** Packaging / CTR | THM-01 +20%, THM-02 +2% | $355 | $3,553 | $3,908 |
| **G2** Topic selection | TOP-02 +5%, TOP-03 +5% | $888 | $888 | $1,776 |
| **G3** Retention / AVD | SCR-04 +4%, ANA-02 +4% | $711 | $711 | $1,422 |
| **G4** Separate platform inventory | PUB-03 +15% | $2,665 | $2,665 | $5,330 |
| **G5** Non-English audience | PUB-02 +5% at $3.73, ANA-04 +15% at the same blend | $474 | $1,421 | $1,895 |
| **G6** Library refresh | ANA-03, 100 videos at +60% | $345 | $1,184 | $1,777 |
| **G7** Production throughput | REN-02 +30 videos/mo | $0 | $592 | $592 |
| **T** Withholding | CMP-04 | $666 | $1,066 | $1,466 |
| **C** Cost lines | INF-01 $12, INF-04 $2, SCR-02 $2, AUD-01 $5 | $21 | $21 | $21 |

Two things follow, and both matter more than the totals:

* **Only one of `THM-01`/`THM-02`, one of `TOP-02`/`TOP-03` and one of `SCR-04`/`ANA-02` can be credited at a time.** They are not
  six levers. They are three levers with two names each. Building both is still correct engineering; forecasting both is not.
* **`REN-02` can legitimately be worth $0.** It buys 30 more videos per month, worth one video-month each only while views per video
  per day holds - and that is exactly the number that falls as a library grows. Its low bound is 0.

## 3. Reconciliation to one top line

### At 40 views/video/day (base $7,475/month)

| Line | Low | Likely | High |
|---|---|---|---|
| G1 Packaging | $151 | $1,512 | $1,663 |
| G2 Topic selection | $378 | $378 | $756 |
| G3 Retention | $302 | $302 | $604 |
| G4 Separate platform inventory | $1,134 | $1,134 | $2,268 |
| G5 Non-English audience | $202 | $605 | $807 |
| G6 Library refresh | $147 | $504 | $756 |
| G7 Production throughput | $0 | $252 | $252 |
| T Withholding | $284 | $454 | $624 |
| C Cost lines | $21 | $21 | $21 |
| **Sum of group gains** | **$2,619** | **$5,162** | **$7,750** |
| Base PPM | $7,475 | $7,475 | $7,475 |
| **Resulting PPM** | **$10,094** | **$12,637** | **$15,225** |
| Resulting $/day | $336 | $421 | $508 |

### At 61 views/video/day (base $11,444/month)

| Line | Low | Likely | High |
|---|---|---|---|
| G1 Packaging | $231 | $2,306 | $2,537 |
| G2 Topic selection | $576 | $576 | $1,152 |
| G3 Retention | $461 | $461 | $922 |
| G4 Separate platform inventory | $1,729 | $1,729 | $3,459 |
| G5 Non-English audience | $307 | $922 | $1,229 |
| G6 Library refresh | $224 | $769 | $1,153 |
| G7 Production throughput | $0 | $384 | $384 |
| T Withholding | $432 | $692 | $951 |
| C Cost lines | $21 | $21 | $21 |
| **Sum of group gains** | **$3,981** | **$7,860** | **$11,809** |
| Base PPM | $11,444 | $11,444 | $11,444 |
| **Resulting PPM** | **$15,425** | **$19,304** | **$23,253** |
| Resulting $/day | $514 | $643 | $775 |

### At 94 views/video/day (base $17,681/month)

| Line | Low | Likely | High |
|---|---|---|---|
| G1 Packaging | $355 | $3,553 | $3,908 |
| G2 Topic selection | $888 | $888 | $1,776 |
| G3 Retention | $711 | $711 | $1,422 |
| G4 Separate platform inventory | $2,665 | $2,665 | $5,330 |
| G5 Non-English audience | $474 | $1,421 | $1,895 |
| G6 Library refresh | $345 | $1,184 | $1,777 |
| G7 Production throughput | $0 | $592 | $592 |
| T Withholding | $666 | $1,066 | $1,466 |
| C Cost lines | $21 | $21 | $21 |
| **Sum of group gains** | **$6,125** | **$12,101** | **$18,187** |
| Base PPM | $17,681 | $17,681 | $17,681 |
| **Resulting PPM** | **$23,806** | **$29,782** | **$35,868** |
| Resulting $/day | $794 | $993 | $1,196 |

### The nine outcomes, side by side

| Base | Item case | Group gains | Resulting PPM | $/day | % of $1,500/day | % of $2,000/day |
|---|---|---|---|---|---|---|
| 40 views/video/day | low | $2,619 | **$10,094** | $336 | 22% | 17% |
| 40 views/video/day | likely | $5,162 | **$12,637** | $421 | 28% | 21% |
| 40 views/video/day | high | $7,750 | **$15,225** | $508 | 34% | 25% |
| 61 views/video/day | low | $3,981 | **$15,425** | $514 | 34% | 26% |
| 61 views/video/day | likely | $7,860 | **$19,304** | $643 | 43% | 32% |
| 61 views/video/day | high | $11,809 | **$23,253** | $775 | 52% | 39% |
| 94 views/video/day | low | $6,125 | **$23,806** | $794 | 53% | 40% |
| 94 views/video/day | likely | $12,101 | **$29,782** | $993 | 66% | 50% |
| 94 views/video/day | high | $18,187 | **$35,868** | $1,196 | 80% | 60% |

Percentages divide PPM's `$/day` by the **profit** goal itself ($1,500 / $2,000); the revenue needed for that profit is
$1,502.83 / $2,002.83 per day (sec.8), so they overstate progress by 0.2%.

**The single defensible headline is the likely-likely cell: $19,304/month, $643/day.** Everything else in
the grid is a bound. The span between the lowest corner ($10,094/month, $336/day) and the highest
($35,868/month, $1,196/day) is 3.6x, and almost all of it is the per-video rate, not the
items: at a fixed item case, moving the base from 40 to 94 multiplies PPM by 2.36x, while at a fixed base, moving the item case from low to high multiplies it by 1.51x.

**Weakest remaining assumption:** the +20% views claim behind G1 (`THM-01`, CTR 3.0% to 3.6%). It is the largest single lever in
the review, worth $2,306/month at the likely base, so each 10 percentage points of that claim is +/-$1,153/month. The per-video rate is no longer a hidden assumption - it is the axis of the grid above.

## 4. Worth the hours - ranked by $/month per hour of effort

Ranking uses each item's claim **at the likely base (61 views/video/day)** because effort is unaffected by overlap. `Credited` shows
what the item actually contributes to the likely case: within each group only the leader's dollars are counted.

| Rank | ID | Item | Group | Claim $/mo at 61 | Hours | $/mo per hour | Credited in likely case |
|---|---|---|---|---|---|---|---|
| 1 | `THM-01` | Build Playwright HTML/SVG -> 1920x1080 PNG Thumbnail Factory (3 distinc... | G1 | $2,306 | 3h | **$769/h** | $2,306 |
| 2 | `PUB-03` | Build Facebook In-Stream Cut Generator (3s visual hook + burned caption... | G4 | $1,729 | 3.5h | **$494/h** | $1,729 |
| 3 | `CMP-04` | Complete India USD Payout & Tax Optimization (AdSense SWIFT, US Form W-... | T | $692 | 2h | **$346/h** | $692 |
| 4 | `TOP-03` | Implement automated Topic Scorer (Tier-1 demand, CPM weight, data compl... | G2 | $576 | 2h | **$288/h** | $576 |
| 5 | `SCR-04` | Add Retention Pacing Linter (0-35s hook, open loops, pattern interrupts... | G3 | $461 | 2h | **$230/h** | $461 |
| 6 | `ANA-03` | Build Automated Annual Dataset Refresh Trigger ('2027/2028 Edition' re-... | G6 | $769 | 4h | **$192/h** | $769 |
| 7 | `TOP-02` | Build YouTube Autocomplete & Outlier Competitor Video Miner | G2 | $576 | 3h | **$192/h** | capped by group leader |
| 8 | `ANA-04` | Add Multi-Channel Config Isolation & Multi-Language Audio Dubbing (YouT... | G5 | $922 | 5h | **$184/h** | $922 |
| 9 | `THM-02` | Add Mobile-Scale Legibility Preview (168x94px grid) & Contrast Ratio Ch... | G1 | $231 | 1.5h | **$154/h** | capped by group leader |
| 10 | `ANA-02` | Build Retention Drop-Off Diagnostic & RPM-per-Topic Feedback Loop | G3 | $461 | 3h | **$154/h** | capped by group leader |
| 11 | `PUB-02` | Build Automated Metadata & SRT Subtitle Localizer (German, French, Jap... | G5 | $307 | 3h | **$102/h** | capped by group leader |
| 12 | `REN-02` | Build Core 4K60 Render Engine (atomic scene worker pool + static textur... | G7 | $384 | 4h | **$96/h** | $384 |

Credited total: **$7,839** from these twelve, plus $21 of cost savings from the four negligible items, equals
the $7,860 likely-case sum in section 3. The order of this table is identical at the 40 and 94 bases for every revenue-side
item, because they all scale with revenue together; only the fixed-dollar items (`ANA-03`, `REN-02`, the cost lines) shift, and not
enough to change the order.

A low rank is not a reason to skip an item: `REN-02` and `PUB-02` are prerequisites for items above them, and `PUB-02` is the floor
of G5. `SHR-01` and `ANC-01` are ranked in section 9 instead, because they move variables this table's twelve never touched.

## 5. The 53 items that do not move PPM

Sixteen items move PPM - the twelve in section 4, `SHR-01` and `ANC-01` in group G8 (section 9), `ANA-05` inside G6, and `ANA-06`
inside G1. The other 53 do not, and adding them to a forecast is how the plan's earlier numbers got inflated: 4 with negligible
cost savings, 6 unpriceable, and 43 at exactly $0 - including the seven readiness controls added by D-19, which buy correctness
rather than revenue.

* **Gates - not deltas:** `CMP-01`, `CMP-03`, `PUB-01`, `VAL-01`. The base already assumes they passed, so they cannot be counted twice.
* **Risk spine - large if a failure happens, $0 until it does:** `DAT-02`, `DAT-03`, `DAT-06`, `DAT-07`, `SCR-03`, `CMP-02`,
  `AUD-04`, `QAG-01`, `DAT-09`, `AUD-06`. `AUD-06` is the sharpest case in the list: the repository's one non-negotiable claim is
  0% hallucination, and nothing else verifies what the voice actually says. A demonetisation or a strike costs more than the entire base; that is insurance, not a lever.
* **Labour savers:** `DAT-08`, `ORC-01`, `ORC-02`, `QAG-02`, `ANA-01`, `INF-05`. Hours, not dollars. `ANA-07` belongs here too: it
  records the review minutes that rule R14 acts on, which is a capacity instrument rather than a revenue lever.
* **Readiness controls (D-19) - $0, and the reason the gate can pass at all:** `INF-06` (contracts and goldens), `INF-07`
  (artifact store, migrations, restore), `INF-08` (cost reservation and caps), `INF-09` (the R18 recovery drill), `ORC-03` (replay,
  retry taxonomy, quarantine), `CMP-06` (license ledger, private-by-default publishing). "No PPM impact" is not "no value": without
  these, `VAL-01`'s acceptance criteria cannot be met, and an unmet gate is worth less than nothing at month 24.
* **Negligible cost wins (counted, in group C):** `INF-01` +$12, `INF-04` +$2, `SCR-02` +$2, `AUD-01` +$5 - $21/month at every
  base, all under $7/h at the tracker's own effort estimates.
* **Mechanism, not margin:** `REN-01`, `REN-03` to `REN-09`, `SCR-01`, `TOP-01`, `DAT-01`, `AUD-03`, `AUD-05`.
  `AUD-05` in particular: YouTube re-normalises loudness itself, so -14 LUFS does not change RPM.

## 6. Not quantifiable from current data (six items)

These have a real mechanism but no defensible size. Each gets the single measurement that would price it, and **all six are
counted at $0 in section 3** - not at an invented number.

| Item | Why it cannot be priced | The one measurement that fixes it |
|---|---|---|
| `DAT-04` OECD | extra coverage may make more slate topics viable, or none | % of the 30-video slate passing a 40-country, 5-year gate, with vs without OECD |
| `DAT-05` DBnomics/UN/IMF/OWID | same, four providers deep | the same gate metric, per provider |
| `AUD-02` pronunciation lexicon | pronunciation plausibly affects retention, by an unknown amount | AVD on 5 episodes with vs without the lexicon |
| `REN-07` template variety | novelty effect unknown | CTR and AVD of the two new templates vs the bar-chart baseline over 10 videos |
| `TOP-04` demand gate | it removes no-demand episodes, which raises the measured ratio without adding views - the size depends on how many episodes it would have refused | share of queued episodes refused, and the trailing-28-day views of the accepted cohorts before vs after (VIEW_OPTIMIZATION 17) |
| `PUB-04` session bridging | session duration plausibly raises the next upload's impressions, by an unknown amount | views-per-viewer and Browse/Suggested share before vs after on 10 matched episodes |

## 7. What this does not claim - and the plan's own fudge factors

* It does **not** claim any of these dollars exist today. Base A is $0 and that is the measured state.
* It does **not** claim the resulting PPM is reachable in month 1; that is the Month-13-onward steady state.
* It does **not** include sponsorships, which the plan excludes by decision D2, nor annual-refresh compounding beyond one cycle.

Three numbers in the plan itself are the pattern this review refuses to repeat:

1. `01-ai-data-documentary-part-06-of-06.md` computes an effective RPM of **$22.46** as $6 x 1.6 (geo) x 1.8 (mid-rolls) x 1.3
   (keyword seeding), then multiplies by a **0.55 fill-rate adjustment**. Four unmeasured multipliers compounded, then discounted
   by a fifth hand-picked number. None of the five is measured anywhere.
2. The branch document claims the intelligence layer adds **$400-600/day** with no derivation at all.
3. The same document claims "+80-100% CTR = 2x views", while part-05 states 2% vs 6% CTR is "500 lifetime views vs 50,000" - a 100x
   claim that cannot be linear. This review uses +20% views for a 3.0% to 3.6% CTR move instead.

The plan's Year-3 figure ($92,400/month, 2,500 videos at 220,000 views/day) is not reproduced here: it rests on 88 views per video
per day - inside the 40-94 range used here - and on $11 RPM, which is above the $7 used here.

## 8. The $1,500-$2,000/day of profit goal, measured against these numbers

PPM is revenue and the goal is profit, so there are two conversions, both fixed by this review rather than chosen here.
**$/day = PPM/month / 30**, and **revenue needed = profit goal + $85/month** of infrastructure (sec.0). The full 2-3 FTE stack is
priced in `IMPROVEMENT_VALUE_AT_2K.md` sec.1.4; the tables below use this review's own $85/month line, so they read as the solo case -
the only regime where this review's 900-video base is reachable without hiring.

**Why the floor moved.** The goal is **$1,500-$2,000 of profit per day** (`AGENTS.md` sec.1, `README.md` line 3, `docs/TRACKER.md`
line 4, `docs/ARCHITECTURE.md` line 3). Earlier printings of this section measured a lower bound on revenue rather than profit; that
bound is retired, and every percentage below is against the $1,500 floor or the $2,000 top of the profit range.

**That $85/month is infrastructure only.** `IMPROVEMENT_VALUE_AT_2K.md` sec.1.4 keeps this conversion and adds the 2-3 FTE labour
line: under the full stack profit is **93.0-95.3%** of revenue - **$1,394.86-$1,429.44/day** at $1,500/day and
**$1,894.86-$1,929.44/day** at $2,000/day, against $45,085-$60,085/month of revenue here. A per-month reading of the same wording was
considered and rejected in that memo's sec.1.5; it is not the target anywhere in this repository.

| Profit target | PPM/month needed | Revenue/month needed | Daily views at $7 RPM | at $9 | at $10 |
|---|---|---|---|---|---|
| $1,500/day | $45,000 | $45,085 | 214,690 | 166,981 | 150,283 |
| $2,000/day | $60,000 | $60,085 | 286,119 | 222,537 | 200,283 |

Views/day = revenue x 1000 / (30 x RPM). At the $1,500 floor and $10 RPM: 45,085,000 / 300 = 150,283 views/day.

### 8.1 The nine outcomes against the goal

| Base | Item case | PPM/month | $/day | % of $1,500/day | % of $2,000/day |
|---|---|---|---|---|---|
| measured today | - | $0 | $0 | 0% | 0% |
| 40 views/video/day | low | $10,094 | $336 | 22% | 17% |
| 40 views/video/day | likely | $12,637 | $421 | 28% | 21% |
| 40 views/video/day | high | $15,225 | $508 | 34% | 25% |
| 61 views/video/day | low | $15,425 | $514 | 34% | 26% |
| 61 views/video/day | likely | **$19,304** | **$643** | 43% | 32% |
| 61 views/video/day | high | $23,253 | $775 | 52% | 39% |
| 94 views/video/day | low | $23,806 | $794 | 53% | 40% |
| 94 views/video/day | likely | $29,782 | $993 | 66% | 50% |
| 94 views/video/day | high | $35,868 | $1,196 | 80% | 60% |
| **goal, solo** | $1,500/day of profit | $45,085 | $1,503 | 100% | 75% |
| **goal, solo** | $2,000/day of profit | $60,085 | $2,003 | 134% | 100% |

The percentages divide `$/day` by the profit goal itself; the revenue that profit needs is $1,502.83/$2,002.83 per day, so they
overstate progress by 0.2%.

So the answer to the goal is a band, not a number: **$643/day if the plan's own Month 13-16 rate and the likely
item case both hold, rising to $993/day at the Month 25-28 rate, and falling to $336/day if neither does.**
At 61 views/video/day the items deliver 43% of the $1,500/day floor; at 94 they deliver
66% of it and 50% of the $2,000/day top.

**The goal turns on one number, and it is the one the base now varies over.** At 94 views/video/day the twelve items reach
65% of the floor on their own; at 40 they reach 28% of it. No tracker item can move that number - only publishing can.

### 8.2 What it takes in videos x views-per-video x RPM

Revenue needed for the $1,500/day profit floor is $45,085/month. Growth required from each base, and the share the twelve items
supply in the likely case:

| Base | Revenue/month | Growth needed to $1,500/day | Items supply | Still missing |
|---|---|---|---|---|
| 40 views/video/day | $7,560 | 5.96x | 1.69x | 3.57x |
| 61 views/video/day | $11,529 | 3.91x | 1.69x | 2.34x |
| 94 views/video/day | $17,766 | 2.54x | 1.68x | 1.51x |

Videos needed = revenue x 1000 / (RPM x 30 x views per video per day). Months assume 30 videos/month from a 900-video library.

| Views/video/day | $7 RPM | $9 RPM | $10 RPM |
|---|---|---|---|
| 40 | 5,367 videos (149 months) | 4,175 videos (109 months) | 3,757 videos (95 months) |
| 61 | 3,520 videos (87 months) | 2,738 videos (61 months) | 2,464 videos (52 months) |
| 94 | 2,284 videos (46 months) | 1,776 videos (29 months) | 1,599 videos (23 months) |

For $2,000/day multiply every cell by 1.33. At 900 videos the $1,500/day floor needs **239 views per
video per day at $7 RPM** (214,690 / 900), **186 at $9** (166,981 / 900) and
**167 at $10** (150,283 / 900).

### 8.3 The plan's own tables disagree on that number

| Source | Views per video per day it implies |
|---|---|
| `branches.md` projection, Month 7-9 (10,000 / 450) | 22 |
| `branches.md` projection, Month 13-16 (55,000 / 900) | 61 |
| `branches.md` projection, Month 25-28 (170,000 / 1,800) | 94 |
| ARCHITECTURE Phase 1 mid-point (20,000 / 110) | 182 |
| ARCHITECTURE Phase 2 mid-point (65,000 / 300) | 217 |
| ARCHITECTURE Phase 3 mid-point (130,000 / 725) | 179 |
| ARCHITECTURE Phase 4 mid-point (230,000 / 1,000) | 230 |

Twenty-two to two hundred and thirty is a tenfold spread on the single input that decides whether $1,500/day of profit arrives in month
25 or never, and the two tables sit 2-4x apart from each other. This review ranges over 40-94 - the projection table's own span - which
is the defensible part of the plan's evidence. **No repository file measures it, because nothing has been published.**

### 8.4 Verdict against the goal

The best single item, `THM-01`, is worth $2,306/month ($77/day) at the likely base and
$9,017/month ($301/day) once the channel earns $1,500/day of profit - the same percentage, 3.9 times the money.
All twelve together reach $19,304/month ($643/day).

* At **61 views/video/day** - the plan's own Month 13-16 rate - the floor needs 3.91x the revenue, of which the items
  supply 1.69x. That is $643/day, 43% of the floor.
* At **94** - the plan's Month 25-28 rate - the items nearly close it: $993/day, 66% of the floor.
* At **40** - this review's floor - the same items reach $421/day, 28% of it.

Two things are therefore true at once. The goal is a views-and-RPM problem that the tracker only multiplies - no item, alone, moves
it. And the multiplier is worth having at any base: `THM-01` is $50/day at 40 views/video/day, $77/day at 61, and $118/day at 94,
before a single extra video exists. The cheapest honest next step is still not one of the twelve: it is `ANA-01`, which replaces the
whole 40-94 axis with a measured number after 30 published episodes - at $0/month of PPM.

---

## 9. The five items added by DECISIONS.md D-04

These were missing from a tracker that presented itself as complete: two of the seven priced multipliers had no item at all, the
compliance artifact multiplier 7 depends on was referenced but never scheduled, and the offline-test rule in `AGENTS.md` section 5
had no funding.

| ID | Item | Kind | Group | Verdict | Claim (as shown: per day, or per episode) | Worth the hours? |
|---|---|---|---|---|---|---|
| `VAL-01` | First launch episode through the real 1440p60 factory | g | - | **Gate** | $0 directly. It establishes complete operating telemetry and is launch inventory | Yes - required end-to-end acceptance |
| `DAT-09` | Record/replay fixture harness for all 7 providers | c | - | No impact | $0 of revenue; it is what makes "offline deterministic tests" true rather than aspirational | Yes - 2h, and every connector test after it is trustworthy |
| `SHR-01` | 60s Shorts hook extractor with burned captions and long-form link | a | G8 | Moves PPM (new) | 400-1,000 long-form views x $10.50 RPM / 1000 = **$4.20-$10.50 per episode**, earned once per episode over the Short's lifetime | Yes - the cheapest new surface in the plan |
| `ANC-01` | Dataset page, SVG chart exports, embeddable feed per episode | a | G8 | Moves PPM (new) | 22% of revenue = **$330-$440/day of revenue** at the $1,500-$2,000 goals - the ancillary line no item previously touched | Yes - $95/h at the likely base, and it is demonetisation insurance |
| `CMP-05` | The `docs/compliance/W8BEN_CHECKLIST.md` artifact CMP-04 executes | c | T | No impact on PPM | $0 of PPM. CMP-04's **+$70/day** at the $1,500/day end is cash retained - a withholding line, not a revenue lever | Yes - 1.5h before the first payout cycle |

**Why G8 is its own group, and why it is not added to sections 2-4.** G8's two items move different variables: the Shorts funnel
adds *long-form views* to episodes that already exist, and the ancillary lane adds *revenue that is not advertising*. Neither
multiplies ad revenue, so neither belongs in the CTR / RPM / throughput groups, and neither can be added to the twelve-item
package without double counting the 22% ancillary share the memo already holds constant (`IMPROVEMENT_VALUE_AT_2K.md` 1.1-1.4).
G8 is therefore priced and deliberately excluded from every total in this document.

**What the two new movers do to the arithmetic above: nothing.** `SHR-01`'s claim is $4.20-$10.50 per episode against a
fixed-dollar `REN-02` claim of $252-$592 per month of PPM arithmetic at the likely base, so it cannot reorder section 4. `ANC-01` is priced off
revenue the base already assumes, so crediting it inside section 3 would count the same dollars twice.

---

## 10. The three items added by DECISIONS.md D-10 (views per video)

`v = views / videos` is a ratio, so the only levers that raise it are more views on existing episodes, fewer bad episodes, or
revenue-side surfaces. These three were missing from a tracker that had no line item for the metric the whole model rests on.

| ID | Item | Kind | Group | Verdict | Claim | Worth the hours? |
|---|---|---|---|---|---|---|
| `TOP-04` | Pre-production demand gate: stale-result test and query-volume rubric per episode | g | - | **Filter** | $0 directly and unpriceable in size (section 6). It raises views/video/day by removing the denominator - the only mechanism in the plan that prevents a no-demand video from existing | Yes - 2h to build, 10 min per episode |
| `PUB-04` | Session bridging: pillar playlist, named-next end screen, pinned comment | a | G9 | Moves PPM (new, unpriceable) | Session duration is the channel-level signal that allocates the next upload's impressions; no defensible size here (section 6) | Yes - 2.5h, and it costs nothing per episode after that |
| `ANA-05` | First refresh wave: re-master the top 10 episodes when datasets update | a | G6 | Moves PPM, **capped by G6's leader** | A refresh adds views with **no new library**, so it is the one lever that raises views/video/day without dilution. G6's claim (100 refreshed videos at +60%) belongs to `ANA-03`; this is the single hand-run proof of it | Yes - 2.5h buys the first measurement of the refresh effect |

**G9 is deliberately unpriceable and excluded from sections 2-4.** Session bridging has a documented mechanism and no measured size
in this repository, exactly like the four items in section 6 - so it is counted at $0 there rather than given an invented percentage.
`ANA-05` joins G6 because a refresh is a refresh whether a cron or the owner runs it, and counting both would double G6.

---

## 11. The seven readiness controls (D-19)

These items exist because `IMPLEMENTATION_READINESS.md` §9 requires the controls and, by its own rule, an unscheduled control is not
work. None of them moves PPM, and that is the point: they are what makes the `VAL-01` gate passable at all.

| ID | Item | Kind | Group | Verdict | $/month delta (arithmetic) | Worth the hours? |
|---|---|---|---|---|---|---|
| `INF-06` | Typed contract package, schema versions and golden fixtures for every boundary <sub>3h - P0</sub> | b | - | No impact | $0 - it converts "the pipeline works" into "the pipeline cannot produce a malformed boundary object" | Yes - the cheapest bug class to prevent is the one that crosses a stage |
| `INF-07` | Content-addressed artifact store with migration, restore and backup smoke tests <sub>3h - P0</sub> | b | - | No impact | $0 - an immutable artifact is what makes a re-render, a dispute or a rollback possible | Yes - without it, a rerun silently overwrites the evidence |
| `INF-08` | Cost reservation and hard caps before every GPU or paid-model call <sub>2h - P0</sub> | b | - | No impact (protects the cost base, added to group C only when it fires) | $0 measured; its value is the loss it prevents, and the loss is unbounded if a retry loop is left running | Yes - a $100/mo budget is one runaway loop away from being false |
| `INF-09` | The R18 recovery drill: rebuild one published episode from R2 and frozen snapshots <sub>2h - P1</sub> | b | - | No impact | $0 unless the channel is lost, at which point it is the entire library | Yes - `R18` demanded this drill and nothing performed it; the drill is the insurance |
| `ORC-03` | Deterministic replay command plus the retry/quarantine error taxonomy <sub>2.5h - P0</sub> | b | - | No impact | $0 - but a blocker that cannot be reproduced cannot be fixed | Yes - it is also the item that makes `VAL-01`'s "replay evidence" criterion true |
| `CMP-06` | Asset license ledger and publish-private-by-default policy <sub>2h - P0</sub> | b | - | No impact | $0 - a licence gap is a strike or a takedown, which is negative revenue | Yes - one unlicensed stem can cost the channel |
| `ANA-07` | Operator-review telemetry at the approval gate, feeding the capacity profiles <sub>1.5h - P0</sub> | b | - | No impact | $0 - it is the instrument rule R14 reads; without it the load rule has no input | Yes - the binding constraint in `BASELINE.md` §8 is the calendar, and this is the only item that measures it |
