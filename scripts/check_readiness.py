#!/usr/bin/env python3
"""Check the execution contract against the tracker and the other documents.

`IMPLEMENTATION_READINESS.md` is the handoff an AI agent will actually execute, so
its claims are checked the same way the forecast's are: every control it demands
must be scheduled, the integration gate must stay unreachable until its inputs
exist, and no document may promise a capability the register has not bought.

Sections:
  1. the integration gate (VAL-01) is not reachable
  2. every required control has a tracker item, and every item is real work
  3. the capacity calendar still re-derives from the current build
  4. the launch preset, the state machine and the cadence language are consistent
  5. the completion gate is evidence, not adjectives
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

READY = read("docs/IMPLEMENTATION_READINESS.md")
BASELINE = read("docs/BASELINE.md")
DECISIONS = read("docs/DECISIONS.md")
SPRINT = read("docs/SPRINT_30_DAYS.md")
README = read("README.md")
ITEMS = json.load(open("tracker/items.json", encoding="utf-8"))["items"]
BY_ID = {i["id"]: i for i in ITEMS}
TOTAL_HOURS = sum(float(i["effort_hours"]) for i in ITEMS)

# ---- 1. the integration gate -------------------------------------------
val = BY_ID["VAL-01"]
ck.ck("VAL-01 is scheduled but gated", val["status"] == "todo", val["status"])
ck.ck("VAL-01 keeps at least twelve dependencies", len(val["dependencies"]) >= 12, str(len(val["dependencies"])))
ck.ck("every VAL-01 dependency exists", all(d in BY_ID for d in val["dependencies"]), str(val["dependencies"]))
unblocked = {i["id"] for i in ITEMS if i["status"] == "todo" and all(d in BY_ID and BY_ID[d]["status"] == "done"
                                                                   for d in i["dependencies"])}
ck.ck("VAL-01 is not reachable on an empty tracker", "VAL-01" not in unblocked, "VAL-01 appears in track.py next")
ck.ck("readiness §1 records that the tracker, not the doc, is the authority",
      "the authority**" in READY and "no longer appears in `track.py next`" in READY, "§1 stale")
ck.ck("readiness §1 no longer claims VAL-01 is displayed as unblocked",
      "is currently displayed as unblocked" not in READY, "old defect text remains")

# ---- 2. §9 controls -> tracker items -----------------------------------
control_tables = [t for t in tables(READY.splitlines()) if t and t[0].lstrip("| ").startswith("Control")]
ck.ck("the control map exists", len(control_tables) == 1, str(len(control_tables)))
ctrl_rows = [cells(r) for r in control_tables[0][2:]] if control_tables else []
ck.ck("the control map covers thirteen controls", len(ctrl_rows) == 13, str(len(ctrl_rows)))
required_controls = (
    "typed contract package", "migration and restore", "content-addressed artifact", "durable stage-event",
    "deterministic replay", "retry classification", "backup verification", "secrets and configuration",
    "cost reservation", "operator-review telemetry", "rights and license ledger", "publish-private-by-default",
    "reproducibility report",
)
for name in required_controls:
    row = next((r for r in ctrl_rows if name in r[0].lower()), None)
    ck.ck(f"control scheduled: {name}", row is not None, "control has no row")
    if row:
        ids = re.findall(r"`([A-Z]{3}-\d\d)`", row[1])
        ck.ck(f"control {name} points at real work", bool(ids) and all(i in BY_ID for i in ids), str(ids))
ck.ck("the new controls are in the tracker",
      all(i in BY_ID for i in ("INF-06", "INF-07", "INF-08", "INF-09", "ORC-03", "CMP-06", "ANA-07")), "missing item")
new_controls = ("INF-06", "INF-07", "INF-08", "INF-09", "ORC-03", "CMP-06", "ANA-07")
ck.ck("the seven new controls cost 16.0h",
      abs(sum(float(BY_ID[i]["effort_hours"]) for i in new_controls) - 16.0) < 0.01,
      str(sum(float(BY_ID[i]["effort_hours"]) for i in new_controls)))
ck.ck("D-19 records the chain", "D-19" in DECISIONS and "62 → **69 items**" in DECISIONS, "D-19 missing")
ck.ck("readiness quotes the live totals", f"{len(ITEMS)} items / {TOTAL_HOURS:g}h" in READY,
      f"{len(ITEMS)} / {TOTAL_HOURS:g}")

# ---- 3. the capacity calendar re-derives -------------------------------
PER_EP = (2, 4)
for cap, lo, hi in ((3, 82, 102), (5, 49, 61), (8, 31, 38)):
    want_lo = (TOTAL_HOURS + 30 * PER_EP[0]) / cap
    want_hi = (TOTAL_HOURS + 30 * PER_EP[1]) / cap
    ck.ck(f"capacity {cap}h/day -> {lo}-{hi} days", abs(want_lo - lo) < 1 and abs(want_hi - hi) < 1,
          f"{want_lo:.0f}-{want_hi:.0f}")
for band in ("**82–102 days**", "**49–61 days**", "**31–38 days**"):
    ck.ck(f"D-16 shows {band}", band in DECISIONS, band)
total_lo, total_hi = TOTAL_HOURS + 60, TOTAL_HOURS + 120
ck.ck("readiness projects the same total", f"{total_lo:g}–{total_hi:g}h" in BASELINE,
      f"{total_lo:g}-{total_hi:g}")
ck.ck("the retired 45-day window is described as retired", "retired** 45-day window" in BASELINE, "45-day claim live")

# ---- 4. preset, states, cadence language -------------------------------
ck.ck("readiness fixes the launch preset", "canonical launch preset is 1440p60" in READY, "preset unclear")
ck.ck("4K60 is registered as post-YPP everywhere",
      "post-YPP" in READY and "4K60 at launch" not in READY and "4K60 at launch" not in SPRINT, "4K60 over-promised")
ck.ck("1080p30 is an explicit fallback", "1080p30 is an explicit fallback" in READY, "fallback undocumented")
for state in ("QUARANTINED", "REPAIR_REQUIRED", "BLOCKED", "PAUSED"):
    ck.ck(f"stage machine has {state}", state in READY, state)
ck.ck("retry taxonomy is complete",
      all(w in READY for w in ("Transient:", "Repairable:", "Permanent:", "Suspected corruption:")), "taxonomy incomplete")
ck.ck("no document promises a fixed publishing rate",
      "two or three videos per day" in READY and "2-3 videos/day throughput" not in README, "README still advertises 2-3/day")
ck.ck("README lists every decision", "D-01…D-22" in README, "README decision range stale")
ck.ck("README lists the live item count", f"{len(ITEMS)}-item Master Track List" in README, "README count stale")

# ---- 5. the round-5 record ---------------------------------------------
ck.ck("the register records round 5", "## 10. Round 5" in BASELINE, "section 10 missing")
ck.ck("round 5 states the control gap", "9 of the 13 had no tracker item" in BASELINE, "gap unrecorded")
ck.ck("round 5 states the cost of closing it", "**16.0h**" in BASELINE, "cost unrecorded")

# ---- 6. the completion gate is evidence --------------------------------
gate = READY.split("## 11. Completion gate for the first episode")[-1]
numbered = re.findall(r"^\d+\. ", gate, re.M)
ck.ck("the completion gate has twelve criteria", len(numbered) == 12, str(len(numbered)))
for phrase in ("frozen snapshot", "spoken-number", "replay produces the same logical results", "operator effort"):
    ck.ck(f"gate requires: {phrase}", phrase in gate, phrase)
val_ac = BY_ID["VAL-01"]["acceptance_criteria"].lower()
for phrase in ("replay evidence", "operator review time", "artifact hashes"):
    ck.ck(f"VAL-01 acceptance criteria carry: {phrase}", phrase in val_ac, phrase)
ck.ck("the review telemetry item feeds R14", "R14" in BY_ID["ANA-07"]["acceptance_criteria"], "no rule link")
ck.ck("the drill item feeds R18", "R18" in BY_ID["INF-09"]["acceptance_criteria"], "no rule link")

sys.exit(ck.report())
