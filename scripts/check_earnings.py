#!/usr/bin/env python3
"""Re-derive every figure in docs/EARNINGS_MODEL.md from the register's constants.

The earnings document is the one an owner reads to decide whether to keep going,
so its numbers get the same treatment as the forecast's: computed here, from
BASELINE.md's band and the tracker's cadence, and compared with the text.

Sections:
  1. the identity and the RPM band conversions
  2. the monthly ladder rows
  3. the arrival months for all nine v x RPM combinations
  4. the stream shares (Shorts is noise, ancillary is on trial)
  5. the cash-timing claims and the pre-YPP zero
"""

import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

EARN = read("docs/EARNINGS_MODEL.md")
BASELINE = read("docs/BASELINE.md")

GOAL = 1500.0
COST = 85.0
RPM_AD = 10.50
AD_SHARE = 0.78
RPM_TOTAL = RPM_AD / AD_SHARE              # 13.46
BAND_TOTAL = (8.00, 16.00)                 # $6.24/$12.48 divided back by 0.78
V_BAND = (40, 61, 94)
V_BASE = 61


def library(month: int) -> int:
    """30 videos a month for six months, then 75 a month once R20 passes."""
    return 30 * month if month <= 6 else 180 + 75 * (month - 6)


def arrival_month(v: int, rpm: float) -> int:
    need = GOAL * 1000 / (v * rpm)
    m = 1
    while library(m) < need:
        m += 1
    return m


# ---- 1. the identity ----------------------------------------------------
ck.ck("RPM_total is the ad-side figure divided back", abs(RPM_TOTAL - 13.4615) < 0.001, f"{RPM_TOTAL:.4f}")
ck.ck("the band divides back to $8.00-$16.00",
      abs(6.24 / AD_SHARE - BAND_TOTAL[0]) < 0.001 and abs(12.48 / AD_SHARE - BAND_TOTAL[1]) < 0.001,
      f"{6.24/AD_SHARE:.2f}-{12.48/AD_SHARE:.2f}")
ck.ck("register keeps the ad-side band", "6.24" in BASELINE and "12.48" in BASELINE, "band missing")
for token in ("$13.46", "$8.00", "$16.00", "revenue/month = library videos × views per video per day × 30 × RPM_total / 1000"):
    ck.ck(f"model states {token}", token in EARN, token)
ck.ck("the model tiers both revenue inputs as unmeasured",
      "**U** — unmeasured; retired by `VAL-01` Day 17" in EARN and "retired at YPP approval" in EARN,
      "status tiers missing")

# ---- 2. the monthly ladder ---------------------------------------------
ladder = next(t for t in tables(EARN.splitlines()) if t and t[0].lstrip("| ").startswith("Month | Library"))
rows = [cells(r) for r in ladder[2:]]
ck.ck("the ladder has ten rows", len(rows) == 10, str(len(rows)))
seen = {}
for r in rows:
    seen[int(r[0])] = (r[1].replace(",", ""), r[2].replace(",", ""), r[3], r[4], r[5])
ck.ck("the ladder covers the documented months", set(seen) == {1, 2, 3, 6, 9, 12, 18, 24, 28, 36}, str(sorted(seen)))
for month, (lib_cell, views_cell, day_cell, month_cell, profit_cell) in seen.items():
    lib = library(month)
    views = lib * V_BASE
    day = views * RPM_TOTAL / 1000
    ck.ck(f"month {month} library is {lib}", lib_cell == str(lib), lib_cell)
    ck.ck(f"month {month} views/day is {views:,}", views_cell == str(views), views_cell)
    ck.ck(f"month {month} day revenue is ${day:,.0f}/day",
          day_cell == f"${day:,.0f}/day", day_cell)
    ck.ck(f"month {month} month revenue is ${day*30:,.0f}/month",
          month_cell == f"${day*30:,.0f}/month", month_cell)
    ck.ck(f"month {month} profit is ${day*30-COST:,.0f}/month",
          profit_cell == f"${day*30-COST:,.0f}/month", profit_cell)
