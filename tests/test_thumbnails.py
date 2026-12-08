"""THM-01 — Thumbnail factory: 3 distinct CTR variants at 1920x1080, <10s."""

from __future__ import annotations

import hashlib
import struct
import time
from pathlib import Path

import pytest

from factory.render.thumbnails import (
    GEN_BUDGET_S,
    MOBILE_THUMB_H,
    MOBILE_THUMB_W,
    THUMBNAIL_H,
    THUMBNAIL_W,
    VARIANTS,
    contrast_ratio,
    contrast_report,
    encode_png,
    relative_luminance,
    wcag_aa_pass,
    ThumbnailFactory,
)

FACTS = {
    "country_a": "USA",
    "country_b": "IND",
    "value_a": 70000,
    "value_b": 9000,
    "period": "2026",
    "source": "World Bank",
    "license": "CC-BY-4.0",
}


def _stamp_png(html: str, width: int, height: int) -> bytes:
    """Deterministic stub render: distinct PNG per distinct HTML."""
    return encode_png(
        width,
        height,
        [[(int(b) % 256, 128, 64) for b in hashlib.sha256(html.encode()).digest()[:width * 3]] for _ in range(height)],
    )


def test_generates_three_distinct_variants(tmp_path: Path) -> None:
    factory = ThumbnailFactory(render_fn=_stamp_png)
    results = factory.generate("ep-001", FACTS, tmp_path)
    assert [r.variant for r in results] == list(VARIANTS)
    assert len({r.bytes_sha256 for r in results}) == 3  # all distinct
    assert len({r.png_path.name for r in results}) == 3


def test_each_thumbnail_is_1920x1080(tmp_path: Path) -> None:
    factory = ThumbnailFactory(render_fn=_stamp_png)
    for r in factory.generate("ep-001", FACTS, tmp_path):
        assert r.size == (THUMBNAIL_W, THUMBNAIL_H)


def test_generation_under_10s_budget(tmp_path: Path) -> None:
    factory = ThumbnailFactory(render_fn=_stamp_png)
    started = time.monotonic()
    factory.generate("ep-001", FACTS, tmp_path)
    assert time.monotonic() - started < GEN_BUDGET_S


def test_output_is_valid_png(tmp_path: Path) -> None:
    factory = ThumbnailFactory(render_fn=_stamp_png)
    for r in factory.generate("ep-001", FACTS, tmp_path):
        data = r.png_path.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        # IHDR chunk: length 13, type IHDR, then width/height
        assert struct.unpack(">I", data[8:12])[0] == 13
        assert data[12:16] == b"IHDR"
        w, h = struct.unpack(">II", data[16:24])
        assert (w, h) == (THUMBNAIL_W, THUMBNAIL_H)


def test_templates_are_distinct_html() -> None:
    factory = ThumbnailFactory()
    htmls = {v: factory.build_html(v, "ep-001", FACTS) for v in VARIANTS}
    assert len(set(htmls.values())) == 3
    assert "Map Contrast" in htmls["map_contrast"]
    assert "Flag Showdown" in htmls["flag_showdown"]
    assert "Outlier Spike" in htmls["outlier_spike"]


def test_unknown_variant_rejected() -> None:
    factory = ThumbnailFactory()
    with pytest.raises(ValueError, match="unknown variant"):
        factory.build_html("not_a_variant", "ep-001", FACTS)


def test_encode_png_is_deterministic_and_rounds_trip() -> None:
    rows = [[(10, 20, 30) for _ in range(4)] for _ in range(3)]
    a = encode_png(4, 3, rows)
    b = encode_png(4, 3, rows)
    assert a == b
    assert a[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = struct.unpack(">II", a[16:24])
    assert (w, h) == (4, 3)


def test_fallback_engine_produces_distinct_pngs() -> None:
    from factory.render.thumbnails import _default_render_fn

    h1 = "<html>map_contrast USA vs IND $61,000 PPP gap</html>"
    h2 = "<html>flag_showdown USA VS IND $61,000 PPP gap</html>"
    p1 = _default_render_fn(h1, 1920, 1080)
    p2 = _default_render_fn(h2, 1920, 1080)
    assert p1[:8] == b"\x89PNG\r\n\x1a\n"
    assert p1 != p2  # distinct variants → distinct PNGs
    assert len(p1) > 1000


# ---- THM-02: WCAG AA contrast checker ----


def test_relative_luminance_bounds() -> None:
    assert relative_luminance((0, 0, 0)) == 0.0
    assert relative_luminance((255, 255, 255)) == 1.0
    assert 0.0 < relative_luminance((34, 211, 238)) < 1.0


def test_contrast_ratio_known_values() -> None:
    # White on black = 21:1
    assert contrast_ratio((255, 255, 255), (0, 0, 0)) == pytest.approx(21.0, rel=1e-6)
    # Identical colors = 1:1
    assert contrast_ratio((34, 211, 238), (34, 211, 238)) == pytest.approx(1.0)


def test_wcag_aa_pass_fail() -> None:
    # White on black passes AA (21:1 >> 4.5:1)
    assert wcag_aa_pass((255, 255, 255), (0, 0, 0)) is True
    # Gray #bbbbbb on white #FFFFFF is ~1.9:1, fails AA
    assert wcag_aa_pass((0xBB, 0xBB, 0xBB), (0xFF, 0xFF, 0xFF)) is False


def test_wcag_aa_large_text_threshold() -> None:
    # Gray #808080 on white is ~4.0:1: passes large-text AA (3.0) but not normal (4.5)
    assert wcag_aa_pass((0x80, 0x80, 0x80), (0xFF, 0xFF, 0xFF), large=True) is True
    assert wcag_aa_pass((0x80, 0x80, 0x80), (0xFF, 0xFF, 0xFF), large=False) is False


def test_contrast_report_flags_failures() -> None:
    pairs = [
        ("good", "#FFFFFF", "#000000"),
        ("bad", "#BBBBBB", "#FFFFFF"),
    ]
    report = contrast_report(pairs)
    assert len(report) == 2
    assert report[0]["pass"] is True
    assert report[1]["pass"] is False
    assert "ratio" in report[0] and "fg" in report[0] and "bg" in report[0]


# ---- THM-02: mobile contact sheet ----


def test_contact_sheet_is_mobile_size_and_valid_png(tmp_path: Path) -> None:
    factory = ThumbnailFactory(render_fn=_stamp_png)
    result = factory.contact_sheet("ep-001", FACTS, tmp_path)
    assert result.variant == "contact_sheet"
    assert result.size[1] == MOBILE_THUMB_H  # height = 94
    assert result.size[0] == 3 * MOBILE_THUMB_W + 2 * 4  # 3 panels + gaps
    data = result.png_path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = struct.unpack(">II", data[16:24])
    assert (w, h) == result.size


def test_contact_sheet_distinct_facts_produce_distinct_sheets(tmp_path: Path) -> None:
    factory = ThumbnailFactory(render_fn=_stamp_png)
    result = factory.contact_sheet("ep-001", FACTS, tmp_path)
    other = factory.contact_sheet("ep-001", {**FACTS, "country_a": "FRA"}, tmp_path)
    assert other.bytes_sha256 != result.bytes_sha256
