# PRD-04 — Script Generation & Fact-Audit Engine

**Track:** T04 — Claude Narrative Script & Fact-Audit Engine  
**Status:** Done  
**Dependencies:** DAT-07 (DataBrief), TOP-03 (TopicBrief)  
**Blocks:** SCR-03, SCR-04, REN-02 (future)

---

## 1. Overview

Generate 1,700–2,600 word causal documentary scripts with SceneGraph JSON output. Every number must trace to a Fact ID. Retention pacing validated by linter. Provider fallback on repeated failure.

---

## 2. Requirements

### Script Generator (SCR-02)
- Generates 1,700–2,600 word scripts
- Output: SceneGraph JSON (acts → scenes with narration/template/facts/duration/sfx_cues)
- Cost ≤ $0.30 per script
- Cache hit rate > 70% (prompt caching)
- Provider fallback on repeated failure (primary → alternate)
- Versioned prompts via PromptRegistry

### SceneGraph Schema (SCR-01)
- `scene_id`: pattern `^s\d{2,3}$`
- `template`: one of 8 templates (BarChartRace, WorldChoroplethMap, etc.)
- `narration`: min 20 chars
- `facts`: list[str] — every scene grounded with Fact IDs
- `duration_s`: 15–35 seconds
- `sfx_cues`: list[str] — sound effect cues
- `acts`: list[Act] with index 1..n in order
- Total duration: 600–1080s (10–18 min)
- No back-to-back identical templates

### Fact-Audit Gate (SCR-03)
- Extracts currency, percent, rank, year, range claims
- Maps to Fact IDs within 5% rounding tolerance
- Repair hints for unverified claims
- Rejects scripts with ungrounded numbers

### Retention Pacing Linter (SCR-04)
- Hook with contrast in first 0–35s
- Pattern interrupts every ≤55s (template changes)
- Mid-video inversion / climax
- End-screen bridge in final 10s
- Score 0–100, pass/fail

---

## 3. Model Registry (config/models.yaml)

```yaml
models:
  primary:
    provider: anthropic
    model_id: claude-3-5-sonnet-20260101
    cost_per_1k_input_tokens: 0.003
    cost_per_1k_output_tokens: 0.015
    prompt_caching: true
  alternate:
    provider: anthropic
    model_id: claude-3-haiku-20260101
    cost_per_1k_input_tokens: 0.00025
    cost_per_1k_output_tokens: 0.00125
    prompt_caching: true
cost_budget_usd_per_script: 0.30
cache_target_hit_rate: 0.70
```

---

## 4. Prompt Templates (config/prompts/)

- `documentary_script.json` — v1 prompt with cacheable prefix
- Versioned via PromptRegistry with cache hit/miss accounting

---

## 5. Acceptance Criteria

- [ ] Script generates 1,700–2,600 words + SceneGraph
- [ ] Cost ≤ $0.30 per script
- [ ] Cache hit rate > 70%
- [ ] Fallback to alternate provider on repeated failure
- [ ] Fact-audit gate rejects ungrounded claims (5% tolerance)
- [ ] Retention linter validates hook, interrupts, inversion, bridge
- [ ] SceneGraph passes structural validation (no back-to-back templates, 600–1080s)
- [ ] Every scene cites Fact IDs present in DataBrief
