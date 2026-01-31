"""
Verify v3 quality review fixes and compare to v2.
"""

import json
from collections import defaultdict

def load_trends(filepath):
    with open(filepath) as f:
        return json.load(f)

def find_duplicate_keywords(trends_by_category):
    """Find keywords appearing in multiple trends."""
    keyword_locations = defaultdict(list)

    for category, trends in trends_by_category.items():
        for trend in trends:
            trend_name = trend.get("trend_name", "Unknown")
            for kw in trend.get("keywords", []):
                keyword_locations[kw].append(f"{category}:{trend_name}")

    duplicates = {k: v for k, v in keyword_locations.items() if len(v) > 1}
    return duplicates

def find_duplicate_trend_names(trends_by_category):
    """Find trend names appearing in multiple categories."""
    name_locations = defaultdict(list)

    for category, trends in trends_by_category.items():
        for trend in trends:
            name = trend.get("trend_name", "Unknown")
            name_locations[name].append(category)

    duplicates = {k: v for k, v in name_locations.items() if len(v) > 1}
    return duplicates

def check_licensed_ip(trends_by_category):
    """Check if known licensed IP is in licensed_ip_trends."""
    known_licensed_ip = [
        "survivor", "love island", "happy gilmore", "taco bell",
        "gracie's corner", "gracies corner", "squishmallow",
        "eras tour", "taylor swift", "bluey", "paw patrol",
        "minecraft", "roblox", "fortnite", "pokemon", "disney",
        "frozen", "barbie", "cocomelon"
    ]

    # Get all trends NOT in licensed_ip_trends
    issues = []
    for category, trends in trends_by_category.items():
        if category == "licensed_ip_trends":
            continue
        for trend in trends:
            # Skip if already marked as can_produce=false (properly flagged)
            if not trend.get("can_produce", True):
                continue

            trend_name = trend.get("trend_name", "").lower()
            keywords = " ".join(trend.get("keywords", [])).lower()
            combined = trend_name + " " + keywords

            for ip in known_licensed_ip:
                if ip in combined:
                    issues.append(f"{category}: '{trend.get('trend_name')}' contains '{ip}'")

    return issues

def check_catchalls(trends_by_category):
    """Check for catch-all trend names."""
    forbidden_names = [
        "cultural fiesta", "cultural celebration", "sports party",
        "themed party", "party essentials", "miscellaneous"
    ]

    issues = []
    for category, trends in trends_by_category.items():
        for trend in trends:
            trend_name = trend.get("trend_name", "").lower()
            for forbidden in forbidden_names:
                if forbidden in trend_name:
                    issues.append(f"{category}: '{trend.get('trend_name')}'")

    return issues

def check_misclassifications(trends_by_category):
    """Check for known misclassifications."""
    issues = []

    # Sweet 16 should be in birthday_trends, not kids_party_trends
    for trend in trends_by_category.get("kids_party_trends", []):
        if "sweet 16" in trend.get("trend_name", "").lower():
            issues.append("Sweet 16 in kids_party_trends (should be birthday_trends)")
        for kw in trend.get("keywords", []):
            if "sweet 16" in kw.lower():
                issues.append(f"Keyword '{kw}' in kids_party_trends (should be birthday_trends)")

    return issues

def count_stats(trends_by_category):
    """Count basic stats."""
    total_trends = 0
    total_keywords = 0
    licensed_ip_count = 0

    for category, trends in trends_by_category.items():
        total_trends += len(trends)
        for trend in trends:
            total_keywords += len(trend.get("keywords", []))
            if not trend.get("can_produce", True):
                licensed_ip_count += 1

    return {
        "total_trends": total_trends,
        "total_keywords": total_keywords,
        "licensed_ip_trends": licensed_ip_count
    }

