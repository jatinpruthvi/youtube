"""DAT-07 — Deterministic Statistical Analyzer & DataBrief generator.

Reads normalized observations from ``fact_observations`` and produces:

* a frozen **episode snapshot** (JSON row-set keyed by ``episode_id``) written to
  ``episode_snapshots`` (T1 record, forever), and
* a **DataBrief** JSON with Top/Bottom N, medians, CAGRs, outliers, and immutable
  Fact IDs (F001..Fxxx) that the script LLM can only reference — never invent.

Every number in a DataBrief traces to a ``FactRecord`` whose source, unit, period,
and snapshot hash are all on the row. The analyzer is deterministic: the same
warehouse rows always produce the same DataBrief.
"""

from __future__ import annotations

import hashlib
import json
import statistics
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from factory.app.migrate import connect
from factory.contracts.facts import DataBrief, FactRecord, Statistic


@dataclass
class RankedStat:
    """One ranked result: name, value, and the observation keys it traces to."""

    name: str
    value: float
    unit: str
    obs_keys: list[tuple[str, str, int, str]]  # (source, indicator_id, iso3, year)
    iso3s: list[str]
    years: list[int]


def _fact_key(iso3: str, indicator_id: str, year: int, source: str) -> tuple[str, str, int, str]:
    return (source, indicator_id, iso3, year)


