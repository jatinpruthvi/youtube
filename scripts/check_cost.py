#!/usr/bin/env python3
"""Re-derive the cost review from the same constants as the forecast.

A cost document is where a plan quietly deletes the insurance, so every line is
recomputed here: the cap versus the meter at both cadences, what each neutral
lever saves, what each rejected saving would cost, the budget line that breaches
at scale, and the labour multiple that makes the whole exercise small.

Sections:
  1. the stack: cap, meter at 30 and at 75 episodes
  2. the neutral levers and the post-reduction meter
  3. the rejected savings, each with its price
  4. the model line that breaches at scale
  5. labour, unit economics and the stop rule
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

COST = read("docs/COST_REVIEW.md")
BASELINE = read("docs/BASELINE.md")
DESIGN = read("docs/SYSTEM_DESIGN.md")
EARN = read("docs/EARNINGS_MODEL.md")

CPX41, CPX31 = 27.0, 15.0
GPU_CAP, STOR_CAP, LLM_CAP = 35.0, 5.0, 10.0
GPU_30, GPU_75 = (2.18, 3.91), (5.40, 9.80)
ST_30, ST_75 = (1.29, 2.40), (3.21, 5.90)
LLM_PER_EP = 0.30
EPS_30, EPS_75 = 30, 75
REV_MONTH_12 = 15_520
BUILD_HOURS = 186.5
WAGE = 20.0


def meter(cpx, gpu, st, eps):
    return cpx + gpu[0] + st[0] + eps * LLM_PER_EP, cpx + gpu[1] + st[1] + eps * LLM_PER_EP


cap = CPX41 + GPU_CAP + STOR_CAP + LLM_CAP
m30 = meter(CPX41, GPU_30, ST_30, EPS_30)
m75 = meter(CPX41, GPU_75, ST_75, EPS_75)

# ---- 1. the stack -------------------------------------------------------
ck.ck("the reservation is $77 before L1", cap == 77.0, f"{cap}")
ck.ck("the meter at 30 episodes is $39.5-$42.3", abs(m30[0] - 39.47) < 0.05 and abs(m30[1] - 42.31) < 0.05,
      f"{m30[0]:.2f}-{m30[1]:.2f}")
ck.ck("the meter at 75 episodes is $58.1-$65.2", abs(m75[0] - 58.10) < 0.05 and abs(m75[1] - 65.20) < 0.05,
      f"{m75[0]:.2f}-{m75[1]:.2f}")
ck.ck("the cap is 1.8-2.0x the meter at 30", abs(cap / m30[1] - 1.82) < 0.05 and abs(cap / m30[0] - 1.95) < 0.05,
      f"{cap/m30[0]:.2f}-{cap/m30[1]:.2f}")
ck.ck("the review states both ratios", "1.8–2.0×" in COST, "ratio missing")
ck.ck("slack at 75 episodes is $11.80", abs(77 - m75[1] - 11.80) < 0.05, f"{77-m75[1]:.2f}")
ck.ck("the review states the 75-episode slack", "$11.80" in COST, "slack missing")
ck.ck("storage tiers come from the design", "§8" in COST and "T2 media" in DESIGN, "no tier reference")

# ---- 2. the neutral levers ---------------------------------------------
l1 = CPX41 - CPX31
l2_30 = (0.25 * EPS_30 * LLM_PER_EP, 0.50 * EPS_30 * LLM_PER_EP)
l2_75 = (0.25 * EPS_75 * LLM_PER_EP, 0.50 * EPS_75 * LLM_PER_EP)
l3_30, l3_75 = (0.60, 1.00), (1.50, 2.50)
l4_30, l4_75 = (0.14, 0.18), (0.35, 0.45)
save30 = (l1 + l2_30[0] + l3_30[0] + l4_30[0], l1 + l2_30[1] + l3_30[1] + l4_30[1])
save75 = (l1 + l2_75[0] + l3_75[0] + l4_75[0], l1 + l2_75[1] + l3_75[1] + l4_75[1])
ck.ck("L1 saves $12 a month", l1 == 12.0, f"{l1}")
ck.ck("L2 saves $2.25-$4.50 at 30 episodes", abs(l2_30[0] - 2.25) < 0.01 and abs(l2_30[1] - 4.50) < 0.01, str(l2_30))
ck.ck("L2 saves $5.63-$11.25 at 75 episodes", abs(l2_75[0] - 5.625) < 0.01 and abs(l2_75[1] - 11.25) < 0.01, str(l2_75))
ck.ck("total neutral saving is $14.99-$17.68 at 30", abs(save30[0] - 14.99) < 0.01 and abs(save30[1] - 17.68) < 0.01,
      f"{save30[0]:.2f}-{save30[1]:.2f}")
ck.ck("total neutral saving is $19.48-$26.20 at 75", abs(save75[0] - 19.48) < 0.01 and abs(save75[1] - 26.20) < 0.01,
      f"{save75[0]:.2f}-{save75[1]:.2f}")
after30 = (m30[0] - save30[1], m30[1] - save30[0])
after75 = (m75[0] - save75[1], m75[1] - save75[0])
ck.ck("the post-reduction meter is $21.79-$27.32 at 30",
      abs(after30[0] - 21.79) < 0.02 and abs(after30[1] - 27.32) < 0.02, f"{after30[0]:.2f}-{after30[1]:.2f}")
ck.ck("the post-reduction meter is $31.90-$45.72 at 75",
      abs(after75[0] - 31.90) < 0.02 and abs(after75[1] - 45.72) < 0.02, f"{after75[0]:.2f}-{after75[1]:.2f}")
ck.ck("headroom under the envelope at 75 is $54.28", abs(100 - after75[1] - 54.28) < 0.05, f"{100-after75[1]:.2f}")
ck.ck("the review states that headroom", "$54.28" in COST, "headroom missing")
ck.ck("L2 is conditional on a batch tier", "conditional**" in COST and "batch tier" in COST, "condition dropped")
ck.ck("L2 never touches the script call", "never the script" in COST, "script quality at risk")
ck.ck("L1 moves QC to the worker", "moves to the GPU worker" in COST, "QC contention unaddressed")

# ---- 3. the rejected savings -------------------------------------------
levers = next(t for t in tables(COST.splitlines()) if t and t[0].lstrip("| ").startswith("Rejected saving"))
rows = [cells(r) for r in levers[2:]]
ck.ck("six savings are explicitly rejected", len(rows) == 6, str(len(rows)))
for row in rows:
    ck.ck(f"rejection {row[0][:28]} carries a price", "$" in row[1], row[1])
    ck.ck(f"rejection {row[0][:28]} says what it costs", len(row[2]) > 50, row[0])
joined = " ".join(" ".join(r) for r in rows).lower()
for token in ("cpu-only rendering", "1080p30", "spot gpu", "cheaper model tier", "human approval gate", "backblaze"):
    ck.ck(f"rejects {token}", token in joined, token)
ck.ck("the approval gate is named as the largest line",
      "$1,200–$6,000/month of value" in COST, "labour not priced in the rejection table")
ck.ck("CPU rendering rejection cites the blueprint measurement",
      "10–20 hours per 4K60 video" in COST, "no evidence")
ck.ck("the insurance items are listed as a floor", "§7. The floor" in COST or "## 7. The floor" in COST, "no floor")
for item in ("AUD-06", "CMP-06", "CMP-02", "QAG-02", "INF-08"):
    ck.ck(f"floor protects {item}", item in COST, item)

# ---- 4. the line that breaches at scale --------------------------------
llm75 = EPS_75 * LLM_PER_EP
ck.ck("the model line breaches at 75 episodes", llm75 > LLM_CAP, f"{llm75}")
ck.ck("the breach is $12.50 and 125%", abs((llm75 - LLM_CAP) - 12.5) < 0.01 and abs(llm75 / LLM_CAP - 2.25) < 0.01,
      f"{llm75:.2f} / {llm75/LLM_CAP:.2f}x")
ck.ck("the review states the 125% breach", "125% breach" in COST, "breach unstated")
ck.ck("D-07's proof is quoted correctly", "30 episodes × $0.30 = $9.00" in COST, "no quote")
ck.ck("the fix is a unit cost, not an allowance",
      "unit cost, not a monthly allowance" in COST, "fix missing")
ck.ck("the plan's cadence is the 75-episode ramp",
      "75 by month 10" in COST or "75 by month 10" in BASELINE or "month 10" in BASELINE, "cadence unstated")

# ---- 5. labour, unit economics, the stop rule --------------------------
labour = (EPS_30 * 2, EPS_30 * 4)
ck.ck("review is 60-120 hours a month", labour == (60, 120), str(labour))
ck.ck("review is worth $1,200-$2,400", abs(labour[0] * WAGE - 1200) < 1 and abs(labour[1] * WAGE - 2400) < 1,
      str([h * WAGE for h in labour]))
ck.ck("labour is 44-110x the infra line",
      abs(labour[0] * WAGE / after30[1] - 43.9) < 0.5 and abs(labour[1] * WAGE / after30[0] - 110.1) < 0.6,
      f"{labour[0]*WAGE/after30[1]:.0f}x-{labour[1]*WAGE/after30[0]:.0f}x")
ck.ck("the review states the multiple", "44–110×" in COST, "multiple missing")
ck.ck("build labour is $3,730 at $20/h", abs(BUILD_HOURS * WAGE - 3730) < 1, f"{BUILD_HOURS*WAGE:.0f}")
ck.ck("build is 11-14x a year of infra",
      abs(BUILD_HOURS * WAGE / (after30[1] * 12) - 11.4) < 0.2 and abs(BUILD_HOURS * WAGE / (after30[0] * 12) - 14.3) < 0.2,
      f"{BUILD_HOURS*WAGE/(after30[1]*12):.1f}x-{BUILD_HOURS*WAGE/(after30[0]*12):.1f}x")
ck.ck("the review states the yearly comparison", "11–14×" in COST, "year comparison missing")
share_lo, share_hi = after30[0] / REV_MONTH_12, after30[1] / REV_MONTH_12
ck.ck("infra is 0.14-0.18% of month-12 revenue", abs(share_lo - 0.001404) < 0.0002 and abs(share_hi - 0.001760) < 0.0002,
      f"{share_lo:.4%}")
ck.ck("the review states the revenue share", "0.14–0.18%" in COST, "share missing")
ck.ck("the revenue anchor matches the earnings model", "$15,520/month" in EARN and "$517/day" in EARN, "anchor drift")
unit = (after30[0] / EPS_30, after30[1] / EPS_30)
ck.ck("unit cost is $0.73-$0.91 an episode", abs(unit[0] - 0.726) < 0.01 and abs(unit[1] - 0.911) < 0.01,
      f"{unit[0]:.2f}-{unit[1]:.2f}")
ck.ck("unit cost falls to $0.43-$0.61 at 75",
      abs(after75[0] / EPS_75 - 0.425) < 0.01 and abs(after75[1] / EPS_75 - 0.610) < 0.01,
      f"{after75[0]/EPS_75:.2f}-{after75[1]/EPS_75:.2f}")
ck.ck("the review explains why unit cost falls", "falls** with cadence" in COST or "falls* with cadence" in COST
      or "unit cost *falls* with cadence" in COST, "amortisation unexplained")
ck.ck("R21 is pre-registered in the register", "R21" in BASELINE, "rule missing from BASELINE")
ck.ck("R21 stops optimisation at YPP", "cost optimisation stops" in COST and "YPP approval" in COST, "stop rule unclear")
ck.ck("the cost review is linked from the README", "COST_REVIEW.md" in read("README.md"), "not in navigation")

# ---- vocabulary (D-20, R23) --------------------------------------------
res_after = CPX31 + GPU_CAP + STOR_CAP + LLM_CAP
ck.ck("the post-L1 reservation is $65", abs(res_after - 65.0) < 1e-9, f"{res_after}")
ck.ck("the ledger does not call the column a cap", "Plan cap" not in COST, "Plan cap")
ck.ck("the ledger names its column a reservation", "| Line | Reservation |" in COST, "header not renamed")
ck.ck("the ledger defines all three words", all(w in COST for w in ("**reservation**", "**envelope**", "**meter**")), "vocabulary thin")
ck.ck("the ledger retires the word cap", '"The cap" is retired as a word' in COST, "no retirement note")
ck.ck("the ledger points at D-20 and R23", "`D-20`" in COST and "`R23`" in COST, "no pointers")
ck.ck("the ledger names L1 as what moves it to $65", "$65/month of cost" in COST and "`L1`" in COST, "L1 unlinked")


sys.exit(ck.report())
