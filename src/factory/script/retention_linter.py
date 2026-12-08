"""SCR-04 — Retention Pacing Linter.

Scores script retention structure and rejects scripts lacking:
* a cold hook with contrast/open loop in the first 35 seconds,
* pattern interrupts at least every 55 seconds,
* a mid-video inversion / climax,
* an end-screen bridge in the final 10 seconds.

Works on a SceneGraph (from SCR-01) using scene durations and template
changes to compute pacing.
"""

from __future__ import annotations

from dataclasses import dataclass

from factory.contracts.script import SceneGraph


@dataclass(frozen=True)
class PacingFinding:
    """One pacing check result."""

    check: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class RetentionScore:
    """Retention pacing score for a SceneGraph."""

    score: float  # 0–100
    passed: bool
    findings: list[PacingFinding]


class RetentionLinter:
    """Lint a SceneGraph for retention pacing."""

    HOOK_MAX_S = 35.0          # hook must land within first 35s
    INTERRUPT_MAX_GAP_S = 55.0 # pattern interrupt at least every 55s
    BRIDGE_MIN_S = 10.0        # end-screen bridge in final 10s

    # Contrast keywords that signal a strong hook / inversion / bridge
    HOOK_CONTRAST = (
        "but", "however", "yet", "although", "despite", "contrary", "surprisingly",
        "unexpectedly", "ironically", "actually", "in fact",
    )
    INVERSION_KEYWORDS = (
        "inversion", "flip", "reverse", "opposite", "turnaround", "plot twist",
        "however the data", "but actually", "re-rank", "second axis",
    )
    BRIDGE_KEYWORDS = (
        "next", "coming up", "stay tuned", "don't miss", "in the next",
        "episode", "part two", "continue", "bridge",
    )

    def __init__(self, scene_graph: SceneGraph) -> None:
        self._sg = scene_graph
        self._scenes = scene_graph.scenes()

    def _scene_timestamps(self) -> list[tuple[str, float, float]]:
        """Return [(scene_id, start_s, end_s)] in order."""
        timestamps: list[tuple[str, float, float]] = []
        t = 0.0
        for scene in self._scenes:
            timestamps.append((scene.scene_id, t, t + scene.duration_s))
            t += scene.duration_s
        return timestamps

    def _has_hook_contrast(self, narration: str) -> bool:
        n = narration.lower()
        return any(k in n for k in self.HOOK_CONTRAST)

    def _has_inversion(self, narration: str) -> bool:
        n = narration.lower()
        return any(k in n for k in self.INVERSION_KEYWORDS)

    def _has_bridge(self, narration: str) -> bool:
        n = narration.lower()
        return any(k in n for k in self.BRIDGE_KEYWORDS)

    def lint(self) -> RetentionScore:
        findings: list[PacingFinding] = []
        timestamps = self._scene_timestamps()
        total = timestamps[-1][2] if timestamps else 0.0

        # ---- 1. Hook in first 35s with contrast ---------------------------
        hook_scenes = [(sid, s, e) for sid, s, e in timestamps if s < self.HOOK_MAX_S]
        hook_ok = bool(hook_scenes)
        hook_contrast_ok = False
        if hook_scenes:
            # Check the first scene's narration for contrast
            first_scene = self._scenes[0]
            hook_contrast_ok = self._has_hook_contrast(first_scene.narration)
        findings.append(
            PacingFinding(
                "hook_0_to_35s",
                hook_ok and hook_contrast_ok,
                f"first scene starts at 0s, {'has contrast' if hook_contrast_ok else 'lacks contrast'}",
            )
        )

        # ---- 2. Pattern interrupts every <=55s ---------------------------
        # A pattern interrupt = template change between consecutive scenes
        interrupt_ok = True
        interrupt_detail = ""
        for i in range(len(timestamps) - 1):
            _, s1, e1 = timestamps[i]
            _, s2, _ = timestamps[i + 1]
            gap = s2 - e1  # should be 0 (contiguous)
            template_changed = (
                self._scenes[i].template != self._scenes[i + 1].template
            )
            # Check that within any 55s window, there's a template change
            window_start = s1
            window_end = s1 + self.INTERRUPT_MAX_GAP_S
            window_scenes = [
                self._scenes[j]
                for j, (_, st, en) in enumerate(timestamps)
                if st < window_end and en > window_start
            ]
            templates_in_window = {sc.template for sc in window_scenes}
            if len(templates_in_window) < 2 and window_end < total:
                interrupt_ok = False
                interrupt_detail = (
                    f"no template change in 55s window starting at {s1:.0f}s"
                )
                break
        findings.append(
            PacingFinding(
                "pattern_interrupt_every_55s",
                interrupt_ok,
                interrupt_detail or "template changes keep pace within 55s",
            )
        )

        # ---- 3. Mid-video inversion / climax ------------------------------
        mid_s = total / 2
        mid_scenes = [
            sc for sc, (sid, s, e) in zip(self._scenes, timestamps)
            if s <= mid_s <= e or (s < mid_s + 30 and e > mid_s - 30)
        ]
        inversion_ok = any(
            self._has_inversion(sc.narration) for sc in mid_scenes
        ) or total < 300  # short scripts exempt
        findings.append(
            PacingFinding(
                "mid_video_inversion",
                inversion_ok,
                f"inversion detected near midpoint ({mid_s:.0f}s)"
                if inversion_ok
                else "no mid-video inversion found",
            )
        )

        # ---- 4. End-screen bridge in final 10s ---------------------------
        bridge_start = max(0.0, total - self.BRIDGE_MIN_S)
        bridge_scenes = [
            sc for sc, (sid, s, e) in zip(self._scenes, timestamps)
            if e > bridge_start
        ]
        bridge_ok = any(self._has_bridge(sc.narration) for sc in bridge_scenes)
        findings.append(
            PacingFinding(
                "end_screen_bridge",
                bridge_ok,
                f"bridge in final {self.BRIDGE_MIN_S}s"
                if bridge_ok
                else "no end-screen bridge in final 10s",
            )
        )

        # ---- Score --------------------------------------------------------
        passed = all(f.ok for f in findings)
        score = 100.0 * sum(1 for f in findings if f.ok) / len(findings) if findings else 0.0

        return RetentionScore(score=round(score, 1), passed=passed, findings=findings)

    def lint_string(self) -> tuple[bool, list[str]]:
        """Convenience: (passed, reason_strings)."""
        result = self.lint()
        reasons = [
            f"{f.check}: {f.detail}" for f in result.findings if not f.ok
        ]
        return result.passed, reasons


def lint_scene_graph(scene_graph: SceneGraph) -> RetentionScore:
    """Module-level convenience."""
    return RetentionLinter(scene_graph).lint()
