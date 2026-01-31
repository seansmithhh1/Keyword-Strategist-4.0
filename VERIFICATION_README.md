# Keyword Categorization Verification System

## Overview

This system categorizes Amazon party keywords using GPT-4o-mini and includes a verification framework to measure accuracy and prevent regressions.

## Current Version: v8 (Final)

**Performance on 1000 keywords:**
- Party Products: 851 (85.1%)
- Non-Party: 149 (14.9%)
- Estimated accuracy: 99.6%

**Performance on golden test set (35 keywords):**
- Weighted Accuracy: 97.6%
- Critical Priority Accuracy: 97.6%

## Files

| File | Purpose |
|------|---------|
| `config.py` | Contains SYSTEM_PROMPT (v8) and category definitions |
| `keyword_categorizer.py` | Main categorization script |
| `verify_categorization.py` | Verification/comparison script |
| `Test Data/golden_test_set.csv` | 35 curated test keywords with expected values |
| `verification_results/baseline_v8.json` | v8 baseline scores for comparison |

## Usage

### Run Categorization

```bash
# On a file (keywords in column C by default)
python3 keyword_categorizer.py "input.xlsx" -o "output/categorized.csv"

# Specify keyword column (0-indexed)
python3 keyword_categorizer.py "input.csv" -o "output.csv" -c 0
```

### Run Verification

```bash
# Verify against golden set
python3 verify_categorization.py "output/results.csv" \
    --golden-set "Test Data/golden_test_set.csv" \
    --prompt-version "v9" \
    --baseline "verification_results/baseline_v8.json"
```

## Iteration Workflow

1. **Modify prompt** in `config.py`
2. **Run on golden set** (fast, cheap):
   ```bash
   python3 keyword_categorizer.py "Test Data/golden_test_set.csv" -o "output/golden_test_vX.csv" -c 0
   ```
3. **Verify**:
   ```bash
   python3 verify_categorization.py "output/golden_test_vX.csv" \
       --golden-set "Test Data/golden_test_set.csv" \
       --prompt-version "vX" \
       --baseline "verification_results/baseline_v8.json"
   ```
4. **Accept only if**: improvements > regressions AND weighted accuracy improves

## Success Criteria

- Weighted accuracy > 85%
- Critical priority keywords > 90% correct
- Zero regressions on non_party_flag for known Non-Party products

## Field Weights

```
non_party_flag: 3.0  (most critical)
product_type:   2.0
theme_category: 1.5
occasion:       1.5
demographic:    1.0
identifier:     0.5  (least critical)
```

## Key Fixes in v8

| Issue | Fix |
|-------|-----|
| Party products flagged as Non-Party | Added explicit examples (party napkins, chair covers, etc.) |
| Identifier containing product words | Added rule: NEVER include product words |
| Identifier containing demographics | Added rule: NEVER include demographics or age ranges |
| Streamers → Decorations | Added Streamers as dedicated product type |
| Tents → Supplies | Added Furniture/Tents as dedicated product type |
| Backdrops → Decorations | Added Backdrops as dedicated product type |
| Superbowl → Generic occasion | Added Sports Event examples |
| Onederland → Generic occasion | Added 1st Birthday examples |
| IP party (stranger things party) as Non-Party | Added rule: "[IP name] party" = Party Product |
| Mario party as Party Product | Added exception: mario party = Non-Party (video game) |

## Cost

- 200 keywords: ~$0.01
- 1000 keywords: ~$0.05

## Version History

| Version | Weighted Accuracy | Notes |
|---------|-------------------|-------|
| v3 (baseline) | 64.4% | Original prompt |
| v4 | 99.1% | Fixed Non-Party issues, identifier rules |
| v5-v7 | 77-84% | Iterations with some regressions |
| v8 (final) | 97.6% | Balanced fixes, production ready |
