# Keyword Strategist 4.0 - Trend Discovery Pipeline

## Overview

This tool discovers trending party product keywords from Amazon search data and groups them into actionable trends for the merchandising team. It uses a multi-phase AI pipeline to categorize, score, and intelligently group keywords.

---

## Pipeline Summary

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         KEYWORD STRATEGIST PIPELINE                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  RAW AMAZON DATA                                                            │
│       │                                                                     │
│       ▼                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ PHASE 1: CATEGORIZATION                                              │   │
│  │ Model: gpt-4o-mini (fast, cheap)                                     │   │
│  │ File: keyword_categorizer.py                                         │   │
│  │                                                                       │   │
│  │ What it does:                                                         │   │
│  │ • Tags each keyword with product type, theme, occasion, demographic  │   │
│  │ • Filters out non-party products (video games, brand names)          │   │
│  │ • Extracts the "identifier" (what makes each keyword unique)         │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│       │                                                                     │
│       ▼                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ PHASE 2A: SCORING & POOL GENERATION                                  │   │
│  │ Model: None (pure math/rules)                                        │   │
│  │ File: keyword_scorer.py                                              │   │
│  │                                                                       │   │
│  │ What it does:                                                         │   │
│  │ • Calculates trend scores based on YoY growth, MoM momentum, rank    │   │
│  │ • Filters to ~500-1000 high-potential keywords ("trend pool")        │   │
│  │ • Pre-assigns keywords to trend categories based on Phase 1 tags     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│       │                                                                     │
│       ▼                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ PHASE 2B: AI TREND GROUPING                                          │   │
│  │ Model: gpt-4o (smart, fast)                                          │   │
│  │ File: trend_grouper.py                                               │   │
│  │                                                                       │   │
│  │ What it does:                                                         │   │
│  │ • Groups related keywords into named trends (e.g., "Disco Birthday") │   │
│  │ • Creates ~30 trends per category (9 categories = ~270 trends)       │   │
│  │ • Identifies licensed IP and suggests adjacent producible themes     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│       │                                                                     │
│       ▼                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ PHASE 2B v3: QUALITY REVIEW PASS                                     │   │
│  │ Model: gpt-5.2 (most accurate)                                       │   │
│  │ File: trend_grouper.py (run_quality_review_pass function)            │   │
│  │                                                                       │   │
│  │ What it does:                                                         │   │
│  │ • Reviews ALL trends across ALL categories together                  │   │
│  │ • Finds duplicate keywords and trend names                           │   │
│  │ • Catches missed licensed IP (TV shows, movies, brands, YouTube)     │   │
│  │ • Splits catch-all groups into specific trends                       │   │
│  │ • Fixes misclassifications (e.g., Sweet 16 in wrong category)        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│       │                                                                     │
│       ▼                                                                     │
│  FINAL OUTPUT: trend_groupings.json                                        │
│  (~150-270 actionable trends organized by category)                        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Models Used & Why

| Phase | Model | Cost | Speed | Why This Model? |
|-------|-------|------|-------|-----------------|
| **Phase 1: Categorization** | `gpt-4o-mini` | $0.05/1000 kw | ~2 min | Simple tagging task. Fast & cheap. Runs on thousands of keywords. |
| **Phase 2A: Scoring** | None | Free | Instant | Pure math. No AI needed for calculating growth percentages. |
| **Phase 2B: Grouping** | `gpt-4o` | ~$0.10/run | ~20 sec/category | Needs to understand context to group related keywords. Runs 9x (once per category). Speed matters. |
| **Phase 2B v3: Review** | `gpt-5.2` | ~$0.15/run | ~30 sec | Most critical step. Needs to catch subtle issues like "Gracie's Corner = YouTube channel". Runs only 1x at end. Accuracy > speed. |

### Why gpt-5.2 for the Review Pass?

We tested 6 models. Here's how they scored on catching known issues:

| Model | Issues Found | Licensed IP Caught | Catch-alls Split | Score |
|-------|--------------|-------------------|------------------|-------|
| **gpt-5.2** | 11/11 | 8/8 ✓ | All ✓ | **110** |
| gpt-5-mini | 5/11 | 8/8 ✓ | All ✓ | 85 |
| gpt-4o-2024-05-13 | 10/11 | 7/8 | None | 70 |
| gpt-4o | 10/11 | 7/8 | Removed only | 70 |
| gpt-4-turbo | 3/11 | 6/8 | Removed only | 35 |
| gpt-4o-mini | 4/11 | 1/8 ✗ | Neither ✗ | 15 |

**gpt-5.2 wins because it:**
- Correctly identified Squishmallow as a licensed toy brand
- Correctly identified Gracie's Corner as a YouTube channel
- Correctly identified Survivor as a CBS TV show
- Split "Cultural Fiesta" into Luau, Fiesta, Western, Nautical
- Split "Sports Party" into Soccer, Baseball, Football, etc.

