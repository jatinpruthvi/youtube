#!/usr/bin/env python3
"""Keep the stated test counts equal to the real number of tests.

    python3 scripts/check_test_counts.py

Several docs quote how many tests exist. Those numbers drifted apart (222, 247,
256 for the same suite), so this check counts ``def test_`` functions under
``tests/`` and fails if any doc states a different number. Fix the doc, or fix
the suite; the two must agree.

Stdlib only, so it runs in CI without an install step.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ("README.md", "task.md", "PROJECT_STRUCTURE.md", "CLAUDE.md", "blocker.md")

TEST_DEF = re.compile(r"^\s*(?:async\s+)?def\s+test_", re.MULTILINE)
# The lookbehind keeps IDs such as "SCR-02 tests" from reading as a count.
CLAIM = re.compile(r"(?<![\w/-])(\d+)\s+(?:test functions|tests\b|passed\b)", re.IGNORECASE)


def real_count() -> int:
    return sum(
        len(TEST_DEF.findall(path.read_text(encoding="utf-8")))
        for path in sorted((ROOT / "tests").glob("*.py"))
    )


def claims(path: Path) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        for match in CLAIM.finditer(line):
            found.append((int(match.group(1)), f"{path.name}:{lineno}: {line.strip()}"))
    return found


def main() -> int:
    expected = real_count()
    problems: list[str] = []
    for name in DOCS:
        path = ROOT / name
        if not path.is_file():
            problems.append(f"{name}: missing")
            continue
        for number, where in claims(path):
            if number != expected:
                problems.append(f"states {number}, suite has {expected} — {where}")

    if problems:
        print(f"test counts: {len(problems)} stale claim(s); expected {expected}")
        for problem in problems:
            print(f"  {problem}")
        return 1
    print(f"test counts: every doc says {expected}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
