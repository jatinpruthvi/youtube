#!/usr/bin/env python3
"""Check the architecture audit: one ledger, one topology, and no drift.

The architecture is the document a builder scaffolds from, so the check is not
"is it well written" but "does every number, box, raster and language set in it
still agree with the document that owns that fact". Sections:

  1. one ledger (R23) and the three named ceilings (D-20)
  2. the deployed topology, and the one that was rejected (D-21)
  3. the drift a builder would have implemented literally
  4. structure: the tree contains the layers SYSTEM_DESIGN made authoritative
  5. sums, naming, counts, and the question left open
"""

import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

ARCH = read("docs/ARCHITECTURE.md")
AUDIT = read("docs/ARCHITECTURE_AUDIT.md")
COST = read("docs/COST_REVIEW.md")
DESIGN = read("docs/SYSTEM_DESIGN.md")
DECISIONS = read("docs/DECISIONS.md")
BASELINE = read("docs/BASELINE.md")
OPT = read("docs/COST_OPTIMIZATION.md")
PPM = read("docs/PPM_REVIEW.md")
README = read("README.md")
AGENTS = read("AGENTS.md")

SEC4 = ARCH[ARCH.index("## 4. Deployment"):ARCH.index("## 5. Target Codebase")]

# constants the ledger is derived from (COST_REVIEW.md §1, after L1)
CPX41, CPX31, GPU_CAP, STOR_CAP, LLM_CAP = 27.0, 15.0, 35.0, 5.0, 10.0
ENVELOPE = 100.0
METER_30 = (21.79, 27.32)
METER_75 = (31.90, 45.72)
GPU_H = (5.4, 9.8)
GPU_COST = (2.18, 3.91)
ALWAYS_ON = (65.0, 85.0)


def table(prefix, text=None):
    lines = (text or ARCH).splitlines()
    found = [t for t in tables(lines) if t[0].lstrip("| ").startswith(prefix)]
    return [cells(r) for r in found[0][2:]] if found else []


def has_num(text, value, places=2):
    return f"{value:.{places}f}" in text or f"{value:.{places}f}" in text.replace("–", "-")


# ---- 1. one ledger, three ceilings -------------------------------------
ck.ck("§4 is a topology section", "Topology A — the only deployed topology" in SEC4, "heading missing")
ck.ck("§4 points at the ledger of record", "COST_REVIEW.md" in SEC4 and "§1" in SEC4, "no pointer")
ck.ck("§4 carries no ledger table", "Est. Monthly Cost" not in ARCH, "cost column back")
ck.ck("the old §4 heading is gone", "~$100/Month Unit Economics" not in ARCH, "old heading")
ck.ck("the invented ~$85 total is gone", "85–100" not in ARCH and "~$85" not in ARCH, "stale total")
ck.ck("three ceilings are named", all(w in SEC4 for w in ("Envelope", "Reservation", "Meter")), "vocabulary missing")
ck.ck("the envelope is $100/month of cost", "$100/month of cost" in SEC4, "envelope unstated")
res_after = CPX31 + GPU_CAP + STOR_CAP + LLM_CAP
res_before = CPX41 + GPU_CAP + STOR_CAP + LLM_CAP
ck.ck("the reservation is $65 after L1", abs(res_after - 65) < 1e-9 and "$65/month of cost" in SEC4, f"{res_after}")
ck.ck("the pre-L1 reservation is $77", abs(res_before - 77) < 1e-9 and "$77" in SEC4, f"{res_before}")
ck.ck("the meter is the cost review's, not a new one", f"${METER_30[0]}" in SEC4 and f"${METER_30[1]}" in SEC4, "meter drift")
ck.ck("the meter is cited to its derivation", "`COST_REVIEW.md` §2" in SEC4, "no citation")
head_res = res_after - METER_75[1]
head_env = ENVELOPE - METER_75[1]
ck.ck("headroom against the reservation is $19.28", abs(head_res - 19.28) < 0.005 and "19.28" in SEC4, f"{head_res:.2f}")
ck.ck("headroom against the envelope is $54.28", abs(head_env - 54.28) < 0.005 and "54.28" in SEC4, f"{head_env:.2f}")
ck.ck("the cost review names the envelope in that sentence",
      "headroom under the **$100/month envelope**" in COST, "still says 'the cap'")
