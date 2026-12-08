#!/usr/bin/env python3
"""Check the freeze record: what v1.0 binds, and what it refuses to claim.

A freeze document is only worth anything if it is (a) accurate about the state it
freezes, (b) explicit about what is still open, and (c) hard to edit. This script
checks all three, and it derives the frozen counts from the registers rather than
from the table that summarises them.

Sections:
  1. the verdict, and what it does not claim
  2. the counts, derived from DECISIONS / BASELINE / SYSTEM_DESIGN
  3. the open items cannot move the shape
  4. the contract version rule and the change-control clause
  5. what will not be revisited, and the version history
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

FZ = read("docs/ARCHITECTURE_FREEZE.md")
GATE = read("docs/PRE_FREEZE_GATE.md")
DECISIONS = read("docs/DECISIONS.md")
BASELINE = read("docs/BASELINE.md")
DESIGN = read("docs/SYSTEM_DESIGN.md")
AUDIT = read("docs/ARCHITECTURE_AUDIT.md")
ITEMS = read("tracker/items.json")
README = read("README.md")
AGENTS = read("AGENTS.md")

DECISION_IDS = sorted({int(m) for m in re.findall(r"^## D-(\d+)", DECISIONS, re.M)})
RULE_IDS = sorted({int(m) for m in re.findall(r"^\| \*\*R(\d+)\*\*", BASELINE, re.M)})
CONTRACTS = len(re.findall(r"^\| `[A-Z][A-Za-z]+` \|", DESIGN.split("## 4.")[1].split("## 5.")[0], re.M))


def table(prefix):
    found = [t for t in tables(FZ.splitlines()) if t[0].lstrip("| ").startswith(prefix)]
    return [cells(r) for r in found[0][2:]] if found else []


# ---- 1. the verdict ----------------------------------------------------
ck.ck("the freeze is versioned", "version 1.0" in FZ, "no version")
ck.ck("the claim is split in two", "**the architecture is final; the project is not released.**" in FZ, "claims conflated")
ck.ck("it does not claim the episode exists", "the first episode has never run" in FZ, "overclaims")
ck.ck("the burden of proof flips", "the burden of proof flips" in FZ, "no consequence")
ck.ck("freezing is defined as 'not quietly'", "nothing changes *quietly*" in FZ, "no principle")
ck.ck("the freeze is dated to a commit", "as of this commit" in FZ, "undated")

# ---- 2. the counts, derived -------------------------------------------
frozen = table("Class")
ck.ck("the frozen table has twelve rows", len(frozen) == 12, str(len(frozen)))
ck.ck("the decision count matches the register", max(DECISION_IDS) == 22 and "**22**" in FZ, str(max(DECISION_IDS)))
ck.ck("the rule count matches the register", max(RULE_IDS) == 25 and "**25**" in FZ, str(max(RULE_IDS)))
ck.ck("the contract count is eleven", CONTRACTS == 11 and "**11**" in FZ, str(CONTRACTS))
layers = [w for w in ("interfaces/", "app/", "domain/", "contracts/", "adapters/", "storage/") if w in DESIGN]
ck.ck("the layer count is six", len(layers) == 6 and "| 6 |" in FZ, f"{len(layers)}")
ck.ck("the topology is singular", "no fallback topology" in FZ and "`D-21`" in FZ, "fallback survives")
ck.ck("the launch preset is 1440p60", "**1440p60** launch" in FZ and "`REN-10`" in FZ, "preset drift")
ck.ck("the storage tier is 393 GB", "**393 GB**" in FZ, "capacity drift")
ck.ck("the localisation set is the decided one", "`es-419`/`pt-BR`/`hi` captions only" in FZ and "`ar` dropped" in FZ, "language drift")
ck.ck("the quota figure is carried", "**3,050**" in FZ and "**76%**" in FZ, "quota drift")
ck.ck("the money vocabulary is carried", "envelope / reservation / meter" in FZ, "vocabulary drift")
ck.ck("the credential contract is carried", "`Personal` user type" in FZ and "`R25`" in FZ, "credential drift")
ck.ck("every frozen class names its home", all(len(r[2]) > 3 for r in frozen), "a class has no home")

# ---- 3. what is open ---------------------------------------------------
open_items = table("Open item")
ck.ck("five open items", len(open_items) == 5, str(len(open_items)))
ck.ck("each is tied to a gate", all(any(g in r[1] for g in ("G1", "G4", "G5", "VAL-01", "none yet")) for r in open_items), "gate missing")
ck.ck("none of them can move the shape", all("**no**" in r[3] or "parameters only" in r[3] for r in open_items), "an open item can reshape")
ck.ck("the one parameter escape is ranked as v1.1", "**parameters only.**" in FZ and "that is a v1.1" in FZ, "escape unranked")
ck.ck("the episode gate is pending, not met", "**pending**" in FZ and "`VAL-01`" in FZ, "episode claimed")
conds = table("# | Condition")
ck.ck("the five conditions are scored", len(conds) == 5, str(len(conds)))
ck.ck("three are met", sum("**met**" in r[2] for r in conds) == 3, "met count")
ck.ck("one is designed, one is pending", any("**designed**" in r[2] for r in conds) and any("**pending**" in r[2] for r in conds), "partials missing")
ck.ck("the scoring is not five green ticks", "Three are met outright" in FZ, "tally unclear")
ck.ck("the gate remains the authority", "PRE_FREEZE_GATE.md` §1" in FZ, "no pointer")

# ---- 4. version rule and change control -------------------------------
ck.ck("contracts carry a schema_version", "`schema_version`" in FZ, "no version field")
ck.ck("additive is minor, meaning is major", "**Additive**" in FZ and "**meaning** changes" in FZ, "version rule thin")
ck.ck("a migration note is required", "migration note" in FZ, "no migration")
ck.ck("the silent-default ban is restated", "silent default" in FZ, "RenderSpec rule lost")
ck.ck("contracts import only pydantic", "imports nothing but `pydantic`" in FZ, "dependency rule lost")
ck.ck("change control has four requirements", "all four, in one commit" in FZ, "no procedure")
ck.ck("a change needs a decision id", "`D-23`+" in FZ, "no id")
ck.ck("a change needs a re-derived figure", "re-derived from constants" in FZ, "restatement allowed")
ck.ck("a change needs a checker", "checker update" in FZ, "unenforceable changes allowed")
ck.ck("a change needs a version bump if boundaries move", "contract version bump" in FZ, "boundary change free")
ck.ck("the admissible triggers are named", "**a measurement, a dated platform change, or a failure**" in FZ, "preference-driven change allowed")
ck.ck("preference is not a trigger", "not admissible because a review prefers it" in FZ, "taste allowed")
ck.ck("the audit is the precedent", "ARCHITECTURE_AUDIT.md" in FZ, "no precedent")

# ---- 5. rejected list and version history -----------------------------
rej = table("Rejected")
ck.ck("nine rejections are recorded", len(rej) == 9, str(len(rej)))
ck.ck("each rejection cites its number", all(len(r[2]) > 5 for r in rej), "a rejection has no number")
ck.ck("D-21's multiple is carried", "22–30×" in FZ, "GPU rejection drift")
ck.ck("the free tier's duty cycle is carried", "1.5–3.8%" in FZ, "free-tier rejection drift")
ck.ck("the MinIO comparison is carried", "$18.86" in FZ and "$5.89" in FZ, "storage rejection drift")
ck.ck("the 4K60 multiple is carried", "2.25×" in FZ, "preset rejection drift")
ck.ck("the pillar read is carried", "32–118" in FZ, "pillar rejection drift")
ck.ck("the token field is carried", "refresh_token_expires_in: 604800" in FZ, "credential rejection drift")
ck.ck("the Postgres precedent is carried", "twelfth undrived rule" in FZ, "deferral drift")
ck.ck("the version ladder is stated", "`v1.0`" in FZ and "**v1.1**" in FZ and "**v2.0**" in FZ, "no ladder")
ck.ck("a topology change is a v2.0", "**v2.0** is a topology change" in FZ, "topology change unranked")
ck.ck("the expected next event is 'nothing'", '"nothing" is the expected outcome' in FZ, "no expectations set")

# ---- 6. wiring ---------------------------------------------------------
ck.ck("the freeze is routed from README", "ARCHITECTURE_FREEZE.md" in README, "not in README")
ck.ck("the freeze is routed from AGENTS", "ARCHITECTURE_FREEZE.md" in AGENTS, "not in AGENTS")
ck.ck("gate G5 is closed by it", "CLOSED — specification frozen" in GATE, "gate disagrees")
ck.ck("the enforcement item exists and is done", "INF-06" in ITEMS and "\"status\": \"done\"" in ITEMS, "no enforcement task")

sys.exit(ck.report())
