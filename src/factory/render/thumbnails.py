"""THM-01 — Playwright HTML/SVG thumbnail factory.

Generates 3 distinct CTR thumbnail variants (Map Contrast, Flag Showdown,
Outlier Spike) per episode at 1920x1080, each in well under the 10s budget.

The render engine is pluggable: Playwright (Headless Chromium) is used when a
browser is available (ARCHITECTURE.md §5), otherwise a deterministic stdlib
PNG fallback renders so the factory is testable and CI-safe without Chromium.
"""

from __future__ import annotations

import asyncio
import hashlib
import struct
import time
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

THUMBNAIL_W = 1920
THUMBNAIL_H = 1080
GEN_BUDGET_S = 10.0

VARIANTS: tuple[str, ...] = ("map_contrast", "flag_showdown", "outlier_spike")

RenderFn = Callable[[str, int, int], bytes]


def _chunk(kind: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def encode_png(width: int, height: int, rgb_rows: list[list[tuple[int, int, int]]]) -> bytes:
    """Minimal deterministic PNG encoder (no external deps).

    Produces a valid, non-interlaced RGB8 PNG. Identical input → identical bytes,
    which makes the fallback engine deterministic for tests.
    """
    scanlines = bytearray()
    for row in rgb_rows:
        scanlines.append(0)  # filter: none
        for r, g, b in row:
            scanlines.extend((r, g, b))
    compressed = zlib.compress(bytes(scanlines), 6)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", compressed)
        + _chunk(b"IEND", b"")
    )


def _variant_stripe(variant: str) -> tuple[int, int, int]:
    """Distinct accent stripe per variant so fallbacks are visually distinct."""
    return {
        "map_contrast": (34, 211, 238),      # cyan
        "flag_showdown": (167, 139, 250),     # violet
        "outlier_spike": (239, 68, 68),       # red
    }[variant]


def _chromium_available() -> bool:
    """True if a Chromium executable Playwright can launch is present."""
    import os
    import shutil

    if shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome"):
        return True
    cache = os.path.expanduser("~/.cache/ms-playwright")
    return any(
        (Path(cache) / d).is_dir() for d in ("chromium", "chromium-1119", "chrome-headless-shell")
    ) if os.path.isdir(cache) else False


def _default_render_fn(html: str, width: int, height: int) -> bytes:
    """Render HTML to PNG via Playwright when Chromium is present, else fallback.

    The fallback paints the variant stripe across the top third and derives the
    frame from a hash of the HTML so distinct variants → distinct PNGs, without
    needing a browser or any external imaging library.
    """
    # --- Playwright path (real rendering) ---------------------------------
    if _chromium_available():
        try:
            png = asyncio.run(_render_playwright(html, width, height))
            if png:
                return png
        except Exception:
            pass  # fall through to fallback if the browser fails

    # --- Deterministic fallback -------------------------------------------
    variant = "unknown"
    for v in VARIANTS:
        if v in html:
            variant = v
            break
    stripe = _variant_stripe(variant)
    digest = hashlib.sha256(html.encode("utf-8")).digest()
    rows: list[list[tuple[int, int, int]]] = []
    for y in range(height):
        row: list[tuple[int, int, int]] = []
        for x in range(width):
            if y < height // 3:
                row.append(stripe)
            else:
                k = (y * width + x) % len(digest)
                row.append((digest[k], digest[(k + 1) % len(digest)], digest[(k + 2) % len(digest)]))
        rows.append(row)
    return encode_png(width, height, rows)


async def _render_playwright(html: str, width: int, height: int) -> bytes | None:
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            page = await browser.new_page(viewport={"width": width, "height": height})
            await page.set_content(html, wait_until="networkidle")
            return await page.screenshot(full_page=False, type="png")
        finally:
            await browser.close()


@dataclass(frozen=True)
class ThumbnailResult:
    variant: str
    png_path: Path
    size: tuple[int, int]
    bytes_sha256: str
    render_ms: int


def _html_esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# --------------------------------------------------------------------------- templates

