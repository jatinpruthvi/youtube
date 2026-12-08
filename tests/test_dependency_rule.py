"""The dependency rule, as a test rather than a sentence.

``contracts/`` may import ``pydantic`` and the standard library, nothing else. A
provider SDK in a contract is how "provider-neutral" stops being true.
"""

from __future__ import annotations

import ast
import pathlib
import sys

PKG = pathlib.Path(__file__).resolve().parents[1] / "src" / "factory" / "contracts"
ALLOWED_THIRD_PARTY = {"pydantic"}


def imports(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


def test_contracts_import_only_pydantic_and_stdlib() -> None:
    offenders: dict[str, set[str]] = {}
    for path in sorted(PKG.glob("*.py")):
        stdlib = set(sys.stdlib_module_names)
        bad = {m for m in imports(path) if m not in stdlib and m not in ALLOWED_THIRD_PARTY}
        if bad:
            offenders[path.name] = bad
    assert not offenders, f"contracts import outside the boundary: {offenders}"


def test_contracts_do_not_import_sibling_layers() -> None:
    for path in sorted(PKG.glob("*.py")):
        names = imports(path)
        for layer in ("adapters", "storage", "app", "interfaces", "domain"):
            assert layer not in names, f"{path.name} imports {layer}"
