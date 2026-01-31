"""
Keyword Trend Scoring System

Discovers hidden, non-obvious trending keywords for the merch team.
Separate from tagging/categorization code.

Usage:
    python keyword_scorer.py [--categorized path/to/categorized.csv]
"""

import pandas as pd
import numpy as np
import math
import re
import os
import argparse
from pathlib import Path
from typing import Optional, Tuple

from scoring_config import (
    SCORING_WEIGHTS,
    TIER_THRESHOLDS,
    RANK_QUALITY_SCALE,
    GROWTH_CAPS,
    GENERIC_PATTERNS,
    GENERIC_MODIFIERS,
    ADULT_LANE_MOTIFS,
    KIDS_LANE_MOTIFS,
    EXCLUDE_NON_PARTY,
    Q3_MONTHS,
    Q3_WEEKS,
    OUTPUT_DIR,
    KEYWORD_OUTPUT_FILE,
    THEME_OUTPUT_FILE,
    NOVELTY_PARAMS,
    BUBBLE_UP_TRACKS,
    LICENSED_IP_PATTERNS,
    POOL_OUTPUT_FILE,
    PHASE1_TO_TREND_MAPPING,
    PHASE1_ASSIGNMENT_PRIORITY,
    DEFAULT_TREND_CATEGORY,
    TREND_CATEGORIES,
    GENERIC_PRODUCT_EXCLUSIONS,
)


# =============================================================================
# DATA LOADING
# =============================================================================

def parse_number(value) -> Optional[float]:
    """Parse a number from potentially formatted string (commas, percentages, etc.)"""
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)

    s = str(value).strip()
    if s in ['', '#N/A', '#REF!', '#DIV/0!', 'N/A', '-', '  ']:
        return None

    # Remove commas and spaces
    s = s.replace(',', '').replace(' ', '')
    # Remove percentage sign
    s = s.replace('%', '')

    try:
        return float(s)
    except ValueError:
        return None


def load_raw_data(filepath: str) -> pd.DataFrame:
    """
    Load the raw Amazon keyword tracking CSV with multi-row headers.
    Returns a DataFrame with keywords and extracted Q3 monthly metrics.

    CSV Structure (verified by inspection):
    - Column 2: Keyword
    - Columns 18-22: SEP (WK 39) - Weekly format: Volume, Rank, LY, MoM%, YoY%
    - Columns 23-27: AUG - Monthly format: Rank, Volume, LY, MoM%, YoY%
    - Columns 28-32: JUL - Monthly format: Rank, Volume, LY, MoM%, YoY%
    """
    print(f"Loading raw data from {filepath}...")

    # Read the entire CSV with no header
    df_raw = pd.read_csv(filepath, header=None, dtype=str)

    # Hardcoded column mapping based on CSV structure analysis
    # SEP uses weekly format (WK 39): Volume first, then Rank
    # AUG/JUL use monthly format: Rank first, then Volume
    col_mapping = {
        # SEP (WK 39) - Weekly format: Volume, Rank, LY, MoM%, YoY%
        'SEP_volume': 18,
        'SEP_rank': 19,
        'SEP_ly': 20,
        'SEP_mom': 21,
        'SEP_yoy': 22,
        # AUG - Monthly format: Rank, Volume, LY, MoM%, YoY%
        'AUG_rank': 23,
        'AUG_volume': 24,
        'AUG_ly': 25,
        'AUG_mom': 26,
        'AUG_yoy': 27,
        # JUL - Monthly format: Rank, Volume, LY, MoM%, YoY%
        'JUL_rank': 28,
        'JUL_volume': 29,
        'JUL_ly': 30,
        'JUL_mom': 31,
        'JUL_yoy': 32,
    }

    print(f"Using column mapping: SEP(18-22), AUG(23-27), JUL(28-32)")

    # Extract data starting from row 3 (index 2)
    data_df = df_raw.iloc[2:].copy()
    data_df.reset_index(drop=True, inplace=True)

    # Column 2 is the keyword
    data_df['keyword'] = data_df[2].str.strip()

    # Filter out empty keywords
    data_df = data_df[data_df['keyword'].notna() & (data_df['keyword'] != '')]

    # Extract metrics using column mapping
    for month in Q3_MONTHS:
        for metric in ['rank', 'volume', 'ly', 'mom', 'yoy']:
            col_key = f'{month}_{metric}'
            if col_key in col_mapping:
                col_idx = col_mapping[col_key]
                data_df[col_key] = data_df[col_idx].apply(parse_number)

    # Select only the columns we need
    keep_cols = ['keyword']
    for month in Q3_MONTHS:
        keep_cols.extend([f'{month}_rank', f'{month}_volume', f'{month}_ly',
                          f'{month}_mom', f'{month}_yoy'])

    available_cols = [c for c in keep_cols if c in data_df.columns]
    result_df = data_df[available_cols].copy()

    print(f"Loaded {len(result_df)} keywords")

    # Print sample of first few rows to verify data quality
    print(f"\nSample data (first 3 rows):")
    sample = result_df.head(3)[['keyword', 'SEP_rank', 'SEP_yoy', 'AUG_rank', 'AUG_yoy', 'JUL_rank', 'JUL_yoy']]
    print(sample.to_string(index=False))

    return result_df


def load_categorization(filepath: str) -> pd.DataFrame:
    """Load categorization data from a previously categorized CSV."""
    print(f"Loading categorization from {filepath}...")
    df = pd.read_csv(filepath)

    # Expected columns: keyword, product_type, theme_category, occasion, demographic, non_party_flag, identifier
    required_cols = ['keyword']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Categorization file missing required column: {col}")

    print(f"Loaded categorization for {len(df)} keywords")
    return df