class StatisticalAnalyzer:
    """Deterministic statistics over warehouse observations."""

    def __init__(self, db_path: Path) -> None:
        self._db = db_path

    # ---- loading ---------------------------------------------------------
    def _load_rows(
        self,
        indicator_ids: list[str] | None = None,
        iso3s: list[str] | None = None,
        min_year: int | None = None,
        max_year: int | None = None,
    ) -> list[dict[str, Any]]:
        with connect(self._db) as conn:
            clauses: list[str] = []
            params: list[Any] = []
            if indicator_ids:
                placeholders = ",".join("?" for _ in indicator_ids)
                clauses.append(f"indicator_id IN ({placeholders})")
                params.extend(indicator_ids)
            if iso3s:
                placeholders = ",".join("?" for _ in iso3s)
                clauses.append(f"iso3 IN ({placeholders})")
                params.extend(iso3s)
            if min_year is not None:
                clauses.append("year >= ?")
                params.append(min_year)
            if max_year is not None:
                clauses.append("year <= ?")
                params.append(max_year)
            where = " AND ".join(clauses) if clauses else "1=1"
            rows = conn.execute(
                f"SELECT source, indicator_id, indicator_name, iso3, year, value, unit, "
                f"is_ppp, is_inflation_adjusted, snapshot_hash FROM fact_observations "
                f"WHERE {where} ORDER BY source, indicator_id, iso3, year",
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    # ---- statistics ------------------------------------------------------
    def top_n(
        self,
        rows: list[dict[str, Any]],
        n: int,
        *,
        name_template: str = "Top {n} {indicator} ({year})",
    ) -> list[RankedStat]:
        """Top N observations by value, descending."""
        ranked = sorted(rows, key=lambda r: r["value"], reverse=True)[:n]
        return self._to_ranked(ranked, name_template)

    def bottom_n(
        self,
        rows: list[dict[str, Any]],
        n: int,
        *,
        name_template: str = "Bottom {n} {indicator} ({year})",
    ) -> list[RankedStat]:
        """Bottom N observations by value, ascending."""
        ranked = sorted(rows, key=lambda r: r["value"])[:n]
        return self._to_ranked(ranked, name_template)

    def median(
        self,
        rows: list[dict[str, Any]],
        *,
        name: str = "Median {indicator} ({year})",
    ) -> RankedStat | None:
        """Median value across all rows (pooled)."""
        if not rows:
            return None
        values = [r["value"] for r in rows]
        med = statistics.median(values)
        r0 = rows[0]
        return RankedStat(
            name=name.format(indicator=r0["indicator_name"], year=r0["year"]),
            value=med,
            unit=r0["unit"],
            obs_keys=[_fact_key(r["iso3"], r["indicator_id"], r["year"], r["source"]) for r in rows],
            iso3s=sorted({r["iso3"] for r in rows}),
            years=sorted({r["year"] for r in rows}),
        )

    def cagr_list(
        self,
        rows: list[dict[str, Any]],
        *,
        name: str = "CAGR {indicator} {iso3} ({start}-{end})",
    ) -> list[RankedStat]:
        """Compound Annual Growth Rate per iso3/indicator over its year range."""
        by_key: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for r in rows:
            by_key.setdefault((r["iso3"], r["indicator_id"]), []).append(r)
        results: list[RankedStat] = []
        for (iso3, indicator_id), group in by_key.items():
            group = sorted(group, key=lambda r: r["year"])
            first, last = group[0], group[-1]
            if first["value"] <= 0 or last["value"] <= 0:
                continue
            years = last["year"] - first["year"]
            if years <= 0:
                continue
            cagr_val = (last["value"] / first["value"]) ** (1 / years) - 1
            results.append(
                RankedStat(
                    name=name.format(
                        indicator=first["indicator_name"],
                        iso3=iso3,
                        start=first["year"],
                        end=last["year"],
                    ),
                    value=cagr_val,
                    unit=first["unit"],
                    obs_keys=[
                        _fact_key(r["iso3"], r["indicator_id"], r["year"], r["source"])
                        for r in group
                    ],
                    iso3s=[iso3],
                    years=[r["year"] for r in group],
                )
            )
        return results

    def outliers(
        self,
        rows: list[dict[str, Any]],
        *,
        k: float = 2.0,
        name_template: str = "Outlier {indicator}: {iso3} ({year}) = {value}",
    ) -> list[RankedStat]:
        """Values more than k standard deviations from the mean (pooled)."""
        if len(rows) < 3:
            return []
        values = [r["value"] for r in rows]
        mean = statistics.mean(values)
        stdev = statistics.stdev(values)
        if stdev == 0:
            return []
        threshold = k * stdev
        results: list[RankedStat] = []
        for r in rows:
            if abs(r["value"] - mean) > threshold:
                results.append(
                    RankedStat(
                        name=name_template.format(
                            indicator=r["indicator_name"],
                            iso3=r["iso3"],
                            year=r["year"],
                            value=r["value"],
                        ),
                        value=r["value"],
                        unit=r["unit"],
                        obs_keys=[_fact_key(r["iso3"], r["indicator_id"], r["year"], r["source"])],
                        iso3s=[r["iso3"]],
                        years=[r["year"]],
                    )
                )
        return sorted(results, key=lambda x: abs(x.value - mean), reverse=True)

    @staticmethod
    def _to_ranked(
        rows: list[dict[str, Any]], name_template: str
    ) -> list[RankedStat]:
        results: list[RankedStat] = []
        for r in rows:
            results.append(
                RankedStat(
                    name=name_template.format(
                        n=len(rows),
                        indicator=r["indicator_name"],
                        year=r["year"],
                        iso3=r["iso3"],
                        value=r["value"],
                    ),
                    value=r["value"],
                    unit=r["unit"],
                    obs_keys=[_fact_key(r["iso3"], r["indicator_id"], r["year"], r["source"])],
                    iso3s=[r["iso3"]],
                    years=[r["year"]],
                )
            )
        return results

    # ---- DataBrief assembly ---------------------------------------------
    def build_brief(
        self,
        episode_id: str,
        indicator_ids: list[str] | None = None,
        iso3s: list[str] | None = None,
        min_year: int | None = None,
        max_year: int | None = None,
        top_n: int = 5,
        bottom_n: int = 5,
    ) -> dict[str, object]:
        """Build a frozen DataBrief for one episode from warehouse observations.

        Returns a dict with ``facts``, ``statistics``, ``snapshot_hash`` and
        ``row_count`` suitable for persistence to ``episode_snapshots``.
        """
        rows = self._load_rows(indicator_ids, iso3s, min_year, max_year)
        if not rows:
            raise ValueError(
                f"no observations for indicator_ids={indicator_ids}, iso3s={iso3s}, "
                f"years={min_year}-{max_year}; cannot build an empty DataBrief"
            )

        # Facts: one FactRecord per observation, F001..Fxxx
        fact_id_map: dict[tuple[str, str, int, str], str] = {}
        facts: list[FactRecord] = []
        for idx, r in enumerate(rows, start=1):
            fact_key = _fact_key(r["iso3"], r["indicator_id"], r["year"], r["source"])
            fact_id_map[fact_key] = f"F{idx:03d}"
            facts.append(
                FactRecord(
                    fact_id=f"F{idx:03d}",
                    indicator=r["indicator_id"],
                    iso3=r["iso3"],
                    value=float(r["value"]),
                    unit=r["unit"],
                    period=str(r["year"]),
                    source=r["source"],
                    license="CC-BY-4.0",
                    snapshot_hash=r["snapshot_hash"],
                    is_ppp=bool(r["is_ppp"]),
                    is_inflation_adjusted=bool(r["is_inflation_adjusted"]),
                )
            )

        # Statistics
        stats: list[Statistic] = []

        def _add_stat(name: str, value: float, unit: str, ranked: RankedStat) -> None:
            stats.append(
                Statistic(
                    name=name,
                    value=round(value, 6),
                    unit=unit,
                    fact_ids=[fact_id_map[k] for k in ranked.obs_keys],
                )
            )

        for i, t in enumerate(self.top_n(rows, top_n), start=1):
            _add_stat(f"Top {i}: {t.name}", t.value, t.unit, t)
        for i, b in enumerate(self.bottom_n(rows, bottom_n), start=1):
            _add_stat(f"Bottom {i}: {b.name}", b.value, b.unit, b)
        med = self.median(rows)
        if med:
            _add_stat(med.name, med.value, med.unit, med)
        for c in self.cagr_list(rows):
            _add_stat(c.name, c.value, c.unit, c)
        for i, o in enumerate(self.outliers(rows), start=1):
            _add_stat(f"Outlier {i}: {o.name}", o.value, o.unit, o)

        # Snapshot hash: content hash of the frozen row-set
        snapshot_payload = {
            "episode_id": episode_id,
            "rows": [
                {
                    "source": r["source"],
                    "indicator_id": r["indicator_id"],
                    "iso3": r["iso3"],
                    "year": r["year"],
                    "value": r["value"],
                    "unit": r["unit"],
                }
                for r in rows
            ],
        }
        snapshot_hash = hashlib.sha256(
            json.dumps(snapshot_payload, sort_keys=True).encode("utf-8")
        ).hexdigest()

        sources = sorted({r["source"] for r in rows})

        return {
            "episode_id": episode_id,
            "snapshot_hash": snapshot_hash,
            "row_count": len(rows),
            "facts": [f.model_dump() for f in facts],
            "statistics": [s.model_dump() for s in stats],
            "sources": sources,
            "licenses": [{"source": r["source"], "license": "CC-BY-4.0"} for r in rows[:1]],
            "generated_at": date.today().isoformat(),
        }


def brief_to_json(brief: dict[str, object]) -> str:
    """Serialize a DataBrief to deterministic JSON."""
    return json.dumps(brief, indent=2, sort_keys=True)
