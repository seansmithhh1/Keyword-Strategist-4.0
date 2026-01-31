"""
Investigate missed themes from merch team report.
Check if keywords exist in raw data and trend pool.
"""

import csv
import json
from collections import defaultdict

# Missed themes to search for - key search terms (expanded)
MISSED_THEMES = {
    # Birthday themes
    "aging like fine wine": ["aging like fine wine", "fine wine", "wine birthday", "wine party"],
    "aged to perfection": ["aged to perfection", "whiskey", "bourbon"],
    "fall birthday": ["fall birthday", "autumn birthday", "fall party", "pumpkin birthday"],
    "halloween birthday": ["halloween birthday", "spooky birthday", "halloween party"],
    "boo you're two": ["boo you're two", "boo youre two", "boo two", "spooky two"],
    "ballerina": ["ballerina", "ballet", "tutu"],
    "medieval": ["medieval", "knight", "castle", "dragon"],
    "birthday crowns": ["birthday crown", "crown party", "party crown", "tiara"],
    "strawberry": ["strawberry", "berry"],
    "berry first birthday": ["berry first", "berry 1st", "berry one", "berry sweet"],
    "berry sweet baby": ["berry sweet", "strawberry baby", "strawberry shower"],
    "30th birthday": ["30th", "thirty", "dirty thirty"],
    "40th birthday": ["40th", "forty", "fabulous forty"],
    "50th birthday": ["50th", "fifty"],
    "70th birthday": ["70th", "seventy"],

    # Bachelorette/Bridal
    "bride fuzzy socks": ["bride sock", "fuzzy sock", "bridal sock"],
    "love is brewing": ["love is brewing", "brewing"],
    "fall in love bridal": ["fall in love", "fall bridal"],
    "snow in love": ["snow in love", "winter bridal", "winter bride"],
    "apres ski": ["apres ski", "ski bach", "ski party", "slope"],
    "boots and bubbly": ["boots and bubbly", "boots bubbly", "cowgirl bridal"],
    "miss to mrs": ["miss to mrs", "miss mrs", "from miss"],
    "she found her boo": ["found her boo", "boo bridal", "boo bride"],
    "halloween bridal": ["halloween bridal", "halloween bride", "spooky bridal"],
    "bride sweatshirt": ["bride sweatshirt", "bridal sweatshirt", "wifey sweatshirt"],
    "espresso martini": ["espresso martini", "martini", "espresso"],

    # Holiday/Seasonal
    "dia de los muertos": ["dia de los muertos", "day of the dead", "sugar skull", "muertos"],
    "trunk or treat": ["trunk or treat", "trunk treat"],
    "thanksgiving": ["thanksgiving"],
    "girlsgiving": ["girlsgiving", "girls giving"],
    "veterans day": ["veterans day", "veteran"],

    # Aesthetic/Era
    "celestial": ["celestial", "moon and stars", "astrology"],
    "speakeasy": ["speakeasy", "1920", "roaring 20", "gatsby", "great gatsby"],
    "prohibition": ["prohibition"],
    "two to the moon": ["two to the moon", "moon two", "space two"],
    "over the moon baby shower": ["over the moon", "moon baby"],

    # Drink themes
    "gimme one margarita": ["gimme one margarita", "one margarita", "margarita one"],

    # Sports
    "f1": ["f1 ", "formula 1", "formula one", "race car"],

    # Life events
    "divorce party": ["divorce", "freedom party", "newly single", "single party"],
    "retirement": ["retirement", "retiring", "retired"],

    # Licensed IP to watch
    "betty boop": ["betty boop"],
    "stray kids": ["stray kids", "skz party"],
    "twilight": ["twilight"],
    "gilmore girls": ["gilmore", "stars hollow"],
}

def load_raw_data(filepath):
    """Load raw Amazon keyword data."""
    keywords = []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for i, row in enumerate(reader):
                # Skip header rows (first 2 rows)
                if i < 2:
                    continue
                # Keyword is in column index 2 (3rd column)
                if len(row) > 2:
                    kw = row[2].strip().lower()
                    if kw and kw != '':
                        keywords.append({
                            'keyword': kw,
                            'full_row': row
                        })
    except Exception as e:
        print(f"Error loading {filepath}: {e}")
    return keywords

