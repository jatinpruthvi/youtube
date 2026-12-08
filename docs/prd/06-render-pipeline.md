# PRD-06 — GPU Rendering & Visual Template Library

**Track:** T06 — 4K 60FPS GPU Rendering & Visual Template Library  
**Status:** Blocked (requires GPU worker — INF-01)  
**Dependencies:** INF-01 (GPU worker), REN-01 (design system), AUD-03 (audio mastering)  
**Blocks:** REN-03…REN-10, ORC-01

---

## 1. Overview

GPU rendering engine producing 1440p60 at launch, 4K60 post-YPP. Atomic scene parallelism, static texture caching, OpenGL/Skia rasterization, direct NVENC streaming. 8 reusable parameterized visual templates.

---

## 2. Requirements

### Design System (REN-01 — Done)
- `config/style_guide.yaml` — 1440p60 raster, typography, palette, safe margins, animation curves
- Font/flag/Natural Earth asset packs in `assets/`
- `assets/licenses.json` — commercial license manifest
- `RenderSpec` contract with `source_footer`, `safe_zone_px`, template/asset versions

### Render Engine (REN-02…REN-09 — Blocked)
- Scene splitter: 25–45 atomic scenes (15–35s each)
- Parallel GPU render workers: ManimGL / ModernGL + pre-baked layers
- Static layer pre-baking: dark slate grid, world map base geometry, flag sprite atlas
- Direct NVENC streaming: FFmpeg HEVC/H.264
- Content-addressed artifact storage

### Templates (8 total)
| # | Template | Description |
|---|----------|-------------|
| 1 | BarChartRace | Smooth interpolated rankings with flags, rolling year counter, top-15 windowing |
| 2 | WorldChoroplethMap | Vector Natural Earth projection with zoom/pan, animated color legend |
| 3 | AnimatedBubbleScatter | Animated bubble scatter with size/color encoding |
| 4 | SpotlightCountryCard | High-contrast stat card with flag, rank badge, 3 KPIs, sparkline |
| 5 | DualSplitComparison | Side-by-side country comparison with delta |
| 6 | HistoricalLineRace | Line chart racing through time |
| 7 | DistributionHistogram | Animated histogram with distribution shifts |
| 8 | ChapterTitleCard | Title card with contrast hook text |

---

## 3. RenderSpec Schema

```
RenderSpec:
  episode_id: str
  preset: str (1440p60 \| 1080p30 \| 4k60)
  width: int (cross-checked with preset)
  height: int
  fps: int
  template_versions: dict[str, str]  # all 8 templates versioned
  asset_versions: dict[str, str]     # fonts, flags, geo, bgm, sfx
  safe_zone_px: int
  source_footer: str  # "Source: World Bank · 2026 · CC-BY-4.0"
```

Presets:
| Preset | Width | Height | FPS |
|--------|-------|--------|-----|
| 1440p60 | 2560 | 1440 | 60 |
| 1080p30 | 1920 | 1080 | 30 |
| 4k60 | 3840 | 2160 | 60 |

---

## 4. Blockers

- **REN-02 requires GPU worker (INF-01)** — parallel render workers
- **REN-03…REN-09 depend on REN-02** — individual template renderers
- **REN-09 requires REN-08** — render to R2 + NVMe pruning
- All blocked until INF-01 provisioned

---

## 5. Acceptance Criteria

- [ ] 1440p60 render preset produces 2560×1440@60 output
- [ ] RenderSpec validates preset/raster/fps consistency
- [ ] All 8 templates versioned in RenderSpec
- [ ] Scene splitter produces 25–45 atomic scenes
- [ ] Parallel workers render scenes independently
- [ ] NVENC encoding produces valid MP4
- [ ] Content-addressed artifact storage with SHA-256 hashes
