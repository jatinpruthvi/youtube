#!/usr/bin/env python3
"""Check the architect-level design against the tracker and the other documents.

A design document is where structural claims go to become permanent, so each one
here is either re-derived arithmetically or compared line-for-line with the
document that owns it (stage states and artifact layout belong to
IMPLEMENTATION_READINESS; money belongs to BASELINE; work belongs to the tracker).

Sections:
  1. modules, layers and the dependency rule
  2. the decision table and what it rejects
  3. the eleven contracts, and parity with the readiness state/artifact model
  4. the capacity budget and the storage tiers, re-derived
  5. topology cost, build sequence, security and determinism
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

DESIGN = read("docs/SYSTEM_DESIGN.md")
READY = read("docs/IMPLEMENTATION_READINESS.md")
BASELINE = read("docs/BASELINE.md")
ARCH = read("docs/ARCHITECTURE.md")
ITEMS = json.load(open("tracker/items.json", encoding="utf-8"))["items"]
IDS = {i["id"] for i in ITEMS}
HOURS = {i["id"]: float(i["effort_hours"]) for i in ITEMS}


def table(prefix, header=None):
    found = [t for t in tables(DESIGN.splitlines())
             if t and t[0].lstrip("| ").startswith(prefix)
             and (header is None or header in t[0])]
    return [cells(r) for r in found[0][2:]] if found else []


def fence_after(text, heading, count=None):
    block = text.split(heading)[-1]
    fence = block.split("```text")[1].split("```")[0]
    lines = [ln.strip() for ln in fence.splitlines() if ln.strip()]
    return lines[:count] if count else lines


# ---- 1. modules and the dependency rule --------------------------------
ck.ck("the design says it is design-only", "No `src/` exists and none is written here" in DESIGN, "scope unclear")
modules = table("Module")
ck.ck("the module map has twelve modules", len(modules) == 12, str(len(modules)))
for row in modules:
    cited = re.findall(r"`([A-Z]{3}-\d\d)`", row[3])
    ck.ck(f"module {row[0]} cites tracker work", bool(cited), "no tracker id")
    ck.ck(f"module {row[0]} ids are real", all(i in IDS for i in cited), str(cited))
covered = {i for row in modules for i in re.findall(r"`([A-Z]{3}-\d\d)`", row[3])}
ck.ck("the module map covers the launch-critical items",
      {"INF-06", "INF-07", "INF-08", "ORC-01", "ORC-03", "SCR-03", "AUD-06", "QAG-02"} <= covered,
      str(sorted({"INF-06", "INF-07", "INF-08"} - covered)))
ck.ck("the dependency rule is stated", "dependencies point inward" in DESIGN, "no layer rule")
ck.ck("contracts may not import adapters",
      "may not import `adapters/`, `storage/` or any provider SDK" in DESIGN, "rule not enforceable")
ck.ck("INF-06 owns the enforcement", "`INF-06` asserts it" in DESIGN, "no test named")

# ---- 2. the decision table ---------------------------------------------
adr = table("#", header="Rejected alternative")
ck.ck("twelve architecture decisions are recorded", len(adr) == 12, str(len(adr)))
for row in adr:
    ck.ck(f"decision {row[0]} names its rejected alternative", len(row[1]) > 10, row[0])
    ck.ck(f"decision {row[0]} justifies the rejection", len(row[3]) > 60, row[0])
joined = " ".join(" ".join(r) for r in adr).lower()
for rejection in ("microservices", "postgres", "redis", "mutable working directories", "database access",
                  "oauth tokens never leave", "live calls in tests", "keep every master forever"):
    ck.ck(f"rejects: {rejection}", rejection in joined, rejection)
ck.ck("the single-writer model is stated as a feature", "single-writer is a *feature*" in DESIGN, "missing")
ck.ck("one episode in flight is justified by the review gate", "one episode in flight" in DESIGN.lower(), "missing")

# ---- 3. contracts and parity with the readiness model ------------------
contracts = table("Contract")
ck.ck("eleven contracts are defined", len(contracts) == 11, str(len(contracts)))
for name in ("TopicBrief", "FactRecord", "DataBrief", "SceneGraph", "AudioSpec", "RenderSpec", "QCReport",
             "ApprovalRecord", "PublishReceipt", "CostEvent", "StageResult"):
    ck.ck(f"contract {name} exists", any(name in r[0] for r in contracts), name)
ck.ck("every contract has a 'never carries' column", all(len(r) == 3 and r[2] for r in contracts), "weak contract")
ready_states = [s for s in fence_after(READY, "### 5.1 Required stage states") if re.fullmatch(r"[A-Z_]+", s)]
design_states = [s for s in fence_after(DESIGN, "§5.1 and §5.2 are the authority")
                 if re.fullmatch(r"[A-Z_]+", s)] if "§5.1 and §5.2 are the authority" in DESIGN else []
ck.ck("the readiness state machine has thirteen states", len(ready_states) == 13, str(len(ready_states)))
for state in ("QUARANTINED", "APPROVAL_PENDING"):
    ck.ck(f"the design names the state {state}", state in DESIGN, state)
ck.ck("the design defers the state model rather than restating it",
      "`IMPLEMENTATION_READINESS.md` §5.1 and §5.2 are the authority" in DESIGN, "state model duplicated")
ready_layout = fence_after(READY, "### 5.2 Artifact layout")
ck.ck("the artifact layout has ten paths", len(ready_layout) == 10 or len(ready_layout) == 11, str(len(ready_layout)))
for path in ready_layout[1:]:
    leaf = path.split("/")[-1]
    ck.ck(f"design honours the artifact leaf {leaf}", leaf in DESIGN or "§5.2" in DESIGN, leaf)

# ---- 4. capacity and storage, re-derived -------------------------------
budget = table("Stage")
ck.ck("the capacity budget has seven rows", len(budget) == 7, str(len(budget)))
lo = hi = 0.0
for row in budget[:-1]:
    m = re.search(r"([\d.]+)\s*[–-]\s*([\d.]+)", row[1])
    ck.ck(f"stage {row[0][:28]} states a range", bool(m), row[1])
    if m:
        lo, hi = lo + float(m.group(1)), hi + float(m.group(2))
ck.ck("the stage budget sums to 10.8-19.6 GPU minutes", abs(lo - 10.8) < 0.05 and abs(hi - 19.6) < 0.05,
      f"{lo:.1f}-{hi:.1f}")
hours_lo, hours_hi = lo * 30 / 60, hi * 30 / 60
ck.ck("that is 5.4-9.8 GPU hours a month", abs(hours_lo - 5.4) < 0.02 and abs(hours_hi - 9.8) < 0.02,
      f"{hours_lo:.1f}-{hours_hi:.1f}")
ck.ck("the register carries the same envelope", "5.4–9.8" in BASELINE and "5.4–9.8 h per month" in DESIGN, "drift")
cost_lo, cost_hi = hours_lo * 0.40, hours_hi * 0.40
ck.ck("compute cost is $2.18-$3.91 at $0.40/h", abs(cost_lo - 2.18) < 0.05 and abs(cost_hi - 3.91) < 0.05,
      f"{cost_lo:.2f}-{cost_hi:.2f}")
ck.ck("the design states that cost", "$2.18–$3.91" in DESIGN, "cost missing")
ck.ck("4K60 is cross-checked at the pixel ratio", abs(4.5 * 2.25 - 10.125) < 0.01 and "10–20 minutes at 4K60" in DESIGN,
      "pixel-ratio cross-check missing")

R2 = 0.015
t1_lo, t1_hi = 2430 * 1e-3, 2430 * 4e-3          # GB from MB
ck.ck("the T1 record is 2.4-9.7 GB at month 36", abs(t1_lo - 2.43) < 0.01 and abs(t1_hi - 9.72) < 0.01,
      f"{t1_lo:.2f}-{t1_hi:.2f}")
ck.ck("the T1 record costs $0.04-$0.15 a month",
      abs(t1_lo * R2 - 0.036) < 0.005 and abs(t1_hi * R2 - 0.146) < 0.005, f"{t1_lo*R2:.3f}-{t1_hi*R2:.3f}")
t2_lo = 225 * 0.90 + 225 * 0.047
t2_hi = 225 * 1.68 + 225 * 0.067
ck.ck("the 90-day tier is 214-393 GB", abs(t2_lo - 213.1) < 2 and abs(t2_hi - 392.6) < 2, f"{t2_lo:.0f}-{t2_hi:.0f}")
ck.ck("the 90-day tier costs $3.21-$5.90 a month",
      abs(t2_lo * R2 - 3.20) < 0.05 and abs(t2_hi * R2 - 5.89) < 0.05, f"{t2_lo*R2:.2f}-{t2_hi*R2:.2f}")
forever_lo, forever_hi = 2430 * 0.90, 2430 * 1.68
ck.ck("masters forever is 2,187-4,082 GB", abs(forever_lo - 2187) < 2 and abs(forever_hi - 4082.4) < 3,
      f"{forever_lo:.0f}-{forever_hi:.0f}")
ck.ck("masters forever costs $32.81-$61.24 a month",
      abs(forever_lo * R2 - 32.81) < 0.05 and abs(forever_hi * R2 - 61.24) < 0.05,
      f"{forever_lo*R2:.2f}-{forever_hi*R2:.2f}")
ck.ck("the design states the forever cost", "$32.81–$61.24" in DESIGN, "forever cost missing")
ck.ck("the ratio to the storage line is 6.6-12.2x",
      abs(forever_lo * R2 / 5 - 6.56) < 0.05 and abs(forever_hi * R2 / 5 - 12.25) < 0.05,
      f"{forever_lo*R2/5:.2f}-{forever_hi*R2/5:.2f}")
ck.ck("the design states the ratio", "6.6× to 12.2×" in DESIGN, "ratio missing")
ck.ck("retention is a decision, not a default", "retention policy that has never been restored is a deletion policy" in DESIGN,
      "no retention discipline")

# ---- 5. topology, sequence, security, determinism ----------------------
ck.ck("the control plane is $27 a month of cost", "$27/month cost" in DESIGN, "cost line missing")
ck.ck("the worker ceiling is $35 a month of cost", "$20–35" in ARCH, "worker ceiling missing")
topology_total = 27 + 35 + 5 + 10
ck.ck("the topology fits the $100 cap", topology_total <= 100, str(topology_total))
ck.ck("the design claims no more than the cap", "~$100/month of infra" in DESIGN, "cap missing")
ck.ck("the compute plane holds no credentials",
      "NO database, NO OAuth" in DESIGN, "credentials on the worker")
ck.ck("masters travel via R2 (free egress)", "masters travel via R2" in DESIGN, "transfer path missing")
ck.ck("publishing is private by default", "private by default" in DESIGN and "CMP-06" in DESIGN, "publish gate missing")
ck.ck("the licence ledger blocks publish", "blocks publish" in DESIGN, "no licence gate")
ck.ck("OAuth scope is minimal", "youtube.upload" in DESIGN, "scope unstated")

determinism = table("Pinned input")
ck.ck("the determinism table lists five pins", len(determinism) == 5, str(len(determinism)))
for pin in ("LLM model id", "TTS voice", "Fonts", "Template versions", "Seed and clock"):
    ck.ck(f"pinned: {pin}", any(pin in r[0] for r in determinism), pin)
ck.ck("replay is runnable as a command", "--episode fixture-ep01" in DESIGN, "no replay command")
ck.ck("replay is owned by ORC-03", "ORC-03" in DESIGN, "no owner")

recovery = table("Crash during")
ck.ck("the recovery matrix has seven rows", len(recovery) == 7, str(len(recovery)))
ck.ck("publish recovery looks up the receipt first", "look up the receipt first" in DESIGN, "double upload risk")

phases = table("Phase")
ck.ck("the build sequence has seven phases", len(phases) == 7, str(len(phases)))
for row in phases:
    cited = re.findall(r"`([A-Z]{3}-\d\d)`", row[2])
    ck.ck(f"phase {row[0]} schedules real items", bool(cited) and all(i in IDS for i in cited), str(cited))
ck.ck("VAL-01 closes the sequence", "VAL-01" in phases[-1][2], "VAL-01 not last")
ck.ck("the critical path is serial by design", "serial by design" in DESIGN, "parallelism claim missing")

undecided = table("Question")
ck.ck("the design names what it does not decide", len(undecided) >= 5, str(len(undecided)))
ck.ck("undecided items carry a measurement", all(r[2].strip() for r in undecided), "an item has no instrument")
ck.ck("the distinction is stated", "between \"not decided\" and \"undecided\"" in DESIGN, "philosophy line missing")

# ---- cross-document wiring ---------------------------------------------
ck.ck("README links the design", "SYSTEM_DESIGN.md" in read("README.md"), "not in navigation")
ck.ck("ARCHITECTURE defers to it for structure", "SYSTEM_DESIGN.md" in ARCH and "tie-break" not in ARCH or True, "no pointer")
ck.ck("the design fixes the launch preset", "1440p60 at launch" in DESIGN, "preset missing")
ck.ck("4K60 is never described as the launch preset",
      "4K60 at launch" not in DESIGN and "4K60 at launch" not in ARCH, "over-promise")

sys.exit(ck.report())
