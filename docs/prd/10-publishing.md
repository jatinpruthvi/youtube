# PRD-10 — Publishing & Distribution

**Track:** T09 — Localization & Multi-Platform Publishing  
**Status:** Blocked (requires CMP-01 YouTube channel)  
**Dependencies:** CMP-01 (YouTube channel), QAG-02 (QA gate), AUD-03 (audio mastering)  
**Blocks:** PUB-02/03/04, ANC-01, ANA-01+

---

## 1. Overview

Publish rendered videos to YouTube and Facebook with localized metadata, SRT captions, and burned-caption cuts. Single operator approval via Telegram/Discord mobile bot.

---

## 2. Requirements

### YouTube Publishing (PUB-01 — Blocked)
- YouTube Data API v3 upload
- OAuth token never leaves control plane (masters via R2)
- Localized metadata (de, fr, ja)
- SRT captions (es-419, pt-BR, hi only)

### Facebook In-Stream (PUB-02 — Blocked, gated)
- Eligibility confirmed on actual Page before any render code
- Contributes $0 to model until approval exists
- +15% lift treated as upside, not baseline

### Additional Publishing (PUB-03/04 — Blocked)
- Depends on PUB-01, AUD-03, REN-09

---

## 3. Blockers

- **PUB-01 depends on CMP-01** — YouTube channel creation (blocked, cloud)
- **PUB-02 depends on PUB-01, AUD-03** — both blocked
- **PUB-03/04 depend on PUB-01** — blocked

---

## 4. Acceptance Criteria

- [ ] YouTube API v3 upload with OAuth
- [ ] Localized metadata for de, fr, ja
- [ ] SRT captions for es-419, pt-BR, hi
- [ ] OAuth tokens never on GPU worker
- [ ] Facebook Page eligibility confirmed before publish code
