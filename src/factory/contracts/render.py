"""RenderSpec — the raster, and the ban on silent defaults."""

from __future__ import annotations

from pydantic import Field, model_validator

from .base import Contract
from .script import TEMPLATES

PRESETS: dict[str, tuple[int, int, int]] = {
    # preset: (width, height, fps) — D-12: 1440p60 at launch, 4K60 behind REN-10
    "1440p60": (2560, 1440, 60),
    "1080p30": (1920, 1080, 30),
    "4k60": (3840, 2160, 60),
}


class RenderSpec(Contract):
    """What to render, at which raster, from which template and asset versions.

    Binds every template (REN-01):
      * resolution preset      -> ``preset`` / ``width`` / ``height`` / ``fps``
      * source footer          -> ``source_footer``
      * safe zones             -> ``safe_zone_px``
      * template versions      -> ``template_versions`` (pins camera/template behavior)
      * asset versions         -> ``asset_versions`` (fonts, flags, geo, BGM/SFX)

    Per-scene concerns live on ``Scene`` rather than here: ``Fact IDs`` on
    ``Scene.facts`` (validated against the DataBrief via ``validate_against``),
    ``timing`` on ``Scene.duration_s``, ``camera`` moves are template behavior
    pinned by ``template_versions``, and ``SFX`` on ``Scene.sfx_cues``.

    Never carries a default that silently differs from the config: every field is
    required, and the preset is cross-checked against the raster and the frame
    rate instead of being trusted.
    """

    contract_name = "RenderSpec"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    preset: str = Field(pattern=r"^(1440p60|1080p30|4k60)$")
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: int = Field(gt=0)
    template_versions: dict[str, str] = Field(min_length=1)
    asset_versions: dict[str, str] = Field(min_length=1)
    safe_zone_px: int = Field(gt=0)
    source_footer: str = Field(min_length=1)

    @model_validator(mode="after")
    def _preset_is_authoritative(self) -> "RenderSpec":
        w, h, fps = PRESETS[self.preset]
        if (self.width, self.height, self.fps) != (w, h, fps):
            raise ValueError(
                f"preset {self.preset} means {w}x{h}@{fps}, got "
                f"{self.width}x{self.height}@{self.fps}"
            )
        unknown = sorted(set(self.template_versions) - set(TEMPLATES))
        if unknown:
            raise ValueError(f"unknown templates in template_versions: {unknown}")
        missing = sorted(set(TEMPLATES) - set(self.template_versions))
        if missing:
            raise ValueError(f"every template is versioned, missing: {missing}")
        return self
