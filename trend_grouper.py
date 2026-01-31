"""
Trend Grouper - AI-Powered Trend Grouping

Takes the trend pool from keyword_scorer.py and uses GPT-4o to group
keywords into 30 trends per category (9 categories = 270 total trends).

Usage:
    python trend_grouper.py [--pool path/to/trend_pool.csv]
"""

import pandas as pd
import json
import os
import argparse
import math
import re
from typing import Optional
from openai import OpenAI

from scoring_config import (
    OUTPUT_DIR,
    POOL_OUTPUT_FILE,
    GROUPINGS_OUTPUT_FILE,
    KEYWORD_OUTPUT_FILE,
    AI_GROUPING_CONFIG,
    TREND_CATEGORIES,
    CATEGORY_DESCRIPTIONS,
    LICENSED_IP_PATTERNS,
    CATEGORY_SPECIFIC_HINTS,
    ANTI_CATCHALL_RULES,
    THEME_DISCOVERY_RULES,
)
from config import OPENAI_API_KEY


# =============================================================================
# AI GROUPING FUNCTIONS
# =============================================================================

def load_trend_pool(filepath: str) -> pd.DataFrame:
    """Load the trend pool CSV."""
    print(f"Loading trend pool from {filepath}...")
    df = pd.read_csv(filepath)
    print(f"Loaded {len(df)} keywords")

    # Check for Phase 1 category column
    if 'primary_trend_category' in df.columns:
        print("Found Phase 1 pre-assignments - will use category-based batching")
        category_dist = df['primary_trend_category'].value_counts()
        print(f"\nCategory distribution:")
        for cat, count in category_dist.items():
            print(f"  {cat}: {count}")
    else:
        print("WARNING: No Phase 1 pre-assignments found - will use legacy batching")

    return df


def batch_by_category(pool_df: pd.DataFrame) -> dict:
    """
    Batch keywords by pre-assigned trend category (from Phase 1).
    Returns dict mapping category -> DataFrame of keywords.
    """
    batches = {}

    # Check if we have Phase 1 category assignments
    if 'primary_trend_category' not in pool_df.columns:
        print("WARNING: No primary_trend_category column - cannot batch by category")
        return batches

    for category in TREND_CATEGORIES:
        category_kws = pool_df[pool_df['primary_trend_category'] == category].copy()
        if len(category_kws) > 0:
            batches[category] = category_kws
            print(f"  {category}: {len(category_kws)} keywords")

    return batches


def format_keyword_with_context(row: pd.Series) -> str:
    """
    Format a keyword with its Phase 1 context for the AI prompt.
    Example: "disco birthday party [Era/Decade, Milestone Birthday, Adults, identifier: disco]"

    Phase 2B v3: Added variant count for ESTABLISHED_DEMAND keywords.
    """
    keyword = row['keyword']
    context_parts = []

    # Add theme_category
    theme = row.get('theme_category', '')
    if pd.notna(theme) and str(theme).strip():
        context_parts.append(str(theme).strip())

    # Add occasion
    occasion = row.get('occasion', '')
    if pd.notna(occasion) and str(occasion).strip():
        context_parts.append(str(occasion).strip())

    # Add demographic
    demo = row.get('demographic', '')
    if pd.notna(demo) and str(demo).strip():
        context_parts.append(str(demo).strip())

    # Add identifier
    identifier = row.get('identifier', '')
    if pd.notna(identifier) and str(identifier).strip():
        context_parts.append(f"identifier: {str(identifier).strip()}")

    # Add licensed IP flag
    if row.get('is_licensed_ip', False):
        context_parts.append("LICENSED-IP")

    # Add new keyword flag
    if row.get('is_new_keyword', False):
        context_parts.append("NEW")

    # Add trend tier (HOT/RISING) for emphasis
    tier = row.get('trend_tier', '')
    if tier in ['HOT', 'RISING']:
        context_parts.append(tier)

    # Add ESTABLISHED_DEMAND flag with variant count
    qualified_tracks = str(row.get('qualified_tracks', ''))
    if 'ESTABLISHED_DEMAND' in qualified_tracks:
        variant_count = row.get('variant_count')
        if pd.notna(variant_count) and variant_count:
            context_parts.append(f"ESTABLISHED_DEMAND: {int(variant_count)} variants")
        else:
            context_parts.append("ESTABLISHED_DEMAND")

    # Format output
    if context_parts:
        return f"{keyword} [{', '.join(context_parts)}]"
    return keyword


def create_category_prompt(category: str, keywords_df: pd.DataFrame) -> str:
    """
    Create a focused prompt for a single category with Phase 1 context.
    This is the new category-based approach.

    Phase 2B v2: Includes anti-catch-all rules and category-specific hints.
    """
    # Format keywords with context
    keywords_with_context = []
    for _, row in keywords_df.iterrows():
        formatted = format_keyword_with_context(row)
        keywords_with_context.append(formatted)

    # Build category-specific prompt
    category_desc = CATEGORY_DESCRIPTIONS.get(category, "Miscellaneous trends")

    # Special instructions for licensed IP
    licensed_ip_instructions = ""
    if category == "licensed_ip_trends":
        licensed_ip_instructions = """
IMPORTANT FOR LICENSED IP:
- These keywords represent licensed properties we CANNOT produce
- For EACH trend, you MUST identify the adjacent producible opportunity
- Example: "Frozen party" -> adjacent_opportunity: "ice princess, winter wonderland, snowflake themes"
- Example: "Spider-man party" -> adjacent_opportunity: "generic superhero, comic book pop art"
- Example: "Bluey party" -> adjacent_opportunity: "blue dog, cartoon puppy, Australian animals"
"""

    # Get category-specific hints (Phase 2B v2)
    category_hints = CATEGORY_SPECIFIC_HINTS.get(category, "")

    prompt = f"""You are a trend analyst for a party supplies company. Group these pre-categorized keywords into actionable trends.

CATEGORY: {category}
DESCRIPTION: {category_desc}
{licensed_ip_instructions}
{THEME_DISCOVERY_RULES}
{ANTI_CATCHALL_RULES}
{f"CATEGORY-SPECIFIC GUIDANCE:{category_hints}" if category_hints else ""}

KEYWORDS WITH PHASE 1 CONTEXT ({len(keywords_with_context)} keywords):
Context format: keyword [theme_category, occasion, demographic, identifier: X, flags]

{chr(10).join([f"- {kw}" for kw in keywords_with_context])}

INSTRUCTIONS:
1. Group related keywords into named trends (e.g., "Disco Birthday", "Coquette Aesthetic")
2. Each trend should have 1-10 related keywords
   - Single-keyword trends are VALID if the keyword is HOT/RISING tier or ESTABLISHED_DEMAND
   - Example: "bourbon party decorations" (HOT) → Create "Bourbon Party" trend
   - Example: "strawberry party decorations" (ESTABLISHED_DEMAND: 31 variants) → Create "Strawberry Party" trend
   - Don't force clustering just to avoid single-keyword trends
3. All trends belong to the "{category}" category
4. Rate signal strength: "high" (many keywords, strong demand), "medium", or "low"
5. Keywords marked [LICENSED-IP] cannot be produced - set can_produce: false and provide adjacent_opportunity
6. Keywords marked [NEW] are emerging trends with no prior year data
7. Keywords marked [HOT] or [RISING] have strong trend signals - prioritize creating trends for these
8. Keywords marked [ESTABLISHED_DEMAND] represent themes with many search variants - create a trend even if single keyword
9. Use the Phase 1 context (theme, occasion, demographic, identifier) to group intelligently
10. Add brief notes explaining the trend opportunity
11. CRITICAL: Create SPECIFIC named trends only - NO catch-all groups (see rules above)

SINGLE-KEYWORD TREND EXAMPLES (valid when keyword has strong signal):
GOOD (create the trend):
- "bourbon party decorations" (HOT) → Create "Bourbon Party" trend
- "retirement party plates" (HOT) → Create "Retirement Party" trend
- "moon and stars party decorations" (RISING) → Create "Celestial Party" trend
- "strawberry party decorations" (ESTABLISHED_DEMAND: 31 variants) → Create "Strawberry Party" trend

BAD (don't create catch-alls):
- "party decorations" (any tier) → Too generic, skip
- "misc party stuff" → Not a real theme

TARGET: ~{AI_GROUPING_CONFIG['target_trends_per_category']} distinct trends for this category

OUTPUT FORMAT (JSON):
{{
  "trends": [
    {{
      "trend_name": "Disco Birthday",
      "keywords": ["disco birthday party", "disco ball birthday", "70s disco birthday"],
      "signal_strength": "high",
      "can_produce": true,
      "notes": "Strong theme for milestone 30th/40th birthdays, retro nostalgia"
    }},
    {{
      "trend_name": "Frozen Princess Party",
      "keywords": ["frozen birthday party", "elsa party decorations"],
      "signal_strength": "high",
      "can_produce": false,
      "adjacent_opportunity": "Ice princess, winter wonderland, snowflake themes",
      "notes": "High demand for Frozen - capture with non-licensed ice/winter princess alternatives"
    }}
  ],
  "uncategorized": ["keyword1", "keyword2"]
}}

Note: Put keywords that don't fit any specific trend in the "uncategorized" array rather than forcing them into a catch-all group.

Respond ONLY with valid JSON. Group ALL keywords provided into trends."""

    return prompt


def create_batch_prompt(keywords_batch: list, batch_num: int, total_batches: int) -> str:
    """Create the prompt for a batch of keywords (legacy random batching fallback)."""

    categories_desc = "\n".join([
        f"- {cat}: {CATEGORY_DESCRIPTIONS[cat]}"
        for cat in TREND_CATEGORIES
    ])

    prompt = f"""You are a trend analyst for a party supplies company. Analyze these Amazon keywords and group them into trend themes.

BATCH {batch_num}/{total_batches}

CATEGORIES (group keywords into these 9 categories):
{categories_desc}

KEYWORDS TO ANALYZE:
{chr(10).join([f"- {kw}" for kw in keywords_batch])}

INSTRUCTIONS:
1. Group related keywords into named trends (e.g., "Disco Birthday", "Coquette Aesthetic", "Safari Party")
2. Each trend should have 2-10 related keywords
3. Assign each trend to ONE of the 9 categories above
4. Rate signal strength: "high" (many keywords, strong demand), "medium", or "low"
5. For licensed_ip_trends, set can_produce: false BUT identify the adjacent producible theme in notes
   - Example: "Frozen party" -> notes: "Adjacent opportunity: ice princess, winter wonderland, snowflake themes"
   - Example: "Paw Patrol party" -> notes: "Adjacent opportunity: puppy party, dog theme, paw prints"
   - Example: "Spider-man party" -> notes: "Adjacent opportunity: generic superhero, comic book pop art"
6. Add brief notes explaining the trend opportunity (for non-licensed, explain why it's trending)

OUTPUT FORMAT (JSON):
{{
  "trends": [
    {{
      "trend_name": "Disco Birthday",
      "category": "birthday_trends",
      "keywords": ["disco birthday party", "disco ball birthday", "70s disco birthday"],
      "signal_strength": "high",
      "can_produce": true,
      "notes": "Strong theme for milestone 30th/40th birthdays, retro nostalgia"
    }},
    {{
      "trend_name": "Frozen Princess Party",
      "category": "licensed_ip_trends",
      "keywords": ["frozen birthday party", "elsa party decorations"],
      "signal_strength": "high",
      "can_produce": false,
      "adjacent_opportunity": "Ice princess, winter wonderland, snowflake themes",
      "notes": "High demand for Frozen - capture with non-licensed ice/winter princess alternatives"
    }}
  ]
}}

Respond ONLY with valid JSON. Group ALL keywords provided."""

    return prompt