def merge_data(raw_df: pd.DataFrame, cat_df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """Merge raw metrics data with categorization if available."""
    if cat_df is None:
        # No categorization - add placeholder columns
        raw_df['product_type'] = None
        raw_df['theme_category'] = None
        raw_df['occasion'] = None
        raw_df['demographic'] = None
        raw_df['non_party_flag'] = 'Party Product'  # Assume party product by default
        raw_df['identifier'] = None
        return raw_df

    # Merge on keyword (left join to keep all raw keywords)
    merged = raw_df.merge(cat_df, on='keyword', how='left')

    # Fill missing categorization with defaults
    merged['non_party_flag'] = merged['non_party_flag'].fillna('Party Product')

    print(f"Merged data: {len(merged)} keywords ({len(merged) - merged['product_type'].isna().sum()} with categorization)")
    return merged


# =============================================================================
# SCORING FUNCTIONS
# =============================================================================

def calculate_rank_quality(rank: Optional[float]) -> float:
    """
    Convert Amazon rank to a quality score (0-100).
    Uses log scale: <10k incredible, <50k great, >1.5M poor
    """
    if rank is None or pd.isna(rank) or rank <= 0:
        return 25  # Unknown rank gets middle-low score

    # Use log scale for scoring
    for threshold, score in sorted(RANK_QUALITY_SCALE.items()):
        if rank < threshold:
            return score

    return 5  # Default for very high ranks


def calculate_growth_score(pct_change: Optional[float], is_yoy: bool = False) -> float:
    """
    Convert a percentage change to a score (0-100).
    Positive changes score higher, negative changes score lower.

    Scale:
    - -90% -> 5
    - -50% -> 25
    - 0% -> 50
    - 50% -> 75
    - 100% -> 87
    - 200% -> 95
    - 500% -> 100
    """
    if pct_change is None or pd.isna(pct_change):
        return 50  # No data gets neutral score

    # Cap extreme values
    pct = max(GROWTH_CAPS['min_pct'], min(GROWTH_CAPS['max_pct'], pct_change))

    if pct >= 0:
        # Positive growth: map 0% to 50, 100% to 87, 500% to 100
        # Use piecewise linear with generous scoring for moderate growth
        if pct <= 100:
            # 0-100%: map to 50-87 (strong reward for doubling)
            return 50 + (pct / 100) * 37
        elif pct <= 200:
            # 100-200%: map to 87-95
            return 87 + ((pct - 100) / 100) * 8
        else:
            # 200-500%: map to 95-100 (diminishing returns for extreme growth)
            return 95 + ((pct - 200) / 300) * 5
    else:
        # Negative growth: map -90% to 5, 0% to 50
        # Linear mapping, but keep floor at 5 (not 0) to avoid excessive penalty
        return max(5, 50 + (pct / 90) * 45)


def calculate_novelty_score(keyword: str, identifier: Optional[str],
                            theme_category: Optional[str]) -> float:
    """
    Calculate novelty/specificity score.
    Penalizes generic keywords, boosts specific motifs.
    """
    score = NOVELTY_PARAMS['base_score']
    keyword_lower = keyword.lower()

    # Check for generic patterns (penalize)
    is_generic = False
    for pattern in GENERIC_PATTERNS:
        if pattern.lower() == keyword_lower or keyword_lower.startswith(pattern.lower() + ' '):
            is_generic = True
            break

    # Check if keyword is ONLY generic + modifier
    if not is_generic:
        for modifier in GENERIC_MODIFIERS:
            for pattern in GENERIC_PATTERNS[:10]:  # Check main generic patterns
                test_pattern = f"{pattern} {modifier}".lower()
                if keyword_lower == test_pattern or keyword_lower == f"{modifier} {pattern}".lower():
                    is_generic = True
                    break

    if is_generic:
        score -= NOVELTY_PARAMS['generic_penalty']

    # Check for identifier (boost)
    if identifier and str(identifier).strip() and str(identifier).lower() not in ['', 'n/a', 'nan']:
        score += NOVELTY_PARAMS['identifier_bonus']

    # Check for brand-relevant motifs (boost)
    motif_found = False

    # Check adult lane motifs
    for category, motifs in ADULT_LANE_MOTIFS.items():
        for motif in motifs:
            if motif.lower() in keyword_lower:
                motif_found = True
                break
        if motif_found:
            break

    # Check kids lane motifs
    if not motif_found:
        for category, motifs in KIDS_LANE_MOTIFS.items():
            for motif in motifs:
                if motif.lower() in keyword_lower:
                    motif_found = True
                    break
            if motif_found:
                break

    if motif_found:
        score += NOVELTY_PARAMS['motif_bonus']

    # Multi-word specificity bonus (3+ words that aren't generic)
    words = keyword_lower.split()
    if len(words) >= 3 and not is_generic:
        score += NOVELTY_PARAMS['multi_word_bonus']

    # Clamp to valid range
    return max(NOVELTY_PARAMS['min_score'], min(NOVELTY_PARAMS['max_score'], score))


def calculate_new_keyword_score(row: pd.Series) -> Tuple[float, bool]:
    """
    Calculate new keyword bonus.
    Returns (score, is_new_keyword).
    New keywords (no LY data) get a big bonus.
    """
    # Check if we have LY data for any Q3 month
    ly_cols = [f'{month}_ly' for month in Q3_MONTHS]
    has_ly = False

    for col in ly_cols:
        if col in row.index:
            val = row[col]
            if val is not None and not pd.isna(val):
                has_ly = True
                break

    if not has_ly:
        # New keyword - big bonus
        return (100, True)
    else:
        # Established keyword - no bonus
        return (0, False)


def calculate_rank_improvement(row: pd.Series) -> float:
    """
    Calculate rank improvement score.
    Measures how much rank improved over Q3.
    """
    # Get ranks for each month
    ranks = []
    for month in Q3_MONTHS:
        col = f'{month}_rank'
        if col in row.index:
            val = row[col]
            if val is not None and not pd.isna(val) and val > 0:
                ranks.append(val)

    if len(ranks) < 2:
        return 50  # Not enough data, neutral score

    # Calculate improvement (lower rank is better)
    # Compare earliest to latest rank
    earliest_rank = ranks[-1]  # JUL is last in Q3_MONTHS order
    latest_rank = ranks[0]     # SEP is first

    if earliest_rank == 0:
        return 50

    # Improvement percentage (positive = rank got better/lower)
    improvement_pct = (earliest_rank - latest_rank) / earliest_rank * 100

    # Map to 0-100 score
    # -50% worsening -> 0, 0% -> 50, +50% improvement -> 100
    normalized = (improvement_pct + 50) / 100 * 100
    return max(0, min(100, normalized))


def calculate_growth_consistency(row: pd.Series) -> float:
    """
    Calculate growth consistency score.
    Measures how many periods show positive growth.
    """
    growth_signals = 0
    total_signals = 0

    # Check MoM for each month
    for month in Q3_MONTHS:
        col = f'{month}_mom'
        if col in row.index:
            val = row[col]
            if val is not None and not pd.isna(val):
                total_signals += 1
                if val > 0:
                    growth_signals += 1

    # Check YoY for each month
    for month in Q3_MONTHS:
        col = f'{month}_yoy'
        if col in row.index:
            val = row[col]
            if val is not None and not pd.isna(val):
                total_signals += 1
                if val > 0:
                    growth_signals += 1

    if total_signals == 0:
        return 50  # No data, neutral score

    # Score based on proportion of positive signals
    return (growth_signals / total_signals) * 100


def calculate_trend_score(row: pd.Series) -> dict:
    """
    Calculate the composite trend score for a keyword.
    Returns a dict with all component scores and the final score.
    """
    # Get best (MAX) values for growth metrics across Q3
    max_mom = None
    max_yoy = None
    best_rank = None
    months_with_yoy = 0

    for month in Q3_MONTHS:
        # MoM
        mom_col = f'{month}_mom'
        if mom_col in row.index:
            val = row[mom_col]
            if val is not None and not pd.isna(val):
                if max_mom is None or val > max_mom:
                    max_mom = val

        # YoY
        yoy_col = f'{month}_yoy'
        if yoy_col in row.index:
            val = row[yoy_col]
            if val is not None and not pd.isna(val):
                months_with_yoy += 1
                if max_yoy is None or val > max_yoy:
                    max_yoy = val

        # Rank (MIN is best)
        rank_col = f'{month}_rank'
        if rank_col in row.index:
            val = row[rank_col]
            if val is not None and not pd.isna(val) and val > 0:
                if best_rank is None or val < best_rank:
                    best_rank = val

    # Calculate component scores
    yoy_score = calculate_growth_score(max_yoy, is_yoy=True)
    mom_score = calculate_growth_score(max_mom, is_yoy=False)
    rank_quality_score = calculate_rank_quality(best_rank)
    rank_improvement_score = calculate_rank_improvement(row)
    consistency_score = calculate_growth_consistency(row)

    # New keyword bonus
    new_kw_score, is_new = calculate_new_keyword_score(row)

    # Novelty score
    identifier = row.get('identifier', None)
    theme_cat = row.get('theme_category', None)
    novelty_score = calculate_novelty_score(row['keyword'], identifier, theme_cat)

    # Calculate weighted composite score
    composite = (
        SCORING_WEIGHTS['yoy_pct'] * yoy_score +
        SCORING_WEIGHTS['new_keyword_bonus'] * new_kw_score +
        SCORING_WEIGHTS['mom_pct'] * mom_score +
        SCORING_WEIGHTS['novelty_specificity'] * novelty_score +
        SCORING_WEIGHTS['rank_quality'] * rank_quality_score +
        SCORING_WEIGHTS['rank_improvement'] * rank_improvement_score +
        SCORING_WEIGHTS['growth_consistency'] * consistency_score
    )

    # Calculate max rank improvement as a metric
    ranks = []
    for month in Q3_MONTHS:
        col = f'{month}_rank'
        if col in row.index:
            val = row[col]
            if val is not None and not pd.isna(val) and val > 0:
                ranks.append(val)

    max_rank_improvement = None
    if len(ranks) >= 2:
        max_rank_improvement = max(ranks) - min(ranks)

    return {
        'trend_score': round(composite, 2),
        'yoy_score': round(yoy_score, 2),
        'mom_score': round(mom_score, 2),
        'rank_quality_score': round(rank_quality_score, 2),
        'rank_improvement_score': round(rank_improvement_score, 2),
        'consistency_score': round(consistency_score, 2),
        'new_kw_score': round(new_kw_score, 2),
        'novelty_score': round(novelty_score, 2),
        'is_new_keyword': is_new,
        'best_rank': best_rank,
        'max_rank_improvement': max_rank_improvement,
        'max_yoy_pct': max_yoy,
        'max_mom_pct': max_mom,
        'months_with_yoy': months_with_yoy,
    }


def assign_tier(score: float) -> str:
    """Assign a tier based on the trend score."""
    if score >= TIER_THRESHOLDS['HOT']:
        return 'HOT'
    elif score >= TIER_THRESHOLDS['RISING']:
        return 'RISING'
    elif score >= TIER_THRESHOLDS['WATCHING']:
        return 'WATCHING'
    else:
        return 'STABLE'


# =============================================================================
# MULTI-TRACK BUBBLE-UP SYSTEM (Phase 2)
# =============================================================================

def check_brand_motif_match(keyword: str) -> Tuple[bool, list]:
    """
    Check if a keyword matches any Brand Bible motifs.
    Returns (matched, list_of_matched_motifs).
    """
    keyword_lower = keyword.lower()
    matched_motifs = []

    # Check adult lane motifs
    for category, motifs in ADULT_LANE_MOTIFS.items():
        for motif in motifs:
            if motif.lower() in keyword_lower:
                matched_motifs.append(f"adult:{category}:{motif}")

    # Check kids lane motifs
    for category, motifs in KIDS_LANE_MOTIFS.items():
        for motif in motifs:
            if motif.lower() in keyword_lower:
                matched_motifs.append(f"kids:{category}:{motif}")

    return (len(matched_motifs) > 0, matched_motifs)


def check_licensed_ip(keyword: str) -> bool:
    """Check if a keyword matches licensed IP patterns (can't produce)."""
    keyword_lower = keyword.lower()
    for pattern in LICENSED_IP_PATTERNS:
        if pattern.lower() in keyword_lower:
            return True
    return False


def is_generic_product_keyword(keyword: str) -> bool:
    """
    Check if a keyword is a generic product search (not a trend).
    These are functional searches WITHOUT themed content.

    Returns True if the keyword should be EXCLUDED from the trend pool.

    IMPORTANT: Keywords with specific themes (e.g., "retirement party decorations")
    should NOT be filtered - only pure generic terms like "party decorations".
    """
    keyword_lower = keyword.lower().strip()
    words = keyword_lower.split()

    # Very short keywords with generic terms - likely generic
    if len(words) <= 2:
        for exclusion in GENERIC_PRODUCT_EXCLUSIONS:
            if keyword_lower == exclusion.lower():
                return True

    # Check for EXACT matches only (not substrings)
    # This prevents filtering "retirement party decorations" when we only want to filter "party decorations"
    for exclusion in GENERIC_PRODUCT_EXCLUSIONS:
        exclusion_lower = exclusion.lower()
        # Exact match only
        if keyword_lower == exclusion_lower:
            return True

    # Check for pure generic patterns (generic modifier + generic base only)
    # e.g., "party hats for kids", "bulk party favors", "serving trays for party"
    pure_generic_starts = [
        "party hats", "party blowers", "party poppers", "party glasses",
        "party balloons", "party banners", "party streamers", "party lights",
        "party backdrop", "party tablecloth", "party plates", "party cups",
        "party napkins", "party favor bags", "serving trays", "serving bowls",
        "cake stands", "cylinder stands", "chair covers", "table covers",
        "warming trays", "utensil holder",
    ]

    for pattern in pure_generic_starts:
        if keyword_lower.startswith(pattern + " for "):
            return True
        if keyword_lower.startswith(pattern + " bulk"):
            return True
        if keyword_lower == pattern:
            return True

    # Check for pure generic product searches (no theme identifier)
    # These are functional, not trend-based
    pure_generics = [
        "confetti", "balloons", "banners", "streamers", "centerpieces",
        "photo booth props", "tablecloths", "napkins", "plates", "cups",
    ]
    if keyword_lower in pure_generics:
        return True

    return False


def assign_trend_category(row: pd.Series) -> Tuple[str, str, float]:
    """
    Assign a trend category based on Phase 1 categorization data.
    Returns (primary_category, secondary_category, confidence).

    Uses priority order: occasion > theme_category > demographic > is_new_keyword
    """
    primary = None
    secondary = None
    confidence = 0.0

    # Check each Phase 1 field in priority order
    for field in PHASE1_ASSIGNMENT_PRIORITY:
        if field not in PHASE1_TO_TREND_MAPPING:
            continue

        field_value = row.get(field, '')
        if pd.isna(field_value) or not str(field_value).strip():
            continue

        field_value = str(field_value).strip()
        mapping = PHASE1_TO_TREND_MAPPING[field]

        # Check for exact match first
        if field_value in mapping:
            category = mapping[field_value]
            if primary is None:
                primary = category
                confidence = 0.9  # High confidence for exact match
            elif secondary is None and category != primary:
                secondary = category
            continue

        # Check for partial matches (e.g., "Licensed IP - TV/Movie" matches "Licensed IP")
        for key, category in mapping.items():
            if field_value.startswith(key.split(' - ')[0]) or key.startswith(field_value):
                if primary is None:
                    primary = category
                    confidence = 0.7  # Medium confidence for partial match
                elif secondary is None and category != primary:
                    secondary = category
                break

    # Special case: is_new_keyword routes to emerging_new_trends
    is_new = row.get('is_new_keyword', False)
    if is_new:
        if primary is None:
            primary = "emerging_new_trends"
            confidence = 0.6  # New keyword without other tags
        elif secondary is None and primary != "emerging_new_trends":
            secondary = "emerging_new_trends"

    # Check for licensed IP - always tag as licensed_ip_trends (may override)
    keyword = row.get('keyword', '')
    if check_licensed_ip(keyword):
        if primary != "licensed_ip_trends":
            secondary = primary  # Demote current primary to secondary
            primary = "licensed_ip_trends"
            confidence = 0.95  # Very high confidence for licensed IP detection

    # Fallback to default
    if primary is None:
        primary = DEFAULT_TREND_CATEGORY
        confidence = 0.3  # Low confidence for default

    return (primary, secondary or '', confidence)


def evaluate_track_qualification(row: pd.Series, scores: dict) -> list:
    """
    Evaluate which tracks a keyword qualifies for.
    Returns list of qualifying track names.
    """
    qualifying_tracks = []
    keyword = row['keyword']

    # Track 1: HOT (Score)
    hot_config = BUBBLE_UP_TRACKS['HOT']['criteria']
    if scores['trend_score'] >= hot_config['score_min']:
        qualifying_tracks.append('HOT')

    # Track 2: RISING (Score)
    rising_config = BUBBLE_UP_TRACKS['RISING']['criteria']
    if scores['trend_score'] >= rising_config['score_min']:
        qualifying_tracks.append('RISING')

    # Track 3: NEW + STRONG
    new_strong_config = BUBBLE_UP_TRACKS['NEW_STRONG']['criteria']
    if scores['is_new_keyword'] and scores['best_rank'] is not None:
        if scores['best_rank'] < new_strong_config['rank_max']:
            qualifying_tracks.append('NEW_STRONG')

    # Track 4: ESTABLISHED WINNERS
    est_config = BUBBLE_UP_TRACKS['ESTABLISHED_WINNERS']['criteria']
    if scores['best_rank'] is not None and scores['best_rank'] < est_config['rank_max']:
        qualifying_tracks.append('ESTABLISHED_WINNERS')

    # Track 5: STRONG MOMENTUM (MoM > 50% OR YoY > 50%, with rank < 500k)
    momentum_config = BUBBLE_UP_TRACKS['STRONG_MOMENTUM']['criteria']
    has_strong_mom = scores['max_mom_pct'] is not None and scores['max_mom_pct'] > momentum_config['mom_min']
    has_strong_yoy = scores['max_yoy_pct'] is not None and scores['max_yoy_pct'] > momentum_config['yoy_min']
    has_valid_rank = scores['best_rank'] is not None and scores['best_rank'] < momentum_config['rank_max']

    if (has_strong_mom or has_strong_yoy) and has_valid_rank:
        qualifying_tracks.append('STRONG_MOMENTUM')

    # Track 6: BRAND RELEVANT
    brand_config = BUBBLE_UP_TRACKS['BRAND_RELEVANT']['criteria']
    motif_matched, matched_motifs = check_brand_motif_match(keyword)

    if motif_matched:
        score_ok = scores['trend_score'] > brand_config['score_min']
        # Fix NaN rank bug: Treat NaN rank as passing (new keywords lack rank data)
        # NaN rank means the keyword is new/emerging, so we don't want to penalize it
        rank_passes = scores['best_rank'] is None or pd.isna(scores['best_rank']) or scores['best_rank'] < brand_config['rank_max']

        # Check if using AND logic (both required) or OR logic
        if brand_config.get('and_score_rank', False):
            # Both score AND rank must meet criteria (tightened)
            if score_ok and rank_passes:
                qualifying_tracks.append('BRAND_RELEVANT')
        else:
            # Either score OR rank meets criteria (original)
            if score_ok or rank_passes:
                qualifying_tracks.append('BRAND_RELEVANT')

    # Track 7: STABLE_DEMAND - good rank without needing growth (captures established themes)
    stable_config = BUBBLE_UP_TRACKS.get('STABLE_DEMAND', {}).get('criteria', {})
    if stable_config:
        rank_max = stable_config.get('rank_max', 3000)
        score_min = stable_config.get('score_min', 35)

        rank_ok = scores['best_rank'] is not None and scores['best_rank'] <= rank_max
        score_ok = scores['trend_score'] >= score_min
        not_generic = not is_generic_product_keyword(keyword)

        if rank_ok and score_ok and not_generic:
            qualifying_tracks.append('STABLE_DEMAND')

    return qualifying_tracks


def is_generic_identifier(identifier: str) -> bool:
    """
    Check if an identifier represents a generic product category (not a real theme).
    These should be excluded from ESTABLISHED_DEMAND track.

    Returns True if the identifier is too generic to be a meaningful theme.
    """
    if not identifier or pd.isna(identifier):
        return True

    identifier_lower = str(identifier).lower().strip()

    # Empty or placeholder identifiers
    if identifier_lower in ['', 'n/a', 'nan', 'none', 'null']:
        return True

    # Generic product categories (not real themes)
    generic_identifiers = [
        'party', 'birthday', 'decorations', 'supplies', 'favors',
        'plates', 'cups', 'napkins', 'banners', 'balloons',
        'confetti', 'streamers', 'tablecloth', 'centerpiece',
        'serving', 'utensil', 'tableware', 'disposable',
    ]

    if identifier_lower in generic_identifiers:
        return True

    return False


def get_established_demand_representatives(scored_df: pd.DataFrame) -> pd.DataFrame:
    """
    For themes with 5+ variants, return only the best-ranked keyword per theme.
    Other variants provide implicit support but don't flood the pool.

    This implements the ESTABLISHED_DEMAND track criteria:
    - min_variant_count >= 5 (at least 5 raw keywords share this identifier)
    - best_rank < 100,000 (decent Amazon rank)
    - exclude_generic = True (skip generic product identifiers)

    Returns a DataFrame with representative keywords and their variant counts.
    """
    from scoring_config import BUBBLE_UP_TRACKS

    config = BUBBLE_UP_TRACKS.get('ESTABLISHED_DEMAND', {}).get('criteria', {})
    min_variant_count = config.get('min_variant_count', 5)
    max_rank = config.get('max_rank', 100_000)

    # Filter to rows with valid identifiers
    df_with_id = scored_df[
        scored_df['identifier'].notna() &
        (scored_df['identifier'] != '') &
        (scored_df['identifier'].astype(str).str.lower() != 'nan')
    ].copy()

    if len(df_with_id) == 0:
        return pd.DataFrame()

    # Normalize identifiers for grouping
    df_with_id['identifier_normalized'] = df_with_id['identifier'].astype(str).str.lower().str.strip()

    # Group by identifier and count variants
    variant_counts = df_with_id.groupby('identifier_normalized').size().to_dict()

    # Filter to identifiers with 5+ variants
    qualified_identifiers = {k: v for k, v in variant_counts.items() if v >= min_variant_count}

    print(f"\nESTABLISHED_DEMAND Analysis:")
    print(f"  Total unique identifiers: {len(variant_counts)}")
    print(f"  Identifiers with {min_variant_count}+ variants: {len(qualified_identifiers)}")

    # For each qualified identifier, get the best-ranked keyword
    representatives = []
    for identifier_norm, count in qualified_identifiers.items():
        # Skip generic identifiers
        if is_generic_identifier(identifier_norm):
            continue

        theme_keywords = df_with_id[df_with_id['identifier_normalized'] == identifier_norm]

        # Filter by rank threshold
        theme_with_valid_rank = theme_keywords[
            theme_keywords['best_rank'].notna() &
            (theme_keywords['best_rank'] < max_rank)
        ]

        if theme_with_valid_rank.empty:
            continue

        # Sort by rank (lower is better) and take the best one
        best_keyword = theme_with_valid_rank.nsmallest(1, 'best_rank')

        if not best_keyword.empty:
            row_data = best_keyword.iloc[0].to_dict()
            row_data['variant_count'] = count
            row_data['is_representative'] = True
            representatives.append(row_data)

    result_df = pd.DataFrame(representatives)

    if len(result_df) > 0:
        print(f"  Representatives selected: {len(result_df)}")
        # Show top 10 by variant count
        top_by_variants = sorted(representatives, key=lambda x: -x['variant_count'])[:10]
        print(f"\n  Top 10 themes by variant count:")
        for rep in top_by_variants:
            print(f"    {rep['identifier']}: {rep['variant_count']} variants, rank {rep['best_rank']:.0f}")

    return result_df


def generate_trend_pool(scored_df: pd.DataFrame, raw_df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate the trend pool by combining all bubble-up tracks.
    Returns DataFrame with ~500 keywords (tightened) tagged with qualifying tracks
    and pre-assigned trend categories from Phase 1 data.

    Phase 2B v2: Filters out generic product keywords before processing.
    Phase 2B v3: Adds ESTABLISHED_DEMAND track for themes with 5+ keyword variants.
    """
    print("\n" + "="*80)
    print("GENERATING MULTI-TRACK TREND POOL (TIGHTENED THRESHOLDS)")
    print("="*80)

    # Get ESTABLISHED_DEMAND representatives (themes with 5+ variants)
    established_demand_df = get_established_demand_representatives(scored_df)

    # Create lookup dict: keyword -> variant_count for established demand representatives
    established_demand_lookup = {}
    if len(established_demand_df) > 0:
        for _, rep_row in established_demand_df.iterrows():
            established_demand_lookup[rep_row['keyword']] = rep_row['variant_count']

    pool_records = []
    pool_keywords = set()  # Track which keywords are already in pool
    track_counts = {track: 0 for track in BUBBLE_UP_TRACKS.keys()}
    category_counts = {cat: 0 for cat in TREND_CATEGORIES}
    generic_filtered_count = 0

    for idx, row in scored_df.iterrows():
        # Phase 2B v2: Filter out generic product keywords
        if is_generic_product_keyword(row['keyword']):
            generic_filtered_count += 1
            continue
        # Get scores from the scored_df row
        scores = {
            'trend_score': row['trend_score'],
            'is_new_keyword': row['is_new_keyword'],
            'best_rank': row['best_rank'],
            'max_mom_pct': row['max_mom_pct'],
            'max_yoy_pct': row['max_yoy_pct'],
        }

        # Evaluate track qualification
        qualifying_tracks = evaluate_track_qualification(row, scores)

        # Check if this keyword qualifies for ESTABLISHED_DEMAND track
        variant_count = established_demand_lookup.get(row['keyword'], 0)
        if variant_count > 0:
            qualifying_tracks.append('ESTABLISHED_DEMAND')

        if qualifying_tracks:
            # Check for brand motif matches
            motif_matched, matched_motifs = check_brand_motif_match(row['keyword'])

            # Check for licensed IP
            is_licensed = check_licensed_ip(row['keyword'])

            # Assign trend category based on Phase 1 data
            primary_cat, secondary_cat, confidence = assign_trend_category(row)

            pool_record = {
                'keyword': row['keyword'],
                'trend_score': row['trend_score'],
                'best_rank': row['best_rank'],
                'qualified_tracks': '|'.join(qualifying_tracks),
                'track_count': len(qualifying_tracks),
                'matched_motifs': '|'.join(matched_motifs) if matched_motifs else '',
                'is_licensed_ip': is_licensed,
                'is_new_keyword': row['is_new_keyword'],
                'max_yoy_pct': row['max_yoy_pct'],
                'max_mom_pct': row['max_mom_pct'],
                'trend_tier': row['trend_tier'],
                # Phase 1 context fields
                'theme_category': row.get('theme_category', ''),
                'occasion': row.get('occasion', ''),
                'demographic': row.get('demographic', ''),
                'identifier': row.get('identifier', ''),
                # Pre-assigned trend category
                'primary_trend_category': primary_cat,
                'secondary_trend_category': secondary_cat,
                'category_confidence': confidence,
                # ESTABLISHED_DEMAND metadata
                'variant_count': variant_count if variant_count > 0 else None,
            }
            pool_records.append(pool_record)
            pool_keywords.add(row['keyword'])

            # Update track counts
            for track in qualifying_tracks:
                track_counts[track] += 1

            # Update category counts
            category_counts[primary_cat] = category_counts.get(primary_cat, 0) + 1

    # Add any ESTABLISHED_DEMAND representatives that didn't qualify via other tracks
    # (These are stable themes that exist but aren't "trending")
    if len(established_demand_df) > 0:
        for _, rep_row in established_demand_df.iterrows():
            if rep_row['keyword'] not in pool_keywords:
                # This keyword only qualifies via ESTABLISHED_DEMAND
                motif_matched, matched_motifs = check_brand_motif_match(rep_row['keyword'])
                is_licensed = check_licensed_ip(rep_row['keyword'])
                primary_cat, secondary_cat, confidence = assign_trend_category(rep_row)

                pool_record = {
                    'keyword': rep_row['keyword'],
                    'trend_score': rep_row['trend_score'],
                    'best_rank': rep_row['best_rank'],
                    'qualified_tracks': 'ESTABLISHED_DEMAND',
                    'track_count': 1,
                    'matched_motifs': '|'.join(matched_motifs) if matched_motifs else '',
                    'is_licensed_ip': is_licensed,
                    'is_new_keyword': rep_row.get('is_new_keyword', False),
                    'max_yoy_pct': rep_row.get('max_yoy_pct'),
                    'max_mom_pct': rep_row.get('max_mom_pct'),
                    'trend_tier': rep_row.get('trend_tier', 'STABLE'),
                    # Phase 1 context fields
                    'theme_category': rep_row.get('theme_category', ''),
                    'occasion': rep_row.get('occasion', ''),
                    'demographic': rep_row.get('demographic', ''),
                    'identifier': rep_row.get('identifier', ''),
                    # Pre-assigned trend category
                    'primary_trend_category': primary_cat,
                    'secondary_trend_category': secondary_cat,
                    'category_confidence': confidence,
                    # ESTABLISHED_DEMAND metadata
                    'variant_count': rep_row['variant_count'],
                }
                pool_records.append(pool_record)
                track_counts['ESTABLISHED_DEMAND'] += 1
                category_counts[primary_cat] = category_counts.get(primary_cat, 0) + 1

    pool_df = pd.DataFrame(pool_records)

    # Sort by track_count (desc), then trend_score (desc)
    pool_df = pool_df.sort_values(['track_count', 'trend_score'], ascending=[False, False])

    # Print generic filtering stats
    if generic_filtered_count > 0:
        print(f"\nFiltered out {generic_filtered_count} generic product keywords")

    # Print track distribution
    print(f"\nPool size: {len(pool_df)} keywords")
    print(f"\nTrack distribution:")
    for track, count in sorted(track_counts.items(), key=lambda x: -x[1]):
        pct = (count / len(pool_df) * 100) if len(pool_df) > 0 else 0
        print(f"  {track}: {count} ({pct:.1f}%)")

    # Print overlap statistics
    print(f"\nTrack overlap (keywords qualifying for multiple tracks):")
    for n in range(1, 7):
        count = len(pool_df[pool_df['track_count'] == n])
        if count > 0:
            print(f"  {n} tracks: {count} keywords")

    # Print licensed IP count
    licensed_count = pool_df['is_licensed_ip'].sum()
    print(f"\nLicensed IP keywords (can't produce): {licensed_count}")

    # Print pre-assigned category distribution
    print(f"\nPre-assigned trend category distribution:")
    for cat in TREND_CATEGORIES:
        count = category_counts.get(cat, 0)
        if count > 0:
            pct = (count / len(pool_df) * 100) if len(pool_df) > 0 else 0
            print(f"  {cat}: {count} ({pct:.1f}%)")

    # Confidence distribution
    if len(pool_df) > 0:
        avg_conf = pool_df['category_confidence'].mean()
        high_conf = len(pool_df[pool_df['category_confidence'] >= 0.7])
        print(f"\nCategory assignment confidence:")
        print(f"  Average: {avg_conf:.2f}")
        print(f"  High confidence (>=0.7): {high_conf} ({high_conf/len(pool_df)*100:.1f}%)")

    return pool_df


# =============================================================================
# REPORT GENERATION
# =============================================================================

def score_keywords(df: pd.DataFrame) -> pd.DataFrame:
    """Score all keywords and return results DataFrame."""
    print("Scoring keywords...")

    # Filter out non-party keywords
    if 'non_party_flag' in df.columns:
        excluded = df[df['non_party_flag'].isin(EXCLUDE_NON_PARTY)]
        print(f"Excluding {len(excluded)} non-party keywords")
        df = df[~df['non_party_flag'].isin(EXCLUDE_NON_PARTY)].copy()

    # Calculate scores for each keyword
    results = []
    for idx, row in df.iterrows():
        scores = calculate_trend_score(row)

        result = {
            'keyword': row['keyword'],
            **scores,
            'trend_tier': assign_tier(scores['trend_score']),
            'theme_category': row.get('theme_category', ''),
            'occasion': row.get('occasion', ''),
            'identifier': row.get('identifier', ''),
            'product_type': row.get('product_type', ''),
        }
        results.append(result)

    results_df = pd.DataFrame(results)

    # Sort by trend score descending
    results_df = results_df.sort_values('trend_score', ascending=False)

    print(f"Scored {len(results_df)} keywords")
    print(f"Tier distribution:")
    print(results_df['trend_tier'].value_counts())

    return results_df


def generate_theme_rollup(keyword_df: pd.DataFrame) -> pd.DataFrame:
    """Generate theme/category level rollup report."""
    print("Generating theme rollup...")

    # Group by theme_category
    if 'theme_category' not in keyword_df.columns or keyword_df['theme_category'].isna().all():
        print("No theme categorization available, skipping rollup")
        return pd.DataFrame()

    # Filter out empty/null themes
    themed_df = keyword_df[keyword_df['theme_category'].notna() &
                           (keyword_df['theme_category'] != '') &
                           (keyword_df['theme_category'] != 'N/A')]

    if len(themed_df) == 0:
        print("No themed keywords found")
        return pd.DataFrame()

    rollup = themed_df.groupby('theme_category').agg({
        'keyword': 'count',
        'trend_score': 'mean',
        'best_rank': 'min',
        'max_yoy_pct': 'max',
    }).reset_index()

    rollup.columns = ['theme_category', 'keyword_count', 'avg_trend_score',
                      'best_rank', 'best_yoy_pct']

    # Find top keyword per theme
    top_keywords = themed_df.loc[
        themed_df.groupby('theme_category')['trend_score'].idxmax()
    ][['theme_category', 'keyword']].rename(columns={'keyword': 'top_keyword'})

    rollup = rollup.merge(top_keywords, on='theme_category', how='left')

    # Determine theme direction
    def get_direction(row):
        avg_score = row['avg_trend_score']
        if avg_score >= 70:
            return 'ACCELERATING'
        elif avg_score >= 55:
            return 'GROWING'
        elif avg_score >= 40:
            return 'STABLE'
        else:
            return 'DECLINING'

    rollup['theme_direction'] = rollup.apply(get_direction, axis=1)

    # Sort by avg trend score
    rollup = rollup.sort_values('avg_trend_score', ascending=False)

    # Round scores
    rollup['avg_trend_score'] = rollup['avg_trend_score'].round(2)

    print(f"Generated rollup for {len(rollup)} themes")

    return rollup


# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description='Keyword Trend Scoring System')
    parser.add_argument('--data', '-d', type=str,
                        default='Test Data/Full-data-AMZ 2025 Party KW Tracking - Topline Party AMZ KW Tracker.csv',
                        help='Path to raw keyword tracking CSV')
    parser.add_argument('--categorized', '-c', type=str,
                        default=None,
                        help='Path to categorized keywords CSV (optional)')
    parser.add_argument('--output-dir', '-o', type=str,
                        default=OUTPUT_DIR,
                        help='Output directory for reports')
    parser.add_argument('--generate-pool', '-p', action='store_true',
                        help='Generate multi-track trend pool for AI grouping')

    args = parser.parse_args()

    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)

    # Load data
    raw_df = load_raw_data(args.data)

    # Load categorization if available
    cat_df = None
    if args.categorized:
        cat_df = load_categorization(args.categorized)

    # Merge data
    merged_df = merge_data(raw_df, cat_df)

    # Score keywords
    scored_df = score_keywords(merged_df)

    # Save keyword-level report
    keyword_output = os.path.join(args.output_dir, KEYWORD_OUTPUT_FILE)
    scored_df.to_csv(keyword_output, index=False)
    print(f"Saved keyword trends to {keyword_output}")

    # Generate and save theme rollup
    theme_df = generate_theme_rollup(scored_df)
    if len(theme_df) > 0:
        theme_output = os.path.join(args.output_dir, THEME_OUTPUT_FILE)
        theme_df.to_csv(theme_output, index=False)
        print(f"Saved theme rollup to {theme_output}")

    # Generate trend pool if requested
    pool_df = None
    if args.generate_pool:
        pool_df = generate_trend_pool(scored_df, raw_df)

        # Save pool
        pool_output = os.path.join(args.output_dir, POOL_OUTPUT_FILE)
        pool_df.to_csv(pool_output, index=False)
        print(f"\nSaved trend pool to {pool_output}")

        # Print sample of pool
        print("\n" + "="*80)
        print("TREND POOL SAMPLE (Top 30 by track count + score)")
        print("="*80)
        sample_cols = ['keyword', 'trend_score', 'best_rank', 'qualified_tracks',
                       'track_count', 'is_licensed_ip']
        print(pool_df.head(30)[sample_cols].to_string(index=False))

        # Return early with pool info
        return scored_df, theme_df, pool_df

    # Print top results
    print("\n" + "="*80)
    print("TOP 20 TRENDING KEYWORDS (Q3 2025)")
    print("="*80)

    top_20 = scored_df.head(20)[['keyword', 'trend_score', 'trend_tier',
                                  'is_new_keyword', 'max_yoy_pct', 'max_mom_pct',
                                  'best_rank', 'identifier']]
    print(top_20.to_string(index=False))

    print("\n" + "="*80)
    print("NEW KEYWORD DISCOVERIES (No LY Data)")
    print("="*80)

    new_kw = scored_df[scored_df['is_new_keyword'] == True].head(20)[
        ['keyword', 'trend_score', 'trend_tier', 'best_rank', 'max_mom_pct']
    ]
    print(new_kw.to_string(index=False))

    print("\n" + "="*80)
    print("HOT TIER KEYWORDS")
    print("="*80)

    hot_kw = scored_df[scored_df['trend_tier'] == 'HOT'].head(30)[
        ['keyword', 'trend_score', 'max_yoy_pct', 'max_mom_pct', 'best_rank', 'identifier']
    ]
    print(hot_kw.to_string(index=False))

    return scored_df, theme_df


if __name__ == '__main__':
    main()
