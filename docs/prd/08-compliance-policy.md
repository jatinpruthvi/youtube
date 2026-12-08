# PRD-08 — Anti-Demonetization Policy & Citation/License Audit

**Track:** T08 — Automated QA Gate & Compliance  
**Status:** Partially Done (CMP-02 done locally; CMP-01 blocked)  
**Dependencies:** SCR-03 (fact audit), AUD-04 (audio licenses), REN-01 (design system)  
**Blocks:** CMP-03/05/06, PUB-01+, VAL-01

---

## 1. Overview

Every episode ships with persistent source overlays, analytical commentary, verified provenance/license manifests, and no unsupported claims or unlicensed commercial assets. The result is a published gate report, not a visual-template-count proxy.

---

## 2. Requirements

### Policy Checklist (CMP-02 — Done)
| Check | Description | Source |
|-------|-------------|--------|
| Source overlay | `RenderSpec.source_footer` present | REN-01 |
| Analytical commentary | Scene narration ≥ 40 chars, reads as commentary | SCR-02 |
| Provenance/license manifest | Every asset version in `licenses.json` | AUD-04, REN-01 |
| No unsupported claims | Fact-audit gate passes (SCR-03) | SCR-03 |
| No unlicensed commercial assets | All packs `commercial_use: true` | AUD-04 |

### Citation/License Audit Manifest
- Episode ID, generated timestamp
- Policy: "anti-demonetization checklist (CMP-02)"
- Asset versions used in render
- License details per pack (license type, commercial use, attribution required)
- Audio specs (voice ID, sample rate)
- `dispute_ready` flag for Content ID disputes

### Gate Report
```
GateReport:
  episode_id: str
  passed: bool
  checks: tuple[PolicyCheck]
  generated_at: ISO-8601 timestamp
  
PolicyCheck:
  check: str
  passed: bool
  detail: str
```

---

## 3. Blockers

- **CMP-01 (YouTube channel creation) blocked** — requires Google OAuth
- **CMP-03/05/06 depend on CMP-01** — campaign/identity items
- **PUB-01+ depends on QAG-02** — publishing workflow
- **VAL-01 depends on AUD-05, AUD-06, REN-09, THM-02, QAG-02, PUB-03, ORC-02** — end-to-end validation

---

## 4. Acceptance Criteria

- [ ] Source overlay present on every render (RenderSpec.source_footer)
- [ ] Analytical commentary ≥ 40 chars per scene
- [ ] All asset versions declared in licenses.json
- [ ] Fact-audit gate passes (no ungrounded claims)
- [ ] All asset packs cleared for commercial use
- [ ] Citation/license manifest generated per episode
- [ ] GateReport with pass/fail per check
