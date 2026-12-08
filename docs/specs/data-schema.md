# Technical Spec — Data Schema

**Source:** `data/schema.sql` (DAT-01)  
**Status:** Done  
**Tracks:** T02

---

## 11-Table Warehouse Schema

| Table | Purpose |
|-------|---------|
| `dim_countries` | ISO-3, ISO-2, display name, short label, region, flag SVG path, GeoJSON polygon ID, currency code |
| `dim_indicators` | Indicator code, name, source, unit, is_ppp flag |
| `fact_observations` | Raw observations: indicator_id, country_id, period, value, snapshot_hash |
| `dim_snapshots` | Snapshot metadata: hash, source, fetched_at, record_count |
| `fact_records` | Normalized facts: fact_id, indicator_id, country_id, value, unit, period, source, license |
| `topic_briefs` | Editorial topics: episode_id, cluster, query, score, demand, cpm, novelty |
| `data_briefs` | Episode data briefs: episode_id, fact_ids, statistics |
| `scene_graphs` | Storyboards: episode_id, prompt_version, acts (JSON) |
| `scene_audio` | Audio per scene: scene_id, wav_sha256, sample_rate, words (JSON) |
| `render_specs` | Render specs: episode_id, preset, width, height, fps, template_versions, asset_versions, safe_zone_px, source_footer |
| `stage_results` | Pipeline stage records: episode_id, run_id, stage, stage_version, input_hash, output_hashes, verdict, replay_ref, timestamps |

---

## Key Constraints

- Every `fact_observation` carries a `snapshot_hash` (SHA-256 of source)
- `fact_records` are content-addressed (fact_id derived from content)
- `scene_graphs` reference `fact_ids` that must exist in `data_briefs`
- `render_specs` cross-check preset against width/height/fps
- No nullable required fields; missing unit/source/period/license = hard failure
