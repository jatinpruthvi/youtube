"""Automated data documentary factory.

Layers (``SYSTEM_DESIGN.md`` §3, frozen in ``ARCHITECTURE_FREEZE.md``)::

    interfaces/  cli, cron entry points, approval bot      (may import everything)
    app/         orchestrator: state machine, cost reservation
    domain/      facts, statistics, audits, pacing rules    (pure; no I/O, no SDKs)
    contracts/   the eleven typed boundary models           (pure; imports only pydantic)
    adapters/    worldbank, llm, tts, asr, youtube, r2 ...
    storage/     sqlite repositories, content-addressed store

Dependencies point inward. A module in ``contracts`` or ``domain`` that imports an
adapter is a bug the test suite fails on, not a matter of taste.
"""

__version__ = "0.1.0"
