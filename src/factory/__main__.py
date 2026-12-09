"""``python -m factory`` — the same entry point as the ``factory`` script."""

from __future__ import annotations

from .interfaces.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
