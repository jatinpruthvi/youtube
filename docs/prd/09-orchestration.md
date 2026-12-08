# PRD-09 — Orchestration & Deterministic Replay

**Track:** T09 — Orchestration & Deterministic Replay  
**Status:** Blocked (requires REN-09, ORC-01 dependencies)  
**Dependencies:** REN-09 (render to R2), PUB-01 (publishing), QAG-02 (QA gate)  
**Blocks:** ORC-02, ORC-03, VAL-01

---

## 1. Overview

Resumable episode DAG orchestrator with scene-level checkpointing. Deterministic replay command that re-runs a finished episode against fixtures with outbound network disabled and reproduces the same logical artifact hashes. Retry/quarantine error taxonomy: transient / repairable / permanent / suspected-corruption.

---

## 2. Requirements

### Orchestrator (ORC-01 — Blocked)
- SQLite state machine with scene-level checkpointing
- StageResult: episode_id, run_id, stage, stage_version, input_hash, output_hashes, verdict, replay_ref, started_at, ended_at
- Verdicts: ok (requires output hashes), failed, quarantined
- No success-shaped empty artifact

### Batch Scheduling (ORC-02 — Blocked)
- Capacity-based batch scheduling
- Single worker, ~12 stage runs/day

### Deterministic Replay (ORC-03 — Blocked)
- Re-run finished episode against fixtures, outbound network disabled
- Reproduce same logical artifact hashes
- Timestamps isolated from content hashes
- Every stage writes durable StageResult + event row including attempt number, validator verdicts, replay reference

### Error Taxonomy
| Type | Action |
|------|--------|
| Transient | Retry with bounded backoff |
| Repairable | Targeted repair creating new hash |
| Permanent | Block the run |
| Suspected corruption | Move run to QUARANTINED for operator inspection |

---

## 3. Blockers

- **ORC-01 depends on AUD-05, REN-09, PUB-01** — all blocked
- **ORC-02 depends on ORC-01, QAG-02** — blocked
- **ORC-03 depends on ORC-01** — blocked

---

## 4. Acceptance Criteria

- [ ] StageResult with input/output hashes as idempotency keys
- [ ] Verdict "ok" requires non-empty output_hashes
- [ ] Replay produces identical artifact hashes
- [ ] Transient errors retry with bounded backoff
- [ ] Repairable errors create new hash
- [ ] Permanent errors block the run
- [ ] Corruption moves run to QUARANTINED
