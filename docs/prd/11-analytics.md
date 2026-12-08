# PRD-11 — Analytics & Attribution

**Track:** T10 — Analytics & Attribution  
**Status:** Blocked (requires PUB-01)  
**Dependencies:** PUB-01 (publishing), ANA-01 depends on PUB-01  
**Blocks:** ANA-02…07

---

## 1. Overview

Track video performance, revenue attribution, and content optimization. Single flagship channel with 3–4 videos/week in Phase 1.

---

## 2. Requirements

### Analytics (ANA-01…07 — Blocked)
| ID | Name | Description | Depends On |
|----|------|-------------|------------|
| ANA-01 | Channel analytics dashboard | Views, watch time, RPM, retention | PUB-01 |
| ANA-02 | Revenue attribution | AdSense + Facebook In-Stream attribution | ANA-01 |
| ANA-03 | Topic performance analysis | Which clusters drive revenue | ANA-01, ORC-01 |
| ANA-04 | Thumbnail A/B test results | CTR by variant | ANA-01, CMP-03 |
| ANA-05 | Retention curve analysis | Drop-off points by scene | ANA-01 |
| ANA-06 | Content gap analysis | Underserved topics | ANA-01, THM-01 |
| ANA-07 | Revenue forecasting | Monthly revenue projection | QAG-02 |

---

## 3. Blockers

- All ANA items depend on PUB-01 (YouTube publishing)
- PUB-01 depends on CMP-01 (YouTube channel, cloud-gated)

---

## 4. Acceptance Criteria

- [ ] Channel analytics dashboard with views, watch time, RPM
- [ ] Revenue attribution by platform (AdSense, Facebook)
- [ ] Topic performance ranking by revenue per episode
- [ ] Thumbnail CTR comparison across variants
- [ ] Retention curve with scene-level drop-off points
