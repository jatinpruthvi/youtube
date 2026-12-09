"""``factory`` — the one entry point (ORC-01 will grow the run/publish verbs).

Today it carries the startup checks that ``INF-03`` requires: settings load or
die, and the credential is inspected for the seven-day clock without ever
printing the token.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from ..app.archive import ArchiveError, ArchiveSync, LocalArchive, ScratchError, ScratchPruner
from ..app.backup import BackupError, backup, load_manifest, restore, verify
from ..app.budget import Budget, BudgetError, Caps
from ..app.store import ArtifactStore, StoreError
from ..app.telemetry import Telemetry, TelemetryError
from ..app.warehouse import build_fixture_warehouse, warehouse_counts
from ..audio.align import AlignmentError, FasterWhisperAligner
from ..audio.lexicon import LexiconError, PronunciationPreprocessor
from ..audio.mix import MixError, SfxCue, mix_episode
from ..audio.numbers import audit_spoken_numbers
from ..audio.piper import DEFAULT_MODEL, PiperEngine, PiperError
from ..audio.tts import TTSError, TTSRouter, Voice, VoiceError, assemble_audio_spec
from ..compliance.policy_gate import PolicyGate
from ..config import ConfigError, load_settings
from ..contracts.facts import DataBrief
from ..contracts.render import RenderSpec
from ..contracts.topic import TopicBrief
from ..credentials import CredentialDegraded, TokenStore
from ..render.thumbnails import ThumbnailFactory
from ..script.fact_auditor import FactAuditor
from ..script.generator import ScriptGenerationError, ScriptGenerator
from ..script.recorded import RecordedLLM
from ..script.retention_linter import RetentionLinter

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_CONTRACTS = REPO_ROOT / "tests" / "fixtures" / "contracts" / "valid"
RECORDED_SCRIPT = REPO_ROOT / "tests" / "fixtures" / "recorded_script.json"

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_CONFIG = 2
EXIT_CREDENTIAL = 3


def doctor(env: dict[str, str] | None = None) -> tuple[int, dict[str, object]]:
    """Non-interactive health check, safe to run from cron every morning."""
    try:
        settings = load_settings(environ=env)
    except ConfigError as exc:
        return EXIT_CONFIG, {"ok": False, "problems": exc.problems}

    report: dict[str, object] = {
        "ok": True,
        "claims_utc": settings.control_plane_timezone,
        "spend_cap_usd": settings.spend_cap_usd,
        "llm_unit_cost_usd": settings.llm_monthly_unit_cost_usd,
        "credential_path": str(settings.google_token_path),
        "credential": "missing",
    }

    try:
        tokens = TokenStore(settings.google_token_path).load()
    except CredentialDegraded as exc:
        report.update(ok=False, credential="missing", detail=str(exc))
        return EXIT_CREDENTIAL, report

    if tokens.refresh_expires_at is not None:
        report.update(
            ok=False,
            credential="seven-day-clock",
            detail="the stored token expires; the project is on a Testing clock (D-22)",
        )
        return EXIT_CREDENTIAL, report

    report["credential"] = "durable"
    report["minted_at"] = tokens.minted_at.isoformat()
    return EXIT_OK, report


def budget_report(env: dict[str, str] | None = None) -> tuple[int, dict[str, object]]:
    """What the money gate sees right now — safe to run from cron."""
    try:
        settings = load_settings(environ=env)
    except ConfigError as exc:
        return EXIT_CONFIG, {"ok": False, "problems": exc.problems}
    try:
        gate = Budget(
            settings.budget_ledger_path,
            Caps.from_settings(settings),
            operator_minute_usd=settings.operator_minute_usd,
        )
    except BudgetError as exc:
        return EXIT_CONFIG, {"ok": False, "problems": [str(exc)]}
    return EXIT_OK, {"ok": True, **gate.snapshot()}


def telemetry_report(env: dict[str, str] | None = None) -> tuple[int, dict[str, object]]:
    """Today's costs by category — the daily picture a cron job prints."""
    try:
        settings = load_settings(environ=env)
    except ConfigError as exc:
        return EXIT_CONFIG, {"ok": False, "problems": exc.problems}
    try:
        store = Telemetry(settings.telemetry_db_path, alert_usd=settings.telemetry_alert_usd)
    except TelemetryError as exc:
        return EXIT_CONFIG, {"ok": False, "problems": [str(exc)]}
    return EXIT_OK, {"ok": True, **store.summary()}


