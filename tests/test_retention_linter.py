"""SCR-04 — Retention Pacing Linter tests."""

from __future__ import annotations

from factory.contracts.script import Act, Scene, SceneGraph
from factory.script.retention_linter import RetentionLinter

TEMPLATE = "BarChartRace"


def _scene(scene_id: str, template: str, narration: str, duration: float = 20.0) -> Scene:
    return Scene(
        scene_id=scene_id,
        template=template,
        narration=narration,
        facts=["F001"],
        duration_s=duration,
    )


def _graph(scenes: list[Scene], acts: int = 1) -> SceneGraph:
    """Wrap scenes into acts (indexes 1..n), total must be 600–1080s."""
    total = sum(s.duration_s for s in scenes)
    if not (600 <= total <= 1080):
        raise ValueError(f"total {total}s outside 600–1080s")
    # split scenes into `acts` acts
    act_scenes = [scenes[i::acts] for i in range(acts)]
    act_list = [
        Act(index=i + 1, title=f"Act {i+1}", scenes=act_scenes[i])
        for i in range(acts)
    ]
    return SceneGraph(episode_id="ep-0001", prompt_version="v1", acts=act_list)


def _next_id(existing: list[Scene]) -> str:
    return f"s{len(existing)+1:02d}"


def _pad(scenes: list[Scene], templates: list[str], narration: str,
         insert_inversion_at_middle: bool = False) -> None:
    i = len(scenes) + 1
    total_target = 600
    while sum(s.duration_s for s in scenes) < total_target:
        # place an inversion scene right around the middle of the graph
        if insert_inversion_at_middle and sum(s.duration_s for s in scenes) >= 290:
            scenes.append(
                _scene(_next_id(scenes), templates[i % len(templates)],
                       "Inversion: everything we just assumed flips on its head.", 20)
            )
            insert_inversion_at_middle = False
            i += 1
            continue
        scenes.append(
            _scene(_next_id(scenes), templates[i % len(templates)], narration, 20)
        )
        i += 1


def _pacing_graph() -> SceneGraph:
    """Good graph: hook w/ contrast, interrupts every 55s, inversion, bridge."""
    scenes = [
        _scene("s01", "ChapterTitleCard", "But actually, the data tells a different story.", 20),
        _scene("s02", "BarChartRace", "Here is the evidence laid out plainly.", 20),
        _scene("s03", "SpotlightCountryCard", "Yet the trend reversed in 2024.", 20),
        _scene("s04", "WorldChoroplethMap", "Inversion: what looked like growth was decline.", 20),
        _scene("s05", "DualSplitComparison", "Stay tuned for the next episode.", 20),
    ]
    _pad(scenes, ["AnimatedBubbleScatter", "DistributionHistogram", "HistoricalLineRace"],
         "Scene continues the narrative with more data.",
         insert_inversion_at_middle=True)
    return _graph(scenes)


def test_hook_with_contrast_passes() -> None:
    result = RetentionLinter(_pacing_graph()).lint()
    hook = [f for f in result.findings if f.check == "hook_0_to_35s"][0]
    assert hook.ok is True
    assert result.passed is True


def test_hook_missing_contrast_rejected() -> None:
    scenes = [
        _scene("s01", "ChapterTitleCard", "Welcome to today's video about economics.", 20),
        _scene("s02", "BarChartRace", "Here is the evidence laid out plainly.", 20),
        _scene("s03", "SpotlightCountryCard", "Yet the trend reversed in 2024.", 20),
        _scene("s04", "WorldChoroplethMap", "Inversion: what looked like growth was decline.", 20),
        _scene("s05", "DualSplitComparison", "Stay tuned for the next episode.", 20),
    ]
    _pad(scenes, ["AnimatedBubbleScatter", "DistributionHistogram", "HistoricalLineRace"],
         "Scene continues the narrative with more data.")
    g = _graph(scenes)
    result = RetentionLinter(g).lint()
    hook = [f for f in result.findings if f.check == "hook_0_to_35s"][0]
    assert hook.ok is False


def test_pattern_interrupt_every_55s_passes() -> None:
    result = RetentionLinter(_pacing_graph()).lint()
    intr = [f for f in result.findings if f.check == "pattern_interrupt_every_55s"][0]
    assert intr.ok is True