def call_gpt4o(client: OpenAI, prompt: str, temperature: float = 0.3, model: str = None, max_retries: int = 3) -> dict:
    """Call GPT API and return parsed JSON response. Retries on failure."""
    model_to_use = model or AI_GROUPING_CONFIG['model']

    # GPT-5 series models don't support temperature parameter
    use_temperature = not model_to_use.startswith("gpt-5")

    for attempt in range(max_retries):
        try:
            kwargs = {
                "model": model_to_use,
                "messages": [
                    {"role": "system", "content": "You are a trend analyst. Respond only with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                "response_format": {"type": "json_object"}
            }
            if use_temperature:
                kwargs["temperature"] = temperature

            response = client.chat.completions.create(**kwargs)

            content = response.choices[0].message.content
            return json.loads(content)

        except Exception as e:
            if attempt < max_retries - 1:
                print(f"  Retry {attempt + 1}/{max_retries} after error: {e}")
                import time
                time.sleep(2)  # Brief pause before retry
            else:
                print(f"Error calling {model_to_use} after {max_retries} attempts: {e}")
                return {"trends": []}


def batch_keywords(keywords: list, batch_size: int) -> list:
    """Split keywords into batches."""
    batches = []
    for i in range(0, len(keywords), batch_size):
        batches.append(keywords[i:i + batch_size])
    return batches


def merge_batch_results(batch_results: list) -> dict:
    """Merge results from multiple batches by category."""
    merged = {cat: [] for cat in TREND_CATEGORIES}

    for result in batch_results:
        if 'trends' not in result:
            continue

        for trend in result['trends']:
            category = trend.get('category', 'other_misc_trends')
            # Validate category
            if category not in TREND_CATEGORIES:
                category = 'other_misc_trends'

            merged[category].append(trend)

    return merged


def consolidate_similar_trends(trends_by_category: dict, client: OpenAI) -> dict:
    """Use AI to consolidate similar trends within each category."""
    print("\nConsolidating similar trends...")

    consolidated = {}
    target_per_category = AI_GROUPING_CONFIG['target_trends_per_category']

    for category, trends in trends_by_category.items():
        if len(trends) == 0:
            consolidated[category] = []
            continue

        if len(trends) <= target_per_category:
            # No consolidation needed
            consolidated[category] = trends
            print(f"  {category}: {len(trends)} trends (no consolidation needed)")
            continue

        # Need to consolidate
        print(f"  {category}: {len(trends)} trends -> consolidating to ~{target_per_category}...")

        # Create consolidation prompt
        trends_json = json.dumps(trends, indent=2)
        prompt = f"""You are a trend analyst. Consolidate these {len(trends)} trends into approximately {target_per_category} distinct trends.

CATEGORY: {category}
DESCRIPTION: {CATEGORY_DESCRIPTIONS[category]}

{ANTI_CATCHALL_RULES}

CURRENT TRENDS:
{trends_json}

INSTRUCTIONS:
1. Merge similar/overlapping trends into single consolidated trends
2. Combine keyword lists from merged trends
3. Keep the strongest signal_strength from merged trends
4. Preserve can_produce flags (if any source is false, result is false)
5. Combine notes from merged trends
6. Target approximately {target_per_category} final trends
7. CRITICAL: Do NOT create catch-all groups - keep trends specific and distinct

OUTPUT FORMAT (JSON):
{{
  "consolidated_trends": [
    {{
      "trend_name": "Merged Trend Name",
      "keywords": ["kw1", "kw2", ...],
      "signal_strength": "high",
      "can_produce": true,
      "notes": "Combined notes..."
    }}
  ]
}}

Respond ONLY with valid JSON."""

        result = call_gpt4o(client, prompt, temperature=0.2)
        consolidated[category] = result.get('consolidated_trends', trends[:target_per_category])

    return consolidated


def derive_trend_name_from_keyword(keyword: str) -> str:
    """
    Derive a trend name from a keyword when no identifier is available.

    Removes common party suffixes and extracts the thematic core.
    Example: "engagement party supplies" -> "Engagement Party"
    """
    kw_lower = keyword.lower()

    # Common suffixes to remove
    suffixes_to_remove = [
        ' party supplies',
        ' party decorations',
        ' party favors',
        ' decorations',
        ' supplies',
        ' favors',
        ' accessories',
        ' tableware',
        ' plates',
        ' cups',
        ' napkins',
        ' banner',
        ' balloons',
    ]

    cleaned = kw_lower
    for suffix in suffixes_to_remove:
        if cleaned.endswith(suffix):
            cleaned = cleaned[:-len(suffix)]
            break

    # If we removed too much (empty or just "party"), use first significant words
    if not cleaned.strip() or cleaned.strip() == 'party':
        words = kw_lower.split()
        # Take first 2-3 words, excluding common terms
        common_terms = {'party', 'decorations', 'supplies', 'favors', 'for', 'the', 'a', 'an'}
        significant_words = [w for w in words if w not in common_terms][:3]
        if significant_words:
            cleaned = ' '.join(significant_words)
        else:
            cleaned = keyword  # Fallback to original

    # Title case and ensure "Party" suffix
    trend_name = cleaned.strip().title()
    if 'party' not in trend_name.lower():
        trend_name = f"{trend_name} Party"

    return trend_name


def is_product_search_not_theme(trend_name: str) -> bool:
    """
    Check if a trend name is actually a product search, not a real theme.
    Returns True if it should be REJECTED (is a product search, not a theme).

    Phase 2B v5: Concept-driven theme validation.
    A theme should have a cohesive visual identity that a designer could create a mood board for.
    Product searches are just people looking for items - they don't represent a visual concept.
    """
    name_lower = trend_name.lower().strip()

    # Generic occasion + product patterns (these are product searches, NOT themes)
    product_patterns = [
        # [Occasion] + [Generic Product] - includes gifts/gift
        r'^(birthday|bachelorette|bridal|wedding|baby\s*shower|graduation|retirement|engagement)\s+(party\s+)?(supplies|decorations|favors?|plates|cups|napkins|sashes|hats|banners|balloons|tableware|centerpieces|invitations|accessories|essentials|novelty\s*items?|games|stuff|items|gifts?)$',
        # Bridal/wedding specific product searches (with optional modifiers like "matching")
        # Note: "pjs sets" needs to be explicit since it's two words
        r'^(matching\s+)?(bridal|wedding)\s+(party\s+)?(hangers|robes|pajamas?|pjs?\s*sets?|pj\s*sets?|totes?|tote\s*bags?|bags|gifts?|slippers|tanks|shirts)$',
        # Generic party products
        r'^party\s+(supplies|decorations|favors|essentials|accessories|tableware)$',
        # Generic occasion alone (not a theme)
        r'^(bachelorette|bridal|birthday|wedding|baby\s*shower|graduation)\s+party$',
        r'^(bachelorette|bridal)\s+shower$',
        # Generic product categories
        r'^(party|celebration|event)\s+(kit|set|pack|bundle)$',
        # Functional items (not themes)
        r'^(serving|cake|dessert)\s+(trays|stands|plates|bowls)$',
        r'^(table|chair)\s+(covers|cloths|runners)$',
        # Reversed word order: [product] for [occasion]
        r'^(sashes|hangers|robes|pajamas?|pjs?|totes?|bags|gifts?|slippers|favors?|banners|games)\s+(for\s+)?(bachelorette|bridal|wedding|birthday|bachelor)\s*(party)?$',
        # Products with generic modifiers
        r'^(fun|matching|cute|custom)\s+(bachelorette|bridal|wedding|birthday)\s+(party\s+)?(stuff|items|things|accessories|gifts?)$',
        # [Occasion] + gifts for [recipient]
        r'^(engagement|bachelorette|bridal|wedding|birthday|bachelor)\s+(party\s+)?gifts?\s+(for\s+)?(couples?|bride|groom|guests?|her|him|women|men)$',
    ]

    for pattern in product_patterns:
        if re.match(pattern, name_lower):
            return True

    # Also reject if the trend name is JUST a product word
    pure_product_words = {
        'decorations', 'supplies', 'favors', 'plates', 'cups', 'napkins',
        'banners', 'balloons', 'tableware', 'centerpieces', 'confetti',
        'streamers', 'invitations', 'accessories', 'essentials'
    }
    if name_lower in pure_product_words:
        return True

    return False


def filter_product_searches_from_trends(trends: list) -> tuple:
    """
    Filter out product searches from a list of trends.
    Returns (valid_trends, rejected_count).

    Phase 2B v5: Post-AI validation to ensure only real themes pass through.
    """
    valid_trends = []
    rejected_count = 0

    for trend in trends:
        trend_name = trend.get('trend_name', '')
        if is_product_search_not_theme(trend_name):
            rejected_count += 1
            # Could optionally log rejected trends for debugging
        else:
            valid_trends.append(trend)

    return valid_trends, rejected_count


def promote_uncategorized_singles(result: dict, keywords_df: pd.DataFrame) -> dict:
    """
    Promote high-scoring uncategorized keywords to their own trends.

    After AI grouping, this checks the "uncategorized" array for high-scoring
    keywords and auto-creates trends for them.

    Phase 2B v4 (Enhanced):
    - Always promotes HOT tier keywords (regardless of identifier)
    - Promotes RISING tier with score >= 65
    - Derives trend name from keyword if no identifier available
    - Adds score-based fallback for high-value keywords

    This ensures single high-value keywords don't get lost in uncategorized.
    """
    uncategorized = result.get('uncategorized', [])
    if not uncategorized:
        return result

    new_trends = []
    remaining_uncategorized = []
    promoted_count = 0

    # Thresholds for score-based promotion
    SCORE_THRESHOLD_HOT = 75      # HOT tier threshold (always promote)
    SCORE_THRESHOLD_RISING = 65   # RISING tier minimum score for promotion without identifier

    for kw in uncategorized:
        # Find this keyword in the DataFrame
        row = keywords_df[keywords_df['keyword'] == kw]
        if row.empty:
            remaining_uncategorized.append(kw)
            continue

        row = row.iloc[0]
        tier = row.get('trend_tier', 'STABLE')
        identifier = row.get('identifier', '')
        qualified_tracks = str(row.get('qualified_tracks', ''))
        variant_count = row.get('variant_count')
        score = row.get('trend_score', 0)

        # Ensure score is numeric
        try:
            score = float(score) if pd.notna(score) else 0
        except (ValueError, TypeError):
            score = 0

        # Check conditions
        is_hot = tier == 'HOT'
        is_rising = tier == 'RISING'
        is_established_demand = 'ESTABLISHED_DEMAND' in qualified_tracks

        # Check if identifier is valid (not empty, not NaN)
        has_valid_identifier = identifier and pd.notna(identifier) and str(identifier).strip()

        # Determine if this keyword should be promoted
        # Priority 1: ALL HOT tier keywords (these should never be lost)
        # Priority 2: RISING with valid identifier
        # Priority 3: RISING with high score (>= 65) even without identifier
        # Priority 4: ESTABLISHED_DEMAND with valid identifier
        # Priority 5: Any keyword with score >= 70 (fallback for high-value keywords)

        should_promote = False
        promotion_reason = ""

        if is_hot:
            # HOT tier: ALWAYS promote (main bug fix)
            should_promote = True
            promotion_reason = f"HOT tier (score: {score:.1f})"
        elif is_rising and has_valid_identifier:
            # RISING with identifier: promote
            should_promote = True
            promotion_reason = f"RISING tier with identifier"
        elif is_rising and score >= SCORE_THRESHOLD_RISING:
            # RISING with high score: promote even without identifier
            should_promote = True
            promotion_reason = f"RISING tier with high score ({score:.1f})"
        elif is_established_demand and has_valid_identifier:
            # ESTABLISHED_DEMAND with identifier: promote
            should_promote = True
            promotion_reason = "ESTABLISHED_DEMAND"
        elif score >= 70:
            # Score-based fallback: high-scoring keywords shouldn't be lost
            should_promote = True
            promotion_reason = f"High score fallback ({score:.1f})"

        if should_promote:
            # Determine trend name
            if has_valid_identifier:
                identifier_str = str(identifier).strip()
                identifier_clean = identifier_str.title()
                if 'party' in identifier_str.lower():
                    trend_name = identifier_clean
                else:
                    trend_name = f"{identifier_clean} Party"
            else:
                # Derive trend name from keyword itself
                trend_name = derive_trend_name_from_keyword(kw)

            # Determine signal strength
            if is_hot:
                signal = "high"
            elif is_rising:
                signal = "medium"
            elif is_established_demand and pd.notna(variant_count) and variant_count >= 10:
                signal = "high"
            elif score >= 70:
                signal = "medium"
            else:
                signal = "medium"

            # Build notes
            notes_parts = [f"Auto-promoted: {promotion_reason}"]
            if tier in ['HOT', 'RISING']:
                notes_parts.append(f"{tier} tier keyword")
            if is_established_demand and pd.notna(variant_count):
                notes_parts.append(f"Represents {int(variant_count)} search variants")
            if not has_valid_identifier:
                notes_parts.append("Trend name derived from keyword")
            notes = ". ".join(notes_parts)

            new_trends.append({
                "trend_name": trend_name,
                "keywords": [kw],
                "signal_strength": signal,
                "can_produce": True,
                "notes": notes
            })
            promoted_count += 1
        else:
            remaining_uncategorized.append(kw)

    if promoted_count > 0:
        print(f"    Promoted {promoted_count} uncategorized keywords to their own trends")

    # Update result
    result['trends'] = result.get('trends', []) + new_trends
    result['uncategorized'] = remaining_uncategorized

    return result


def run_quality_review_pass(trends_by_category: dict, client: OpenAI) -> dict:
    """
    AI-powered quality review of all trends across categories.
    Fixes: duplicates, missed licensed IP, catch-alls, misclassifications.

    Phase 2B v3: Cross-category review pass to catch issues AI missed initially.
    """
    print("\n" + "="*80)
    print("QUALITY REVIEW PASS (Phase 2B v3)")
    print("="*80)

    # Collect all trends with their categories for review
    all_trends_for_review = []
    for category, trends in trends_by_category.items():
        for trend in trends:
            all_trends_for_review.append({
                "category": category,
                "trend_name": trend.get("trend_name", "Unknown"),
                "keywords": trend.get("keywords", []),
                "signal_strength": trend.get("signal_strength", "medium"),
                "can_produce": trend.get("can_produce", True),
                "notes": trend.get("notes", ""),
                "adjacent_opportunity": trend.get("adjacent_opportunity", ""),
            })

    print(f"Reviewing {len(all_trends_for_review)} trends across {len(trends_by_category)} categories...")

    # Build the review prompt
    review_prompt = f"""You are reviewing trend groupings for quality issues. Analyze ALL trends across ALL categories.

CURRENT TRENDS ({len(all_trends_for_review)} total):
{json.dumps(all_trends_for_review, indent=2)}

TASKS - Find and fix these issues:

**CRITICAL: PRESERVE ALL KEYWORDS** - Never delete keywords entirely. When fixing duplicates,
MOVE keywords to the correct trend, don't remove them from the output.

1. DUPLICATE DETECTION (FIX BY MOVING, NOT DELETING)

   A. DUPLICATE KEYWORDS: If a keyword appears in multiple trends:
      - MOVE it to the single most relevant trend (keep it there)
      - Remove it from other trends (but it must still exist in ONE trend)
      - NEVER delete a keyword entirely - every input keyword must appear in output

   B. DUPLICATE TREND NAMES: If the same trend name appears in multiple categories:
      - MERGE all keywords from duplicates into ONE copy in the most appropriate category
      - Remove the empty duplicate trends
      - Example: "Baseball Party" in both emerging_new_trends and other_misc_trends
        → MERGE all keywords into other_misc_trends copy, remove the empty one from emerging_new_trends

   IMPORTANT: The output must have ZERO duplicate trend names, but ALL keywords must be preserved!

2. LICENSED IP DETECTION (use your knowledge - do NOT rely on hardcoded lists)
   Move to licensed_ip_trends if the trend references:
   - TV shows (reality shows like Survivor, Love Island; scripted; kids shows; streaming)
   - Movies and film franchises (Happy Gilmore, etc.)
   - Commercial brands, restaurants, products (Taco Bell, Squishmallow, etc.)
   - Video games and gaming franchises
   - YouTube channels and online creators (Gracie's Corner, etc.)
   - Music artists when using their name/tour/album (Eras Tour, etc.)
   - Sports teams (NFL, NBA, specific team names)

   Examples you should catch:
   - "Survivor party" → Survivor is a CBS reality TV show
   - "Taco Bell party" → Taco Bell is a restaurant brand
   - "Happy Gilmore party" → Happy Gilmore is a movie
   - "Gracie's Corner" → YouTube kids channel
   - "Squishmallow party" → Squishmallow is a licensed toy brand
   - "Love Island party" → Love Island is a reality TV show
   - "Eras Tour" → Taylor Swift's concert tour

3. CATCH-ALL DETECTION - Split these into specific trends:
   Flag and split trends that lump unrelated themes:
   - Multiple distinct cultures in one trend (Hawaiian/Luau ≠ Mexican/Fiesta ≠ Western/Cowboy ≠ Nautical)
   - Multiple distinct sports in one trend (Soccer ≠ Baseball ≠ Football ≠ Basketball)
   - Generic names like "Cultural Celebration", "Sports Party", "Cultural Fiesta"

   REQUIRED SPLITS:
   - Cultural themes → Luau/Hawaiian, Fiesta/Mexican, Western/Cowboy, Nautical each separate
   - Sports themes → Soccer, Baseball, Football, Basketball, Volleyball each separate

4. MISCLASSIFICATION DETECTION
   - Age-specific themes in wrong category (Sweet 16 should be birthday_trends, not kids)
   - Kids themes (1st birthday, Wild One) should be in kids_party_trends
   - Licensed IP not in licensed_ip_trends should be moved

OUTPUT FORMAT (JSON):
{{
  "issues_found": [
    {{
      "type": "duplicate_keyword|duplicate_trend_name|missed_licensed_ip|catch_all|misclassification",
      "description": "Brief description of the issue",
      "affected_trends": ["trend names"],
      "affected_categories": ["category names"]
    }}
  ],
  "corrected_trends": {{
    "birthday_trends": [...],
    "bachelorette_bridal_trends": [...],
    "emerging_new_trends": [...],
    "kids_party_trends": [...],
    "general_party_trends": [...],
    "licensed_ip_trends": [...],
    "color_story_trends": [...],
    "aesthetic_motif_trends": [...],
    "other_misc_trends": [...]
  }}
}}

IMPORTANT:
- Return the COMPLETE corrected_trends object with ALL categories, even if no changes
- For licensed IP, set can_produce: false and add adjacent_opportunity
- When splitting catch-alls, create NEW specific trends with the split keywords
- Ensure every trend has: trend_name, keywords, signal_strength, can_produce, notes

CRITICAL VALIDATION - Your output MUST pass these checks:
1. ZERO duplicate trend names across categories (each trend name appears in exactly ONE category)
2. ZERO duplicate keywords across trends (each keyword appears in exactly ONE trend)
3. ZERO catch-all names like "Party Essentials", "Themed Party", "Cultural Fiesta", "Sports Party"
4. **KEYWORD PRESERVATION**: Total keywords in output must EQUAL total keywords in input
   - Count all keywords in input trends
   - Count all keywords in output trends
   - These numbers MUST match - do not lose any keywords!

When fixing duplicates, MOVE keywords to the correct place - never delete them entirely.
If a keyword doesn't fit any trend, create a new specific trend for it (using its theme/identifier).

Respond ONLY with valid JSON."""

    # Call AI for review (use review_model for better accuracy)
    review_model = AI_GROUPING_CONFIG.get('review_model', AI_GROUPING_CONFIG['model'])
    print(f"Running AI quality review with {review_model}...")
    result = call_gpt4o(client, review_prompt, temperature=0.2, model=review_model)

    # Report issues found
    issues = result.get("issues_found", [])
    if issues:
        print(f"\nIssues detected: {len(issues)}")
        for issue in issues:
            issue_type = issue.get("type", "unknown")
            desc = issue.get("description", "")
            print(f"  - [{issue_type}] {desc}")
    else:
        print("\nNo issues detected.")

    # Return corrected trends or original if no corrections
    corrected = result.get("corrected_trends", {})
    if corrected:
        # Validate we have all categories
        for category in TREND_CATEGORIES:
            if category not in corrected:
                corrected[category] = trends_by_category.get(category, [])

        # Validate keyword preservation
        def count_keywords(trends_dict):
            keywords = set()
            for cat, trends in trends_dict.items():
                for t in trends:
                    for kw in t.get('keywords', []):
                        keywords.add(kw.lower())
            return keywords

        original_keywords = count_keywords(trends_by_category)
        corrected_keywords = count_keywords(corrected)

        lost_keywords = original_keywords - corrected_keywords
        gained_keywords = corrected_keywords - original_keywords

        print(f"\nKeyword preservation check:")
        print(f"  Before review: {len(original_keywords)} unique keywords")
        print(f"  After review: {len(corrected_keywords)} unique keywords")

        if lost_keywords:
            print(f"  WARNING: {len(lost_keywords)} keywords were LOST during review!")
            # Add lost keywords back by creating trends for them
            print(f"  Recovering lost keywords...")
            recovered_count = 0
            for kw in lost_keywords:
                # Find the original trend this keyword belonged to
                original_cat = None
                original_trend_name = None
                for cat, trends in trends_by_category.items():
                    for t in trends:
                        if kw.lower() in [k.lower() for k in t.get('keywords', [])]:
                            original_cat = cat
                            original_trend_name = t.get('trend_name', 'Unknown')
                            break
                    if original_cat:
                        break

                if original_cat and original_cat in corrected:
                    # Find if a similar trend exists in corrected, add keyword there
                    added = False
                    for t in corrected[original_cat]:
                        if t.get('trend_name', '').lower() == original_trend_name.lower():
                            t['keywords'].append(kw)
                            added = True
                            recovered_count += 1
                            break

                    # If not, create a new trend for this keyword
                    if not added:
                        # Extract identifier from keyword for trend name
                        words = kw.replace(' party ', ' ').replace(' decorations', '').replace(' favors', '').split()
                        trend_name = ' '.join(words[:2]).title() + ' Party' if len(words) >= 2 else words[0].title() + ' Party'
                        corrected[original_cat].append({
                            'trend_name': trend_name,
                            'keywords': [kw],
                            'signal_strength': 'medium',
                            'can_produce': True,
                            'notes': 'Recovered from quality review keyword loss'
                        })
                        recovered_count += 1

            print(f"  Recovered {recovered_count} keywords")

        if gained_keywords:
            print(f"  Note: {len(gained_keywords)} new keywords appeared (likely from splits)")

        print(f"\nReview pass complete. Returning corrected trends.")
        return corrected
    else:
        print("\nNo corrections made. Returning original trends.")
        return trends_by_category


def summarize_trends_for_expansion(trends_by_category: dict) -> str:
    """Summarize current trends for the pattern expansion AI pass."""
    summary_lines = []
    for category, trends in trends_by_category.items():
        if trends:
            trend_names = [t.get('trend_name', 'Unknown') for t in trends[:15]]  # Top 15 per category
            summary_lines.append(f"{category}: {', '.join(trend_names)}")
    return "\n".join(summary_lines)


def run_pattern_expansion_pass(trends_by_category: dict, raw_data: pd.DataFrame, client: OpenAI) -> dict:
    """
    AI identifies patterns in trends and suggests related themes to investigate in raw data.

    Phase 3: Pattern expansion to catch related themes like milestone birthdays.

    Example flow:
    1. AI sees "50th Birthday" made it to trends
    2. AI recognizes this is a milestone birthday pattern
    3. AI asks: "Do 30th, 40th, 60th, 70th birthday keywords exist in raw data?"
    4. System searches raw data and returns: "Yes - found 2 keywords for 70th, etc."
    5. AI recommends adding those themes
    """
    print("\n" + "="*80)
    print("PATTERN EXPANSION PASS (Phase 3)")
    print("="*80)

    # Summarize current trends for AI
    trend_summary = summarize_trends_for_expansion(trends_by_category)

    # Get unique keywords from raw data (sample for performance)
    raw_keywords = raw_data['keyword'].dropna().unique().tolist()
    # Create a sample of identifiers/themes from raw keywords
    raw_sample = raw_keywords[:500] if len(raw_keywords) > 500 else raw_keywords

    prompt = f"""You are reviewing trend groupings to identify PATTERNS that suggest related themes exist.

CURRENT TRENDS (summary):
{trend_summary}

SAMPLE OF RAW KEYWORDS AVAILABLE ({len(raw_sample)} shown, {len(raw_keywords)} total):
{chr(10).join([f"- {kw}" for kw in raw_sample[:200]])}

TASK:
1. Identify patterns in the current trends (e.g., "milestone birthdays", "era themes", "drink themes")
2. For each pattern, suggest related themes that SHOULD exist but might be missing
3. Check if those themes appear in the raw keywords sample

Example patterns to look for:
- Milestone birthdays: If 50th exists, check for 30th, 40th, 60th, 70th
- Era themes: If Disco exists, check for 70s, 80s, 90s, Y2K
- Drink themes: If Margarita exists, check for Martini, Wine, Champagne, Bourbon
- Seasonal themes: If Fall exists, check for Winter, Spring, Summer
- Animal themes: If Safari exists, check for Jungle, Zoo, Dinosaur
- Fantasy themes: If Unicorn exists, check for Mermaid, Fairy, Princess

OUTPUT (JSON):
{{
  "patterns_found": [
    {{
      "pattern_name": "Milestone Birthdays",
      "existing_trends": ["50th Birthday"],
      "suggested_additions": ["30th birthday", "40th birthday", "70th birthday"],
      "found_in_raw_data": ["70th birthday party decorations", "30th birthday party supplies"]
    }}
  ],
  "new_trends_to_add": [
    {{
      "trend_name": "70th Birthday Milestone",
      "category": "birthday_trends",
      "keywords": ["70th birthday party decorations"],
      "signal_strength": "medium",
      "can_produce": true,
      "notes": "Pattern expansion: milestone birthday found in raw data"
    }}
  ]
}}

IMPORTANT:
- Only suggest additions that you can verify exist in the raw keywords sample
- Don't suggest licensed IP (Disney, Marvel, etc.)
- Focus on producible party themes
- If no patterns found, return empty arrays

Respond ONLY with valid JSON."""

    print("Analyzing patterns and searching for related themes...")

    # Call AI for pattern expansion
    review_model = AI_GROUPING_CONFIG.get('review_model', AI_GROUPING_CONFIG['model'])
    result = call_gpt4o(client, prompt, temperature=0.3, model=review_model)

    # Report patterns found
    patterns = result.get("patterns_found", [])
    if patterns:
        print(f"\nPatterns identified: {len(patterns)}")
        for pattern in patterns:
            pattern_name = pattern.get("pattern_name", "Unknown")
            existing = pattern.get("existing_trends", [])
            found = pattern.get("found_in_raw_data", [])
            print(f"  - {pattern_name}: {len(found)} related themes found in raw data")
    else:
        print("\nNo expansion patterns identified.")

    # Add new trends from pattern expansion
    new_trends = result.get("new_trends_to_add", [])
    if new_trends:
        print(f"\nAdding {len(new_trends)} trends from pattern expansion:")
        for trend in new_trends:
            category = trend.get("category", "other_misc_trends")
            trend_name = trend.get("trend_name", "Unknown")
            print(f"  - {trend_name} -> {category}")

            # Validate category
            if category not in TREND_CATEGORIES:
                category = "other_misc_trends"

            # Add to appropriate category
            if category not in trends_by_category:
                trends_by_category[category] = []

            # Only add if trend name doesn't already exist
            existing_names = [t.get('trend_name', '').lower() for t in trends_by_category[category]]
            if trend_name.lower() not in existing_names:
                trends_by_category[category].append({
                    "trend_name": trend_name,
                    "keywords": trend.get("keywords", []),
                    "signal_strength": trend.get("signal_strength", "medium"),
                    "can_produce": trend.get("can_produce", True),
                    "notes": trend.get("notes", "Added via pattern expansion")
                })
    else:
        print("\nNo new trends to add from pattern expansion.")

    return trends_by_category


def extract_theme_from_keyword(keyword: str) -> str:
    """
    Extract theme name from keyword pattern '[theme] party [product]'.
    Returns theme string or empty string if no valid theme found.

    Examples:
        "ballerina party decorations" -> "ballerina"
        "medieval party supplies" -> "medieval"
        "space theme party decorations" -> "space theme"
        "birthday party decorations" -> "" (generic)
    """
    keyword_lower = keyword.lower()

    # Must contain 'party'
    if 'party' not in keyword_lower:
        return ''

    # Generic terms that aren't real themes
    GENERIC_TERMS = {
        'birthday', 'bday', 'kids', 'kid', 'adult', 'baby', 'themed', 'theme',
        'generic', 'the', 'a', 'an', 'my', 'our', 'your', 'for', 'with',
        'decorations', 'supplies', 'favors', 'plates', 'cups', 'napkins',
        'tableware', 'balloons', 'banner', 'banners', 'decor', 'stuff',
        'items', 'things', 'pack', 'set', 'kit', 'bulk',
        # Additional filters for noise
        'and', 'or', 'at', 'to', 'of', 'in', 'on', 'el', 'la', 'de',
        'pc', 'pcs', 'piece', 'pieces', 'count'
    }

    # Split on 'party' and take the part before
    parts = keyword_lower.split('party')
    if not parts[0].strip():
        return ''

    # Get words before 'party'
    words_before = parts[0].strip().split()

    # Filter out generic terms, numbers (pack quantities), and short words
    theme_words = []
    for w in words_before:
        # Skip generic terms
        if w in GENERIC_TERMS:
            continue
        # Skip pure numbers (like "24" from "24 pack party favors")
        if w.isdigit():
            continue
        # Skip very short words (likely noise)
        if len(w) < 2:
            continue
        theme_words.append(w)

    if theme_words:
        return ' '.join(theme_words)
    return ''


def run_final_coverage_rescue(trends_by_category: dict, pool_df: pd.DataFrame,
                               scored_df: pd.DataFrame = None) -> dict:
    """
    Final pass to rescue high-value pool keywords that weren't captured in any trend.

    Phase 2B v4: Compares pool keywords against captured keywords and creates
    trends for any high-value keywords that were lost during processing:
    - HOT tier (always)
    - RISING with identifier (always)
    - RISING with score >= 65
    - Any tier with score >= 70
    - WATCHING with BRAND_RELEVANT flag and score >= 55
    - WATCHING with ESTABLISHED_DEMAND flag and variant_count >= 5

    Phase 2B v5: Also scans full scored data for themed WATCHING keywords
    that didn't make it into the pool (dynamic theme extraction).

    This runs after all AI passes to ensure coverage targets are met.
    """
    print("\n" + "="*80)
    print("FINAL COVERAGE RESCUE PASS (Phase 2B v4)")
    print("="*80)

    # Collect all keywords currently in trends
    captured_keywords = set()
    for category, trends in trends_by_category.items():
        for trend in trends:
            for kw in trend.get('keywords', []):
                captured_keywords.add(kw.lower())

    # Find pool keywords that weren't captured
    pool_keywords = set(pool_df['keyword'].str.lower())
    lost_keywords = pool_keywords - captured_keywords

    print(f"Pool keywords: {len(pool_keywords)}")
    print(f"Captured keywords: {len(captured_keywords)}")
    print(f"Lost keywords: {len(lost_keywords)}")

    if not lost_keywords:
        print("No lost keywords to rescue!")
        return trends_by_category

    # Thresholds for rescue
    RESCUE_SCORE_THRESHOLD = 65  # Rescue keywords with score >= 65

    # Analyze lost keywords and determine which to rescue
    rescued_count = 0
    rescued_by_reason = {'HOT': 0, 'RISING': 0, 'HIGH_SCORE': 0, 'WATCHING_BRAND': 0, 'WATCHING_DEMAND': 0, 'WATCHING_THEME': 0}

    for kw in lost_keywords:
        # Find this keyword in pool
        row = pool_df[pool_df['keyword'].str.lower() == kw]
        if row.empty:
            continue

        row = row.iloc[0]
        tier = row.get('trend_tier', 'STABLE')
        score = row.get('trend_score', 0)
        category = row.get('primary_trend_category', 'other_misc_trends')
        identifier = row.get('identifier', '')

        # Extract qualified tracks for BRAND_RELEVANT check
        qualified_tracks = str(row.get('qualified_tracks', ''))
        is_brand_relevant = 'BRAND_RELEVANT' in qualified_tracks
        is_established_demand = 'ESTABLISHED_DEMAND' in qualified_tracks

        # Ensure score is numeric
        try:
            score = float(score) if pd.notna(score) else 0
        except (ValueError, TypeError):
            score = 0

        # Check if identifier is valid
        has_valid_identifier = identifier and pd.notna(identifier) and str(identifier).strip()

        # Determine if this keyword should be rescued
        should_rescue = False
        rescue_reason = ""

        if tier == 'HOT':
            should_rescue = True
            rescue_reason = f"HOT tier (score: {score:.1f})"
            rescued_by_reason['HOT'] += 1
        elif tier == 'RISING' and has_valid_identifier:
            # RISING with identifier should always be rescued
            should_rescue = True
            rescue_reason = f"RISING tier with identifier"
            rescued_by_reason['RISING'] += 1
        elif tier == 'RISING' and score >= RESCUE_SCORE_THRESHOLD:
            should_rescue = True
            rescue_reason = f"RISING tier (score: {score:.1f})"
            rescued_by_reason['RISING'] += 1
        elif score >= 70:
            should_rescue = True
            rescue_reason = f"High score ({score:.1f})"
            rescued_by_reason['HIGH_SCORE'] += 1
        elif tier == 'WATCHING' and is_brand_relevant and score >= 55:
            should_rescue = True
            rescue_reason = f"WATCHING tier with BRAND_RELEVANT (score: {score:.1f})"
            rescued_by_reason['WATCHING_BRAND'] += 1
        elif tier == 'WATCHING' and is_established_demand:
            variant_count = row.get('variant_count', 0)
            if pd.notna(variant_count) and variant_count >= 5:
                should_rescue = True
                rescue_reason = f"WATCHING tier with ESTABLISHED_DEMAND ({int(variant_count)} variants)"
                rescued_by_reason['WATCHING_DEMAND'] += 1

        if should_rescue:
            # Determine trend name
            has_valid_identifier = identifier and pd.notna(identifier) and str(identifier).strip()
            if has_valid_identifier:
                identifier_str = str(identifier).strip()
                identifier_clean = identifier_str.title()
                if 'party' in identifier_str.lower():
                    trend_name = identifier_clean
                else:
                    trend_name = f"{identifier_clean} Party"
            else:
                trend_name = derive_trend_name_from_keyword(row['keyword'])

            # Validate category
            if category not in TREND_CATEGORIES:
                category = 'other_misc_trends'

            # Ensure category exists in trends_by_category
            if category not in trends_by_category:
                trends_by_category[category] = []

            # Check if this trend name already exists (avoid duplicates)
            existing_trend_names = [t.get('trend_name', '').lower() for t in trends_by_category[category]]
            if trend_name.lower() in existing_trend_names:
                # Add keyword to existing trend
                for t in trends_by_category[category]:
                    if t.get('trend_name', '').lower() == trend_name.lower():
                        if row['keyword'] not in t['keywords']:
                            t['keywords'].append(row['keyword'])
                        break
            else:
                # Create new trend
                signal = "high" if tier == 'HOT' else "medium"
                trends_by_category[category].append({
                    "trend_name": trend_name,
                    "keywords": [row['keyword']],
                    "signal_strength": signal,
                    "can_produce": True,
                    "notes": f"Rescued in final pass: {rescue_reason}"
                })

            rescued_count += 1

    # =========================================================================
    # PHASE 2: Rescue themed keywords from full scored data (not just pool)
    # =========================================================================
    # Many legitimate themes (ballerina, medieval, space) are in scored data
    # with decent scores but didn't make it to pool because they lack
    # Phase 1 categorization or don't match hardcoded motif lists.
    new_captured = set(captured_keywords)

    if scored_df is not None:
        print("\n--- Phase 2: Scanning full scored data for themed keywords ---")
        theme_rescue_count = 0

        for _, row in scored_df.iterrows():
            kw = row['keyword'].lower()

            # Skip if already captured
            if kw in captured_keywords or kw in new_captured:
                continue

            tier = row.get('trend_tier', 'STABLE')
            score = row.get('trend_score', 0)

            # Ensure score is numeric
            try:
                score = float(score) if pd.notna(score) else 0
            except (ValueError, TypeError):
                score = 0

            # Only consider WATCHING tier with decent score
            if tier not in ['WATCHING', 'RISING'] or score < 55:
                continue

            # Extract theme from keyword
            extracted_theme = extract_theme_from_keyword(row['keyword'])
            if not extracted_theme:
                continue

            # This is a themed keyword worth rescuing
            trend_name = f"{extracted_theme.title()} Party"
            category = 'aesthetic_motif_trends'  # Default category for themes

            # Create or add to trend
            if category not in trends_by_category:
                trends_by_category[category] = []

            # Check if trend exists
            existing = [t for t in trends_by_category[category]
                        if t.get('trend_name', '').lower() == trend_name.lower()]

            if existing:
                if row['keyword'] not in existing[0]['keywords']:
                    existing[0]['keywords'].append(row['keyword'])
            else:
                trends_by_category[category].append({
                    "trend_name": trend_name,
                    "keywords": [row['keyword']],
                    "signal_strength": "medium",
                    "can_produce": True,
                    "notes": f"Rescued from scored data: {tier} theme '{extracted_theme}' (score: {score:.1f})"
                })

            new_captured.add(kw)
            rescued_by_reason['WATCHING_THEME'] += 1
            theme_rescue_count += 1
            rescued_count += 1

        print(f"  Themed keywords rescued: {theme_rescue_count}")

    # =========================================================================
    # PHASE 3: Pool keyword preservation (ensure 100% pool coverage)
    # =========================================================================
    # Some pool keywords may have been dropped during AI consolidation/review.
    # This ensures ALL pool keywords are captured regardless of tier/score.
    print("\n--- Phase 3: Pool keyword preservation ---")

    # Recalculate captured keywords after phases 1 & 2
    all_captured = set()
    for category, trends in trends_by_category.items():
        for trend in trends:
            for kw in trend.get('keywords', []):
                all_captured.add(kw.lower())

    # Find pool keywords still not captured
    still_lost = pool_keywords - all_captured
    pool_rescue_count = 0

    if still_lost:
        print(f"  Pool keywords not yet captured: {len(still_lost)}")

        for kw in still_lost:
            # Find this keyword in pool
            row = pool_df[pool_df['keyword'].str.lower() == kw]
            if row.empty:
                continue

            row = row.iloc[0]
            category = row.get('primary_trend_category', 'other_misc_trends')
            identifier = row.get('identifier', '')

            # Determine trend name
            has_valid_identifier = identifier and pd.notna(identifier) and str(identifier).strip()
            if has_valid_identifier:
                identifier_str = str(identifier).strip()
                identifier_clean = identifier_str.title()
                if 'party' in identifier_str.lower():
                    trend_name = identifier_clean
                else:
                    trend_name = f"{identifier_clean} Party"
            else:
                trend_name = derive_trend_name_from_keyword(row['keyword'])

            # Validate category
            if category not in TREND_CATEGORIES:
                category = 'other_misc_trends'

            # Ensure category exists
            if category not in trends_by_category:
                trends_by_category[category] = []

            # Check if this trend name already exists
            existing_trend_names = [t.get('trend_name', '').lower() for t in trends_by_category[category]]
            if trend_name.lower() in existing_trend_names:
                # Add keyword to existing trend
                for t in trends_by_category[category]:
                    if t.get('trend_name', '').lower() == trend_name.lower():
                        if row['keyword'] not in t['keywords']:
                            t['keywords'].append(row['keyword'])
                        break
            else:
                # Create new trend
                tier = row.get('trend_tier', 'STABLE')
                trends_by_category[category].append({
                    "trend_name": trend_name,
                    "keywords": [row['keyword']],
                    "signal_strength": "low" if tier == 'STABLE' else "medium",
                    "can_produce": True,
                    "notes": f"Pool preservation rescue: {tier} tier keyword"
                })

            all_captured.add(kw)
            pool_rescue_count += 1
            rescued_count += 1

        print(f"  Pool keywords rescued: {pool_rescue_count}")
    else:
        print(f"  All pool keywords already captured!")

    rescued_by_reason['POOL_PRESERVATION'] = pool_rescue_count

    print(f"\nRescued {rescued_count} keywords total:")
    print(f"  - HOT tier: {rescued_by_reason['HOT']}")
    print(f"  - RISING tier: {rescued_by_reason['RISING']}")
    print(f"  - High score: {rescued_by_reason['HIGH_SCORE']}")
    print(f"  - WATCHING + BRAND_RELEVANT: {rescued_by_reason['WATCHING_BRAND']}")
    print(f"  - WATCHING + ESTABLISHED_DEMAND: {rescued_by_reason['WATCHING_DEMAND']}")
    print(f"  - WATCHING + extracted theme: {rescued_by_reason['WATCHING_THEME']}")
    print(f"  - Pool preservation: {rescued_by_reason['POOL_PRESERVATION']}")

    # Calculate final coverage
    final_coverage = len(all_captured & pool_keywords) / len(pool_keywords) * 100
    print(f"\nFinal coverage: {final_coverage:.1f}%")

    return trends_by_category


def format_final_output(consolidated_trends: dict) -> dict:
    """Format the final output with category keys matching the expected schema."""
    output = {}

    for category in TREND_CATEGORIES:
        trends = consolidated_trends.get(category, [])

        # Ensure each trend has all required fields
        formatted_trends = []
        for trend in trends:
            formatted_trend = {
                "trend_name": trend.get('trend_name', 'Unknown Trend'),
                "keywords": trend.get('keywords', []),
                "signal_strength": trend.get('signal_strength', 'medium'),
                "can_produce": trend.get('can_produce', True),
                "notes": trend.get('notes', '')
            }
            # Include adjacent_opportunity for licensed IP trends
            if trend.get('adjacent_opportunity'):
                formatted_trend['adjacent_opportunity'] = trend['adjacent_opportunity']
            formatted_trends.append(formatted_trend)

        output[category] = formatted_trends

    return output


# =============================================================================
# BUCKETING FOR EXPORT (AI-Powered Theme Bucketing)
# =============================================================================

# 7 target buckets for merch team
EXPORT_BUCKETS = ['bach', 'birthday', 'kids_party', 'holiday', 'colors', 'emerging', 'hot']

# Simple category-to-bucket mapping (no hardcoded keywords!)
# AI will do intelligent routing for anything that needs semantic understanding
CATEGORY_TO_BUCKET = {
    'bachelorette_bridal_trends': 'bach',
    'birthday_trends': 'birthday',
    'kids_party_trends': 'kids_party',
    'color_story_trends': 'colors',
    'general_party_trends': 'holiday',      # AI will refine
    'emerging_new_trends': 'emerging',
    'licensed_ip_trends': 'emerging',       # Can't produce, but track
    'aesthetic_motif_trends': 'emerging',   # AI will re-route
    'other_misc_trends': 'emerging',        # AI will re-route
}

# Bucket descriptions for AI routing
BUCKET_DESCRIPTIONS = {
    'bach': 'Bachelorette, bridal showers, engagement parties, bride-focused events, hen parties',
    'birthday': 'Birthday parties, milestone ages (30th, 40th, etc.), age-specific celebrations, decade themes for adults',
    'kids_party': "Children's party themes, character themes for kids, kid-focused activities, baby showers, first birthdays",
    'holiday': 'Seasonal events, holidays (Christmas, Halloween, etc.), annual celebrations, graduation, retirement',
    'colors': 'Color-based themes, color palettes, aesthetic color stories, metallic/neon/glow themes',
    'emerging': 'New/novel themes, niche interests, unique concepts, trending aesthetics',
    'hot': '(Reserved for HOT-tier themes based on data signals - do not route here manually)',
}


def has_hot_tier_keyword(trend: dict, scored_df: pd.DataFrame) -> bool:
    """Check if any keyword in the trend has HOT tier."""
    if scored_df is None:
        return False
    for kw in trend.get('keywords', []):
        kw_data = scored_df[scored_df['keyword'].str.lower() == kw.lower()]
        if not kw_data.empty:
            tier = kw_data.iloc[0].get('trend_tier', 'STABLE')
            if tier == 'HOT':
                return True
    return False


def pre_route_by_category(trend: dict, source_category: str) -> str:
    """
    Simple pre-routing based on source category only.
    No hardcoded keywords - just category mapping.
    Returns initial bucket assignment.
    """
    return CATEGORY_TO_BUCKET.get(source_category, 'emerging')


def ai_route_themes(themes: list, client, model: str = None) -> dict:
    """
    AI analyzes all themes and routes them to appropriate buckets.
    No hardcoded keywords - AI uses semantic understanding.

    Args:
        themes: List of theme dicts with 'trend_name', 'keywords', 'initial_bucket'
        client: OpenAI client
        model: Model to use (defaults to config)

    Returns:
        Dict mapping theme_name -> bucket
    """
    if not themes:
        return {}

    # Batch themes for efficient API calls (200 per batch)
    batch_size = 200
    all_routings = {}

    for i in range(0, len(themes), batch_size):
        batch = themes[i:i + batch_size]
        batch_num = (i // batch_size) + 1
        total_batches = (len(themes) + batch_size - 1) // batch_size

        print(f"  AI routing batch {batch_num}/{total_batches} ({len(batch)} themes)...")

        # Prepare theme summaries for AI
        theme_summaries = []
        for t in batch:
            keywords_sample = t.get('keywords', [])[:5]
            theme_summaries.append({
                'name': t.get('trend_name', ''),
                'keywords_sample': keywords_sample,
                'initial_bucket': t.get('initial_bucket', 'emerging')
            })

        prompt = f"""You are routing party themes into 7 buckets for a party supplies company.

BUCKET DEFINITIONS:
- bach: {BUCKET_DESCRIPTIONS['bach']}
- birthday: {BUCKET_DESCRIPTIONS['birthday']}
- kids_party: {BUCKET_DESCRIPTIONS['kids_party']}
- holiday: {BUCKET_DESCRIPTIONS['holiday']}
- colors: {BUCKET_DESCRIPTIONS['colors']}
- emerging: {BUCKET_DESCRIPTIONS['emerging']}
- hot: {BUCKET_DESCRIPTIONS['hot']}

THEMES TO ROUTE ({len(batch)} themes):
{json.dumps(theme_summaries, indent=2)}

INSTRUCTIONS:
1. Analyze each theme's name and keywords semantically
2. Route to the MOST appropriate bucket based on meaning
3. Consider: Who would throw this party? What occasion is it for?
4. If the initial_bucket seems correct, keep it
5. If semantics suggest a better bucket, change it
6. DO NOT route to 'hot' bucket - that's determined by data signals

OUTPUT FORMAT (JSON):
{{
  "routing": [
    {{"theme": "Disco Birthday", "bucket": "birthday", "reason": "Adult milestone party theme"}},
    {{"theme": "Dinosaur Party", "bucket": "kids_party", "reason": "Classic children's party theme"}},
    {{"theme": "Rose Gold Aesthetic", "bucket": "colors", "reason": "Color-focused theme"}}
  ]
}}

Respond ONLY with valid JSON."""

        result = call_gpt4o(client, prompt, temperature=0.1, model=model)

        routings = result.get('routing', [])
        for r in routings:
            theme_name = r.get('theme', '')
            bucket = r.get('bucket', 'emerging')
            # Validate bucket
            if bucket not in EXPORT_BUCKETS or bucket == 'hot':
                bucket = 'emerging'
            all_routings[theme_name] = bucket

    return all_routings


def bucket_trends_for_export(trends_by_category: dict, scored_df: pd.DataFrame,
                              client=None, model: str = None) -> dict:
    """
    Reorganize all trends into 7 actionable buckets using AI routing.

    Pipeline:
    1. Extract HOT themes to 'hot' bucket (data-driven, not AI)
    2. Pre-route remaining themes by category
    3. AI routing pass for semantic refinement
    4. Return final bucket assignments

    Returns dict with bucket_name -> list of themes.
    """
    print("\n" + "="*80)
    print("BUCKETING TRENDS FOR EXPORT")
    print("="*80)

    buckets = {bucket: [] for bucket in EXPORT_BUCKETS}
    themes_for_ai_routing = []

    # Step 1: Separate HOT themes (data-driven) and pre-route others
    print("\nStep 1: Pre-routing by category and extracting HOT themes...")
    hot_count = 0
    prerouted_count = 0

    for category, trends in trends_by_category.items():
        for trend in trends:
            trend_copy = trend.copy()
            trend_copy['source_category'] = category

            # Check for HOT tier keywords
            if has_hot_tier_keyword(trend, scored_df):
                buckets['hot'].append(trend_copy)
                hot_count += 1
            else:
                # Pre-route by category, mark for AI refinement
                initial_bucket = pre_route_by_category(trend, category)
                trend_copy['initial_bucket'] = initial_bucket
                themes_for_ai_routing.append(trend_copy)
                prerouted_count += 1

    print(f"  HOT bucket: {hot_count} themes (data-driven)")
    print(f"  Pre-routed for AI refinement: {prerouted_count} themes")

    # Step 2: AI routing pass (if client available)
    if client and themes_for_ai_routing:
        print(f"\nStep 2: AI routing pass ({len(themes_for_ai_routing)} themes)...")

        ai_routings = ai_route_themes(themes_for_ai_routing, client, model=model)

        # Apply AI routing decisions
        routing_changes = 0
        for theme in themes_for_ai_routing:
            theme_name = theme.get('trend_name', '')
            initial = theme.get('initial_bucket', 'emerging')
            final = ai_routings.get(theme_name, initial)

            if final != initial:
                routing_changes += 1

            buckets[final].append(theme)

        print(f"  AI changed routing for {routing_changes} themes")
    else:
        # No AI - just use pre-routing
        print("\nStep 2: Skipping AI routing (no client)")
        for theme in themes_for_ai_routing:
            bucket = theme.get('initial_bucket', 'emerging')
            buckets[bucket].append(theme)

    # Print summary
    print("\nBucket distribution after routing:")
    for bucket, themes in buckets.items():
        print(f"  {bucket}: {len(themes)} themes")

    return buckets


def consolidate_bucket_with_ai(bucket_name: str, trends: list, client,
                                target_count: int = 30, model: str = None) -> list:
    """
    Use AI to consolidate a bucket to ~30 themes.
    Preserves micro-trends as sub_themes field.
    Uses stratified selection to ensure category diversity.

    Args:
        bucket_name: Name of the bucket being consolidated
        trends: List of theme dicts
        client: OpenAI client
        target_count: Target number of themes (default 30)
        model: Model to use (defaults to config)
    """
    if len(trends) <= target_count + 5:
        # Already small enough, just ensure sub_themes field exists
        for t in trends:
            if 'sub_themes' not in t:
                t['sub_themes'] = []
        return trends

    print(f"  Consolidating {bucket_name}: {len(trends)} -> ~{target_count} themes...")

    # STRATIFIED SELECTION: Protect top themes from each source category
    # This ensures bach, kids, colors, etc. all get representation
    MIN_PER_CATEGORY = 2  # Minimum themes to protect from each category

    by_category = {}
    for t in trends:
        cat = t.get('source_category', 'other')
        by_category.setdefault(cat, []).append(t)

    # Sort each category by keyword count (strongest signal first)
    for cat in by_category:
        by_category[cat] = sorted(
            by_category[cat],
            key=lambda t: -len(t.get('keywords', []))
        )

    protected = []
    remaining = []

    for cat, cat_trends in by_category.items():
        # Protect top MIN_PER_CATEGORY from each category
        protected.extend(cat_trends[:MIN_PER_CATEGORY])
        remaining.extend(cat_trends[MIN_PER_CATEGORY:])

    print(f"    Protected {len(protected)} themes across {len(by_category)} categories")
    print(f"    Categories: {', '.join(sorted(by_category.keys()))}")

    # If protected themes already meet target, just return them sorted by signal
    if len(protected) >= target_count:
        print(f"    Protected themes ({len(protected)}) >= target ({target_count}), using protected only")
        for t in protected:
            if 'sub_themes' not in t:
                t['sub_themes'] = []
        return sorted(protected, key=lambda t: -len(t.get('keywords', [])))[:target_count]

    # Calculate how many more we need from AI consolidation
    remaining_target = target_count - len(protected)

    if not remaining:
        # No remaining themes to consolidate
        for t in protected:
            if 'sub_themes' not in t:
                t['sub_themes'] = []
        return protected

    print(f"    AI will consolidate {len(remaining)} remaining -> ~{remaining_target} themes")

    # Prepare trend data for AI (only remaining, not protected)
    trends_summary = []
    for t in remaining:
        trends_summary.append({
            'name': t.get('trend_name', ''),
            'keywords': len(t.get('keywords', [])),
            'signal': t.get('signal_strength', 'medium'),
            'source': t.get('source_category', '')
        })

    prompt = f"""Consolidate these {len(remaining)} party themes into ~{remaining_target} actionable trend groups.

BUCKET: {bucket_name.upper()}
DESCRIPTION: {BUCKET_DESCRIPTIONS.get(bucket_name, '')}

CURRENT THEMES:
{json.dumps(trends_summary, indent=2)}

INSTRUCTIONS:
1. Group similar themes together (e.g., "Disco" + "Dancing Queen" + "70s Funk" → "Disco Party")
2. Keep ~{remaining_target} distinct theme groups
3. PRESERVE micro-trends as sub_themes (don't lose them!)
4. Prioritize themes with more keywords (stronger signal)
5. Keep high-signal themes separate even if similar
6. Merged themes should have meaningful names

OUTPUT FORMAT (JSON):
{{
  "consolidated_themes": [
    {{
      "theme_name": "Disco Party",
      "sub_themes": ["Dancing Queen", "Groovy", "Funk"],
      "merged_from": ["Disco Party", "Dancing Queen Party", "Groovy Party"],
      "signal": "high"
    }}
  ]
}}

Respond ONLY with valid JSON."""

    result = call_gpt4o(client, prompt, temperature=0.2, model=model)
    consolidated_info = result.get('consolidated_themes', [])

    if not consolidated_info:
        # Fallback: return protected + top remaining by keyword count
        for t in protected:
            if 'sub_themes' not in t:
                t['sub_themes'] = []
        sorted_remaining = sorted(remaining, key=lambda t: -len(t.get('keywords', [])))
        for t in sorted_remaining[:remaining_target]:
            if 'sub_themes' not in t:
                t['sub_themes'] = []
        return protected + sorted_remaining[:remaining_target]

    # Merge trend data based on AI consolidation (for remaining themes only)
    consolidated_trends = []
    used_trends = set()

    for cons in consolidated_info:
        merged_names = [n.lower() for n in cons.get('merged_from', [])]
        theme_name = cons.get('theme_name', 'Unknown')
        sub_themes = cons.get('sub_themes', [])

        # Find all trends that were merged
        merged_keywords = []
        best_signal = 'low'
        source_category = ''
        original_notes = []

        for t in remaining:
            t_name = t.get('trend_name', '').lower()
            if t_name in merged_names or t_name == theme_name.lower():
                merged_keywords.extend(t.get('keywords', []))
                used_trends.add(t_name)

                # Track best signal
                sig = t.get('signal_strength', 'medium')
                if sig == 'high' or (sig == 'medium' and best_signal == 'low'):
                    best_signal = sig

                if not source_category:
                    source_category = t.get('source_category', '')

                if t.get('notes'):
                    original_notes.append(t['notes'])

        # If no matches found, this is a new theme name
        if not merged_keywords:
            # Try partial matching
            for t in remaining:
                t_name = t.get('trend_name', '').lower()
                if t_name not in used_trends:
                    for merged_name in merged_names:
                        if merged_name in t_name or t_name in merged_name:
                            merged_keywords.extend(t.get('keywords', []))
                            used_trends.add(t_name)
                            sub_themes.append(t.get('trend_name', ''))
                            if t.get('signal_strength') == 'high':
                                best_signal = 'high'
                            if not source_category:
                                source_category = t.get('source_category', '')
                            break

        # Deduplicate keywords
        merged_keywords = list(dict.fromkeys(merged_keywords))

        consolidated_trends.append({
            'trend_name': theme_name,
            'sub_themes': sub_themes,
            'keywords': merged_keywords,
            'signal_strength': best_signal,
            'can_produce': True,
            'source_category': source_category,
            'notes': f"Consolidated from {len(merged_names)} themes. " + (' '.join(original_notes[:2]) if original_notes else '')
        })

    # Add any unused remaining themes that didn't get merged
    for t in remaining:
        t_name = t.get('trend_name', '').lower()
        if t_name not in used_trends:
            t_copy = t.copy()
            t_copy['sub_themes'] = t_copy.get('sub_themes', [])
            consolidated_trends.append(t_copy)

    # Trim consolidated to remaining_target if still over
    if len(consolidated_trends) > remaining_target + 5:
        consolidated_trends = sorted(
            consolidated_trends,
            key=lambda t: (-len(t.get('keywords', [])), t.get('signal_strength', 'low') != 'high')
        )[:remaining_target]

    # Ensure protected themes have sub_themes field
    for t in protected:
        if 'sub_themes' not in t:
            t['sub_themes'] = []

    # Combine protected + AI consolidated
    final_themes = protected + consolidated_trends
    print(f"    Final: {len(protected)} protected + {len(consolidated_trends)} consolidated = {len(final_themes)} themes")

    return final_themes


def calculate_theme_potential_score(theme: dict, scored_df: pd.DataFrame) -> float:
    """
    Calculate composite potential score for ranking themes.
    Higher score = higher potential = ranked first.
    """
    score = 0.0
    keywords = theme.get('keywords', [])

    if not keywords:
        return 0.0

    # Keyword volume bonus (log scale)
    score += math.log(len(keywords) + 1) * 10

    # Check tier distribution of keywords
    hot_count = 0
    rising_count = 0
    max_yoy = 0
    new_keyword_count = 0

    for kw in keywords:
        kw_data = scored_df[scored_df['keyword'].str.lower() == kw.lower()]
        if not kw_data.empty:
            row = kw_data.iloc[0]
            tier = row.get('trend_tier', 'STABLE')

            if tier == 'HOT':
                hot_count += 1
                score += 40
            elif tier == 'RISING':
                rising_count += 1
                score += 25

            # YoY growth bonus
            yoy = row.get('max_yoy_pct', 0)
            if pd.notna(yoy):
                try:
                    yoy = float(yoy)
                    if yoy > max_yoy:
                        max_yoy = yoy
                    if yoy > 50:
                        score += 15
                    elif yoy > 25:
                        score += 8
                except (ValueError, TypeError):
                    pass

            # New keyword bonus
            if row.get('is_new_keyword', False):
                new_keyword_count += 1
                score += 10

    # Bonus for signal strength
    if theme.get('signal_strength') == 'high':
        score += 20
    elif theme.get('signal_strength') == 'medium':
        score += 10

    # Bonus for having sub-themes (indicates broader trend)
    sub_themes = theme.get('sub_themes', [])
    if sub_themes:
        score += len(sub_themes) * 2

    return score


def get_best_signal(keywords: list, scored_df: pd.DataFrame) -> str:
    """Get highest signal tier from keywords."""
    for kw in keywords:
        row = scored_df[scored_df['keyword'].str.lower() == kw.lower()]
        if not row.empty and row.iloc[0].get('trend_tier') == 'HOT':
            return 'HOT'

    for kw in keywords:
        row = scored_df[scored_df['keyword'].str.lower() == kw.lower()]
        if not row.empty and row.iloc[0].get('trend_tier') == 'RISING':
            return 'RISING'

    return 'WATCHING'


def export_buckets_to_excel(buckets: dict, scored_df: pd.DataFrame, output_path: str):
    """
    Export bucketed trends to Excel - 6 essential columns per tab.
    Themes ranked by potential score (highest first).
    """
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils.dataframe import dataframe_to_rows
    except ImportError:
        print("ERROR: openpyxl not installed. Install with: pip install openpyxl")
        return

    print("\n" + "="*80)
    print("EXPORTING TO EXCEL")
    print("="*80)

    # Create workbook
    wb = Workbook()
    wb.remove(wb.active)  # Remove default sheet

    # Styling
    header_font = Font(bold=True, size=11)
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font_white = Font(bold=True, size=11, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )

    # Signal color fills
    hot_fill = PatternFill(start_color="FF6B6B", end_color="FF6B6B", fill_type="solid")
    rising_fill = PatternFill(start_color="FFE66D", end_color="FFE66D", fill_type="solid")
    watching_fill = PatternFill(start_color="4ECDC4", end_color="4ECDC4", fill_type="solid")

    bucket_summary = []

    for bucket_name in EXPORT_BUCKETS:
        themes = buckets.get(bucket_name, [])

        if not themes:
            continue

        # Calculate scores and sort
        for theme in themes:
            theme['_score'] = calculate_theme_potential_score(theme, scored_df)

        themes_sorted = sorted(themes, key=lambda t: -t.get('_score', 0))

        # Create sheet
        sheet_name = bucket_name.replace('_', ' ').title()
        ws = wb.create_sheet(title=sheet_name)

        # Headers
        headers = ['Rank', 'Theme', 'Sub-Themes', 'Keywords', 'Signal', 'Top Keywords']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font_white
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = thin_border

        # Data rows
        for row_idx, theme in enumerate(themes_sorted, 2):
            keywords = theme.get('keywords', [])
            signal = get_best_signal(keywords, scored_df)
            sub_themes = theme.get('sub_themes', [])

            row_data = [
                row_idx - 1,  # Rank
                theme.get('trend_name', ''),  # Theme
                ', '.join(sub_themes) if sub_themes else '',  # Sub-Themes
                len(keywords),  # Keywords count
                signal,  # Signal
                ', '.join(keywords[:5])  # Top Keywords
            ]

            for col, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_idx, column=col, value=value)
                cell.border = thin_border

                # Color signal column
                if col == 5:  # Signal column
                    cell.alignment = Alignment(horizontal='center')
                    if value == 'HOT':
                        cell.fill = hot_fill
                    elif value == 'RISING':
                        cell.fill = rising_fill
                    elif value == 'WATCHING':
                        cell.fill = watching_fill

                # Center rank column
                if col == 1:
                    cell.alignment = Alignment(horizontal='center')

        # Adjust column widths
        ws.column_dimensions['A'].width = 8   # Rank
        ws.column_dimensions['B'].width = 30  # Theme
        ws.column_dimensions['C'].width = 40  # Sub-Themes
        ws.column_dimensions['D'].width = 10  # Keywords
        ws.column_dimensions['E'].width = 12  # Signal
        ws.column_dimensions['F'].width = 60  # Top Keywords

        bucket_summary.append({
            'bucket': bucket_name,
            'themes': len(themes_sorted),
            'top_3': [t.get('trend_name', '') for t in themes_sorted[:3]]
        })

        print(f"  {sheet_name}: {len(themes_sorted)} themes")

    # Add summary sheet at the beginning
    summary_ws = wb.create_sheet(title="Summary", index=0)
    summary_ws.cell(row=1, column=1, value="Bucket").font = header_font_white
    summary_ws.cell(row=1, column=1).fill = header_fill
    summary_ws.cell(row=1, column=2, value="Themes").font = header_font_white
    summary_ws.cell(row=1, column=2).fill = header_fill
    summary_ws.cell(row=1, column=3, value="Top 3 Themes").font = header_font_white
    summary_ws.cell(row=1, column=3).fill = header_fill

    for row_idx, item in enumerate(bucket_summary, 2):
        summary_ws.cell(row=row_idx, column=1, value=item['bucket'].replace('_', ' ').title())
        summary_ws.cell(row=row_idx, column=2, value=item['themes'])
        summary_ws.cell(row=row_idx, column=3, value=', '.join(item['top_3']))

    summary_ws.column_dimensions['A'].width = 15
    summary_ws.column_dimensions['B'].width = 10
    summary_ws.column_dimensions['C'].width = 60

    # Save
    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)
    wb.save(output_path)
    print(f"\nExported to {output_path}")

    # Print summary
    print("\n=== BUCKET SUMMARY ===")
    total_themes = 0
    for item in bucket_summary:
        print(f"{item['bucket'].replace('_', ' ').title()}: {item['themes']} themes")
        print(f"  Top 3: {', '.join(item['top_3'])}")
        total_themes += item['themes']
    print(f"\nTotal: {total_themes} themes across {len(bucket_summary)} buckets")


def run_export_buckets(groupings_path: str, scored_path: str, output_path: str,
                       consolidate: bool = True, client=None, model: str = None,
                       no_consolidate_cap: bool = False):
    """
    Main function to run the bucketing and export pipeline.

    Pipeline:
    1. Load trend groupings and scored data
    2. Extract HOT themes to 'hot' bucket (data-driven)
    3. AI routing pass for remaining themes
    4. AI consolidation pass per bucket (if needed)
    5. Score, rank, export to Excel

    Args:
        groupings_path: Path to trend groupings JSON
        scored_path: Path to scored keywords CSV
        output_path: Output Excel file path
        consolidate: Whether to run AI consolidation (default True)
        client: OpenAI client (required for AI routing/consolidation)
        model: Model to use for AI calls (defaults to config)
        no_consolidate_cap: If True, use very high target (999) to let AI cluster naturally
    """
    print("\n" + "="*80)
    print("AI-POWERED THEME BUCKETING WITH EXCEL OUTPUT")
    print("="*80)

    if model:
        print(f"Using model: {model}")

    # Load trend groupings
    print(f"\nLoading trend groupings from {groupings_path}...")
    with open(groupings_path, 'r') as f:
        trends_by_category = json.load(f)

    total_trends = sum(len(trends) for trends in trends_by_category.values())
    print(f"Loaded {total_trends} trends across {len(trends_by_category)} categories")

    # Load scored data
    print(f"\nLoading scored data from {scored_path}...")
    scored_df = pd.read_csv(scored_path)
    print(f"Loaded {len(scored_df)} scored keywords")

    # Bucket trends with AI routing
    buckets = bucket_trends_for_export(trends_by_category, scored_df,
                                        client=client, model=model)

    # Consolidate each bucket with AI (optional)
    if consolidate and client:
        # Use very high target when no_consolidate_cap is set to skip consolidation entirely
        target = 99999 if no_consolidate_cap else 30
        threshold = 99999 if no_consolidate_cap else 35  # Only consolidate if over threshold

        if no_consolidate_cap:
            print("\n--- AI CONSOLIDATION PASS (NO CAP - natural clustering) ---")
        else:
            print("\n--- AI CONSOLIDATION PASS ---")

        for bucket_name in EXPORT_BUCKETS:
            if len(buckets[bucket_name]) > threshold:
                buckets[bucket_name] = consolidate_bucket_with_ai(
                    bucket_name,
                    buckets[bucket_name],
                    client,
                    target_count=target,
                    model=model
                )

        print("\nPost-consolidation bucket sizes:")
        for bucket, themes in buckets.items():
            print(f"  {bucket}: {len(themes)} themes")

    # Export to Excel
    export_buckets_to_excel(buckets, scored_df, output_path)

    return buckets


def print_summary(output: dict):
    """Print a summary of the grouped trends."""
    print("\n" + "="*80)
    print("TREND GROUPING SUMMARY")
    print("="*80)

    total_trends = 0
    total_keywords = 0

    for category in TREND_CATEGORIES:
        trends = output.get(category, [])
        trend_count = len(trends)
        keyword_count = sum(len(t.get('keywords', [])) for t in trends)
        total_trends += trend_count
        total_keywords += keyword_count

        # Count can't produce
        cant_produce = sum(1 for t in trends if not t.get('can_produce', True))

        print(f"\n{category}:")
        print(f"  Trends: {trend_count}")
        print(f"  Keywords covered: {keyword_count}")
        if cant_produce > 0:
            print(f"  Can't produce: {cant_produce}")

        # Show top 3 trends
        if trends:
            print("  Top trends:")
            for t in trends[:3]:
                strength = t.get('signal_strength', 'medium')
                kw_count = len(t.get('keywords', []))
                adjacent = t.get('adjacent_opportunity', '')
                if adjacent:
                    print(f"    - {t['trend_name']} ({strength}, {kw_count} kw) -> Adjacent: {adjacent}")
                else:
                    print(f"    - {t['trend_name']} ({strength}, {kw_count} keywords)")

    print(f"\n" + "="*80)
    print(f"TOTAL: {total_trends} trends covering {total_keywords} keywords")
    print("="*80)


# =============================================================================
# MAIN
# =============================================================================

def process_with_category_batching(pool_df: pd.DataFrame, client: OpenAI, skip_consolidate: bool) -> dict:
    """
    Process keywords using category-based batching (new Phase 2B approach).
    Groups keywords by pre-assigned trend category from Phase 1.
    """
    print("\n" + "="*80)
    print("CATEGORY-BASED TREND GROUPING (Phase 2B)")
    print("="*80)

    # Batch by pre-assigned category
    print("\nBatching by pre-assigned category:")
    category_batches = batch_by_category(pool_df)

    if not category_batches:
        print("ERROR: No category batches created")
        return {}

    # Process each category
    category_results = {}
    total_categories = len(category_batches)

    for i, (category, kws_df) in enumerate(category_batches.items(), 1):
        print(f"\n[{i}/{total_categories}] Processing {category} ({len(kws_df)} keywords)...")

        # Create focused prompt for this category
        prompt = create_category_prompt(category, kws_df)

        # Call AI
        result = call_gpt4o(client, prompt)

        # Phase 2B v3: Promote high-scoring uncategorized singles to their own trends
        result = promote_uncategorized_singles(result, kws_df)

        trends = result.get('trends', [])
        uncategorized_count = len(result.get('uncategorized', []))

        # Phase 2B v5: Filter out product searches (not real themes)
        trends, rejected_count = filter_product_searches_from_trends(trends)
        if rejected_count > 0:
            print(f"  -> Filtered {rejected_count} product searches (not themes)")

        print(f"  -> {len(trends)} trends identified")
        if uncategorized_count > 0:
            print(f"  -> {uncategorized_count} keywords remain uncategorized")

        # Store results with category pre-set
        category_results[category] = trends

    # Consolidate if needed (within each category)
    if not skip_consolidate:
        consolidated = consolidate_similar_trends(category_results, client)
    else:
        consolidated = category_results
        print("\nSkipping consolidation (--skip-consolidate flag)")

    return consolidated


def process_with_legacy_batching(pool_df: pd.DataFrame, client: OpenAI, skip_consolidate: bool) -> dict:
    """
    Process keywords using legacy random batching (fallback for pools without Phase 1 data).
    """
    print("\n" + "="*80)
    print("LEGACY BATCH TREND GROUPING")
    print("="*80)

    keywords = pool_df['keyword'].tolist()

    # Batch keywords
    batch_size = AI_GROUPING_CONFIG['batch_size']
    batches = batch_keywords(keywords, batch_size)
    print(f"Created {len(batches)} batches of ~{batch_size} keywords each")

    # Process batches
    batch_results = []
    for i, batch in enumerate(batches, 1):
        print(f"Processing batch {i}/{len(batches)}...")
        prompt = create_batch_prompt(batch, i, len(batches))
        result = call_gpt4o(client, prompt)
        batch_results.append(result)

        # Brief summary
        trend_count = len(result.get('trends', []))
        print(f"  -> {trend_count} trends identified")

    # Merge batch results
    print("\nMerging batch results...")
    merged = merge_batch_results(batch_results)

    # Phase 2B v5: Filter out product searches from all categories
    print("\nFiltering product searches...")
    total_rejected = 0
    for cat in TREND_CATEGORIES:
        if cat in merged and merged[cat]:
            merged[cat], rejected = filter_product_searches_from_trends(merged[cat])
            total_rejected += rejected
    if total_rejected > 0:
        print(f"  Filtered {total_rejected} total product searches (not themes)")

    # Print pre-consolidation counts
    for cat in TREND_CATEGORIES:
        count = len(merged.get(cat, []))
        if count > 0:
            print(f"  {cat}: {count} trends")

    # Consolidate similar trends
    if not skip_consolidate:
        consolidated = consolidate_similar_trends(merged, client)
    else:
        consolidated = merged
        print("\nSkipping consolidation (--skip-consolidate flag)")

    return consolidated


def main():
    parser = argparse.ArgumentParser(description='AI-Powered Trend Grouping')
    parser.add_argument('--pool', '-p', type=str,
                        default=os.path.join(OUTPUT_DIR, POOL_OUTPUT_FILE),
                        help='Path to trend pool CSV')
    parser.add_argument('--output', '-o', type=str,
                        default=os.path.join(OUTPUT_DIR, GROUPINGS_OUTPUT_FILE),
                        help='Output path for trend groupings JSON')
    parser.add_argument('--raw-data', '-r', type=str,
                        default='Test Data/Full-data-AMZ 2025 Party KW Tracking - Topline Party AMZ KW Tracker.csv',
                        help='Path to raw keyword data CSV (for pattern expansion)')
    parser.add_argument('--skip-consolidate', action='store_true',
                        help='Skip the consolidation step (faster but more trends)')
    parser.add_argument('--skip-review', action='store_true',
                        help='Skip the quality review pass (faster but may have issues)')
    parser.add_argument('--skip-expansion', action='store_true',
                        help='Skip the pattern expansion pass (Phase 3)')
    parser.add_argument('--skip-rescue', action='store_true',
                        help='Skip coverage rescue pass (for testing consolidation)')
    parser.add_argument('--dry-run', action='store_true',
                        help='Show what would be done without calling API')
    parser.add_argument('--legacy', action='store_true',
                        help='Force legacy random batching instead of category-based')
    # Export buckets arguments
    parser.add_argument('--export-buckets', type=str, metavar='OUTPUT_PATH',
                        help='Export trends to 7 actionable buckets in Excel format')
    parser.add_argument('--groupings', '-g', type=str,
                        default=os.path.join(OUTPUT_DIR, GROUPINGS_OUTPUT_FILE),
                        help='Path to trend groupings JSON (for --export-buckets)')
    parser.add_argument('--scored', '-s', type=str,
                        default=os.path.join(OUTPUT_DIR, KEYWORD_OUTPUT_FILE),
                        help='Path to scored keywords CSV (for --export-buckets)')
    parser.add_argument('--no-ai-consolidate', action='store_true',
                        help='Skip AI consolidation during bucket export')
    parser.add_argument('--no-consolidate-cap', action='store_true',
                        help='Remove 30-theme cap during consolidation (let AI cluster naturally)')
    parser.add_argument('--bucket-model', type=str, default=None,
                        help='Model for bucket AI calls (e.g., gpt-4o, gpt-5.2). Defaults to config model.')

    args = parser.parse_args()

    # Check for OpenAI API key (prefer config, fallback to env)
    api_key = OPENAI_API_KEY or os.environ.get('OPENAI_API_KEY')

    # Handle --export-buckets mode (separate workflow)
    if args.export_buckets:
        # Validate required files exist
        if not os.path.exists(args.groupings):
            print(f"ERROR: Trend groupings not found at {args.groupings}")
            print("Run 'python trend_grouper.py' first to generate groupings")
            return
        if not os.path.exists(args.scored):
            print(f"ERROR: Scored keywords not found at {args.scored}")
            print("Run 'python keyword_scorer.py' first to generate scored keywords")
            return

        # Initialize OpenAI client (needed for AI routing)
        # Client is used for both routing and consolidation
        client = None
        if not api_key:
            print("WARNING: No API key found - skipping AI routing and consolidation")
            print("Set OPENAI_API_KEY in config.py or environment")
        else:
            client = OpenAI(api_key=api_key)

        # Run export
        run_export_buckets(
            groupings_path=args.groupings,
            scored_path=args.scored,
            output_path=args.export_buckets,
            consolidate=(not args.no_ai_consolidate and client is not None),
            client=client,
            model=args.bucket_model,
            no_consolidate_cap=args.no_consolidate_cap
        )
        return

    # Standard trend grouping workflow
    if not api_key and not args.dry_run:
        print("ERROR: OPENAI_API_KEY not found in config.py or environment")
        print("Set it in config.py or with: export OPENAI_API_KEY='your-key-here'")
        return

    # Load trend pool
    if not os.path.exists(args.pool):
        print(f"ERROR: Trend pool not found at {args.pool}")
        print("Run 'python keyword_scorer.py --generate-pool' first")
        return

    pool_df = load_trend_pool(args.pool)
    keywords = pool_df['keyword'].tolist()

    print(f"\nProcessing {len(keywords)} keywords...")

    # Check if we can use category-based batching
    has_phase1_categories = 'primary_trend_category' in pool_df.columns
    use_category_batching = has_phase1_categories and not args.legacy

    if args.dry_run:
        print("\n[DRY RUN MODE - No API calls will be made]")

        if use_category_batching:
            print("\nWould use CATEGORY-BASED batching (Phase 2B):")
            category_batches = batch_by_category(pool_df)
            print(f"Would process {len(category_batches)} category batches (1 API call each)")
            consolidation_calls = sum(1 for cat, df in category_batches.items()
                                       if len(df) > AI_GROUPING_CONFIG['target_trends_per_category'])
            print(f"Estimated consolidation calls: ~{consolidation_calls}")
            review_call = 0 if args.skip_review else 1
            expansion_call = 0 if args.skip_expansion else 1
            print(f"Quality review pass: {review_call} call")
            print(f"Pattern expansion pass: {expansion_call} call")
            total_calls = len(category_batches) + consolidation_calls + review_call + expansion_call
            print(f"Total estimated API calls: ~{total_calls}")
        else:
            batch_size = AI_GROUPING_CONFIG['batch_size']
            batches = batch_keywords(keywords, batch_size)
            print(f"\nWould use LEGACY batching:")
            print(f"Would create {len(batches)} batches of ~{batch_size} keywords each")
            review_call = 0 if args.skip_review else 1
            expansion_call = 0 if args.skip_expansion else 1
            print(f"Quality review pass: {review_call} call")
            print(f"Pattern expansion pass: {expansion_call} call")
            total_calls = len(batches) + 9 + review_call + expansion_call
            print(f"Estimated API calls: {len(batches)} (batching) + 9 (consolidation) + {review_call} (review) + {expansion_call} (expansion) = {total_calls}")
        return

    # Initialize OpenAI client
    client = OpenAI(api_key=api_key)

    # Process using appropriate method
    if use_category_batching:
        consolidated = process_with_category_batching(pool_df, client, args.skip_consolidate)
    else:
        if has_phase1_categories:
            print("\nNOTE: --legacy flag used, falling back to random batching")
        consolidated = process_with_legacy_batching(pool_df, client, args.skip_consolidate)

    # Run quality review pass (Phase 2B v3)
    if not args.skip_review:
        consolidated = run_quality_review_pass(consolidated, client)
    else:
        print("\nSkipping quality review pass (--skip-review flag)")

    # Run pattern expansion pass (Phase 3)
    if not args.skip_expansion:
        # Load raw data for pattern expansion
        if os.path.exists(args.raw_data):
            print(f"\nLoading raw data for pattern expansion from {args.raw_data}...")
            raw_df = pd.read_csv(args.raw_data, header=None, dtype=str)
            # Extract keywords (column 2, starting from row 3)
            raw_df = raw_df.iloc[2:].copy()
            raw_df['keyword'] = raw_df[2].str.strip()
            raw_df = raw_df[raw_df['keyword'].notna() & (raw_df['keyword'] != '')]
            print(f"Loaded {len(raw_df)} raw keywords")
            consolidated = run_pattern_expansion_pass(consolidated, raw_df, client)
        else:
            print(f"\nWARNING: Raw data not found at {args.raw_data} - skipping pattern expansion")
    else:
        print("\nSkipping pattern expansion pass (--skip-expansion flag)")

    # Run final coverage rescue pass (Phase 2B v4 + v5)
    # This ensures high-value pool keywords don't get lost
    # Phase 2B v5: Also load scored data for theme extraction
    scored_df = None
    scored_path = os.path.join(OUTPUT_DIR, KEYWORD_OUTPUT_FILE)
    if os.path.exists(scored_path):
        print(f"\nLoading scored data for theme extraction from {scored_path}...")
        scored_df = pd.read_csv(scored_path)
        print(f"Loaded {len(scored_df)} scored keywords")
    else:
        print(f"\nWARNING: Scored data not found at {scored_path} - skipping theme extraction")

    if not args.skip_rescue:
        consolidated = run_final_coverage_rescue(consolidated, pool_df, scored_df)
    else:
        print("\nSkipping coverage rescue pass (--skip-rescue flag)")

    # Format final output
    output = format_final_output(consolidated)

    # Save output
    os.makedirs(os.path.dirname(args.output) if os.path.dirname(args.output) else '.', exist_ok=True)
    with open(args.output, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"\nSaved trend groupings to {args.output}")

    # Print summary
    print_summary(output)

    return output


if __name__ == '__main__':
    main()