def load_trend_pool(filepath):
    """Load trend pool CSV."""
    keywords = []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                kw = row.get('keyword', '').lower()
                if kw:
                    keywords.append({
                        'keyword': kw,
                        'trend_score': row.get('trend_score', ''),
                        'trend_tier': row.get('trend_tier', ''),
                        'best_rank': row.get('best_rank', ''),
                        'primary_category': row.get('primary_trend_category', ''),
                        'full_row': row
                    })
    except Exception as e:
        print(f"Error loading {filepath}: {e}")
    return keywords

def load_v3_output(filepath):
    """Load v3 trend groupings."""
    with open(filepath, 'r') as f:
        return json.load(f)

def search_for_theme(theme_name, search_terms, data, data_type="raw"):
    """Search for a theme in the data."""
    matches = []
    for item in data:
        kw = item['keyword']
        for term in search_terms:
            if term.lower() in kw:
                matches.append(item)
                break
    return matches

def main():
    print("="*80)
    print("INVESTIGATION: MISSED THEMES IN RAW DATA")
    print("="*80)

    # Load data
    print("\nLoading data...")
    raw_data = load_raw_data("Test Data/Full-data-AMZ 2025 Party KW Tracking - Topline Party AMZ KW Tracker.csv")
    trend_pool = load_trend_pool("output/trend_pool.csv")
    v3_output = load_v3_output("output/trend_groupings_v3.json")

    print(f"Raw data: {len(raw_data)} keywords")
    print(f"Trend pool: {len(trend_pool)} keywords")

    # Get all keywords in v3 output
    v3_keywords = set()
    for category, trends in v3_output.items():
        for trend in trends:
            for kw in trend.get('keywords', []):
                v3_keywords.add(kw.lower())
    print(f"V3 output: {len(v3_keywords)} unique keywords")

    # Results storage
    results = {
        'in_raw_only': [],        # In raw data but not in trend pool or v3
        'in_pool_not_v3': [],     # In trend pool but didn't make it to v3
        'in_v3': [],              # Made it all the way to v3 (shouldn't happen for "missed")
        'not_in_data': [],        # Not in our data at all
    }

    print("\n" + "="*80)
    print("DETAILED ANALYSIS BY THEME")
    print("="*80)

    for theme_name, search_terms in MISSED_THEMES.items():
        raw_matches = search_for_theme(theme_name, search_terms, raw_data)
        pool_matches = search_for_theme(theme_name, search_terms, trend_pool)

        # Check if any made it to v3
        v3_matches = []
        for match in raw_matches:
            if match['keyword'] in v3_keywords:
                v3_matches.append(match['keyword'])

        print(f"\n### {theme_name.upper()}")
        print(f"Search terms: {search_terms}")
        print(f"Raw data matches: {len(raw_matches)}")
        print(f"Trend pool matches: {len(pool_matches)}")
        print(f"In v3 output: {len(v3_matches)}")

        if len(raw_matches) == 0 and len(pool_matches) == 0:
            results['not_in_data'].append({
                'theme': theme_name,
                'search_terms': search_terms,
                'reason': 'Keywords do not exist in Amazon data'
            })
            print("  STATUS: NOT IN DATA - Keywords don't exist in our Amazon dataset")

        elif len(raw_matches) == 0 and len(pool_matches) > 0:
            # Pool has matches (from categorized/scored data), even if raw doesn't show them
            results['in_pool_not_v3'].append({
                'theme': theme_name,
                'search_terms': search_terms,
                'pool_count': len(pool_matches),
                'sample_keywords': [m['keyword'] for m in pool_matches[:5]],
                'pool_details': [{
                    'keyword': m['keyword'],
                    'trend_score': m['trend_score'],
                    'trend_tier': m['trend_tier'],
                    'category': m['primary_category']
                } for m in pool_matches[:5]],
                'reason': 'In trend pool but AI grouping did not surface this as a distinct trend'
            })
            print("  STATUS: IN POOL BUT MISSED - Keywords in trend pool but AI didn't group them")
            print(f"  Pool keywords:")
            for m in pool_matches[:5]:
                print(f"    - {m['keyword']} (score: {m['trend_score']}, tier: {m['trend_tier']}, cat: {m['primary_category']})")

        elif len(pool_matches) == 0:
            # In raw but not in trend pool - filtered out by scoring
            results['in_raw_only'].append({
                'theme': theme_name,
                'search_terms': search_terms,
                'raw_count': len(raw_matches),
                'sample_keywords': [m['keyword'] for m in raw_matches[:5]],
                'reason': 'Filtered out during scoring phase - did not meet trend thresholds'
            })
            print("  STATUS: FILTERED BY SCORING - Keywords exist but didn't score high enough")
            print(f"  Sample raw keywords: {[m['keyword'] for m in raw_matches[:3]]}")

        elif len(v3_matches) == 0:
            # In pool but not in v3 - AI didn't group them
            results['in_pool_not_v3'].append({
                'theme': theme_name,
                'search_terms': search_terms,
                'pool_count': len(pool_matches),
                'sample_keywords': [m['keyword'] for m in pool_matches[:5]],
                'pool_details': [{
                    'keyword': m['keyword'],
                    'trend_score': m['trend_score'],
                    'trend_tier': m['trend_tier'],
                    'category': m['primary_category']
                } for m in pool_matches[:5]],
                'reason': 'In trend pool but AI grouping did not surface this as a distinct trend'
            })
            print("  STATUS: AI MISSED - Keywords in trend pool but not grouped into a trend")
            print(f"  Pool keywords:")
            for m in pool_matches[:5]:
                print(f"    - {m['keyword']} (score: {m['trend_score']}, tier: {m['trend_tier']}, cat: {m['primary_category']})")
        else:
            results['in_v3'].append({
                'theme': theme_name,
                'v3_keywords': v3_matches
            })
            print("  STATUS: CAPTURED - Actually in v3 output")
            print(f"  V3 keywords: {v3_matches[:3]}")

    # Summary report
    print("\n" + "="*80)
    print("SUMMARY REPORT")
    print("="*80)

    print(f"\n## NOT IN DATA ({len(results['not_in_data'])} themes)")
    print("These keywords simply don't exist in our Amazon search data.")
    print("The merch team likely got these from internal sales data or other sources.")
    for item in results['not_in_data']:
        print(f"  - {item['theme']}")

    print(f"\n## FILTERED BY SCORING ({len(results['in_raw_only'])} themes)")
    print("Keywords exist in raw data but were filtered out by scoring thresholds.")
    print("These didn't meet our trend criteria (YoY growth, rank, momentum).")
    for item in results['in_raw_only']:
        print(f"  - {item['theme']} ({item['raw_count']} raw keywords)")

    print(f"\n## AI GROUPING MISSED ({len(results['in_pool_not_v3'])} themes)")
    print("Keywords made it to trend pool but AI didn't group them into a distinct trend.")
    print("This is an AI/prompt issue - the data was there but not surfaced.")
    for item in results['in_pool_not_v3']:
        print(f"  - {item['theme']} ({item['pool_count']} pool keywords)")
        for detail in item['pool_details'][:2]:
            print(f"      {detail['keyword']} - score:{detail['trend_score']}, tier:{detail['trend_tier']}")

    print(f"\n## ACTUALLY CAPTURED ({len(results['in_v3'])} themes)")
    print("These were marked as 'missed' but are actually in v3 output.")
    for item in results['in_v3']:
        print(f"  - {item['theme']}: {item['v3_keywords'][:2]}")

    # Save detailed results
    with open('output/missed_themes_investigation.json', 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nDetailed results saved to: output/missed_themes_investigation.json")

if __name__ == "__main__":
    main()
