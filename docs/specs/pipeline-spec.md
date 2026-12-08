# Technical Spec — Pipeline Specification

**Source:** `src/factory/script/`, `src/factory/render/`, `src/factory/compliance/`  
**Status:** Partially done (SCR-01…04, REN-01, THM-01/02, CMP-02 done; renderer blocked)  
**Tracks:** T04, T06, T07, T08

---

## Pipeline Stages

```
Stage 1: DataBrief Generation
  Input:  fact_observations (warehouse)
  Output: DataBrief (Facts + Statistics)
  Component: StatisticalAnalyzer.build_brief()

Stage 2: Script Generation
  Input:  TopicBrief + DataBrief JSON
  Output: SceneGraph + script text (1,700–2,600 words)
  Component: ScriptGenerator.generate_script()
  Constraints: Cost ≤ $0.30, cache hit rate > 70%

Stage 3: Fact-Audit Gate
  Input:  Script text + DataBrief
  Output: Pass/Fail + findings + repair hints
  Component: FactAuditor.audit()
  Rules: Currency/percent/rank/year/range claims mapped to Fact IDs within 5% tolerance

Stage 4: Retention Pacing Lint
  Input:  SceneGraph
  Output: Pass/Fail + score (0–100) + findings
  Component: RetentionLinter.lint()
  Checks: Hook (0–35s, contrast), interrupts (≤55s), inversion (midpoint), bridge (final 10s)

Stage 5: Thumbnail Generation
  Input:  Episode facts
  Output: 3 PNG variants (1920×1080) + contact sheet (168×94px panels)
  Component: ThumbnailFactory.generate() / contact_sheet()
  Budget: < 10 seconds for all 3 variants

Stage 6: Policy Gate
  Input:  RenderSpec, scenes, fact_audit_ok, audio_spec
  Output: GateReport (pass/fail per check)
  Component: PolicyGate.check_episode()
  Checks: Source overlay, analytical commentary, provenance/license, no unsupported claims, no unlicensed assets

Stage 7: [BLOCKED] Audio Mastering
  Input:  Scene narration + BGM + SFX
  Output: AudioSpec (48 kHz WAV, -14 LUFS)
  Component: TTS + WhisperX + mastering (requires GPU worker)

Stage 8: [BLOCKED] Video Render
  Input:  SceneGraph + AudioSpec + RenderSpec
  Output: MP4 master (1440p60)
  Component: GPU render workers (requires INF-01)

Stage 9: [BLOCKED] Publish
  Input:  MP4 + metadata
  Output: YouTube/Facebook published video
  Component: YouTube API v3 upload (requires CMP-01)
```

---

## Error Handling

| Stage | Failure Mode | Recovery |
|-------|-------------|----------|
| Script generation | Invalid JSON, fact-audit fail | Retry with alternate provider (max 2 repairs) |
| Fact audit | Ungrounded claim | Repair hint → regenerate SceneGraph |
| Retention lint | Missing hook/inversion/bridge | Fail → revise script |
| Thumbnail | Render timeout (>10s) | TimeoutError |
| Policy gate | Any check fails | GateReport with failed_checks |

---

## Content Addressing

- `content_hash(model)` = SHA-256 of `model_dump_json(exclude={"schema_version"})`
- Used as idempotency key for artifact storage
- StageResult.input_hash / output_hashes form the content chain
- Replay: same inputs → same hashes → deterministic artifact
