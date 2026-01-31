# Full Investigation: Missed Merch Team Themes

**Date:** 2026-01-20
**Investigator:** AI Pipeline Analysis

---

## Executive Summary

| Category | Count | % of Missed | Root Cause |
|----------|-------|-------------|------------|
| **NOT IN DATA** | 19 | 43% | Keywords don't exist in our Amazon search data |
| **FILTERED BY SCORING** | 14 | 32% | Keywords exist but didn't meet trend thresholds |
| **AI MISSED** | 8 | 18% | Keywords in trend pool but AI didn't surface them |
| **ACTUALLY CAPTURED** | 3 | 7% | Were in v3 output (mislabeled as missed) |
| **TOTAL INVESTIGATED** | 44 | 100% | |

---

## Category 1: NOT IN DATA (19 themes)

These keywords **do not exist** in our Amazon search dataset. The merch team is using different data sources (internal sales, Google trends, social media, etc.).

### Themes Not In Amazon Data:
| Theme | Notes |
|-------|-------|
| Halloween Birthday | Halloween+birthday combo not searched on Amazon |
| Boo You're Two | Specific 2nd birthday theme not in data |
| Berry First Birthday | Specific 1st birthday theme not in data |
| Berry Sweet Baby | Baby shower theme not in data |
| 30th Birthday | Milestone age not in filtered party data |
| Bride Fuzzy Socks | Product-specific, not decoration search |
| Fall in Love Bridal | Bridal shower theme not in data |
| Snow in Love | Winter bridal theme not in data |
| Boots and Bubbly | Western bridal theme not in data |
| Miss to Mrs | Bridal transition theme not in data |
| She Found Her Boo | Halloween bridal theme not in data |
| Halloween Bridal | Seasonal crossover not in data |
| Bride Sweatshirt | Apparel, not party decoration |
| Trunk or Treat | Church/community event not in data |
| Thanksgiving | **EXCLUDED by data filter** (see notes) |
| Girlsgiving | New emerging term not yet in data |
| Two to the Moon | Specific 2nd birthday theme not in data |
| Over the Moon Baby Shower | Baby shower theme not in data |
| Gimme One Margarita | Specific phrase not searched |

### Critical Finding: Thanksgiving EXCLUDED
The raw data explicitly **excludes** Thanksgiving keywords:
> "AMZ Keyword 'Party' (excl 'dress', 'outfit', **birthday**, **haloween**, **thanksgiving**, christmas)"

This means our source data was pre-filtered to remove major holiday keywords. This is a **data source limitation**, not a pipeline issue.

### Recommendation:
- Request unfiltered Amazon data that includes birthday, halloween, thanksgiving, christmas
- Or supplement with additional data sources for seasonal keywords

---

## Category 2: FILTERED BY SCORING (14 themes)

These keywords **exist in raw data** but were filtered out during the scoring phase because they didn't meet our trend thresholds (YoY growth, rank, momentum).

### Themes Filtered Out:

| Theme | Raw KW Count | Sample Keywords | Why Filtered |
|-------|--------------|-----------------|--------------|
| **Strawberry** | 31 | strawberry shortcake party decorations, strawberry party favors | Low trend score - stable but not growing |
| **Speakeasy/1920s** | 16 | great gatsby party, roaring 20s party, 1920s party | Low trend score - stable but not trending |
| **Dia de Los Muertos** | 9 | day of the dead party decorations | Low trend score |
| **Ballerina/Ballet** | 8 | ballerina party decorations, ballet party | Low trend score |
| **Birthday Crowns** | 8 | party crowns, crown party favors | Low trend score |
| **Divorce Party** | 8 | divorce party decorations for women | Low trend score |
| **Twilight** | 5 | twilight party decorations | Low trend score |
| **Apres Ski** | 5 | apres ski party, ski party decorations | Low trend score |
| **50th Birthday** | 4 | 50th party decorations, 50th party favors | Low trend score |
| **Stray Kids** | 3 | stray kids party decorations | Low trend score |
| **70th Birthday** | 2 | 70th party decorations, 70th party favors | Low trend score |
| **Love is Brewing** | 1 | baby is brewing party favors | Only 1 keyword variant |
| **Veterans Day** | 1 | veterans day party favors | Only 1 keyword variant |
| **Prohibition** | 1 | prohibition party decorations | Only 1 keyword variant |

