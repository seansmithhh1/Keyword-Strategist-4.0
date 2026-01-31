# Gap Analysis Report: Pipeline vs Merch Team Themes

**Date:** 2026-01-20

## Executive Summary

| Metric | Count |
|--------|-------|
| Total Merch Themes | 110 |
| Captured by Pipeline | 51 (46%) |
| **Missing but IN Raw Data** | **7 (6%)** |
| Missing, NOT in Raw Data | 52 (47%) |

**Key Finding:** 7 important themes exist in our raw Amazon data but are NOT being captured by our pipeline. These are "low-hanging fruit" opportunities.

---

## Critical Gap: Missing Themes That Exist in Raw Data

These themes have Amazon keyword data but our pipeline isn't capturing them:

| Theme | Rank | Score | Tier | Notes |
|-------|------|-------|------|-------|
| **Speakeasy** | 1,564 | 51.28 | WATCHING | 1920s aesthetic, 58% YOY growth per merch |
| **Twilight** | 658 | 49.81 | WATCHING | Licensed IP, black product tagging |
| **Wild One** | 2,876 | 45.53 | STABLE | Safari/jungle 1st birthday |
| **Hotwheels** | 2,227 | 45.35 | STABLE | Licensed IP, car tattoos |
| **Barro** | 2,555 | 39.92 | STABLE | Mexican pottery, uptrending |
| **Real Madrid** | 4,136 | 29.19 | STABLE | Licensed IP, soccer tattoos |
| **Prohibition** | 4,696 | 50.76 | WATCHING | 1920s themed |

### Why These Are Missing

These themes fall in the **STABLE_DEMAND range** (rank < 3,000, score > 35) which we disabled because it was adding too many keywords (2,119) and breaking API limits.

**The dilemma:**
- With STABLE_DEMAND enabled: Pool = 2,899 keywords (breaks API)
- With STABLE_DEMAND disabled: Pool = 1,277 keywords (misses these themes)

---

## Additional High-Value Themes Missing from Pool

These themes also exist in raw data but aren't in our trend pool:

| Theme | Best Rank | Best Score | Tier | In Pool |
|-------|-----------|------------|------|---------|
| Gatsby | 8,853 | 66.5 | RISING | No |
| Strawberry | 627 | 45.72 | STABLE | No |
| Divorce | 739 | 44.74 | STABLE | No |
| Ballerina | 1,487 | 47.01 | STABLE | No |
| Espresso Martini | 3,781 | 53.63 | WATCHING | Yes (1 kw) |

**Note:** "Strawberry" and "Divorce" have excellent ranks (627, 739) but don't qualify because:
- ESTABLISHED_WINNERS requires rank < 500
- RISING requires score >= 70
- STABLE_DEMAND is disabled

---

## Themes Not In Raw Data (52 themes)

These merch themes don't appear in our Amazon keyword data. They may be:
- Emerging trends not yet in search data
- Niche themes with low search volume
- Concepts rather than search terms

**Categories:**
- Birthday themes: 18 (e.g., "Aging Like Fine Wine", "Boo You're Two", "Dirty Thirty")
- Bachelorette/Bridal: 20 (e.g., "Love is Brewing", "Apres Ski", "Boots and Bubbly")
- Holiday/Seasonal: 5 (e.g., "Trunk or Treat", "Girlsgiving")
- Aesthetic/Motif: 6 (e.g., "Two to the Moon", "Coquette/Pink Bows")
- Kids: 1 (e.g., "Tutu Cute")
- Other: 2

---

## Root Cause Analysis

### Current Track Thresholds (scoring_config.py)

| Track | Criteria | Issue |
|-------|----------|-------|
| HOT | score >= 75 | Very few qualify |
| RISING | score >= 70 | Gatsby (66.5) misses by 3.5 points |
| NEW_STRONG | is_new + rank < 5,000 | Only for new keywords |
| ESTABLISHED_WINNERS | rank < 500 | Too tight - misses rank 627-3000 |
| BRAND_RELEVANT | motif_match + score >= 55 + rank < 50k | Only brand bible motifs |
| STABLE_DEMAND | rank < 3,000 + score >= 35 | **DISABLED** |

### The Gap

There's a coverage gap between:
- ESTABLISHED_WINNERS (rank < 500)
- STABLE_DEMAND disabled (was rank < 3,000)

Themes with rank 500-3,000 and moderate scores (40-65) are falling through.

---

## Recommendations

### Option 1: Re-enable STABLE_DEMAND with Tighter Threshold
```python
"STABLE_DEMAND": {
    "criteria": {
        "rank_max": 1_500,  # Tighter than 3,000
        "score_min": 45,    # Higher than 35
    },
}
```
**Estimated impact:** Would capture Speakeasy (1,564), Twilight (658), Ballerina (1,487), Divorce (1,297)

### Option 2: Lower ESTABLISHED_WINNERS Threshold
```python
"ESTABLISHED_WINNERS": {
    "criteria": {"rank_max": 1_000},  # Was 500
}
```
**Estimated impact:** Would capture Twilight (658), Strawberry (627), Divorce (739)

### Option 3: Lower RISING Score Threshold
```python
"RISING": {
    "criteria": {"score_min": 65},  # Was 70
}
```
**Estimated impact:** Would capture Gatsby (66.5), Strawberry themes

### Option 4: Implement Candidate Pool + AI Mining (Original Plan)
Split STABLE_DEMAND into separate file for AI curation - captures themes without bloating main pool.

---

## Summary

**We are missing 7 valuable themes that exist in our data**, primarily because disabling STABLE_DEMAND created a coverage gap for themes with rank 500-3,000.

**Quick wins:**
1. Lower ESTABLISHED_WINNERS to rank < 1,000 (+3 themes)
2. Lower RISING score to >= 65 (+2 themes)

**Full solution:**
Re-implement the candidate pool approach with AI mining to capture STABLE_DEMAND themes without breaking API limits.