ck.ck("the goal month is the first that clears $1,500/day",
      library(27) * V_BASE * RPM_TOTAL / 1000 < GOAL <= library(28) * V_BASE * RPM_TOTAL / 1000,
      f"{library(27)*V_BASE*RPM_TOTAL/1000:.0f}")
ck.ck("the model calls out the 1,827-video library", "1,827 videos" in EARN, "library size missing")
ck.ck("cost is under 1% of revenue by month 12",
      (COST / (library(12) * V_BASE * RPM_TOTAL / 1000 * 30)) < 0.01,
      f"{COST/(library(12)*V_BASE*RPM_TOTAL/1000*30):.4%}")

# ---- 3. arrival months --------------------------------------------------
arrival_tbl = next(t for t in tables(EARN.splitlines()) if t and t[0].lstrip("| ").startswith("`v` |"))
arr_rows = [cells(r) for r in arrival_tbl[2:]]
ck.ck("the arrival table has three v rows", len(arr_rows) == 3, str(len(arr_rows)))
for r in arr_rows:
    v = int(re.sub(r"[*` ]", "", r[0]))
    for rpm, cell in zip(BAND_TOTAL + (RPM_TOTAL,), (r[1], r[3], r[2])):
        want = arrival_month(v, rpm)
        ck.ck(f"v={v} at ${rpm:.2f} arrives in month {want}", f"month {want}" in cell, cell)
ck.ck("six of nine combinations land by month 36",
      sum(1 for v in V_BAND for rpm in (BAND_TOTAL[0], RPM_TOTAL, BAND_TOTAL[1]) if arrival_month(v, rpm) <= 36) == 6,
      "count changed")
ck.ck("the model states the six-of-nine claim", "Six of the nine combinations" in EARN, "claim missing")
ck.ck("the floor case is 67 months", arrival_month(40, 8.00) == 67, str(arrival_month(40, 8.00)))
ck.ck("the model states the 67-month floor", "67 months" in EARN, "floor unstated")

# ---- 4. the streams -----------------------------------------------------
shorts_share = (0.5 * 0.15) / RPM_TOTAL
ck.ck("Shorts are at most 0.6% of revenue", shorts_share < 0.006, f"{shorts_share:.2%}")
ck.ck("the model caps Shorts explicitly", "0.56% of total" in EARN and "≤ 0.6%" in EARN, "shorts share missing")
ck.ck("Facebook is modelled at zero", "$0 modelled" in EARN, "FB not zeroed")
ck.ck("ancillary is on trial, not in the base", "counts it at zero" in EARN and "R11" in EARN, "ancillary not gated")
ck.ck("the model says the answer is one stream",
      "YouTube long-form AdSense.**" in EARN, "the one-stream conclusion is missing")

# ---- 5. cash timing -----------------------------------------------------
ck.ck("months 1-2 are pre-YPP and earn nothing", "$0 — pre-YPP" in EARN, "pre-YPP zero missing")
ck.ck("first cash lands in month 4 at base", "**first payment**, month 3's earnings" in EARN, "cash lag missing")
ck.ck("the payment mechanics are stated", "21st" in EARN and "$100" in EARN, "AdSense mechanics missing")
ypp_1pct, ypp_half = math.ceil(100_000 / (30 * V_BASE * 30)), math.ceil(200_000 / (30 * V_BASE * 30))
ck.ck("YPP timing at 1% is month 2", ypp_1pct == 2, str(ypp_1pct))
ck.ck("YPP timing at 0.5% is month 4", ypp_half == 4, str(ypp_half))
ck.ck("the gate month table uses those numbers",
      "at 0.5% conversion month 4" in EARN and "watch hours clear in month 1" in EARN, "gate timing missing")

# ---- 6. wired into the register ----------------------------------------
for rule in ("R2", "R7", "R9", "R11", "R13", "R15", "R20"):
    ck.ck(f"the model cites {rule}", rule in EARN, rule)
ck.ck("R7 is named as the thing that rewrites the ladder", "`R7` is the rule that keeps this document alive" in EARN,
      "no rewrite rule")
ck.ck("README links the earnings model", "EARNINGS_MODEL.md" in read("README.md"), "not in navigation")

sys.exit(ck.report())