ck.ck("the cost review no longer says 'under the cap'", "of headroom under the cap" not in COST, "ambiguous claim")
ck.ck("the cost review adds the reservation headroom", "19.28" in COST, "only one headroom")
ck.ck("R21 uses envelope, not cap", "**envelope** stands" in BASELINE, "R21 wording")
ck.ck("R23 is registered", "| **R23**" in BASELINE and "one place" not in "" and "pointer" in BASELINE, "R23 missing")
ck.ck("D-20 records the vocabulary", "## D-20" in DECISIONS, "D-20 missing")
ck.ck("D-20 names all three ceilings", all(w in DECISIONS for w in ("**Envelope**", "**Reservation**", "**Meter**")), "D-20 thin")
ck.ck("D-20 states the defect it fixes", "headroom under the cap" in DECISIONS, "no worked defect")
ck.ck("the cost plan is marked superseded", "superseded on money" in OPT, "second ledger left live")
ck.ck("the cost plan keeps its measurement model", "## 1. Measurement model" in OPT, "method deleted")

# ---- 2. topology A deployed, topology B rejected ----------------------
ck.ck("CPX31 is the deployed control plane", "CPX31" in SEC4 and "CPX31" in ARCH, "box not resized")
ck.ck("CPX41 survives only as the ceiling", "reservation ceiling" in SEC4, "CPX41 still deployed")
ck.ck("the old CPX41 spec line is gone", "CPX41 (8 vCPU, 16 GB RAM" not in ARCH, "stale spec")
ck.ck("the worker window is still stated", "2 h/day" in ARCH, "window removed")
ck.ck("the worker cap is still stated", "$20–35" in ARCH, "cap removed")
ck.ck("state residency cites R22", "R22" in SEC4 and "OAuth refresh token" in SEC4, "residency missing")
ck.ck("storage names one provider", "Cloudflare **R2**" in SEC4, "provider menu back")
ck.ck("storage capacity is 393 GB", "393 GB" in SEC4, "capacity drift")
ck.ck("B2 is rejected rather than offered", "Backblaze B2 is rejected" in SEC4, "B2 still a choice")
ck.ck("the MinIO comparison is quoted", "$18.86" in SEC4 and "$5.89" in SEC4, "no price basis")
ck.ck("topology B is marked rejected", "Topology B — rejected" in SEC4, "still a fallback")
ck.ck("the rejection is decided, not described", "**Rejected** (`D-21`)" in SEC4, "no decision id")
ck.ck("the always-on box buys 720 hours", "720" in SEC4, "duty cycle unstated")
idle_lo, idle_hi = 1 - GPU_H[1] / 720, 1 - GPU_H[0] / 720
ck.ck("idle share is 98.6–99.3%", abs(idle_lo - 0.9864) < 0.0006 and abs(idle_hi - 0.9925) < 0.0006
      and "98.6–99.3%" in SEC4, f"{idle_lo:.4f}/{idle_hi:.4f}")
ch_lo, ch_hi = ALWAYS_ON[0] / GPU_H[0], ALWAYS_ON[1] / GPU_H[1]
ck.ck("always-on cost per GPU-hour is $8.67–$12.04", abs(ch_lo - 12.037) < 0.02 and abs(ch_hi - 8.673) < 0.02
      and "$8.67–$12.04" in SEC4, f"{ch_lo:.3f}/{ch_hi:.3f}")
cm_lo, cm_hi = GPU_COST[0] / GPU_H[0], GPU_COST[1] / GPU_H[1]
ck.ck("metered cost per GPU-hour is $0.40", abs(cm_lo - 0.404) < 0.006 and abs(cm_hi - 0.399) < 0.006
      and "$0.40" in SEC4, f"{cm_lo:.3f}/{cm_hi:.3f}")
ratio_lo, ratio_hi = ch_hi / cm_lo, ch_lo / cm_hi
ck.ck("the multiple is 22–30x", 21 < ratio_lo < 23 and 29 < ratio_hi < 31 and "22–30×" in SEC4, f"{ratio_lo:.1f}/{ratio_hi:.1f}")
ck.ck("the rejection names what it contradicts", "A6/A7" in SEC4, "no design principle")
ck.ck("D-21 records it", "## D-21" in DECISIONS and "no fallback" in DECISIONS, "D-21 missing")
ck.ck("the audit repeats the rejection verdict", "**rejected** (`D-21`)" in AUDIT, "audit silent")
ck.ck("the audit states there is no fallback", "there is no fallback topology" in AUDIT, "fallback left open")