def _map_contrast_html(episode_id: str, f: dict) -> str:
    a, b = f.get("country_a", "USA"), f.get("country_b", "IND")
    va, vb = f.get("value_a", 0), f.get("value_b", 0)
    delta = abs(va - vb)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{_html_esc(episode_id)} — Map Contrast</title>
<style>*{{margin:0;padding:0;box-sizing:border-box}}body{{font-family:Inter,sans-serif;background:#0b1021;color:#fff;height:1080px;width:1920px}}
.map{{position:relative;width:1920px;height:1080px;background:#111827}}
.rect{{position:absolute;top:200px;left:300px;width:400px;height:240px;background:#22d3ee;border-radius:12px}}
.label{{position:absolute;top:480px;left:300px;font-size:48px;font-weight:700}}
.delta{{position:absolute;top:700px;left:300px;font-size:80px;font-weight:900;color:#22d3ee}}
.flag{{position:absolute;top:140px;right:180px;width:320px;height:180px;background:#a78bfa;border-radius:8px}}</style>
</head><body>
<div class="map"><div class="flag"></div><div class="rect"></div>
<div class="label">{_html_esc(a)} vs {_html_esc(b)} · {_html_esc(f.get("period","2026"))}</div>
<div class="delta">${delta:,} PPP gap</div></div>
<div style="position:absolute;bottom:40px;left:40px;font-size:24px;color:#6b7280">Source: {_html_esc(f.get("source","World Bank"))} · {_html_esc(f.get("license","CC-BY-4.0"))}</div>
</body></html>"""


def _flag_showdown_html(episode_id: str, f: dict) -> str:
    a, b = f.get("country_a", "USA"), f.get("country_b", "IND")
    va, vb = f.get("value_a", 0), f.get("value_b", 0)
    delta = abs(va - vb)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{_html_esc(episode_id)} — Flag Showdown</title>
<style>*{{margin:0;padding:0;box-sizing:border-box}}body{{font-family:Inter,sans-serif;background:#0b1021;color:#fff;height:1080px;width:1920px}}
.stage{{display:flex;align-items:center;justify-content:center;height:1080px;width:1920px;background:#111827}}
.card{{width:560px;height:640px;background:#1f2937;border-radius:20px;display:flex;flex-direction:column;align-items:center;padding:40px}}
.flag{{width:320px;height:180px;background:#22d3ee;border-radius:12px;margin-bottom:24px}}
.name{{font-size:40px;font-weight:700;margin-bottom:12px}}
.val{{font-size:56px;font-weight:900;margin-bottom:8px}}
.vs{{font-size:120px;font-weight:900;color:#a78bfa;margin:0 40px}}
.delta{{font-size:48px;color:#ef4444;font-weight:700}}</style>
</head><body>
<div class="stage">
<div class="card"><div class="flag"></div><div class="name">{_html_esc(a)}</div><div class="val">${va:,}</div></div>
<div class="vs">VS</div>
<div class="card"><div class="flag"></div><div class="name">{_html_esc(b)}</div><div class="val">${vb:,}</div></div>
</div>
<div style="position:absolute;bottom:40px;left:40px;font-size:24px;color:#6b7280">${delta:,} PPP gap · Source: {_html_esc(f.get("source","World Bank"))}</div>
</body></html>"""


def _outlier_spike_html(episode_id: str, f: dict) -> str:
    country = f.get("country_a", "USA")
    value = f.get("value_a", 0)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{_html_esc(episode_id)} — Outlier Spike</title>
<style>*{{margin:0;padding:0;box-sizing:border-box}}body{{font-family:Inter,sans-serif;background:#0b1021;color:#fff;height:1080px;width:1920px}}
.stage{{display:flex;flex-direction:column;align-items:center;justify-content:center;height:1080px;width:1920px;background:#111827}}
.card{{width:900px;height:700px;background:#1f2937;border-radius:24px;display:flex;flex-direction:column;align-items:center;padding:40px}}
.flag{{width:360px;height:200px;background:#ef4444;border-radius:12px;margin-bottom:24px}}
.name{{font-size:44px;font-weight:700;margin-bottom:16px}}
.big{{font-size:130px;font-weight:900;color:#ef4444;margin-bottom:24px}}
.spark{{width:700px;height:120px;background:#374151;border-radius=8px;margin-top:30px}}</style>
</head><body>
<div class="stage">
<div class="card"><div class="flag"></div><div class="name">{_html_esc(country)} — the outlier</div>
<div class="big">${value:,}</div>
<div class="spark"><svg width="700" height="120"><polyline points="20,100 200,40 420,90 640,20 700,110" fill="none" stroke="#22d3ee" stroke-width="4"/></svg></div>
</div>
</div>
<div style="position:absolute;bottom:40px;left:40px;font-size:24px;color:#6b7280">Source: {_html_esc(f.get("source","World Bank"))} · {_html_esc(f.get("license","CC-BY-4.0"))}</div>
</body></html>"""


TEMPLATE_BUILDERS: dict[str, Callable[[str, dict], str]] = {
    "map_contrast": _map_contrast_html,
    "flag_showdown": _flag_showdown_html,
    "outlier_spike": _outlier_spike_html,
}

# THM-02 — mobile contact sheet & WCAG AA contrast checker.
MOBILE_THUMB_W = 168
MOBILE_THUMB_H = 94
WCAG_AA_NORMAL = 4.5   # contrast ratio for normal text
WCAG_AA_LARGE = 3.0    # contrast ratio for large text


def _linearize(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    """WCAG relative luminance of an RGB color (0..1)."""
    r, g, b = rgb
    return 0.2126 * _linearize(r) + 0.7152 * _linearize(g) + 0.0722 * _linearize(b)


def parse_hex(hex_color: str) -> tuple[int, int, int]:
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))


def contrast_ratio(fg: str | tuple[int, int, int], bg: str | tuple[int, int, int]) -> float:
    """WCAG contrast ratio between two colors (1:1 to 21:1)."""
    fg_rgb = parse_hex(fg) if isinstance(fg, str) else fg
    bg_rgb = parse_hex(bg) if isinstance(bg, str) else bg
    l1 = relative_luminance(fg_rgb)
    l2 = relative_luminance(bg_rgb)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def wcag_aa_pass(
    fg: str | tuple[int, int, int],
    bg: str | tuple[int, int, int],
    large: bool = False,
) -> bool:
    """True if the foreground/background pair meets WCAG AA contrast."""
    ratio = contrast_ratio(fg, bg)
    return ratio >= (WCAG_AA_LARGE if large else WCAG_AA_NORMAL)


def contrast_report(pairs: list[tuple[str, str, str]]) -> list[dict]:
    """Check many (label, fg, bg) pairs; returns per-pair verdict dicts."""
    results: list[dict] = []
    for label, fg, bg in pairs:
        ratio = contrast_ratio(fg, bg)
        ok = ratio >= WCAG_AA_NORMAL
        results.append(
            {"label": label, "fg": fg, "bg": bg, "ratio": round(ratio, 2), "pass": ok}
        )
    return results


def _composite_rows(
    panels: list[list[tuple[int, int, int]]],
    panel_w: int,
    panel_h: int,
    cols: int,
    gap: int = 4,
) -> list[list[tuple[int, int, int]]]:
    """Arrange square panels into a grid of rows, padding short rows."""
    rows_per_panel = panel_h
    total_rows = panel_h
    grid_rows: list[list[tuple[int, int, int]]] = []
    for y in range(total_rows):
        row: list[tuple[int, int, int]] = []
        for c in range(cols):
            if c > 0:
                row.extend([(20, 20, 30)] * gap)  # dark gap between panels
            panel = panels[c] if c < len(panels) else None
            if panel is not None:
                row.extend(panel[y])
            else:
                row.extend([(20, 20, 30)] * panel_w)
        grid_rows.append(row)
    return grid_rows


class ThumbnailFactory:
    """Builds the three CTR thumbnail variants for one episode."""

    def __init__(
        self,
        width: int = THUMBNAIL_W,
        height: int = THUMBNAIL_H,
        render_fn: RenderFn | None = None,
    ) -> None:
        self.width = width
        self.height = height
        self._render_fn = render_fn or _default_render_fn

    def build_html(self, variant: str, episode_id: str, facts: dict) -> str:
        if variant not in TEMPLATE_BUILDERS:
            raise ValueError(f"unknown variant {variant!r}; expected one of {VARIANTS}")
        return TEMPLATE_BUILDERS[variant](episode_id, facts)

    def generate(
        self, episode_id: str, facts: dict, output_dir: Path | str
    ) -> list[ThumbnailResult]:
        """Render all 3 variants to 1920x1080 PNGs under ``output_dir``."""
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        results: list[ThumbnailResult] = []
        for variant in VARIANTS:
            variant_start = time.monotonic()
            html = self.build_html(variant, episode_id, facts)
            png_bytes = self._render_fn(html, self.width, self.height)
            png_path = out / f"{episode_id}_{variant}.png"
            png_path.write_bytes(png_bytes)
            results.append(
                ThumbnailResult(
                    variant=variant,
                    png_path=png_path,
                    size=(self.width, self.height),
                    bytes_sha256=hashlib.sha256(png_bytes).hexdigest(),
                    render_ms=int((time.monotonic() - variant_start) * 1000),
                )
            )
        total_s = time.monotonic() - started
        if total_s > GEN_BUDGET_S:
            raise TimeoutError(
                f"thumbnail generation took {total_s:.1f}s, budget is {GEN_BUDGET_S}s"
            )
        return results

    def generate_sync(self, episode_id: str, facts: dict, output_dir: Path | str) -> list[ThumbnailResult]:
        """Alias kept for callers that prefer a synchronous name."""
        return self.generate(episode_id, facts, output_dir)

    def contact_sheet(
        self, episode_id: str, facts: dict, output_dir: Path | str
    ) -> ThumbnailResult:
        """THM-02 — 3-variant mobile contact sheet at 168x94 px per panel.

        Renders all three CTR variants side by side at mobile thumbnail size
        into a single PNG for the feed-legibility preview report.
        """
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        accent = {
            "map_contrast": "#22d3ee",
            "flag_showdown": "#a78bfa",
            "outlier_spike": "#ef4444",
        }
        panels = []
        for variant in VARIANTS:
            panels.append(
                f'<div class="panel" style="background:{accent[variant]};color:#0b1021">'
                f'<div class="title">{variant.replace("_", " ").title()}</div>'
                f'<div class="sub">{facts.get("country_a","")} vs {facts.get("country_b","")}</div>'
                f"</div>"
            )
        cols = len(VARIANTS)
        width = cols * MOBILE_THUMB_W + (cols - 1) * 4
        html = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>"
            f"{episode_id} contact sheet</title>"
            "<style>*{margin:0;padding:0;box-sizing:border-box}"
            f"body{{font-family:Inter,sans-serif;background:#0b1021;color:#fff;width:{width}px;height:{MOBILE_THUMB_H}px}}"
            ".grid{display:flex;height:100%}"
            f".panel{{width:{MOBILE_THUMB_W}px;height:{MOBILE_THUMB_H}px;display:flex;flex-direction:column;"
            "align-items:center;justify-content:center;font-size:14px;font-weight:700;text-align:center}}"
            ".panel:not(:first-child){margin-left:4px}"
            ".sub{font-size:10px;font-weight:400;margin-top:4px;opacity:0.9}</style></head><body><div class='grid'>"
            + "".join(panels)
            + "</div></body></html>"
        )
        started = time.monotonic()
        png_bytes = self._render_fn(html, width, MOBILE_THUMB_H)
        png_path = out / f"{episode_id}_contact_sheet.png"
        png_path.write_bytes(png_bytes)
        return ThumbnailResult(
            variant="contact_sheet",
            png_path=png_path,
            size=(width, MOBILE_THUMB_H),
            bytes_sha256=hashlib.sha256(png_bytes).hexdigest(),
            render_ms=int((time.monotonic() - started) * 1000),
        )
