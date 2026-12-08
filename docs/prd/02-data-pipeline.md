# PRD-02 — Fact-Grounded Economic Data Layer

**Track:** T02 — Fact-Grounded Economic Data Layer (SQLite + FastMCP)  
**Status:** Done  
**Dependencies:** None  
**Blocks:** DAT-07, DAT-08, TOP-01, SCR-02

---

## 1. Overview

Build the data acquisition and normalization layer that turns raw economic API responses into versioned, hashed Fact Records. Every fact carries:
- Fact ID (F001, F002, ...)
- Indicator code (e.g., `NY.GDP.PCAP.PP.CD`)
- ISO-3 country code
- Value, unit, period
- Source, license, snapshot hash

---

## 2. Requirements

### Connectors (DAT-02 to DAT-05)
| ID | Connector | Source API | Status |
|----|-----------|------------|--------|
| DAT-02 | World Bank | worldbank.org API | Done |
| DAT-03 | FRED | fred.stlouisfed.org API | Done |
| DAT-04 | OECD | oecd.org API | Done |
| DAT-05 | Secondary | IMF, OWID, DBnomics, UN Data | Done |

Each connector:
- Fetches data via public API (no auth required where possible)
- Writes to a cassette for offline replay
- Normalizes to common schema (ISO-3, PPP, CPI, YoY)

### Warehouse (DAT-01)
- 11-table SQLite schema (`data/schema.sql`)
- Content-addressed, append-only
- Snapshot hash per data pull

### Normalizer (DAT-06)
- Converts raw connector output to normalized FactRecord
- Handles ISO-3 mapping, PPP adjustment, CPI deflation, YoY calculation
- Rejects records missing unit, source, period, currency, PPP flag, or snapshot hash

### Analyzer (DAT-07)
- `StatisticalAnalyzer.build_brief()` loads `fact_observations`
- Builds FactRecord F001..Fxxx
- Computes Top/Bottom N, median, CAGR, outliers
- Produces DataBrief JSON

### MCP Server (DAT-08)
- 4 tools: `get_indicator`, `rank_countries`, `get_series`, `search_datasets`
- Warehouse-backed rows with Fact IDs
- Grounding guarantee: every number traces to a Fact ID

---

## 3. Data Model

```
FactRecord:
  fact_id: str          # F001, F002, ...
  indicator: str        # e.g., "NY.GDP.PCAP.PP.CD"
  iso3: str             # e.g., "USA"
  value: float
  unit: str             # e.g., "current international $"
  period: str           # e.g., "2026"
  source: str           # e.g., "worldbank"
  license: str          # e.g., "CC-BY-4.0"
  snapshot_hash: str    # SHA-256 of source snapshot
  is_ppp: bool          # whether PPP-adjusted
```

---

## 4. Grounding Guarantee

- Every number in a script must trace to a Fact ID
- `FactAuditor` rejects claims with no matching Fact ID (5% rounding tolerance)
- `SceneGraph.validate_against(brief)` refuses Fact IDs not in the brief

---

## 5. Acceptance Criteria

- [ ] 11-table warehouse schema created
- [ ] World Bank connector fetches + cassettes data
- [ ] FRED connector fetches + cassettes data
- [ ] OECD connector fetches + cassettes data
- [ ] Secondary connector fetches + cassettes data
- [ ] Normalizer converts raw output to FactRecord
- [ ] Analyzer builds DataBrief with Fact IDs
- [ ] MCP server exposes 4 tools with grounding guarantee
- [ ] All connectors work offline using cassettes