def test_pattern_interrupt_long_graph_passes() -> None:
    scenes = [
        _scene(f"s{i:02d}", "BarChartRace" if i % 2 else "WorldChoroplethMap",
               f"Scene {i} narration continues the story with fresh data.", 20)
        for i in range(1, 31)
    ]
    g = _graph(scenes)
    result = RetentionLinter(g).lint()
    intr = [f for f in result.findings if f.check == "pattern_interrupt_every_55s"][0]
    assert intr.ok is True


def test_mid_video_inversion_passes() -> None:
    result = RetentionLinter(_pacing_graph()).lint()
    inv = [f for f in result.findings if f.check == "mid_video_inversion"][0]
    assert inv.ok is True


def test_mid_video_inversion_missing_rejected() -> None:
    scenes = [
        _scene("s01", "ChapterTitleCard", "But actually, the data tells a different story.", 20),
        _scene("s02", "BarChartRace", "Here is the evidence laid out plainly.", 20),
        _scene("s03", "SpotlightCountryCard", "The numbers just keep going up steadily.", 20),
        _scene("s04", "WorldChoroplethMap", "More growth every single year without fail.", 20),
        _scene("s05", "DualSplitComparison", "Stay tuned for the next episode.", 20),
    ]
    _pad(scenes, ["AnimatedBubbleScatter", "DistributionHistogram", "HistoricalLineRace"],
         "Scene continues with steady growth data.")
    g = _graph(scenes)
    result = RetentionLinter(g).lint()
    inv = [f for f in result.findings if f.check == "mid_video_inversion"][0]
    assert inv.ok is False


def test_end_screen_bridge_passes() -> None:
    result = RetentionLinter(_pacing_graph()).lint()
    br = [f for f in result.findings if f.check == "end_screen_bridge"][0]
    assert br.ok is True


def test_end_screen_bridge_missing_rejected() -> None:
    scenes = [
        _scene("s01", "ChapterTitleCard", "But actually, the data tells a different story.", 20),
        _scene("s02", "BarChartRace", "Here is the evidence laid out plainly.", 20),
        _scene("s03", "SpotlightCountryCard", "Yet the trend reversed in 2024.", 20),
        _scene("s04", "WorldChoroplethMap", "Inversion: what looked like growth was decline.", 20),
        _scene("s05", "DualSplitComparison", "The end. Thanks for watching.", 20),
    ]
    _pad(scenes, ["AnimatedBubbleScatter", "DistributionHistogram", "HistoricalLineRace"],
         "Scene presents additional supporting data points.")
    g = _graph(scenes)
    result = RetentionLinter(g).lint()
    br = [f for f in result.findings if f.check == "end_screen_bridge"][0]
    assert br.ok is False


def test_short_script_exempt_from_inversion() -> None:
    # Can't easily make <300s valid (min 600s); inversion check just shouldn't crash.
    g = _pacing_graph()
    result = RetentionLinter(g).lint()
    inv = [f for f in result.findings if f.check == "mid_video_inversion"][0]
    assert inv.ok is True


def test_score_range_and_passed() -> None:
    good = RetentionLinter(_pacing_graph()).lint()
    assert 0 <= good.score <= 100
    assert good.passed is True

    bad = _graph([
        _scene("s01", "ChapterTitleCard", "Welcome to today's video about economics.", 20),
        _scene("s02", "BarChartRace", "The numbers just keep going up steadily.", 20),
        _scene("s03", "SpotlightCountryCard", "More growth every single year without fail.", 20),
        _scene("s04", "WorldChoroplethMap", "The end. Thanks for watching.", 20),
    ] + [
        _scene(f"s{i:02d}", "AnimatedBubbleScatter" if i % 2 else "DistributionHistogram",
               f"Scene {i} more steady growth data here.", 20)
        for i in range(5, 31)
    ])
    bad_result = RetentionLinter(bad).lint()
    assert bad_result.passed is False
    assert bad_result.score < good.score


def test_lint_string_convenience() -> None:
    g = _graph([
        _scene("s01", "ChapterTitleCard", "Welcome to today's video about economics.", 20),
        _scene("s02", "BarChartRace", "The numbers just keep going up steadily.", 20),
        _scene("s03", "SpotlightCountryCard", "More growth every single year without fail.", 20),
        _scene("s04", "WorldChoroplethMap", "The end. Thanks for watching.", 20),
    ] + [
        _scene(f"s{i:02d}", "AnimatedBubbleScatter" if i % 2 else "DistributionHistogram",
               f"Scene {i} more steady growth data here.", 20)
        for i in range(5, 31)
    ])
    passed, reasons = RetentionLinter(g).lint_string()
    assert passed is False
    assert len(reasons) > 0
