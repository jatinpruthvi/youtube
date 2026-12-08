# PRD-07 — Thumbnail Factory & A/B Packaging

**Track:** T07 — Thumbnail Factory & A/B Packaging  
**Status:** Done  
**Dependencies:** REN-01 (design system)  
**Blocks:** THM-02, REN-09 (future)

---

## 1. Overview

Programmatic thumbnail generator producing 3 distinct CTR variants per episode at 1920×1080, each within 10 seconds. Mobile contact sheet at 168×94px per panel with WCAG AA contrast checking.

---

## 2. Requirements

### Thumbnail Variants (THM-01 — Done)
| Variant | Concept | Accent Color |
|---------|---------|--------------|
| Map Contrast | Two countries side by side, PPP gap highlighted | Cyan (#22d3ee) |
| Flag Showdown | Two flag cards with "VS" between | Violet (#a78bfa) |
| Outlier Spike | One country flag with big number + sparkline | Red (#ef444d) |

Each variant:
- HTML/SVG template rendered via Playwright (Headless Chromium)
- Deterministic stdlib PNG fallback when Chromium unavailable
- 1920×1080 output
- Source footer with license attribution
- Budget: all 3 variants < 10 seconds

### Mobile Contact Sheet & Contrast (THM-02 — Done)
- 3-variant grid at 168×94 px per panel
- WCAG AA contrast: normal text ≥4.5:1, large text ≥3.0:1
- Contact sheet PNG for feed-legibility preview

---

## 3. Architecture

```
ThumbnailFactory
├── build_html(variant, episode_id, facts) → HTML string
├── generate(episode_id, facts, output_dir) → list[ThumbnailResult]
├── contact_sheet(episode_id, facts, output_dir) → ThumbnailResult
└── render_fn: pluggable (Playwright or stdlib PNG fallback)
```

RenderFn: `Callable[[html, width, height], bytes]`

---

## 4. Acceptance Criteria

- [ ] 3 distinct variants generated per episode
- [ ] Each variant is valid 1920×1080 PNG
- [ ] All 3 variants generated within 10 seconds
- [ ] Distinct variants → distinct PNG bytes (SHA-256)
- [ ] Contact sheet: 3 panels at 168×94 px each
- [ ] WCAG AA contrast checker: normal ≥4.5:1, large ≥3.0:1
- [ ] Pluggable render engine (Playwright or fallback)