### Analysis:
These themes have **stable demand** but aren't showing strong **growth signals**. Our scoring prioritizes:
- YoY growth (up vs last year)
- MoM momentum (accelerating)
- Rank improvement (climbing search rankings)

Established themes like Strawberry, Speakeasy, and milestone birthdays are steady sellers but not "trending" by our metrics.

### Recommendation:
- Create a "Stable Demand" bucket in addition to trending
- Lower thresholds for certain product categories (milestone birthdays are always relevant)
- Consider a "merch team override" list for known good themes

---

## Category 3: AI GROUPING MISSED (8 themes)

These keywords **made it to the trend pool** but the AI **didn't create a distinct trend** for them. This is a prompt/AI issue.

### Themes AI Should Have Surfaced:

| Theme | Pool Keywords | Score/Tier | Why AI Missed |
|-------|---------------|------------|---------------|
| **Retirement** | retirement party plates and napkins, retirement party decorations | 77.55 HOT, 44.9 STABLE | Keywords exist but AI didn't consolidate into "Retirement Party" trend |
| **Bourbon/Aged** | bourbon party decorations | 80.55 HOT | AI didn't create "Bourbon Birthday" or "Aged to Perfection" trend |
| **Celestial** | moon and stars party decorations | 72.5 RISING | AI didn't create "Celestial" aesthetic trend |
| **Espresso Martini** | martini party favors | 65.25 RISING | AI didn't connect to espresso/martini theme |
| **40th Birthday** | 40th party favors | 61.75 WATCHING | AI didn't create milestone birthday trends |
| **Betty Boop** | betty boop party decorations | 55.42 WATCHING | Licensed IP but low score, AI didn't surface |
| **Medieval/Dragon** | how to train your dragon party (3 kw) | 67.0 RISING | Licensed IP only - no generic "medieval" created |
| **Gilmore Girls** | happy gilmore party decorations | 75.55 HOT | Wrong match! "Happy Gilmore" ≠ "Gilmore Girls" |

### Root Cause Analysis:

1. **Single-keyword themes** - When only 1 keyword exists for a theme, AI often doesn't create a separate trend for it
2. **Licensed IP overshadowed generic** - "How to Train Your Dragon" was captured as licensed IP, but generic "medieval/dragon" theme wasn't created
3. **Wrong match** - "Gilmore Girls" search matched "Happy Gilmore" which is a different IP (Adam Sandler movie)

### Recommendation:
- Adjust AI prompt to create trends even for single high-scoring keywords
- Explicitly instruct AI to create generic alternatives for licensed IP themes
- Add "adjacent theme" generation for all licensed IP

---

## Category 4: ACTUALLY CAPTURED (3 themes)

These themes were in the merch report AND our v3 output - they weren't actually missed.

| Theme | V3 Keywords |
|-------|-------------|
| Aging Like Fine Wine | wine party decor |
| Fall Birthday | fall party decorations, fall party decor, fall party favors |
| F1/Racing | race car party favors |

---

## Data Source Limitations

### Critical Issue: Pre-Filtered Data

The raw Amazon data we're using **explicitly excludes**:
- Birthday keywords
- Halloween keywords
- Thanksgiving keywords
- Christmas keywords

This means many merch team themes will NEVER appear in our data because they were filtered out at the source.

### Recommendation:
Request the **unfiltered** Amazon Party keyword data, or create a separate data pipeline for seasonal/holiday keywords.

---

## Action Items

### Immediate (Data):
1. [ ] Request unfiltered Amazon keyword data (include birthday, halloween, thanksgiving, christmas)
2. [ ] Add supplemental data sources for seasonal keywords

### Immediate (Scoring):
3. [ ] Create "Stable Demand" bucket for established themes
4. [ ] Lower scoring thresholds for milestone birthdays (30th, 40th, 50th, etc.)
5. [ ] Add "merch team override" list for known high-value themes

### Immediate (AI Grouping):
6. [ ] Update prompt to create trends for single high-scoring keywords
7. [ ] Add explicit instruction to create generic alternatives for all licensed IP
8. [ ] Fix "Gilmore Girls" vs "Happy Gilmore" disambiguation

### Long-term:
9. [ ] Build feedback loop: merch team themes → scoring whitelist
10. [ ] Add Google Trends data as supplemental signal
11. [ ] Create "emerging/watch" category for low-score but merch-identified themes

---

## Files Generated
- `output/missed_themes_investigation.json` - Detailed JSON results
- `output/missed_themes_full_report.md` - This report
