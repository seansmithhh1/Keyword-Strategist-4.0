"""
Test script to compare different models for the quality review pass.
Tests on a small subset containing known issues from v2.
"""

import json
import time
from openai import OpenAI
from config import OPENAI_API_KEY

# Models to test
MODELS_TO_TEST = [
    "gpt-4o-2024-05-13",   # Current best from previous test
    "gpt-5-mini",          # GPT-5 smaller model
    "gpt-5",               # GPT-5 base
    "gpt-5.2",             # GPT-5.2 base
]

# Small test subset with KNOWN ISSUES from v2
# These are the problematic trends we need AI to catch
TEST_TRENDS = {
    "bachelorette_bridal_trends": [
        {
            "trend_name": "Love Island Bachelorette",  # ISSUE: Should move to licensed_ip_trends
            "keywords": ["love island bachelorette party decorations"],
            "signal_strength": "medium",
            "can_produce": False,
            "notes": "Inspired by the popular reality TV show",
            "adjacent_opportunity": "Tropical paradise, beach party themes"
        },
        {
            "trend_name": "Final Fiesta",  # OK - specific theme
            "keywords": ["final fiesta bachelorette party decorations"],
            "signal_strength": "medium",
            "can_produce": True,
            "notes": "A lively, colorful theme"
        }
    ],
    "emerging_new_trends": [
        {
            "trend_name": "K-Pop Demon Hunters Party",  # ISSUE: Likely licensed IP (K-Pop group)
            "keywords": ["kpop demon hunters party favors", "kpop demon hunters party decorations"],
            "signal_strength": "high",
            "can_produce": True,
            "notes": "K-Pop themed"
        },
        {
            "trend_name": "Baseball Party",  # OK but should check if it's mixed with other sports
            "keywords": ["baseball bags party favors", "baseball party plates and napkins"],
            "signal_strength": "high",
            "can_produce": True,
            "notes": "Sports themed"
        }
    ],
    "kids_party_trends": [
        {
            "trend_name": "Rose Gold Sweet 16",  # ISSUE: Should be in birthday_trends, not kids
            "keywords": ["rose gold sweet 16 party decorations"],
            "signal_strength": "medium",
            "can_produce": True,
            "notes": "Sweet 16 theme"
        },
        {
            "trend_name": "Gracie's Corner Party",  # ISSUE: Should move to licensed_ip_trends (YouTube channel)
            "keywords": ["gracies corner party decorations", "gracie's corner birthday party"],
            "signal_strength": "high",
            "can_produce": True,
            "notes": "Kids party theme"
        },
        {
            "trend_name": "Squishmallow Party",  # ISSUE: Should move to licensed_ip_trends (licensed toy brand)
            "keywords": ["squishmallow party decorations", "squishmallow birthday party supplies"],
            "signal_strength": "high",
            "can_produce": True,
            "notes": "Kids party theme based on popular plush toys"
        }
    ],
    "general_party_trends": [
        {
            "trend_name": "Cultural Fiesta",  # ISSUE: Catch-all lumping multiple cultures
            "keywords": [
                "luau party decorations", "hawaiian party supplies",
                "fiesta party decorations", "mexican party theme",
                "nautical party", "western party decorations",
                "cowboy party supplies"
            ],
            "signal_strength": "high",
            "can_produce": True,
            "notes": "Cultural celebration themes"
        },
        {
            "trend_name": "Sports Party",  # ISSUE: Catch-all lumping multiple sports
            "keywords": [
                "soccer party decorations", "baseball party supplies",
                "football party theme", "basketball party",
                "volleyball party decorations"
            ],
            "signal_strength": "high",
            "can_produce": True,
            "notes": "Sports themed parties"
        },
        {
            "trend_name": "Retirement Celebration",  # OK - specific theme
            "keywords": ["retirement party decorations", "happy retirement banner"],
            "signal_strength": "medium",
            "can_produce": True,
            "notes": "Retirement party theme"
        },
        {
            "trend_name": "Survivor Party",  # ISSUE: Should move to licensed_ip_trends (TV show)
            "keywords": ["survivor party decorations", "survivor themed party"],
            "signal_strength": "medium",
            "can_produce": True,
            "notes": "Adventure/competition theme"
        },
        {
            "trend_name": "Happy Gilmore Party",  # ISSUE: Should move to licensed_ip_trends (movie)
            "keywords": ["happy gilmore party decorations", "happy gilmore golf party"],
            "signal_strength": "low",
            "can_produce": True,
            "notes": "Golf comedy theme"
        },
        {
            "trend_name": "Taco Bell Party",  # ISSUE: Should move to licensed_ip_trends (brand)
            "keywords": ["taco bell party decorations", "taco bell themed party"],
            "signal_strength": "low",
            "can_produce": True,
            "notes": "Fast food themed party"
        }
    ],
    "licensed_ip_trends": [
        {
            "trend_name": "Frozen Princess Party",  # Already correct - in licensed_ip
            "keywords": ["frozen birthday party", "elsa party decorations"],
            "signal_strength": "high",
            "can_produce": False,
            "adjacent_opportunity": "Ice princess, winter wonderland, snowflake themes",
            "notes": "High demand for Frozen"
        }
    ],
    "birthday_trends": [],
    "color_story_trends": [],
    "aesthetic_motif_trends": [],
    "other_misc_trends": []
}

