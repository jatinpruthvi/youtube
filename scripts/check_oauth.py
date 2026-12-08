#!/usr/bin/env python3
"""Check the credential design: the seven-day trap, and the fix that cannot regress.

The claims here are external and dated, so the script asserts three different
kinds of thing: that the document says which is Google's statement and which is
a third party's observation; that the decision it produces is the irreversible
one chosen deliberately; and that the runtime contract around the credential is
scheduled work rather than a paragraph.

Sections:
  1. provenance: dated evidence, and observed vs documented kept apart
  2. the decision D-22 and why Personal beats publishing to production
  3. the mint procedure (headless, PKCE, the assertion)
  4. the runtime contract, the taxonomy and the recovery
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

OA = read("docs/OAUTH_DESIGN.md")
GATE = read("docs/PRE_FREEZE_GATE.md")
DECISIONS = read("docs/DECISIONS.md")
BASELINE = read("docs/BASELINE.md")
README = read("README.md")
AGENTS = read("AGENTS.md")
ITEMS = read("tracker/items.json")

SEVEN_DAYS = 7 * 24 * 3600


def table(prefix):
    found = [t for t in tables(OA.splitlines()) if t[0].lstrip("| ").startswith(prefix)]
    return [cells(r) for r in found[0][2:]] if found else []


# ---- 1. provenance -----------------------------------------------------
facts = table("Fact")
ck.ck("the evidence table has ten facts", len(facts) == 10, str(len(facts)))
ck.ck("every fact states its evidence", all(len(r[1]) > 8 for r in facts), "a fact has no source")
ck.ck("every fact states its consequence", all(len(r[2]) > 8 for r in facts), "a fact has no use")
ck.ck("the check date is stated", "2026-11-24" in OA, "undated")
ck.ck("Google's own document is dated", "2026-11-19" in OA, "no dated primary source")
ck.ck("observed evidence is labelled as such", "observed" in OA.lower(), "opinion presented as fact")
ck.ck("the 7-day claim is Google's", "expiring in 7 days" in OA, "no primary quote")
ck.ck("604800 is seven days", SEVEN_DAYS == 604800, str(SEVEN_DAYS))
ck.ck("the Personal-mode quote is present", "not subject to the OAuth user cap or 7-day test user token expiration" in OA, "no quote")
ck.ck("the one-way nature is quoted", "cannot be changed to External or Internal" in OA, "irreversibility unstated")
ck.ck("the 100-token cap is recorded", "100 refresh tokens" in OA, "cap missing")
ck.ck("the six-month rule is recorded", "six months" in OA, "ageing rule missing")
ck.ck("the OOB shutdown is recorded", "Jan 2023" in OA, "dead flow unmentioned")
ck.ck("the revoke observation is attributed", "third-party" in OA.lower(), "observation unattributed")

# ---- 2. the decision ---------------------------------------------------
ck.ck("D-22 exists", "## D-22" in DECISIONS and "| **D-22** |" in DECISIONS, "decision missing")
ck.ck("D-22 names Personal mode", "`Personal`" in DECISIONS, "option unnamed")
ck.ck("D-22 forbids Testing for the pipeline", "never used for the pipeline" in DECISIONS, "Testing allowed")
ck.ck("D-22 explains why the property beats the setting", "cannot regress" in DECISIONS, "no rationale")
opts = table("Option")
ck.ck("four options are compared", len(opts) == 4, str(len(opts)))
ck.ck("Testing is marked forbidden", "forbidden" in opts[0][4], opts[0][4])
ck.ck("Personal is adopted", "adopted" in opts[2][4], opts[2][4])
ck.ck("service accounts are ruled out with a reason", "no Workspace domain" in opts[3][4], opts[3][4])
ck.ck("publishing is called reversible", "reversible" in opts[1][3] or "reversib" in opts[1][3].lower(), "reversibility hidden")
ck.ck("the decision prefers the non-regressing fix", "cannot regress" in OA, "no preference stated")

# ---- 3. the mint procedure --------------------------------------------
steps = table("Route")
ck.ck("three mint routes are compared", len(steps) == 3, str(len(steps)))
ck.ck("paste-the-URL-back is the default", "default" in steps[0][2], "no default route")
ck.ck("device flow is unverified, not adopted", "unverified" in steps[2][2] or "do not build" in steps[2][2], "device flow overclaimed")
ck.ck("PKCE is required", "PKCE `S256`" in OA, "no PKCE")
ck.ck("offline access is required", "`access_type=offline`" in OA, "no offline flag")
ck.ck("a forced prompt is called out as harmful", "walks toward the 100-token cap" in OA, "prompt hazard unstated")
ck.ck("the mint assertion is shown", "refresh_token_expires_in" in OA and "raise SystemExit" in OA, "no assertion")
ck.ck("the assertion refuses a 7-day token", "token is on a 7-day clock" in OA, "assertion weak")
ck.ck("re-consent after a status change is required", "keeps its 7-day clock" in OA, "stale-token trap unstated")

# ---- 4. runtime, taxonomy, recovery -----------------------------------
runtime = table("Control")
ck.ck("five runtime controls", len(runtime) == 5, str(len(runtime)))
ck.ck("the canary is daily", "**daily**" in runtime[0][1], runtime[0][1])
ck.ck("the canary is a real token call", "real token call" in runtime[0][0], "cached check")
ck.ck("invalid_grant degrades, it does not retry", "DEGRADED" in runtime[0][2] and "No automatic re-consent" in runtime[0][2], "retry behaviour")
ck.ck("the daily call is the six-month keep-alive", "keep-alive" in runtime[1][2], "ageing not covered")
ck.ck("scope drift fails loudly", "scope drift" in runtime[3][0].lower(), "scope drift missing")
tax = table("Symptom")
ck.ck("five failure modes are tabulated", len(tax) == 5, str(len(tax)))
ck.ck("quota is separated from auth", "R24" in tax[4][2], "quota mistaken for auth")
ck.ck("the 7-day symptom is recognisable", "exactly 7 days" in tax[1][0], "symptom unnamed")
ck.ck("recovery is bounded", "ten-minute" in OA or "ten minutes" in OA, "recovery unbounded")
ck.ck("the channel is named as the irreplaceable asset", "lost **channel**" in OA, "risk unnamed")
ck.ck("never revoke is stated", "`/revoke`" in OA and "never" in OA.lower(), "revoke hazard unstated")

# ---- 5. wired into the plan -------------------------------------------
ck.ck("the gate now points at the design", "OAUTH_DESIGN.md" in GATE, "gate not linked")
ck.ck("G1 is settled but open", "one console action, design settled" in GATE, "status unclear")
ck.ck("R25 is registered", "| **R25** |" in BASELINE, "R25 missing")
ck.ck("R25 forbids code-driven consent", "Never re-consent from code" in BASELINE, "rule weak")
ck.ck("R25 carries the 7-day number", "7 days" in BASELINE, "rule underived")
ck.ck("INF-03 carries the canary", "daily canary" in ITEMS and "`R25`" in ITEMS, "AC not extended")
ck.ck("PUB-01 stops after one retry", "refreshes once and retries once" in ITEMS, "retry loop allowed")
ck.ck("the design is routed from README", "OAUTH_DESIGN.md" in README, "not in README")
ck.ck("the design is routed from AGENTS", "OAUTH_DESIGN.md" in AGENTS, "not in AGENTS")
rule_ids = [int(m) for m in re.findall(r"^\| \*\*R(\d+)\*\*", BASELINE, re.M)]
ck.ck("R25 is the newest rule", max(rule_ids) == 25, str(max(rule_ids)))
ck.ck("the README counts the register", f"{max(rule_ids)} pre-registered decision rules" in README, "count drift")

sys.exit(ck.report())