def main():
    print("="*70)
    print("VERIFICATION: v2 vs v3 COMPARISON")
    print("="*70)

    v2 = load_trends("output/trend_groupings_v2.json")
    v3 = load_trends("output/trend_groupings_v3.json")

    # Stats comparison
    print("\n## STATS COMPARISON")
    print("-"*70)
    v2_stats = count_stats(v2)
    v3_stats = count_stats(v3)

    print(f"{'Metric':<30} {'v2':>15} {'v3':>15} {'Change':>10}")
    print("-"*70)
    print(f"{'Total Trends':<30} {v2_stats['total_trends']:>15} {v3_stats['total_trends']:>15} {v3_stats['total_trends']-v2_stats['total_trends']:>+10}")
    print(f"{'Total Keywords':<30} {v2_stats['total_keywords']:>15} {v3_stats['total_keywords']:>15} {v3_stats['total_keywords']-v2_stats['total_keywords']:>+10}")
    print(f"{'Licensed IP (can_produce=false)':<30} {v2_stats['licensed_ip_trends']:>15} {v3_stats['licensed_ip_trends']:>15} {v3_stats['licensed_ip_trends']-v2_stats['licensed_ip_trends']:>+10}")

    # Duplicate keywords
    print("\n## DUPLICATE KEYWORDS")
    print("-"*70)
    v2_dupes = find_duplicate_keywords(v2)
    v3_dupes = find_duplicate_keywords(v3)
    print(f"v2: {len(v2_dupes)} duplicate keywords")
    print(f"v3: {len(v3_dupes)} duplicate keywords")
    if v3_dupes:
        print("\nRemaining duplicates in v3:")
        for kw, locs in list(v3_dupes.items())[:5]:
            print(f"  - '{kw}' in: {', '.join(locs)}")
        if len(v3_dupes) > 5:
            print(f"  ... and {len(v3_dupes)-5} more")

    # Duplicate trend names
    print("\n## DUPLICATE TREND NAMES")
    print("-"*70)
    v2_name_dupes = find_duplicate_trend_names(v2)
    v3_name_dupes = find_duplicate_trend_names(v3)
    print(f"v2: {len(v2_name_dupes)} duplicate trend names")
    print(f"v3: {len(v3_name_dupes)} duplicate trend names")
    if v3_name_dupes:
        print("\nRemaining duplicates in v3:")
        for name, cats in v3_name_dupes.items():
            print(f"  - '{name}' in: {', '.join(cats)}")

    # Licensed IP check
    print("\n## LICENSED IP OUTSIDE licensed_ip_trends")
    print("-"*70)
    v2_ip_issues = check_licensed_ip(v2)
    v3_ip_issues = check_licensed_ip(v3)
    print(f"v2: {len(v2_ip_issues)} issues")
    print(f"v3: {len(v3_ip_issues)} issues")
    if v3_ip_issues:
        print("\nRemaining issues in v3:")
        for issue in v3_ip_issues[:10]:
            print(f"  - {issue}")
        if len(v3_ip_issues) > 10:
            print(f"  ... and {len(v3_ip_issues)-10} more")

    # Catch-all check
    print("\n## CATCH-ALL TREND NAMES")
    print("-"*70)
    v2_catchalls = check_catchalls(v2)
    v3_catchalls = check_catchalls(v3)
    print(f"v2: {len(v2_catchalls)} catch-all trends")
    print(f"v3: {len(v3_catchalls)} catch-all trends")
    if v3_catchalls:
        print("\nRemaining catch-alls in v3:")
        for issue in v3_catchalls:
            print(f"  - {issue}")

    # Misclassification check
    print("\n## MISCLASSIFICATIONS")
    print("-"*70)
    v2_misclass = check_misclassifications(v2)
    v3_misclass = check_misclassifications(v3)
    print(f"v2: {len(v2_misclass)} misclassifications")
    print(f"v3: {len(v3_misclass)} misclassifications")
    if v3_misclass:
        print("\nRemaining issues in v3:")
        for issue in v3_misclass:
            print(f"  - {issue}")

    # Summary
    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)

    issues_fixed = (
        (len(v2_dupes) - len(v3_dupes)) +
        (len(v2_name_dupes) - len(v3_name_dupes)) +
        (len(v2_ip_issues) - len(v3_ip_issues)) +
        (len(v2_catchalls) - len(v3_catchalls)) +
        (len(v2_misclass) - len(v3_misclass))
    )

    remaining_issues = len(v3_dupes) + len(v3_name_dupes) + len(v3_ip_issues) + len(v3_catchalls) + len(v3_misclass)

    print(f"Issues fixed from v2 to v3: {issues_fixed}")
    print(f"Remaining issues in v3: {remaining_issues}")

    if remaining_issues == 0:
        print("\n✅ ALL CHECKS PASSED!")
    else:
        print(f"\n⚠️  {remaining_issues} issues remaining - may need iteration")

if __name__ == "__main__":
    main()