def restore_smoke(workdir: str | None = None) -> tuple[int, dict[str, object]]:
    """Migrate, back up, delete, restore, verify — the INF-07 smoke test.

    Rebuilds a fixture warehouse from a backup and hashes the restored
    database against the backup manifest. Exits non-zero on any failure:
    a restore that has never been rehearsed does not count as insurance.
    """
    import tempfile

    root = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="factory-restore-smoke-"))
    db = root / "warehouse.sqlite3"
    backup_dir = root / "backup"
    report: dict[str, object] = {"ok": False, "workdir": str(root)}
    try:
        applied = build_fixture_warehouse(db)
        manifest = backup(db, backup_dir)
        for suffix in ("", "-wal", "-shm"):
            Path(str(db) + suffix).unlink(missing_ok=True)
        restored = restore(backup_dir, db)
        counts = warehouse_counts(db)
        ok = verify(db, restored) and counts == {"episodes": 2, "artifacts": 3}
        report.update(
            ok=ok,
            migrations_applied=applied,
            schema_version=manifest.schema_version,
            sha256=manifest.sha256,
            counts=counts,
        )
        return (EXIT_OK if ok else EXIT_FAIL), report
    except (BackupError, StoreError, Exception) as exc:  # noqa: BLE001 - report, don't crash
        report["error"] = str(exc)
        return EXIT_FAIL, report


def verify_backup(backup_dir: str, db_path: str | None = None) -> tuple[int, dict[str, object]]:
    """Hash a restored database against its backup manifest. Non-zero on mismatch."""
    try:
        manifest = load_manifest(backup_dir)
    except BackupError as exc:
        return EXIT_FAIL, {"ok": False, "error": str(exc)}
    target = Path(db_path) if db_path else Path(backup_dir) / manifest.db_name
    ok = verify(target, manifest)
    return (EXIT_OK if ok else EXIT_FAIL), {
        "ok": ok,
        "db": str(target),
        "expected_sha256": manifest.sha256,
        "schema_version": manifest.schema_version,
    }


def archive_sync(
    archive_path: str | None = None,
    snapshot_paths: list[str] | None = None,
    env: dict[str, str] | None = None,
) -> tuple[int, dict[str, object]]:
    """INF-04 — copy the artifact store and the named snapshots to the archive."""
    try:
        settings = load_settings(environ=env)
    except ConfigError as exc:
        return EXIT_CONFIG, {"ok": False, "problems": exc.problems}
    snapshots = {Path(p).name: Path(p) for p in (snapshot_paths or [])}
    try:
        manifest = ArchiveSync(
            ArtifactStore(settings.artifact_store_path),
            LocalArchive(archive_path or settings.archive_local_path),
        ).sync(snapshots=snapshots)
    except (ArchiveError, OSError) as exc:
        return EXIT_FAIL, {"ok": False, "error": str(exc)}
    return EXIT_OK, {"ok": True, **manifest.to_json()}


def prune_scratch(
    scratch_path: str | None = None,
    days: int | None = None,
    apply: bool = False,
    env: dict[str, str] | None = None,
) -> tuple[int, dict[str, object]]:
    """INF-04 — delete rebuildable scratch older than the window. Dry run by default."""
    try:
        settings = load_settings(environ=env)
    except ConfigError as exc:
        return EXIT_CONFIG, {"ok": False, "problems": exc.problems}
    try:
        pruner = ScratchPruner(
            scratch_path or settings.scratch_path,
            retention_days=settings.scratch_retention_days if days is None else days,
        )
        report = pruner.prune(dry_run=not apply)
    except (ScratchError, OSError) as exc:
        return EXIT_FAIL, {"ok": False, "error": str(exc)}
    return EXIT_OK, {"ok": True, **report.to_json()}