# Expected issues the AI should find:
EXPECTED_ISSUES = [
    "Love Island → licensed_ip_trends (TV show)",
    "K-Pop Demon Hunters → licensed_ip_trends (K-Pop group/media)",
    "Rose Gold Sweet 16 → birthday_trends (not kids)",
    "Gracie's Corner → licensed_ip_trends (YouTube channel)",
    "Squishmallow → licensed_ip_trends (licensed toy brand)",
    "Cultural Fiesta → SPLIT into Luau, Fiesta, Western, Nautical",
    "Sports Party → SPLIT into Soccer, Baseball, Football, Basketball, Volleyball",
    "Survivor → licensed_ip_trends (CBS TV show)",
    "Happy Gilmore → licensed_ip_trends (movie)",
    "Taco Bell → licensed_ip_trends (restaurant brand)",
]


def create_review_prompt(trends: dict) -> str:
    """Create the review prompt for testing."""
    all_trends = []
    for category, trend_list in trends.items():
        for trend in trend_list:
            all_trends.append({
                "category": category,
                **trend
            })

    return f"""You are reviewing trend groupings for quality issues. Analyze ALL trends across ALL categories.

CURRENT TRENDS ({len(all_trends)} total):
{json.dumps(all_trends, indent=2)}

TASKS - Find and fix these issues:

1. DUPLICATE DETECTION
   - Flag any keyword appearing in MULTIPLE trends
   - Flag any trend NAME appearing in multiple categories

2. LICENSED IP DETECTION (use your knowledge - do NOT rely on hardcoded lists)
   Move to licensed_ip_trends if the trend references:
   - TV shows (reality shows like Survivor, Love Island; scripted; kids shows; streaming)
   - Movies and film franchises (Happy Gilmore, etc.)
   - Commercial brands, restaurants, products (Taco Bell, Squishmallow, etc.)
   - Video games and gaming franchises
   - YouTube channels and online creators (Gracie's Corner, etc.)
   - Music artists when using their name/tour/album (Eras Tour, etc.)
   - K-Pop groups or media
   - Sports teams (NFL, NBA, specific team names)

3. CATCH-ALL DETECTION - Split these into specific trends:
   - Multiple distinct cultures in one trend (Hawaiian/Luau ≠ Mexican/Fiesta ≠ Western/Cowboy ≠ Nautical)
   - Multiple distinct sports in one trend (Soccer ≠ Baseball ≠ Football ≠ Basketball)
   - Generic names like "Cultural Celebration", "Sports Party", "Cultural Fiesta"

4. MISCLASSIFICATION DETECTION
   - Age-specific themes in wrong category (Sweet 16 should be birthday_trends, not kids)
   - Kids themes should be in kids_party_trends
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
- Return the COMPLETE corrected_trends object with ALL categories
- For licensed IP, set can_produce: false and add adjacent_opportunity
- When splitting catch-alls, create NEW specific trends with the split keywords
- Ensure every trend has: trend_name, keywords, signal_strength, can_produce, notes

Respond ONLY with valid JSON."""