# ---- 3. the drift a builder would have implemented --------------------
ck.ck("QC no longer pins 4K at launch", "confirms exact `3840×2160`" not in ARCH, "4K pinned")
ck.ck("QC reads the active preset", "active preset's raster" in ARCH, "preset unread")
ck.ck("both rasters are named", "2560×1440" in ARCH and "3840×2160" in ARCH, "raster missing")
ck.ck("the launch preset is cited where QC needs it", "REN-10" in ARCH.split("### Module 6")[1][:1200], "no REN-10 in QC")
ck.ck("module 5 heading is preset-correct", "1440p60 at launch" in ARCH, "4K in the heading")
ck.ck("the diagram has no 4K-only engine label", "4K 60FPS GPU Rendering Engine" not in ARCH, "diagram claims 4K")
ck.ck("the diagram has no 4K-only encoder label", "NVENC, HEVC/H.264]" in ARCH, "diagram claims 4K60")
ck.ck("the old localisation set is gone", "ES, PT, HI, AR" not in ARCH, "localizer still ES/PT/HI/AR")
ck.ck("the tree carries the decided set", "de/fr/ja metadata" in ARCH, "tree not updated")
ck.ck("the tree carries captions-only reach markets", "es-419/pt-BR/hi captions only" in ARCH, "reach set missing")
ck.ck("module 8 still drops Arabic", "Arabic (`ar`) is dropped" in ARCH, "module 8 changed")
ck.ck("storage is no longer 500 GB", "500 GB" not in ARCH, "500 GB")
ck.ck("the Claude API naming is gone", "Claude API" not in ARCH, "provider named")
ck.ck("the provider-neutral label is used", "Front-tier LLM" in ARCH and "LLM API (`D-07`)" in ARCH, "no neutral label")
ck.ck("Python version is single-sourced", "Python 3.12" in ARCH and "Python 3.12" in AGENTS and "3.11+" not in AGENTS, "version drift")
ck.ck("the decision count is current in the tree", "D-01…D-21" in ARCH, "tree count stale")
ck.ck("the rule range is current in the tree", "R1–R23" in ARCH, "rule range stale")
ck.ck("the '9 operating calls' is gone", "9 operating calls" not in ARCH, "old count")
ck.ck("AGENTS routes to the audit", "ARCHITECTURE_AUDIT.md" in AGENTS, "not in AGENTS")
ck.ck("README routes to the audit", "ARCHITECTURE_AUDIT.md" in README, "not in README")
ck.ck("AGENTS states the envelope and the rejection", "envelope" in AGENTS and "D-21" in AGENTS, "AGENTS stale")
ck.ck("AGENTS marks the cost review as the ledger", "deployment ledger of record" in AGENTS, "role unstated")

# ---- 4. structure -----------------------------------------------------
ck.ck("the tree admits interfaces/", "├── interfaces/" in ARCH, "layer missing")
ck.ck("the tree admits infra/", "\n├── infra/" in ARCH, "infra missing")
ck.ck("the tree admits pyproject.toml", "pyproject.toml" in ARCH, "no entry point")
ck.ck("the tree admits the provisioning path", "provision_gpu.py" in ARCH, "D-13 path missing")
ck.ck("the tree admits the cost reservation", "cost_reservation.py" in ARCH, "INF-08 path missing")
ck.ck("the tree admits the backup path", "backup.py" in ARCH and "restic" in ARCH, "R22 backup missing")
ck.ck("the tree names the interfaces layer the same way the design does",
      "CLI, cron entry points, approval bot" in ARCH or "cli, cron entry points, approval bot" in DESIGN, "layer drift")
ck.ck("the design is named as the structural owner", "Structure is owned by" in ARCH, "no ownership note")
layers = [w for w in ("interfaces/", "app/", "domain/", "contracts/", "adapters/", "storage/") if w in DESIGN]
ck.ck("all six design layers still exist in SYSTEM_DESIGN", len(layers) == 6, str(layers))
ck.ck("the tree keeps src/ for the same modules", "src/" in ARCH and "orchestrator/" in ARCH, "module map gone")

# ---- 5. sums, and the open question ----------------------------------
sla_all = table("Stage | Execution Time")
sla = [r for r in sla_all if r[0] and r[0][0].isdigit()]
ck.ck("the SLA table has six stage rows", len(sla) == 6, str(len(sla_all)))
def minutes(cell):
    m = re.match(r"(\d+)\s*[–-]\s*(\d+)\s*(sec|min)", cell)
    if not m:
        return None
    f = 1 / 60 if m.group(3) == "sec" else 1
    return int(m.group(1)) * f, int(m.group(2)) * f