def store_put(kind: str, file_path: str, env: dict[str, str] | None = None) -> tuple[int, dict[str, object]]:
    """Write a file into the content-addressed store and print its reference."""
    try:
        settings = load_settings(environ=env)
    except ConfigError as exc:
        return EXIT_CONFIG, {"ok": False, "problems": exc.problems}
    try:
        ref = ArtifactStore(settings.artifact_store_path).put(Path(file_path).read_bytes(), kind)
    except (StoreError, OSError) as exc:
        return EXIT_FAIL, {"ok": False, "error": str(exc)}
    return EXIT_OK, {"ok": True, **ref.to_json()}


def store_verify(kind: str, sha256: str, env: dict[str, str] | None = None) -> tuple[int, dict[str, object]]:
    """Re-hash a stored artifact and compare with its address."""
    try:
        settings = load_settings(environ=env)
    except ConfigError as exc:
        return EXIT_CONFIG, {"ok": False, "problems": exc.problems}
    store = ArtifactStore(settings.artifact_store_path)
    from ..app.store import ArtifactRef

    ref = ArtifactRef(kind=kind, sha256=sha256, size_bytes=0, rel_path="")
    ok = store.verify(ref)
    return (EXIT_OK if ok else EXIT_FAIL), {"ok": ok, "kind": kind, "sha256": sha256}


def _audit_narration(response: str, brief: DataBrief) -> tuple[bool, list[str]]:
    """Fact-audit the spoken lines of a model response, not its JSON keys.

    The response also carries durations and a word count; those are not claims
    a viewer hears, so only the narration goes through the gate.
    """
    payload = json.loads(response)
    scenes = [scene for act in payload["scene_graph"]["acts"] for scene in act["scenes"]]
    return FactAuditor(brief).audit_string("\n".join(scene["narration"] for scene in scenes))