---

## The 9 Trend Categories

| Category | What Goes Here |
|----------|----------------|
| `birthday_trends` | Milestone birthdays (30th, 40th), era themes (Disco Birthday) |
| `bachelorette_bridal_trends` | Bach parties, bridal showers, engagement |
| `emerging_new_trends` | Brand new trends with no prior year data |
| `kids_party_trends` | Kids themes (dinosaur, unicorn), 1st birthday |
| `general_party_trends` | Holidays, retirement, graduation, seasonal |
| `licensed_ip_trends` | Disney, TV shows, movies, brands we CAN'T produce |
| `color_story_trends` | Color palettes (rose gold, sage green) |
| `aesthetic_motif_trends` | Design styles (coquette, boho, disco) |
| `other_misc_trends` | Anything that doesn't fit above |

---

## Files

| File | Purpose |
|------|---------|
| `keyword_categorizer.py` | Phase 1: Categorize raw keywords |
| `keyword_scorer.py` | Phase 2A: Score keywords, generate trend pool |
| `trend_grouper.py` | Phase 2B: AI grouping + quality review |
| `config.py` | Categorization prompt & API key |
| `scoring_config.py` | Scoring weights, model configs, category rules |
| `verify_categorization.py` | Test categorization accuracy |
| `test_review_models.py` | Compare AI models for review pass |

---

## Usage

### Full Pipeline

```bash
# Step 1: Categorize raw keywords
python3 keyword_categorizer.py "input_data.xlsx" -o "output/categorized.csv"

# Step 2: Score and generate trend pool
python3 keyword_scorer.py --categorized "output/categorized.csv" --generate-pool

# Step 3: Group into trends (includes quality review)
python3 trend_grouper.py -o "output/trend_groupings_v3.json"
```

### Skip Options (for faster iteration)

```bash
# Skip consolidation step (faster, more trends)
python3 trend_grouper.py --skip-consolidate -o output/trends.json

# Skip quality review pass (faster, may have issues)
python3 trend_grouper.py --skip-review -o output/trends.json

# Dry run (see what would happen, no API calls)
python3 trend_grouper.py --dry-run
```

---

## Configuration

### Model Configuration (`scoring_config.py`)

```python
AI_GROUPING_CONFIG = {
    "batch_size": 200,
    "model": "gpt-4o",           # For initial grouping (speed matters)
    "review_model": "gpt-5.2",   # For quality review pass (accuracy matters)
    "temperature": 0.3,
    "target_trends_per_category": 30,
}
```

### Anti-Catch-All Rules

The system enforces strict rules to prevent lazy AI grouping:

**Forbidden trend names:**
- "Themed Party Decorations"
- "Cultural Fiesta" (must split into Luau, Fiesta, Western, etc.)
- "Sports Party" (must split into Soccer, Baseball, Football, etc.)
- "Party Essentials"
- "Miscellaneous Themes"

**Required splits:**
- Each culture = separate trend (Hawaiian ≠ Mexican ≠ Western)
- Each sport = separate trend (Soccer ≠ Baseball ≠ Football)

---

## Output Format

```json
{
  "birthday_trends": [
    {
      "trend_name": "Disco Birthday",
      "keywords": ["disco birthday party", "70s disco birthday"],
      "signal_strength": "high",
      "can_produce": true,
      "notes": "Strong theme for milestone 30th/40th birthdays"
    }
  ],
  "licensed_ip_trends": [
    {
      "trend_name": "Frozen Princess Party",
      "keywords": ["frozen birthday party", "elsa party"],
      "signal_strength": "high",
      "can_produce": false,
      "adjacent_opportunity": "Ice princess, winter wonderland, snowflake themes",
      "notes": "High demand - capture with non-licensed alternatives"
    }
  ]
}
```

---

## Cost Estimates

| Step | API Calls | Cost |
|------|-----------|------|
| Phase 1 (1000 keywords) | ~20 | ~$0.05 |
| Phase 2B Grouping | 9 | ~$0.10 |
| Phase 2B Consolidation | ~6 | ~$0.05 |
| Phase 2B Quality Review | 1 | ~$0.15 |
| **Total** | ~36 | **~$0.35** |

---

## Version History

| Version | Changes |
|---------|---------|
| v1 | Basic AI grouping with random batching |
| v2 | Category-based batching, anti-catch-all rules |
| **v3** | Added gpt-5.2 quality review pass for cross-category fixes |

---

## Troubleshooting

**"Cultural Fiesta" or "Sports Party" in output?**
- The review pass should split these. Check if `--skip-review` was used.

**Licensed IP not detected?**
- gpt-5.2 catches most IP. Some obscure references may slip through.
- Add to `LICENSED_IP_PATTERNS` in scoring_config.py as fallback.

