# PRD-01 — Infrastructure, Compute & Cost Guardrails

**Track:** T01 — Infrastructure, Compute & Cost Guardrails  
**Status:** Blocked (requires cloud account — Hetzner)  
**Dependencies:** None  
**Blocks:** INF-02, AUD-01/02/03, REN-02+, ORC-01/02/03, CMP-03/05/06

---

## 1. Overview

Provision the control plane and a provision-on-demand GPU worker within the monthly cost budget. The control plane runs on a Hetzner CPX41 (or equivalent) and the GPU worker is an on-demand RTX 4090 (or equivalent) spun up only when rendering is needed.

---

## 2. Requirements

### Functional
| ID | Requirement | Priority |
|----|-------------|----------|
| INF-01.1 | Control plane VM with Python 3.12+, Docker, SSH key access | P0 |
| INF-01.2 | On-demand GPU worker provisioning via Hetzner API | P0 |
| INF-01.3 | GPU worker tears down after render job completes | P0 |
| INF-01.4 | Cost tracking: every GPU/hour logged to cost event | P0 |
| INF-01.5 | Hard cost cap enforcement before any GPU or paid-model call | P0 |
| INF-01.6 | `RESERVATION_CAP_USD` = `min(65, SPEND_CAP_USD)` — never hardcoded | P0 |

### Non-Functional
| ID | Requirement |
|----|-------------|
| INF-01.NF1 | Total monthly infrastructure ≤ $100 |
| INF-01.NF2 | No always-on GPU (on-demand only) |
| INF-01.NF3 | All secrets in `.env` / secrets manager, never in code |
| INF-01.NF4 | Worker has no database access (stateless compute plane) |

---

## 3. Architecture

```
Control Plane (Hetzner CPX41, always-on, ~$20/mo)
├── SQLite state store (WAL, single writer)
├── Content-addressed artifact store
├── Stage queue (SQLite table, conditional UPDATE claim)
├── Cost tracker (reservation cap + hard caps)
└── SSH / API to GPU worker

GPU Worker (Hetzner GPU box, on-demand)
├── CUDA + NVENC runtime
├── ManimGL / ModernGL + skia-python
├── FFmpeg with NVENC
├── No database access (stateless)
└── Tears down after job completes
```

---

## 4. Cost Model

| Component | Est. Monthly Cost |
|-----------|-------------------|
| Control plane (CPX41) | ~$20 |
| GPU worker (on-demand, ~60h/mo) | ~$50–$70 |
| Storage (R2/B2) | ~$5–$10 |
| **Total** | **~$100** |

---

## 5. Blockers

- **INF-01 requires Hetzner cloud account** — not available in sandbox
- **INF-02 depends on INF-01** — GPU worker provisioning
- All downstream tracks (T05, T06, T08, T09) depend on this track

---

## 6. Acceptance Criteria

- [ ] Control plane VM provisioned with SSH access
- [ ] GPU worker provisionable via API call
- [ ] Cost reservation cap enforced (`min(65, SPEND_CAP_USD)`)
- [ ] No GPU or paid-model call proceeds without cost check
- [ ] Monthly cost visible in dashboard/CLI