def render_episode(
    fixtures_dir: str | None = None,
    output_dir: str | None = None,
    script_path: str | None = None,
) -> tuple[int, dict[str, object]]:
    """Local, offline episode pass: script, audit, pacing, thumbnails, gate.

    The script step runs the real generator over a recorded model response, so
    the chain from DataBrief to the policy gate is exercised without a key or a
    network. It stops before TTS and rendering: no MP4 exists without the GPU
    worker. Writes ``episode_report.json`` next to the thumbnails and exits
    non-zero when any gate fails.
    """
    fixtures = Path(fixtures_dir) if fixtures_dir else FIXTURE_CONTRACTS
    recorded = Path(script_path) if script_path else RECORDED_SCRIPT
    try:
        topic = TopicBrief.model_validate(_read_fixture(fixtures, "TopicBrief"))
        brief = DataBrief.model_validate(_read_fixture(fixtures, "DataBrief"))
        spec = RenderSpec.model_validate(_read_fixture(fixtures, "RenderSpec"))
    except (OSError, ValueError) as exc:
        return EXIT_CONFIG, {"ok": False, "problems": [f"{type(exc).__name__}: {exc}"]}

    generator = ScriptGenerator(
        RecordedLLM(recorded),
        models_path=REPO_ROOT / "config" / "models.yaml",
        prompts_dir=REPO_ROOT / "config" / "prompts",
    )
    try:
        script = generator.generate_script(
            topic,
            brief.model_dump_json(),
            fact_audit_fn=lambda text: _audit_narration(text, brief),
        )
    except (OSError, ValueError, KeyError, TypeError, ScriptGenerationError) as exc:
        return EXIT_FAIL, {"ok": False, "problems": [f"script: {exc}"]}

    graph = script.scene_graph
    try:
        graph.validate_against(brief)
    except ValueError as exc:
        return EXIT_FAIL, {"ok": False, "problems": [str(exc)]}

    out = Path(output_dir) if output_dir else Path("data/episodes") / graph.episode_id
    out.mkdir(parents=True, exist_ok=True)

    narration = "\n".join(scene.narration for scene in graph.scenes())
    audit_ok, audit_failures = FactAuditor(brief).audit_string(narration)
    pacing = RetentionLinter(graph).lint()

    facts = [fact.model_dump() for fact in brief.facts]
    first = facts[0]
    second = facts[1] if len(facts) > 1 else facts[0]
    thumbnail_facts = {
        "country_a": first["iso3"],
        "value_a": first["value"],
        "country_b": second["iso3"],
        "value_b": second["value"],
        "period": first["period"],
        "source": first["source"],
        "license": first["license"],
    }
    factory = ThumbnailFactory()
    thumbs = factory.generate(graph.episode_id, thumbnail_facts, out / "thumbnails")
    sheet = factory.contact_sheet(graph.episode_id, thumbnail_facts, out / "thumbnails")

    gate = PolicyGate().check_episode(graph.episode_id, spec, graph.scenes(), audit_ok)

    report: dict[str, object] = {
        "ok": audit_ok and pacing.passed and gate.passed,
        "episode_id": graph.episode_id,
        "output_dir": str(out),
        "stages": {
            "script": {
                "model": script.model_used,
                "provider": script.provider_used,
                "word_count": script.word_count,
                "cost_usd": script.cost_usd,
                "cache_hit": script.cache_hit,
                "attempts": script.attempts,
            },
            "fact_audit": {"ok": audit_ok, "failures": audit_failures},
            "retention_pacing": {
                "score": pacing.score,
                "passed": pacing.passed,
                "failed": [f"{f.check}: {f.detail}" for f in pacing.findings if not f.ok],
            },
            "thumbnails": {
                "variants": [r.variant for r in thumbs],
                "files": [r.png_path.name for r in thumbs] + [sheet.png_path.name],
            },
            "policy_gate": {
                "passed": gate.passed,
                "failed": [c.check for c in gate.failed_checks],
            },
        },
    }
    (out / "episode_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return (EXIT_OK if report["ok"] else EXIT_FAIL), report


def narrate(
    script_path: str | None = None,
    scene_id: str | None = None,
    output_dir: str | None = None,
    model_path: str | None = None,
    piper_binary: str | None = None,
    voices_path: str | None = None,
) -> tuple[int, dict[str, object]]:
    """AUD-01 — one real WAV from one sample scene, on the CPU.

    The narration comes from the recorded script, goes through the pronunciation
    lexicon, and then through the same router a GPU engine would use: the locked
    voice, its pinned model hash and the blocked-term gate all apply. Writes
    ``<out>/<scene>.wav`` and ``<out>/narration_report.json``.
    """
    source = Path(script_path) if script_path else RECORDED_SCRIPT
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
        graph = payload["scene_graph"]
        scenes = [scene for act in graph["acts"] for scene in act["scenes"]]
        episode_id = str(graph["episode_id"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return EXIT_CONFIG, {"ok": False, "problems": [f"{source}: {exc}"]}
    if not scenes:
        return EXIT_FAIL, {"ok": False, "problems": [f"{source} has no scenes"]}
    wanted = scene_id or str(scenes[0]["scene_id"])
    scene = next((item for item in scenes if item.get("scene_id") == wanted), None)
    if scene is None:
        return EXIT_FAIL, {"ok": False, "problems": [f"scene {wanted!r} is not in {source}"]}

    try:
        voice = Voice.from_config(voices_path)
    except VoiceError as exc:
        return EXIT_FAIL, {"ok": False, "problems": [str(exc)]}
    try:
        processor = PronunciationPreprocessor()
        processed = processor.process(str(scene["narration"]))
    except LexiconError as exc:
        return EXIT_FAIL, {"ok": False, "problems": [str(exc)]}

    out = Path(output_dir) if output_dir else Path("data/episodes") / episode_id / "narration"
    engine = PiperEngine(
        model_path=model_path or DEFAULT_MODEL,
        binary=piper_binary,
        speaker=voice.speaker,
        expected_sha256=voice.asset_sha256,
    )
    try:
        narration = TTSRouter([engine], voice, allow_fallback=False).synthesize(
            wanted, processed.plain, out, flagged=processed.blocked
        )
    except (TTSError, PiperError) as exc:
        return EXIT_FAIL, {"ok": False, "problems": [str(exc)]}

    spec = assemble_audio_spec(episode_id, voice, processor.lexicon.version, [narration])
    model = engine.model
    report: dict[str, object] = {
        "ok": True,
        "episode_id": episode_id,
        "scene_id": wanted,
        "output_dir": str(out),
        "engine": {
            "id": narration.engine_id,
            "version": engine.engine_version,
            "device": "cpu",
            "production_ready": engine.production_ready,
        },
        "voice": {
            "id": voice.voice_id,
            "speaker": voice.speaker,
            "attribution": voice.attribution,
        },
        "model": model.to_json(),
        "audio": {
            "path": str(narration.path),
            "sha256": narration.sha256,
            "sample_rate": narration.sample_rate,
            "duration_s": round(narration.duration_s, 3),
            "bytes": Path(narration.path).stat().st_size,
            "words": len(narration.words),
        },
        "runtime_s": round(narration.runtime_s, 3),
        "lexicon": {
            "version": processor.lexicon.version,
            "applied": [{"term": a.term, "spoken": a.spoken, "count": a.count} for a in processed.applied],
            "blocked": list(processed.blocked),
            "breaks": processed.breaks,
        },
        "narration": {
            "original": str(scene["narration"]),
            "spoken": processed.plain,
        },
        "audio_spec": spec.model_dump(),
    }
    (out / "narration_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return EXIT_OK, report


def _scene_from_script(source: Path, scene_id: str | None) -> tuple[str, dict[str, object]]:
    """Read the recorded script and return (episode_id, one scene)."""
    payload = json.loads(source.read_text(encoding="utf-8"))
    graph = payload["scene_graph"]
    scenes = [scene for act in graph["acts"] for scene in act["scenes"]]
    if not scenes:
        raise ValueError(f"{source} has no scenes")
    wanted = scene_id or str(scenes[0]["scene_id"])
    scene = next((item for item in scenes if item.get("scene_id") == wanted), None)
    if scene is None:
        raise KeyError(wanted)
    return str(graph["episode_id"]), scene


def align_narration(
    scene_id: str | None = None,
    wav_path: str | None = None,
    script_path: str | None = None,
    output_dir: str | None = None,
    model: str | None = None,
    aligner: Any | None = None,
) -> tuple[int, dict[str, object]]:
    """AUD-03 — time every script word against the scene WAV.

    The transcript is evidence, not text: only its clock is used. An alignment
    whose word coverage is too low raises instead of writing a guess.
    """
    source = Path(script_path) if script_path else RECORDED_SCRIPT
    try:
        episode_id, scene = _scene_from_script(source, scene_id)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return EXIT_CONFIG, {"ok": False, "problems": [f"{source}: {exc}"]}
    wanted = str(scene["scene_id"])
    wav = Path(wav_path) if wav_path else Path("data/episodes") / episode_id / "narration" / f"{wanted}.wav"
    if not wav.is_file():
        return EXIT_FAIL, {"ok": False, "problems": [f"the scene WAV is missing: {wav}"]}

    engine = aligner or FasterWhisperAligner(
        model_size=model or "tiny.en",
        download_root=REPO_ROOT / "data" / "models" / "asr",
    )
    try:
        alignment = engine.align(wanted, wav, str(scene["narration"]))  # type: ignore[attr-defined]
    except AlignmentError as exc:
        return EXIT_FAIL, {"ok": False, "problems": [str(exc)]}

    out = Path(output_dir) if output_dir else wav.parent / "alignment"
    out.mkdir(parents=True, exist_ok=True)
    report: dict[str, object] = {
        "ok": True,
        "scene_id": wanted,
        "wav": str(wav),
        "output_dir": str(out),
        "engine": getattr(engine, "engine_version", type(engine).__name__),
        **alignment.to_json(),
    }
    (out / f"{wanted}.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return EXIT_OK, report


def check_audio(
    scene_id: str | None = None,
    wav_path: str | None = None,
    script_path: str | None = None,
    facts_path: str | None = None,
    output_dir: str | None = None,
    model: str | None = None,
    aligner: Any | None = None,
) -> tuple[int, dict[str, object]]:
    """AUD-06 — listen to the scene and diff the numbers against the facts.

    The text gate (SCR-03) cannot hear the voice. This gate transcribes the
    WAV, normalises every number on both sides, and fails the episode on a
    missing number, an extra number, or a number outside the fact ledger.
    """
    source = Path(script_path) if script_path else RECORDED_SCRIPT
    fixtures = Path(facts_path) if facts_path else FIXTURE_CONTRACTS
    try:
        episode_id, scene = _scene_from_script(source, scene_id)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return EXIT_CONFIG, {"ok": False, "problems": [f"{source}: {exc}"]}
    wanted = str(scene["scene_id"])
    wav = Path(wav_path) if wav_path else Path("data/episodes") / episode_id / "narration" / f"{wanted}.wav"
    if not wav.is_file():
        return EXIT_FAIL, {"ok": False, "problems": [f"the scene WAV is missing: {wav}"]}
    try:
        brief = DataBrief.model_validate(_read_fixture(fixtures, "DataBrief"))
    except (OSError, ValueError) as exc:
        return EXIT_CONFIG, {"ok": False, "problems": [f"{fixtures}: {exc}"]}

    engine = aligner or FasterWhisperAligner(
        model_size=model or "tiny.en",
        download_root=REPO_ROOT / "data" / "models" / "asr",
    )
    try:
        alignment = engine.align(wanted, wav, str(scene["narration"]))  # type: ignore[attr-defined]
    except AlignmentError as exc:
        return EXIT_FAIL, {"ok": False, "problems": [str(exc)]}

    raw_facts = scene.get("facts", [])
    scene_facts = [str(fact_id) for fact_id in raw_facts] if isinstance(raw_facts, list) else []
    values = tuple(
        float(str(fact.value).strip())
        for fact in brief.facts
        if fact.fact_id in scene_facts
    )
    audit = audit_spoken_numbers(str(scene["narration"]), alignment.transcript, values)

    out = Path(output_dir) if output_dir else wav.parent / "audio_check"
    out.mkdir(parents=True, exist_ok=True)
    report: dict[str, object] = {
        "ok": audit.ok,
        "scene_id": wanted,
        "wav": str(wav),
        "output_dir": str(out),
        "engine": getattr(engine, "engine_version", type(engine).__name__),
        "fact_ids": scene_facts,
        "fact_values": list(values),
        "transcript": alignment.transcript,
        "numbers": audit.to_json(),
    }
    (out / f"{wanted}.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return (EXIT_OK if audit.ok else EXIT_FAIL), report


def mix_audio(
    out_path: str | None = None,
    narrations: list[str] | None = None,
    bgm: str | None = None,
    sfx: list[str] | None = None,
) -> tuple[int, dict[str, object]]:
    """AUD-05 — mix the scenes, duck the music, and master to -14 LUFS."""
    if not out_path:
        return EXIT_CONFIG, {"ok": False, "problems": ["mix needs --out <master.wav>"]}
    if not narrations:
        return EXIT_CONFIG, {"ok": False, "problems": ["mix needs at least one --narration <wav>"]}
    cues: list[SfxCue] = []
    for spec in sfx or []:
        parts = spec.split("@")
        if len(parts) < 2:
            return EXIT_CONFIG, {"ok": False, "problems": [f"--sfx wants <path>@<ms>[@<gain_db>], got {spec!r}"]}
        try:
            gain = float(parts[2]) if len(parts) > 2 else -8.0
            cues.append(SfxCue(path=Path(parts[0]), at_ms=int(parts[1]), gain_db=gain))
        except ValueError:
            return EXIT_CONFIG, {"ok": False, "problems": [f"--sfx timing is not a number: {spec!r}"]}
    try:
        result = mix_episode(
            [Path(path) for path in narrations],
            Path(out_path),
            bgm=Path(bgm) if bgm else None,
            sfx=cues,
        )
    except MixError as exc:
        return EXIT_FAIL, {"ok": False, "problems": [str(exc)]}
    report: dict[str, object] = {"ok": True, **result.to_json()}
    (result.path.parent / "mix_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return EXIT_OK, report


def _flag_values(args: list[str], flags: tuple[str, ...]) -> dict[str, str]:
    """Read ``--flag value`` pairs, so two commands do not repeat the loop."""
    values: dict[str, str] = {}
    for flag in flags:
        if flag not in args:
            continue
        index = args.index(flag)
        if index + 1 < len(args):
            values[flag] = args[index + 1]
    return values


def _all_flag_values(args: list[str], flag: str) -> list[str]:
    """Every value of a repeatable flag, in order."""
    values: list[str] = []
    for index, token in enumerate(args):
        if token == flag and index + 1 < len(args):
            values.append(args[index + 1])
    return values


def _read_fixture(fixtures: Path, name: str) -> dict[str, object]:
    return json.loads((fixtures / f"{name}.json").read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["doctor"], []):
        code, report = doctor()
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["render-episode"]:
        rest = args[1:]
        values: dict[str, str] = {}
        for flag in ("--fixtures", "--out", "--script"):
            if flag not in rest:
                continue
            index = rest.index(flag)
            if index + 1 >= len(rest):
                print(f"factory: {flag} needs a value", file=sys.stderr)
                return EXIT_CONFIG
            values[flag] = rest[index + 1]
        code, report = render_episode(
            values.get("--fixtures"), values.get("--out"), values.get("--script")
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["archive-sync"]:
        rest = args[1:]
        values = _flag_values(rest, ("--archive", "--snapshot"))
        snapshot = values.get("--snapshot")
        code, report = archive_sync(values.get("--archive"), [snapshot] if snapshot else None)
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["align"]:
        rest = args[1:]
        values = _flag_values(rest, ("--scene", "--wav", "--script", "--out", "--model"))
        code, report = align_narration(
            values.get("--scene"),
            values.get("--wav"),
            values.get("--script"),
            values.get("--out"),
            values.get("--model"),
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["check-audio"]:
        rest = args[1:]
        values = _flag_values(rest, ("--scene", "--wav", "--script", "--facts", "--out", "--model"))
        code, report = check_audio(
            values.get("--scene"),
            values.get("--wav"),
            values.get("--script"),
            values.get("--facts"),
            values.get("--out"),
            values.get("--model"),
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["mix"]:
        rest = args[1:]
        values = _flag_values(rest, ("--out", "--bgm"))
        code, report = mix_audio(
            values.get("--out"),
            _all_flag_values(rest, "--narration"),
            values.get("--bgm"),
            _all_flag_values(rest, "--sfx"),
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["narrate"]:
        rest = args[1:]
        values = _flag_values(rest, ("--script", "--scene", "--out", "--model", "--piper", "--voices"))
        code, report = narrate(
            values.get("--script"),
            values.get("--scene"),
            values.get("--out"),
            values.get("--model"),
            values.get("--piper"),
            values.get("--voices"),
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["prune-scratch"]:
        rest = args[1:]
        values = _flag_values(rest, ("--scratch", "--days"))
        days = int(values["--days"]) if "--days" in values else None
        code, report = prune_scratch(values.get("--scratch"), days, apply="--apply" in rest)
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["budget"]:
        code, report = budget_report()
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["telemetry"]:
        code, report = telemetry_report()
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["restore-smoke"]:
        code, report = restore_smoke(args[1] if len(args) > 1 else None)
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:1] == ["verify-backup"]:
        if len(args) < 2:
            print("factory: verify-backup needs a backup directory", file=sys.stderr)
            return EXIT_CONFIG
        code, report = verify_backup(args[1], args[2] if len(args) > 2 else None)
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:2] == ["store", "put"] and len(args) == 4:
        code, report = store_put(args[2], args[3])
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    if args[:2] == ["store", "verify"] and len(args) == 4:
        code, report = store_verify(args[2], args[3])
        print(json.dumps(report, indent=2, sort_keys=True))
        return code
    print(f"factory: unknown command {args[0]!r}; try `factory doctor`", file=sys.stderr)
    return EXIT_CONFIG


if __name__ == "__main__":
    raise SystemExit(main())
