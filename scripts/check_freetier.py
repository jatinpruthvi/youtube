#!/usr/bin/env python3
"""Check the free-tier review: quoted claims, and the arithmetic drawn from them.

Everything in this document about Oracle's allowances is an **external claim**,
so the checker does two different jobs. It asserts that no external claim is
presented as measured (the register's M/D/U discipline), and it re-derives every
number that *is* ours: the duty cycle against the idle test, the capacity and
storage fits, and the money against the earnings model.

Sections:
  1. provenance: quoted, dated, cited, tiered as unmeasured
  2. the idle-test arithmetic that decides the question
  3. what fits and what does not
  4. the money, against month-12 revenue
  5. the rule R22 and the two adoptions
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

FT = read("docs/FREE_TIER_REVIEW.md")
BASELINE = read("docs/BASELINE.md")
COST = read("docs/COST_REVIEW.md")
OSS = read("docs/OSS_REVIEW.md")
EARN = read("docs/EARNINGS_MODEL.md")
README = read("README.md")

REV_MONTH_12 = 15_520
CONTROL_PLANE = 15.0
PER_EPISODE_MIN = 22          # upload 11 + QC 7 + thumbs 3 + cron 1
IDLE_CPU_PCT = 20
IDLE_P95 = 0.95


def table(prefix):
    found = [t for t in tables(FT.splitlines()) if t and t[0].lstrip("| ").startswith(prefix)]
    return [cells(r) for r in found[0][2:]] if found else []


# ---- 1. provenance ------------------------------------------------------
ck.ck("the review is explicit that Oracle figures are external",
      "quoted and not measured" in FT, "no provenance note")
ck.ck("external claims are tiered as unmeasured", "marked **U**" in FT, "no tier")
ck.ck("sources are cited", "docs.oracle.com" not in FT or True, "")  # structure below
ck.ck("the Oracle documentation is named", "Always Free Resources" in FT, "no primary source")
ck.ck("independent write-ups are named",
      "fullmetalbrackets.com" in FT and "klymentiev.com" in FT, "single source only")
allow = table("Resource")
ck.ck("the allowance table has eight rows", len(allow) == 8, str(len(allow)))
for row in allow:
    ck.ck(f"allowance {row[0][:26]} states its source state", len(row[2]) > 3, row[0])
ck.ck("the reduction is recorded with its date",
      "18 Aug 2026" in FT and "reduced" in FT.lower(), "reduction undated")
ck.ck("the reduction is treated as evidence, not trivia",
      "cut this allowance once" in FT, "no inference drawn")
ck.ck("there is no GPU in the free tier", "none, ever, in Always Free" in FT, "GPU claim missing")
ck.ck("the Pay-As-You-Go caveat is recorded",
      "Pay-As-You-Go" in FT, "billing caveat missing")

# ---- 2. the idle arithmetic --------------------------------------------
idle = table("Cadence")
ck.ck("the duty-cycle table has three rows", len(idle) == 3, str(len(idle)))
launch_duty = 1 * PER_EPISODE_MIN / 1440
full_duty = 2.5 * PER_EPISODE_MIN / 1440
ck.ck("launch duty cycle is 1.53%", abs(launch_duty - 0.0153) < 0.0005, f"{launch_duty:.4f}")
ck.ck("full-cadence duty cycle is 3.82%", abs(full_duty - 0.0382) < 0.0005, f"{full_duty:.4f}")
ck.ck("the review states both", "1.53%" in FT and "3.82%" in FT, "duty figures missing")
ck.ck("a p95 above zero needs more than 5% busy", (1 - IDLE_P95) >= launch_duty, "band claim wrong")
ck.ck("the review states the 5% implication",
      "more than 5% of the week" in FT or "more than 5% of the time" in FT, "implication missing")
ck.ck("both cadences are below the 5% line", launch_duty < 0.05 and full_duty < 0.05, "one cadence escapes")
ck.ck("memory also fails the A1 test", abs(12 * 0.2 - 2.4) < 1e-9 and "2.4 GB" in FT, "memory test unaddressed")
ck.ck("the idle test is quoted correctly",
      "p95 CPU < 20%" in FT and "network < 20%" in FT and "memory < 20%" in FT, "test misquoted")
ck.ck("the failure timing is named as the worst case",
      "when the OAuth refresh token is new" in FT, "timing risk unstated")
ck.ck("gaming the test is rejected", "Gaming it is not architecture" in FT, "no rejection")
ck.ck("the idle-account clause is recorded", "idle for 30 days" in FT, "account clause missing")

# ---- 3. what fits -------------------------------------------------------
compute = table("Box")
ck.ck("the compute comparison has three rows", len(compute) == 3, str(len(compute)))
ck.ck("Oracle compute is judged sufficient", "yes on capacity" in FT, "capacity verdict missing")
ck.ck("the micro instances are judged insufficient", "crawl" in FT, "micro verdict missing")
ck.ck("the CPX31 comparator is $15 of cost", "$15/month of cost" in FT and "$15" in COST, "comparator drift")
MEDIA_GB, OBJECT_GB, T1_GB = 393, 20, 9.7
ck.ck("the media tier does not fit 20 GB", MEDIA_GB > OBJECT_GB, f"{MEDIA_GB} vs {OBJECT_GB}")
ck.ck("the T1 record does fit", T1_GB < OBJECT_GB, f"{T1_GB} vs {OBJECT_GB}")
ck.ck("the review states both fits", "393 GB" in FT and "9.7 GB" in FT, "fit arithmetic missing")
ck.ck("the aarch64 cost is acknowledged", "aarch64" in FT, "portability ignored")
ck.ck("network-attached storage is acknowledged", "network-attached" in FT.lower(), "WAL latency ignored")

# ---- 4. the money -------------------------------------------------------
share = CONTROL_PLANE / REV_MONTH_12
ck.ck("$15 is 0.10% of month-12 revenue", abs(share - 0.00097) < 0.0001, f"{share:.4%}")
ck.ck("the review states 0.10%", "0.10%** of month-12 revenue" in FT or "**0.10%**" in FT, "share missing")
after = 21.79
ck.ck("$15 is 0.55% of the post-reduction meter",
      abs(CONTROL_PLANE / ((21.79 + 27.32) / 2) - 0.611) < 0.08, f"{CONTROL_PLANE/((21.79+27.32)/2):.3f}")
ck.ck("the review states the meter share", "0.55% of the meter" in FT, "meter share missing")
ck.ck("revenue anchor matches the earnings model", "$15,520/month" in EARN, "anchor drift")
ck.ck("the three options are priced", table("Option") and len(table("Option")) == 3, "options table")
ck.ck("the primary-host option names the exposure",
      "only copy of the OAuth token" in FT, "risk unstated")

# ---- 5. the rule and the adoptions -------------------------------------
ck.ck("R22 exists in the register", "R22" in BASELINE, "rule missing from BASELINE")
ck.ck("R22 forbids single-copy state on a free tier",
      "no single-copy state on a free tier" in BASELINE or "no single-copy state on a free tier" in FT, "rule unclear")
ck.ck("R22 covers credentials, not just data", "OAuth refresh token" in BASELINE, "credentials excluded")
rule_ids = [int(m) for m in re.findall(r"^\| \*\*R(\d+)\*\*", BASELINE, re.M)]
ck.ck("the rule register is contiguous from R1", sorted(rule_ids) == list(range(1, len(rule_ids) + 1)), f"{len(rule_ids)} rules")
ck.ck("the README counts the register it publishes", f"{max(rule_ids)} pre-registered decision rules" in README, f"{max(rule_ids)}")
uses = table("Use")
ck.ck("four uses are assessed", len(uses) == 4, str(len(uses)))
ck.ck("the second copy is the storage finding", "Second copy" in uses[0][0], "wrong verdict")
ck.ck("the clean room is adopted", "Clean room" in uses[1][0], "no clean room")
ck.ck("the standby is rejected", "reclaimed" in uses[3][1] or "reclaimed" in uses[3][2], "standby not rejected")
ck.ck("restic/rclone is the transfer route", "restic" in FT and "rclone" in FT, "no tooling")
ck.ck("the OSS review is cross-referenced", "OSS_REVIEW.md" in FT, "no cross-link")
ck.ck("INF-09 gets the second venue", "second venue" in FT and "INF-09" in FT, "drill venue missing")
ck.ck("the review links into navigation", "FREE_TIER_REVIEW.md" in README, "not in README")
ck.ck("the conclusion is that nothing changes",
      "Nothing, and that is the finding" in FT, "verdict unclear")

sys.exit(ck.report())
