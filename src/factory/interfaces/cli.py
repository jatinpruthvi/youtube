"""``factory`` — the one entry point (ORC-01 will grow the run/publish verbs).

Today it carries the startup checks that ``INF-03`` requires: settings load or
die, and the credential is inspected for the seven-day clock without ever
printing the token.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from ..app.backup import BackupError, backup, load_manifest, restore, verify
from ..app.budget import Budget, BudgetError, Caps
from ..app.store import ArtifactStore, StoreError
from ..app.telemetry import Telemetry, TelemetryError
from ..app.warehouse import build_fixture_warehouse, warehouse_counts
from ..compliance.policy_gate import PolicyGate
from ..config import ConfigError, load_settings
from ..contracts.facts import DataBrief
from ..contracts.render import RenderSpec
from ..contracts.script import SceneGraph
from ..credentials import CredentialDegraded, TokenStore
from ..render.thumbnails import ThumbnailFactory
from ..script.fact_auditor import FactAuditor
from ..script.retention_linter import RetentionLinter

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_CONTRACTS = REPO_ROOT / "tests" / "fixtures" / "contracts" / "valid"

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


def render_episode(
    fixtures_dir: str | None = None, output_dir: str | None = None
) -> tuple[int, dict[str, object]]:
    """Local, offline episode pass: audit, pacing, thumbnails, policy gate.

    The script step needs a paid model, so this verb starts from a recorded
    SceneGraph (the contract fixture by default) and runs every gate after it.
    It stops before TTS and rendering: no MP4 exists without the GPU worker.
    Writes ``episode_report.json`` next to the thumbnails and exits non-zero
    when any gate fails.
    """
    fixtures = Path(fixtures_dir) if fixtures_dir else FIXTURE_CONTRACTS
    try:
        brief = DataBrief.model_validate(_read_fixture(fixtures, "DataBrief"))
        graph = SceneGraph.model_validate(_read_fixture(fixtures, "SceneGraph"))
        spec = RenderSpec.model_validate(_read_fixture(fixtures, "RenderSpec"))
    except (OSError, ValueError) as exc:
        return EXIT_CONFIG, {"ok": False, "problems": [f"{type(exc).__name__}: {exc}"]}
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
        fixtures_dir = output_dir = None
        for flag in ("--fixtures", "--out"):
            if flag not in rest:
                continue
            index = rest.index(flag)
            if index + 1 >= len(rest):
                print(f"factory: {flag} needs a value", file=sys.stderr)
                return EXIT_CONFIG
            if flag == "--fixtures":
                fixtures_dir = rest[index + 1]
            else:
                output_dir = rest[index + 1]
        code, report = render_episode(fixtures_dir, output_dir)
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