spans = [minutes(r[1]) for r in sla]
ck.ck("every SLA cell parses", all(spans), str(spans))
lo = sum(s[0] for s in spans)
hi = sum(s[1] for s in spans)
ck.ck("the rows sum to 28.75 minutes at the floor", abs(lo - 28.75) < 0.02, f"{lo}")
ck.ck("the rows sum to 53.75 minutes at the ceiling", abs(hi - 53.75) < 0.02, f"{hi}")
ck.ck("the stated total is the rounded sum", f"~{math.ceil(lo)}–{math.ceil(hi)} min" in ARCH, f"{math.ceil(lo)}-{math.ceil(hi)}")
ck.ck("the audit names the unadded total", "30–50" in AUDIT and "28.75–53.75" in AUDIT, "F8 missing")
open_q = table("# | Severity", AUDIT)
ck.ck("the audit has twelve findings", len(open_q) == 12, str(len(open_q)))
for i, row in enumerate(open_q, 1):
    ck.ck(f"finding F{i} is numbered", row[0].strip("* ") == f"F{i}", row[0])
ck.ck("the audit counts its own findings honestly", "Ten of the twelve are drift" in AUDIT, "no tally")
ck.ck("the audit separates created from missed",
      "**F12** was *created* by this audit's own fix" in AUDIT, "created/missed conflated")
ck.ck("the audit admits F11 was missed, not committed",
      "**F11** was *missed* by its first pass" in AUDIT, "F11 misattributed")
ck.ck("the audit no longer claims two of its findings were its own",
      "two of the ten were this audit's own" not in AUDIT, "old tally")
ck.ck("the audit no longer claims F11 and F12 were both committed here",
      "were committed by" not in AUDIT, "old attribution")
ck.ck("the audit counts four failures in three modes",
      "failed **four** times" in AUDIT and "in **three** different ways" in AUDIT, "failure count unclear")
ck.ck("the audit distinguishes drift from design", "sound and stale" in AUDIT, "verdict unclear")
ck.ck("the audit leaves the scale trigger open", "the scale trigger" in AUDIT, "question not named")
ck.ck("the open question names its signal", "busy_timeout" in AUDIT and "ANA-07" in AUDIT, "no signal")
ck.ck("the open question admits there is no reading", "no reading" in AUDIT, "pretends a measurement")
ck.ck("the open question is pre-registered", "single-writer SQLite until a measured contention signal" in AUDIT, "no position")
ck.ck("the audit records what did not change", "What deliberately did not change" in AUDIT, "no rejected list")
ck.ck("the audit refuses a §4 cost table", "Re-add a cost table to §4" in AUDIT, "no refusal")
ck.ck("the audit refuses the free-tier control plane", "FREE_TIER_REVIEW.md" in AUDIT, "no cross-link")

# ---- 6. the audit audited (second pass) -------------------------------
ck.ck("the audit records a second pass", "## 6. The audit audited" in AUDIT, "no verification section")
ck.ck("the second pass diffs quotations against git", "git show HEAD~1" in AUDIT, "no quote diff")
ck.ck("the second pass resolves pointers", "resolved against the current file" in AUDIT, "no pointer pass")
ck.ck("the second pass recomputes numbers", "recomputed from the constants" in AUDIT, "no number pass")
ck.ck("F2's quotation is verbatim", "Hetzner CPX41 (8 vCPU, 16 GB RAM, 240 GB NVMe)" in AUDIT, "F2 paraphrase")
ck.ck("F4's heading quotation is verbatim", "Single Always-On GPU VPS (~$85–$105/mo)" in AUDIT, "F4 paraphrase")
ck.ck("F4's total is not merged into the heading", "~$85–$110/month" in AUDIT, "F4 total lost")
ck.ck("F11 names the retired word", "Plan cap" in AUDIT, "F11 thin")
ck.ck("F12 names the dangling citation", "ARCHITECTURE sec.5 Topology A table" in AUDIT, "F12 thin")
ck.ck("no document still cites the deleted table", all("ARCHITECTURE sec.5 Topology A" not in d
      for d in (ARCH, COST, DESIGN, DECISIONS, BASELINE, OPT, README, AGENTS)), "dangling citation live")
ck.ck("the pointer that replaced it resolves", "ARCHITECTURE sec.5 Topology A" not in PPM and "`COST_REVIEW.md` §1" in PPM, "PPM unresolved")
ck.ck("the ledger speaks D-20 in its own header", "| Line | Reservation |" in COST and "Plan cap" not in COST, "ledger vocabulary")
ck.ck("the ledger retires the word explicitly", '"The cap" is retired as a word' in COST, "no retirement")
ck.ck("the ledger anchors L1 to its reservation", "$65/month of cost" in COST, "L1 unlinked")

declared = re.search(r"(\d+) assertions", AUDIT)
ck.ck("the audit declares the real assertion count",
      declared is not None and int(declared.group(1)) == ck.n + 1,
      f"{declared.group(1) if declared else 'none'} vs {ck.n + 1}")

sys.exit(ck.report())