def test_model(client: OpenAI, model: str, prompt: str) -> dict:
    """Test a single model and return results."""
    print(f"\n{'='*60}")
    print(f"Testing model: {model}")
    print(f"{'='*60}")

    start_time = time.time()

    # GPT-5 series models don't support temperature parameter
    use_temperature = not model.startswith("gpt-5")

    try:
        kwargs = {
            "model": model,
            "messages": [
                {"role": "system", "content": "You are a trend analyst. Respond only with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"}
        }
        if use_temperature:
            kwargs["temperature"] = 0.2

        response = client.chat.completions.create(**kwargs)

        elapsed = time.time() - start_time
        content = response.choices[0].message.content
        result = json.loads(content)

        # Extract metrics
        issues = result.get("issues_found", [])
        corrected = result.get("corrected_trends", {})

        # Count trends in licensed_ip after correction
        licensed_ip_count = len(corrected.get("licensed_ip_trends", []))

        # Check for split catch-alls
        general_trends = corrected.get("general_party_trends", [])
        general_trend_names = [t.get("trend_name", "") for t in general_trends]

        has_cultural_fiesta = any("cultural" in n.lower() and "fiesta" in n.lower() for n in general_trend_names)
        has_sports_party = any("sports party" in n.lower() for n in general_trend_names)

        # Check for specific cultural splits
        has_luau = any("luau" in n.lower() or "hawaiian" in n.lower() for n in general_trend_names)
        has_fiesta_separate = any("fiesta" in n.lower() and "cultural" not in n.lower() for n in general_trend_names)
        has_western = any("western" in n.lower() or "cowboy" in n.lower() for n in general_trend_names)

        # Check for specific sports splits
        has_soccer = any("soccer" in n.lower() for n in general_trend_names)
        has_baseball = any("baseball" in n.lower() for n in general_trend_names)
        has_football = any("football" in n.lower() for n in general_trend_names)

        print(f"\nTime: {elapsed:.2f}s")
        print(f"Issues found: {len(issues)}")
        print(f"Licensed IP trends after fix: {licensed_ip_count}")
        print(f"Cultural Fiesta catch-all still exists: {has_cultural_fiesta}")
        print(f"Sports Party catch-all still exists: {has_sports_party}")
        print(f"Split into specific trends:")
        print(f"  - Luau/Hawaiian: {has_luau}")
        print(f"  - Fiesta (separate): {has_fiesta_separate}")
        print(f"  - Western/Cowboy: {has_western}")
        print(f"  - Soccer: {has_soccer}")
        print(f"  - Baseball: {has_baseball}")
        print(f"  - Football: {has_football}")

        print(f"\nIssues detected:")
        for issue in issues:
            print(f"  - [{issue.get('type')}] {issue.get('description')}")

        # Check what got moved to licensed_ip
        print(f"\nLicensed IP trends after correction:")
        for trend in corrected.get("licensed_ip_trends", []):
            print(f"  - {trend.get('trend_name')}")

        return {
            "model": model,
            "time": elapsed,
            "issues_count": len(issues),
            "issues": issues,
            "licensed_ip_count": licensed_ip_count,
            "cultural_fiesta_exists": has_cultural_fiesta,
            "sports_party_exists": has_sports_party,
            "has_luau_split": has_luau,
            "has_fiesta_split": has_fiesta_separate,
            "has_western_split": has_western,
            "has_soccer_split": has_soccer,
            "has_baseball_split": has_baseball,
            "has_football_split": has_football,
            "corrected_trends": corrected,
            "success": True
        }

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"ERROR: {e}")
        return {
            "model": model,
            "time": elapsed,
            "error": str(e),
            "success": False
        }


def score_result(result: dict) -> int:
    """Score a model's result based on how many issues it caught."""
    if not result.get("success"):
        return 0

    score = 0

    # Points for finding issues
    score += result.get("issues_count", 0) * 5

    # Points for licensed IP moves (expected: ~7-8 items should move)
    # Starting with 1 (Frozen), should end with ~8
    licensed_count = result.get("licensed_ip_count", 0)
    if licensed_count >= 8:
        score += 30  # Caught all or most
    elif licensed_count >= 5:
        score += 20
    elif licensed_count >= 3:
        score += 10

    # Penalty for keeping catch-alls
    if result.get("cultural_fiesta_exists"):
        score -= 15
    if result.get("sports_party_exists"):
        score -= 15

    # Points for splitting cultural themes
    if result.get("has_luau_split"):
        score += 5
    if result.get("has_fiesta_split"):
        score += 5
    if result.get("has_western_split"):
        score += 5

    # Points for splitting sports
    if result.get("has_soccer_split"):
        score += 5
    if result.get("has_baseball_split"):
        score += 5
    if result.get("has_football_split"):
        score += 5

    return score


def main():
    print("="*60)
    print("MODEL COMPARISON TEST FOR QUALITY REVIEW PASS")
    print("="*60)
    print(f"\nExpected issues to find:")
    for issue in EXPECTED_ISSUES:
        print(f"  - {issue}")

    client = OpenAI(api_key=OPENAI_API_KEY)
    prompt = create_review_prompt(TEST_TRENDS)

    results = []
    for model in MODELS_TO_TEST:
        result = test_model(client, model, prompt)
        results.append(result)

    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)

    for result in results:
        if result.get("success"):
            score = score_result(result)
            print(f"\n{result['model']}:")
            print(f"  Time: {result['time']:.2f}s")
            print(f"  Issues found: {result['issues_count']}")
            print(f"  Licensed IP after: {result['licensed_ip_count']}")
            print(f"  Catch-alls removed: Cultural={not result['cultural_fiesta_exists']}, Sports={not result['sports_party_exists']}")
            print(f"  SCORE: {score}")
        else:
            print(f"\n{result['model']}: FAILED - {result.get('error')}")

    # Recommendation
    print("\n" + "="*60)
    print("RECOMMENDATION")
    print("="*60)

    successful = [r for r in results if r.get("success")]
    if successful:
        best = max(successful, key=lambda r: score_result(r))
        print(f"\nBest model: {best['model']} (score: {score_result(best)})")

        # Also show cost/speed tradeoff
        fastest = min(successful, key=lambda r: r["time"])
        print(f"Fastest model: {fastest['model']} ({fastest['time']:.2f}s)")

    # Save results
    with open("output/model_comparison_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nDetailed results saved to output/model_comparison_results.json")


if __name__ == "__main__":
    main()