**Too many/few trends?**
- Adjust `target_trends_per_category` in `AI_GROUPING_CONFIG`
- Use `--skip-consolidate` for more granular trends

---

## Latest Pipeline Run

**Date:** 2026-01-20

### Phase 1: Keyword Scoring ✅

**Command:** `python3 keyword_scorer.py -p`

**Note:** STABLE_DEMAND track disabled in `scoring_config.py` (was adding 2,119 keywords, breaking API limits).

**Input:**
- Raw data: 11,081 Amazon keywords with Q3 2025 metrics

**Output:**
| Metric | Value |
|--------|-------|
| Keywords scored | 11,081 |
| Trend pool size | 1,277 |
| Generic filtered | 60 |
| Licensed IP in pool | 113 |

**Tier Distribution:**
| Tier | Count | % |
|------|-------|---|
| HOT | 11 | 0.1% |
| RISING | 1,964 | 17.7% |
| WATCHING | 4,240 | 38.3% |
| STABLE | 4,866 | 43.9% |

**Track Distribution (pool):**
| Track | Count | % |
|-------|-------|---|
| BRAND_RELEVANT | 543 | 42.5% |
| NEW_STRONG | 404 | 31.6% |
| ESTABLISHED_WINNERS | 363 | 28.4% |
| RISING | 188 | 14.7% |
| HOT | 11 | 0.9% |

**Files generated:**
- `output/q3_keyword_trends.csv` - all scored keywords
- `output/trend_pool.csv` - 1,277 keywords for AI grouping

### Phase 2: Trend Grouping ✅

**Command:** `python3 trend_grouper.py`

**AI Grouping Results:**
| Category | Trends | Keywords |
|----------|--------|----------|
| emerging_new_trends | 68 | 553 |
| licensed_ip_trends | 35 | 113 |
| other_misc_trends | 48 | 161 |
| **Subtotal (AI)** | **147** | **827** |

**After Consolidation + Quality Review:**
- Merged duplicate trend names (Tea Party, Disco, Jungle Safari, etc.)
- Fixed duplicate keywords across trends
- Moved Onederland to kids_party_trends
- Moved Taco Bell, Monster Jam, Bratz to licensed_ip_trends

**Pattern Expansion Added:** 12 trends (80s Party, 90s Party, Neon Party, Sweet 16, etc.)

**Final Results (after rescue pass):**
| Category | Trends | Keywords | Top Trend |
|----------|--------|----------|-----------|
| birthday_trends | 1 | 1 | Sweet 16 Party |
| bachelorette_bridal_trends | 4 | 6 | Final Fiesta |
| emerging_new_trends | 395 | 446 | Wine Tasting (4 kw) |
| kids_party_trends | 1 | 2 | Onederland Party |
| general_party_trends | 21 | 161 | Tea Party (52 kw) |
| licensed_ip_trends | 46 | 144 | Minecraft (22 kw) |
| aesthetic_motif_trends | 2,367 | 3,716 | Bow Party (19 kw) |
| other_misc_trends | 236 | 263 | Western Party (5 kw) |
| **Total** | **3,071** | **4,739** | |

**Note:** Rescue pass inflates trend count by scanning full 11,081 scored keywords. Core AI grouping produced 147 quality trends.

**Files generated:**
- `output/trend_groupings.json` - all trends organized by category

### Phase 3: Export Buckets ✅

**Command:** `python3 trend_grouper.py --export-buckets output/trend_buckets.xlsx`

**Process:**
1. Pre-routing by category (extracted 8 HOT themes)
2. AI routing pass (16 batches, 3,063 themes)
3. AI consolidation (reduced to ~30 per bucket)

**Final Bucket Distribution:**
| Bucket | Themes | Top 3 |
|--------|--------|-------|
| bach | 30 | Bachelorette Party, Bachelor Party, Bridal Party |
| birthday | 28 | Disco Party, Summer Turned Pretty Party, Sweet Party |
| kids_party | 30 | Video Game Party, Tea Party, Barbie Party |
| holiday | 30 | Pool Party, Holiday Party, Beach & Luau |
| colors | 30 | Glow Party, Pink Party, Orange Party |
| emerging | 30 | Jbl Party, Bow Party, Football Party |
| hot | 8 | Tea Party, Minecraft Party, Jungle Safari Party |
| **Total** | **186** | |

**Files generated:**
- `output/trend_buckets.xlsx` - Excel file with 7 sheets (one per bucket)

---

## Pipeline Complete

**Summary:**
- Input: 11,081 raw Amazon keywords
- Pool: 1,277 keywords (after disabling STABLE_DEMAND)
- AI Grouping: 147 trends (before rescue pass)
- Final Output: 186 actionable themes in 7 buckets

**Key Configuration Change:**
- Disabled STABLE_DEMAND track in `scoring_config.py` (was adding 2,119 keywords, exceeding API limits)
