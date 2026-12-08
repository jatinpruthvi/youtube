#!/usr/bin/env python3
"""Check the pre-freeze gate: what still blocks a final architecture.

Two of the seven gates were closed by correcting a *belief* rather than building
something, so this script asserts the corrections as hard as the work: the
reversed private-lock verdict, the 2026 quota costs, and the seven-day refresh
token that no document had noticed. Every figure is re-derived from the method
costs and the plan's cadence, not read back from the prose.

Sections:
  1. the gate table and its statuses
  2. G1: the OAuth token lifetime, and that the fix is scheduled
  3. G2: the stale blocker that was removed
  4. G3: the publish quota, derived
  5. G4-G7: the measurement, the freeze, the reconciliations, the deferral
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

GATE = read("docs/PRE_FREEZE_GATE.md")
ARCH = read("docs/ARCHITECTURE.md")
BASELINE = read("docs/BASELINE.md")
SPRINT = read("docs/SPRINT_30_DAYS.md")
DESIGN = read("docs/SYSTEM_DESIGN.md")
README = read("README.md")
AGENTS = read("AGENTS.md")
ITEMS = read("tracker/items.json")

# YouTube Data API v3 method costs and buckets (2026 rule)
UPLOAD_BUCKET = 100          # videos.insert calls per day
GENERAL_BUCKET = 10_000      # units per day, everything else
CAPTION_INS = 400
CAPTION_UPD = 450
SET_THUMB = 50
PLAYLIST_INS = 50
VIDEO_UPD = 50
CAPTION_TRACKS = 7           # en, de, fr, ja + es-419, pt-BR, hi
THUMB_SETS = 3
CADENCE_75 = 75 / 30         # episodes per day at 75 a month


def table(prefix):
    found = [t for t in tables(GATE.splitlines()) if t[0].lstrip("| ").startswith(prefix)]
    return [cells(r) for r in found[0][2:]] if found else []


# ---- 1. the gate table -------------------------------------------------
gates = table("Gate")
ck.ck("the gate has seven rows", len(gates) == 7, str(len(gates)))
for i, row in enumerate(gates, 1):
    ck.ck(f"gate G{i} is numbered", row[0].strip("* ") == f"G{i}", row[0])
status = {r[0].strip("* "): r[2] for r in gates}
ck.ck("G1 is settled in design, open in the console", "OPEN" in status["G1"] and "console action" in status["G1"], status["G1"])
ck.ck("G1 hands off to the credential design", "OAUTH_DESIGN.md" in status["G1"] and "`D-22`" in status["G1"], "no handoff")
ck.ck("G2 is closed by a stale belief", "CLOSED" in status["G2"] and "stale" in status["G2"], status["G2"])
ck.ck("G3 is closed by derivation", "CLOSED" in status["G3"] and "derived" in status["G3"], status["G3"])
ck.ck("G4 needs a measurement", "OPEN" in status["G4"] and "provisioning run" in status["G4"], status["G4"])
ck.ck("G5 is frozen in specification, enforced by INF-06", "CLOSED" in status["G5"] and "`INF-06`" in status["G5"], status["G5"])
ck.ck("G7 is deferred, not open", "DEFERRED" in status["G7"], status["G7"])
ck.ck("every gate names what it blocks", all(len(r[3]) > 3 for r in gates), "a gate blocks nothing")
ck.ck("the five conditions of final are stated", len(table("# | Condition")) == 5, "definition missing")
ck.ck("final is not 'no more edits'", 'Not "no more edits"' in GATE, "no definition")
ck.ck("VAL-01 is the acceptance test", "VAL-01" in GATE and "D-02" in GATE, "no first-episode gate")

# ---- 2. G1: the seven-day token ---------------------------------------
ck.ck("G1 quotes Google's rule", "issued a refresh token expiring in 7 days" in GATE, "no primary quote")
ck.ck("G1 is sourced and dated", "identity/protocols/oauth2" in GATE and "2026-11-19" in GATE, "undated source")
ck.ck("the lifetime is tabulated", "| Refresh-token lifetime in `Testing` status | **7 days** |" in GATE, "no table row")
ck.ck("the detection field is named", "refresh_token_expires_in: 604800" in GATE, "no field")
ck.ck("604800 seconds is seven days", 604800 == 7 * 24 * 3600, "arithmetic")
ck.ck("the canary threshold is stated", "**5 days**" in GATE, "no canary")
ck.ck("the failure mode is named", "looks like an auth error, not like an expiry" in GATE, "silent failure")
ck.ck("the fix is an account action", "account action, not code" in GATE, "fix unclear")
ck.ck("verification is separated from publishing status", "verification is a *separate*" in GATE, "conflated")
ck.ck("manual weekly re-auth is rejected", "A cron job that re-authorises weekly by hand" in GATE, "no rejection")
ck.ck("G1 ties back to A7 and R22", "`A7`" in GATE and "`R22`" in GATE, "no design link")
ck.ck("INF-03's criterion now carries it", "refresh_token_expires_in" in ITEMS and "OAUTH_DESIGN.md" in ITEMS, "AC not extended")

# ---- 3. G2: the blocker that is not ----------------------------------
ck.ck("the reversal date is recorded", "2 November 2026" in GATE, "no date")
ck.ck("the original rule's date is recorded", "28 July 2020" in GATE, "no history")
ck.ck("the current wording is quoted", "not restricted to private viewing mode" in GATE, "no quote")
ck.ck("the audit is scoped to quota only", "quota above the default" in GATE, "audit still a publish blocker")
ck.ck("the phantom is explicitly forbidden", "**Do not add this blocker.**" in GATE, "re-addable")
ck.ck("the correction is compared to the Oracle error", "Oracle 4 OCPU/24 GB" in GATE, "no precedent")
ck.ck("the real remaining constraints are named", "100-test-user cap" in GATE, "nothing named")

# ---- 4. G3: the quota, derived ---------------------------------------
quota = table("Call")
ck.ck("the quota table has five cost rows plus a total", len(quota) == 6, str(len(quota)))
ck.ck("captions are 7 x 400", CAPTION_TRACKS * CAPTION_INS == 2800 and "| **2,800** |" in GATE, "caption cost")
ck.ck("thumbnails are 3 x 50", THUMB_SETS * SET_THUMB == 150 and "| 150 |" in GATE, "thumbnail cost")
units = CAPTION_TRACKS * CAPTION_INS + THUMB_SETS * SET_THUMB + PLAYLIST_INS + VIDEO_UPD
ck.ck("the per-episode total is 3,050 units", units == 3050 and "**3,050**" in GATE, str(units))
per_day = GENERAL_BUCKET / units
ck.ck("that is 3.27 episodes a day", abs(per_day - 3.2787) < 0.001 and "**3.27**" in GATE, f"{per_day:.4f}")
ck.ck("the plan's cadence is 2.5 a day", abs(CADENCE_75 - 2.5) < 1e-9 and "**2.5/day**" in GATE, f"{CADENCE_75}")
share = CADENCE_75 * units / GENERAL_BUCKET
ck.ck("which uses 76% of the general bucket", abs(share - 0.7625) < 0.001 and "**76%**" in GATE, f"{share:.4f}")
headroom = (GENERAL_BUCKET - CADENCE_75 * units) / units
ck.ck("headroom is 0.77 episodes", abs(headroom - 0.7787) < 0.001 and "**0.77 episodes/day**" in GATE, f"{headroom:.4f}")
ck.ck("the upload bucket is not the constraint", "40×" in GATE and UPLOAD_BUCKET / CADENCE_75 == 40, "bucket claim")
ck.ck("captions.update costs more than insert", CAPTION_UPD > CAPTION_INS and "**450**" in GATE, "retry cost unstated")
ck.ck("the quota day is Pacific, not UTC", "midnight Pacific" in GATE and "`A9`" in GATE, "UTC assumption")
ck.ck("R24 is registered", "| **R24** |" in BASELINE, "R24 missing")
ck.ck("R24 carries the derived numbers", "3,050" in BASELINE and "3.27" in BASELINE and "76%" in BASELINE, "rule underived")
ck.ck("R24 makes quotaExceeded a stop signal", "never retry" in BASELINE and "`quotaExceeded`" in BASELINE, "retry allowed")
ck.ck("PUB-01's criterion carries the budget", "3,050 general units" in ITEMS and "`R24`" in ITEMS, "AC not extended")

# ---- 5. G4-G7 ---------------------------------------------------------
meas = table("To measure")
ck.ck("three things are to be measured", len(meas) == 3, str(len(meas)))
ck.ck("cold start is one of them", "cold-start" in meas[0][0], "cold start missing")
ck.ck("the dollar rate is another", "dollars per GPU-hour" in meas[1][0], "rate missing")
ck.ck("the GPU costs are labelled assumed until then", "assumed" in GATE and "list price" in GATE, "no label")
ck.ck("the freeze is the contracts", "`contracts/`" in GATE and "eleven" in GATE, "freeze undefined")
ck.ck("the design's contract count is eleven", "the eleven typed boundary models" in DESIGN or "eleven" in DESIGN, "count drift")
ck.ck("the sprint gate is repointed at the ledger", "100–115" not in SPRINT and "COST_REVIEW.md" in SPRINT, "stale band")
ck.ck("the deferral cites the audit", "ARCHITECTURE_AUDIT.md" in GATE, "no cross-link")
ck.ck("the deferral refuses to invent a threshold", "twelfth undrived rule" in GATE, "threshold invented")
ck.ck("the order of operations is stated", "G1 before any publish code" in GATE, "no order")
ck.ck("the gate is routed from README", "PRE_FREEZE_GATE.md" in README, "not in README")
ck.ck("the gate is routed from AGENTS", "PRE_FREEZE_GATE.md" in AGENTS, "not in AGENTS")
rule_ids = [int(m) for m in re.findall(r"^\| \*\*R(\d+)\*\*", BASELINE, re.M)]
ck.ck("the gate was written at R24 or later", max(rule_ids) >= 24, str(max(rule_ids)))
ck.ck("the rule count is derived, not typed", f"{max(rule_ids)} pre-registered decision rules" in README
      and f"{max(rule_ids)} pre-registered" in AGENTS, "count drift")

sys.exit(ck.report())
