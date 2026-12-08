# PRD-03 — Topic Intelligence & Editorial Queue

**Track:** T03 — Topic Intelligence & Editorial Queue  
**Status:** Done  
**Dependencies:** DAT-07 (analyzer)  
**Blocks:** SCR-02

---

## 1. Overview

Score candidate topics by demand, CPM, and novelty. Select episodes with high monetization potential and verifiable data. Output a TopicBrief that feeds the script generator.

---

## 2. Requirements

### Topic Scoring (TOP-03)
- Score = 0.50×demand + 0.25×CPM + 0.25×novelty (0–100 scale)
- Hard filters: source verifiability + policy safety
- `requires_approval` always true

### Topic Clusters (TOP-01)
- Group related indicators into clusters (e.g., "GDP per capita", "Employment", "Population")
- Each cluster has a query, demand signal, CPM estimate

### Miners (TOP-02)
- YouTube outlier miner: find high-performing data documentary videos
- Autocomplete miner: find trending search queries

### Demand Gate (TOP-04)
- Gate topics based on demand score threshold
- Only approved topics proceed to script generation

---

## 3. TopicBrief Schema

```
TopicBrief:
  episode_id: str
  cluster: str
  query: str
  score: float (0-100)
  demand: float
  cpm: float
  novelty: float
  requires_approval: bool (always true)
  fact_ids: list[str]        # relevant Fact IDs from DataBrief
```

---

## 4. Acceptance Criteria

- [ ] Topic scorer computes 0.50×demand + 0.25×CPM + 0.25×novelty
- [ ] Hard filters reject unverifiable or unsafe topics
- [ ] `requires_approval` is always true
- [ ] YouTube outlier miner identifies high-performing videos
- [ ] Autocomplete miner identifies trending queries
- [ ] DemandGate filters topics by threshold
- [ ] TopicBrief includes relevant Fact IDs
