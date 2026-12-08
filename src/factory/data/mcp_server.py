"""DAT-08 — FastMCP data-grounding server.

Exposes four tools over stdio:

* ``get_indicator`` — one observation for a country/indicator/year
* ``rank_countries`` — rank countries by an indicator (Top/Bottom N)
* ``get_series`` — time series for a country/indicator
* ``search_datasets`` — search available indicators/sources

Every row comes from ``fact_observations`` and carries its Fact ID (F001..Fxxx).
A number never leaves this server unless it is present in the warehouse —
Claude can never receive a figure that isn't grounded in a frozen snapshot.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, List

from fastmcp import FastMCP

from factory.app.migrate import connect

mcp = FastMCP("data-grounding")

SCHEMA_PATH = Path("data/schema.sql")


def _init_db(db_path: Path) -> None:
    """Ensure the warehouse schema exists (idempotent)."""
    with connect(db_path) as conn:
        conn.executescript(SCHEMA_PATH.read_text())


def _fact_id(source: str, indicator_id: str, iso3: str, year: int) -> str:
    import hashlib

    blob = f"{source}|{indicator_id}|{iso3}|{year}".encode("utf-8")
    return f"F{int(hashlib.sha256(blob).hexdigest(), 16) % 1000:03d}"


@mcp.tool()
def get_indicator(
    source: str,
    indicator_id: str,
    iso3: str,
    year: int,
    db_path: str = "data/production.db",
) -> str:
    """Get one observation for a country/indicator/year.

    Returns the value, unit, Fact ID, and source metadata. Returns an error
    message if no matching row exists — never a fabricated number.
    """
    db = Path(db_path)
    _init_db(db)
    with connect(db) as conn:
        row = conn.execute(
            "SELECT source, indicator_id, indicator_name, iso3, year, value, unit, "
            "is_ppp, is_inflation_adjusted, snapshot_hash FROM fact_observations "
            "WHERE source = ? AND indicator_id = ? AND iso3 = ? AND year = ?",
            (source, indicator_id, iso3.upper(), year),
        ).fetchone()
    if row is None:
        return json.dumps(
            {
                "error": "not_found",
                "message": f"no observation for {source}/{indicator_id}/{iso3}/{year}",
            },
            indent=2,
        )
    fact_id = _fact_id(row["source"], row["indicator_id"], row["iso3"], row["year"])
    return json.dumps(
        {
            "fact_id": fact_id,
            "source": row["source"],
            "indicator_id": row["indicator_id"],
            "indicator_name": row["indicator_name"],
            "iso3": row["iso3"],
            "year": row["year"],
            "value": row["value"],
            "unit": row["unit"],
            "is_ppp": bool(row["is_ppp"]),
            "is_inflation_adjusted": bool(row["is_inflation_adjusted"]),
            "snapshot_hash": row["snapshot_hash"],
        },
        indent=2,
    )


@mcp.tool()
def rank_countries(
    indicator_id: str,
    year: int,
    n: int = 10,
    order: str = "desc",
    source: str | None = None,
    db_path: str = "data/production.db",
) -> str:
    """Rank countries by an indicator value for one year.

    Returns the top or bottom N countries with their values, units, and Fact IDs.
    ``order`` is ``desc`` (highest first) or ``asc`` (lowest first).
    """
    db = Path(db_path)
    _init_db(db)
    with connect(db) as conn:
        clauses = ["indicator_id = ?", "year = ?"]
        params: List[Any] = [indicator_id, year]
        if source:
            clauses.append("source = ?")
            params.append(source)
        where = " AND ".join(clauses)
        direction = "DESC" if order == "desc" else "ASC"
        rows = conn.execute(
            f"SELECT source, indicator_id, indicator_name, iso3, year, value, unit, "
            f"snapshot_hash FROM fact_observations WHERE {where} "
            f"ORDER BY value {direction} LIMIT ?",
            params + [n],
        ).fetchall()
    if not rows:
        return json.dumps(
            {"error": "not_found", "message": f"no observations for {indicator_id} in {year}"},
            indent=2,
        )
    results = []
    for row in rows:
        fact_id = _fact_id(row["source"], row["indicator_id"], row["iso3"], row["year"])
        results.append(
            {
                "fact_id": fact_id,
                "iso3": row["iso3"],
                "value": row["value"],
                "unit": row["unit"],
                "source": row["source"],
                "indicator_name": row["indicator_name"],
            }
        )
    return json.dumps(
        {"indicator_id": indicator_id, "year": year, "order": order, "countries": results},
        indent=2,
    )


@mcp.tool()
def get_series(
    source: str,
    indicator_id: str,
    iso3: str,
    start_year: int | None = None,
    end_year: int | None = None,
    db_path: str = "data/production.db",
) -> str:
    """Get a time series for a country/indicator.

    Returns all observations for the given source/indicator/country, optionally
    filtered by year range. Each point carries its Fact ID.
    """
    db = Path(db_path)
    _init_db(db)
    with connect(db) as conn:
        clauses = ["source = ?", "indicator_id = ?", "iso3 = ?"]
        params: List[Any] = [source, indicator_id, iso3.upper()]
        if start_year is not None:
            clauses.append("year >= ?")
            params.append(start_year)
        if end_year is not None:
            clauses.append("year <= ?")
            params.append(end_year)
        where = " AND ".join(clauses)
        rows = conn.execute(
            f"SELECT source, indicator_id, indicator_name, iso3, year, value, unit, "
            f"snapshot_hash FROM fact_observations WHERE {where} ORDER BY year",
            params,
        ).fetchall()
    if not rows:
        return json.dumps(
            {"error": "not_found", "message": f"no series for {source}/{indicator_id}/{iso3}"},
            indent=2,
        )
    points = []
    for row in rows:
        fact_id = _fact_id(row["source"], row["indicator_id"], row["iso3"], row["year"])
        points.append(
            {
                "fact_id": fact_id,
                "year": row["year"],
                "value": row["value"],
                "unit": row["unit"],
            }
        )
    return json.dumps(
        {
            "source": source,
            "indicator_id": indicator_id,
            "indicator_name": rows[0]["indicator_name"],
            "iso3": iso3.upper(),
            "points": points,
        },
        indent=2,
    )


@mcp.tool()
def search_datasets(
    query: str | None = None,
    source: str | None = None,
    limit: int = 20,
    db_path: str = "data/production.db",
) -> str:
    """Search available indicators/datasets in the warehouse.

    Returns distinct (source, indicator_id, indicator_name) combinations
    matching the query, with a sample observation count per indicator.
    """
    db = Path(db_path)
    _init_db(db)
    with connect(db) as conn:
        clauses: list[str] = []
        params: List[Any] = []
        if source:
            clauses.append("source = ?")
            params.append(source)
        if query:
            clauses.append("(indicator_id LIKE ? OR indicator_name LIKE ?)")
            like = f"%{query}%"
            params.extend([like, like])
        where = " AND ".join(clauses) if clauses else "1=1"
        rows = conn.execute(
            f"SELECT DISTINCT source, indicator_id, indicator_name, "
            f"COUNT(*) AS obs_count, MIN(year) AS first_year, MAX(year) AS last_year, "
            f"COUNT(DISTINCT iso3) AS country_count "
            f"FROM fact_observations WHERE {where} "
            f"GROUP BY source, indicator_id, indicator_name "
            f"ORDER BY obs_count DESC LIMIT ?",
            params + [limit],
        ).fetchall()
    results = []
    for row in rows:
        results.append(
            {
                "source": row["source"],
                "indicator_id": row["indicator_id"],
                "indicator_name": row["indicator_name"],
                "observations": row["obs_count"],
                "first_year": row["first_year"],
                "last_year": row["last_year"],
                "country_count": row["country_count"],
            }
        )
    return json.dumps({"query": query, "source": source, "indicators": results}, indent=2)


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
