"""
Configuration for Keyword Trend Scoring System
Defines weights, thresholds, generic patterns, and brand-relevant motifs
"""

# =============================================================================
# SCORING WEIGHTS (must sum to 1.0)
# =============================================================================

SCORING_WEIGHTS = {
    "yoy_pct": 0.25,           # YoY% - validates sustained/new trends (highest)
    "new_keyword_bonus": 0.20,  # No LY data = potentially new trend (big signal)
    "mom_pct": 0.15,           # MoM% - recent momentum
    "novelty_specificity": 0.15, # Penalize generic, boost specific motifs
    "rank_quality": 0.10,       # Amazon rank (log scale)
    "rank_improvement": 0.10,   # Is rank getting better over time
    "growth_consistency": 0.05, # How many periods show growth
}

# =============================================================================
# TIER THRESHOLDS
# =============================================================================

TIER_THRESHOLDS = {
    "HOT": 75,      # Top trending: new + strong momentum OR established + exceptional growth
    "RISING": 62,   # Solid YoY + positive MoM, rank improving
    "WATCHING": 48, # Some positive signals, worth monitoring
    "STABLE": 0,    # Established keyword, steady performance
}

# =============================================================================
# AMAZON RANK SCALE (for rank_quality scoring)
# =============================================================================

# Rank thresholds and their quality scores (0-100)
RANK_QUALITY_SCALE = {
    10_000: 100,      # < 10k = incredible demand
    50_000: 85,       # < 50k = great demand
    100_000: 70,      # < 100k = very good demand
    500_000: 50,      # < 500k = good demand
    1_000_000: 30,    # < 1M = moderate demand
    1_500_000: 15,    # < 1.5M = low demand
    2_000_000: 5,     # > 1.5M = very low demand (data excludes >2M)
}

# =============================================================================
# GROWTH METRIC CAPS (to handle extreme outliers)
# =============================================================================

GROWTH_CAPS = {
    "min_pct": -90,    # Floor for percentage changes
    "max_pct": 500,    # Ceiling for percentage changes
}

# =============================================================================
# GENERIC KEYWORD PATTERNS (penalize these)
# High-volume but not insight-generating keywords
# =============================================================================

GENERIC_PATTERNS = [
    # Core generic terms (exact match or as sole descriptor)
    "party decorations",
    "birthday party decorations",
    "party supplies",
    "birthday party supplies",
    "party favors",
    "party plates",
    "party cups",
    "party napkins",
    "party games",
    "party essentials",
    "party accessories",
    "party items",
    "party stuff",
    "party kit",
    "party pack",
    "party set",
    # Generic occasions without specificity
    "birthday party",
    "birthday decorations",
    "birthday supplies",
    # Highly generic single-word patterns
    "party",
    "birthday",
    "decorations",
    "supplies",
]

# Words that indicate genericness when they're the ONLY modifier
GENERIC_MODIFIERS = [
    "for kids",
    "for adults",
    "for girls",
    "for boys",
    "for women",
    "for men",
    "bulk",
    "wholesale",
    "cheap",
    "small",
    "large",
    "mini",
]

# =============================================================================
# BRAND-RELEVANT MOTIF FAMILIES (boost these)
# From Brand Bible - high-value trends to hunt for
# =============================================================================

# xo, Fetti (adult lane): Women 25-40, bachelorettes, bridal, milestone birthdays
ADULT_LANE_MOTIFS = {
    # Drink-led themes
    "drinks": [
        "espresso martini", "martini", "aperol spritz", "aperol", "spritz",
        "wine", "wine night", "prosecco", "champagne", "mimosa", "margarita",
        "cocktail", "whiskey", "bourbon", "tequila", "seltzer", "beer",
    ],
    # Location + season
    "location_season": [
        "ski", "slopes", "après ski", "apres ski", "mountain", "aspen",
        "beach", "tropical", "palm springs", "cabo", "miami", "vegas",
        "lake", "hamptons", "coastal", "nautical",
    ],
    # Aesthetic hooks
    "aesthetics": [
        "coquette", "bow", "bows", "ribbon", "lace",
        "cherry", "cherries",
        "emerald", "sage", "olive",
        "lavender", "lilac", "mauve",
        "blush", "dusty rose", "rose gold",
        "disco", "mirrorball", "glitter",
        "boho", "bohemian", "macrame",
        "minimalist", "modern", "chic",
    ],
    # Pop-culture adjacent
    "pop_culture": [
        "eras", "taylor", "swiftie", "reputation",
        "guts", "olivia",
        "barbie", "malibu",
        "bridgerton", "regency",
    ],
    # Phrase-driven hooks
    "phrases": [
        "last toast", "final fling", "last rodeo",
        "girls night", "girls' night", "girls night in",
        "bride tribe", "bride squad",
        "wifey", "mrs", "future mrs",
        "dirty thirty", "thirty flirty",
        "lucky in love", "last fling",
    ],
    # Soft motifs
    "soft_motifs": [
        "butterfly", "butterflies",
        "celestial", "moon", "stars", "starry",
        "floral", "flower", "flowers", "botanical",
        "garden", "greenery",
        "pearl", "pearls", "opalescent",
    ],
    # Bachelorette/bridal specifics
    "bridal": [
        "bachelorette", "bridal shower", "bridal",
        "bride to be", "engagement",
        "nash bash", "nashville",
        "austin bachelorette", "scottsdale",
        "bach", "bach party",
    ],
    # Milestone occasions
    "milestones": [
        "sweet 16", "sweet sixteen",
        "quinceañera", "quinceanera",
        "30th", "40th", "50th", "21st",
        "thirty", "forty", "fifty",
    ],
}

# Petit Fetti (kids lane): Parents planning kids parties ages 3-12
KIDS_LANE_MOTIFS = {
    # Popular kids characters (non-licensed trends to track)
    "character_adjacent": [
        "dinosaur", "dino", "t-rex", "trex",
        "unicorn", "rainbow unicorn",
        "mermaid", "under the sea",
        "safari", "jungle", "zoo",
        "princess", "prince", "castle",
        "superhero", "hero",
        "space", "astronaut", "rocket",
        "pirate", "treasure",
        "fairy", "fairies", "enchanted",
    ],
    # Activity themes
    "activities": [
        "tea party", "tea time",
        "art party", "painting party", "craft",
        "slime", "slime party",
        "dance party", "disco",
        "pool party", "splash",
        "sleepover", "slumber party", "pajama",
        "camping", "camp out",
        "sports", "soccer", "basketball", "baseball",
    ],
    # Color/aesthetic for kids
    "kids_aesthetics": [
        "pastel", "pastel rainbow",
        "groovy", "retro",
        "daisy", "daisies", "sunflower",
        "ice cream", "donut", "candy",
        "balloon", "balloon garland",
    ],
    # Age milestones
    "age_milestones": [
        "first birthday", "1st birthday", "one",
        "wild one", "two wild", "young wild three",
        "onederland", "winter onederland",
    ],
}

# =============================================================================
# NON-PARTY EXCLUSIONS
# These categories should be excluded from scoring entirely
# =============================================================================

EXCLUDE_NON_PARTY = [
    "Non-Party: Entertainment",
    "Non-Party: Brand",
]

# =============================================================================
# DATA COLUMN MAPPINGS
# Maps Q3 monthly/weekly data columns
# =============================================================================

# Monthly columns: For Q3 we want JUL, AUG, SEP
# Format in CSV: "MONTH YEAR RANK", "MONTH", "LY", "MoM%", "YoY%"
Q3_MONTHS = ["JUL", "AUG", "SEP"]

# Weekly columns: For Q3 we want WK 26 (late Jun), WK 31, WK 35, WK 39
# Format in CSV: "WK XX", "WK XX Rank", "LY", "MoM%", "YoY%"
Q3_WEEKS = ["WK 26", "WK 31", "WK 35", "WK 39"]

# =============================================================================
# OUTPUT CONFIGURATION
# =============================================================================

OUTPUT_DIR = "output"
KEYWORD_OUTPUT_FILE = "q3_keyword_trends.csv"
THEME_OUTPUT_FILE = "q3_theme_trends.csv"

# =============================================================================
# NOVELTY SCORING PARAMETERS
# =============================================================================

NOVELTY_PARAMS = {
    # Base score for all keywords
    "base_score": 50,

    # Penalty for matching generic patterns (subtracted from score)
    "generic_penalty": 30,

    # Bonus for having a non-empty identifier (added to score)
    "identifier_bonus": 20,

    # Bonus for matching brand-relevant motifs (added to score)
    "motif_bonus": 25,

    # Bonus for multi-word specific phrases (3+ words, not generic)
    "multi_word_bonus": 10,

    # Penalty cap (don't go below 0)
    "min_score": 0,

    # Bonus cap (don't exceed 100)
    "max_score": 100,
}

# =============================================================================
# BUBBLE-UP TRACKS (Phase 2)
# Keywords qualify through multiple independent tracks
# =============================================================================

# TIGHTENED for ~500 keyword pool (test-first approach)
BUBBLE_UP_TRACKS = {
    "HOT": {
        "description": "Top composite scorers",
        "criteria": {"score_min": 75},
    },
    "RISING": {
        "description": "Solid growth signals",
        "criteria": {"score_min": 70},  # was 62
    },
    "NEW_STRONG": {
        "description": "Emerging trends with strong demand",
        "criteria": {"is_new": True, "rank_max": 5_000},  # was 50k, then 15k - tightened to ~500 pool
    },
    "ESTABLISHED_WINNERS": {
        "description": "Top performers on Amazon",
        "criteria": {"rank_max": 500},  # was 1k
    },
    "STRONG_MOMENTUM": {
        "description": "Exceptional growth rate",
        "criteria": {"mom_min": 100, "yoy_min": 100, "rank_max": 100_000, "or_growth": True},  # was 50%/500k
    },
    "BRAND_RELEVANT": {
        "description": "Strategic fit with Brand Bible motifs (both score+rank required)",
        "criteria": {"motif_match": True, "score_min": 55, "rank_max": 50_000, "and_score_rank": True},  # both required now
    },
    # NEW TRACK: Stable demand themes with high keyword variant counts
    "ESTABLISHED_DEMAND": {
        "description": "Themes with high keyword variant count indicating stable market demand",
        "criteria": {
            "min_variant_count": 5,      # At least 5 raw keywords share this identifier
            "max_rank": 100_000,         # Decent Amazon rank
            "exclude_generic": True,     # Skip generic products
        },
    },
    # DISABLED: Was pulling in too many keywords (2,119 = 73% of pool), breaking API limits
    # "STABLE_DEMAND": {
    #     "description": "Established market demand themes (good rank, stable)",
    #     "criteria": {
    #         "rank_max": 3_000,           # Good demand signal (rank < 3k)
    #         "score_min": 35,             # Not completely flat/declining
    #         "exclude_generic": True,     # Skip generic products
    #     },
    # },
}

# =============================================================================
# AI GROUPING CONFIGURATION
# Settings for GPT-4o trend grouping
# =============================================================================

AI_GROUPING_CONFIG = {
    "batch_size": 200,
    "model": "gpt-4o",           # For initial grouping (speed matters)
    "review_model": "gpt-5.2",   # For quality review pass (accuracy matters)
    "temperature": 0.3,
    "target_trends_per_category": 55,  # 55 × 9 categories = ~495 trends
}

# The 9 trend categories for grouping
TREND_CATEGORIES = [
    "birthday_trends",
    "bachelorette_bridal_trends",
    "emerging_new_trends",
    "kids_party_trends",
    "general_party_trends",
    "licensed_ip_trends",
    "color_story_trends",
    "aesthetic_motif_trends",
    "other_misc_trends",
]

# Category descriptions for AI prompting
CATEGORY_DESCRIPTIONS = {
    "birthday_trends": "Birthday party themes - milestone ages, party types, birthday-specific motifs",
    "bachelorette_bridal_trends": "Bachelorette, bridal shower, engagement - bride-focused celebrations",
    "emerging_new_trends": "New/emerging trends - no LY data or rapid recent growth, novelty items",
    "kids_party_trends": "Kids party themes - characters, activities, age milestones for children",
    "general_party_trends": "General party themes - holidays, seasonal, adult celebrations",
    "licensed_ip_trends": "Licensed IP - Disney, Marvel, TV shows, sports teams (can't produce, but note ADJACENT producible themes)",
    "color_story_trends": "Color stories - specific color palettes, metallics, color combinations",
    "aesthetic_motif_trends": "Aesthetics/motifs - design styles, visual patterns, decorative elements",
    "other_misc_trends": "Other/misc - trends that don't fit above categories",
}

# Licensed IP detection patterns (can't produce)
LICENSED_IP_PATTERNS = [
    # Disney
    "disney", "mickey", "minnie", "frozen", "elsa", "anna", "moana", "encanto",
    "mirabel", "lilo", "stitch", "toy story", "woody", "buzz lightyear",
    "pixar", "cars", "lightning mcqueen", "finding nemo", "dory",
    "little mermaid", "ariel", "cinderella", "belle", "beauty and the beast",
    "lion king", "simba", "aladdin", "jasmine", "tangled", "rapunzel",
    "princess disney", "disney princess", "winnie the pooh", "tigger",
    # Marvel/DC
    "marvel", "avengers", "spider-man", "spiderman", "spider man", "batman",
    "superman", "wonder woman", "captain america", "iron man", "hulk",
    "thor", "black panther", "dc comics",
    # TV/Movies
    "paw patrol", "cocomelon", "bluey", "peppa pig", "sesame street", "elmo",
    "barney", "pokemon", "pikachu", "hello kitty", "spongebob", "minions",
    "harry potter", "star wars", "mandalorian", "baby yoda", "grogu",
    "transformers", "jurassic", "jurassic park", "lego",
    # Sports
    "nfl", "nba", "mlb", "nhl", "super bowl", "team logo",
    # Gaming
    "minecraft", "fortnite", "roblox", "mario", "nintendo", "sonic",
    # Other licensed
    "barbie official", "hot wheels", "my little pony", "care bears",
]

# Pool output configuration
POOL_OUTPUT_FILE = "trend_pool.csv"
GROUPINGS_OUTPUT_FILE = "trend_groupings.json"

# =============================================================================
# PHASE 1 → PHASE 2 TREND CATEGORY MAPPING
# Maps Phase 1 categorization tags to trend categories for pre-assignment
# =============================================================================

PHASE1_TO_TREND_MAPPING = {
    # Map by occasion (highest priority for routing)
    "occasion": {
        "Bachelorette": "bachelorette_bridal_trends",
        "Wedding/Engagement": "bachelorette_bridal_trends",
        "Bridal Shower": "bachelorette_bridal_trends",
        "Milestone Birthday": "birthday_trends",
        "Birthday": "birthday_trends",
        "1st Birthday": "kids_party_trends",
        "Holiday": "general_party_trends",
        "Sports Event": "general_party_trends",
        "Seasonal": "general_party_trends",
        "Baby Shower": "general_party_trends",
        "Graduation": "general_party_trends",
        "Gender Reveal": "general_party_trends",
    },
    # Map by theme_category
    "theme_category": {
        "Licensed IP - TV/Movie": "licensed_ip_trends",
        "Licensed IP - Kids Characters": "licensed_ip_trends",
        "Licensed IP - Gaming": "licensed_ip_trends",
        "Licensed IP - Music/Celebrity": "licensed_ip_trends",
        "Licensed IP - Sports": "licensed_ip_trends",
        "Color": "color_story_trends",
        "Era/Decade": "aesthetic_motif_trends",
        "Theme - Animals": "aesthetic_motif_trends",
        "Theme - Fantasy": "aesthetic_motif_trends",
        "Theme - Activity": "aesthetic_motif_trends",
        "Theme - Nature": "aesthetic_motif_trends",
        "Theme - Food": "aesthetic_motif_trends",
        "Theme - Space/Sci-Fi": "aesthetic_motif_trends",
        "Theme - Sports": "aesthetic_motif_trends",
        "Theme - Travel/Places": "aesthetic_motif_trends",
    },
    # Map by demographic (kids route to kids_party_trends)
    "demographic": {
        "Kids (General)": "kids_party_trends",
        "Kids (Age-Specific)": "kids_party_trends",
        "Kids (Boys)": "kids_party_trends",
        "Kids (Girls)": "kids_party_trends",
    },
}

# Priority order for category assignment (first match wins)
PHASE1_ASSIGNMENT_PRIORITY = [
    "occasion",      # Occasion is most specific
    "theme_category", # Then theme
    "demographic",   # Then demographic
]

# Default category when no Phase 1 tags match
DEFAULT_TREND_CATEGORY = "other_misc_trends"

# =============================================================================
# GENERIC PRODUCT EXCLUSIONS (Phase 2B v2)
# These are product searches, not trends - filter from pool
# =============================================================================

GENERIC_PRODUCT_EXCLUSIONS = [
    # Generic party supplies (no theme)
    "party hats", "party blowers", "party poppers", "party glasses",
    "party balloons", "party banners", "party streamers",
    "party lights", "party backdrop", "party tablecloth",
    "party plates", "party cups", "party napkins",
    "party favor bags", "party favors bulk", "bulk party favors",
    # Serving/tableware (functional, not themed)
    "serving trays for party", "serving bowls for party",
    "cake stands for party", "cylinder stands for party",
    "chair covers for party", "table covers for party",
    "warming trays for buffets party", "utensil holder for party",
    # Generic serving items
    "serving trays", "serving bowls", "cake stands", "cylinder stands",
    "chair covers", "table covers", "warming trays", "utensil holder",
    # Generic occasion terms (too broad)
    "party decorations", "party supplies", "party favors",
    "bachelor party decorations", "bachelor party", "bachelor party favors",
    "bachelorette party decorations", "bachelorette party supplies",
    "bachelorette party accessories", "bachelorette party",
    "birthday party decorations", "birthday party supplies",
    "birthday decorations", "birthday supplies",
    # Generic product types
    "confetti", "balloons", "banners", "streamers", "centerpieces",
    "photo booth props", "tablecloths", "napkins", "plates", "cups",
]

# =============================================================================
# CATEGORY-SPECIFIC HINTS (Phase 2B v2)
# Injected into prompts to guide AI grouping quality
# =============================================================================

CATEGORY_SPECIFIC_HINTS = {
    "bachelorette_bridal_trends": """
DISCOVER THEMES using the pattern types above. For bachelorette/bridal, look for:

- PHRASES: Catchy sayings about marriage, last single moments, bride life
  Patterns: "last [X] before [Y]", "same [X] forever", "[X] til I die"
- POP CULTURE: Movies/shows about weddings, friendships, female empowerment
- AESTHETICS: Bride-specific styles (coquette bride, boho bride, gothic bride, disco bride)
- ACTIVITIES: What bach parties DO (wine tour, spa, beach trip, camping, ski trip)
- DESTINATIONS: Popular bach trip locations create their own themes

DO NOT create themes from:
- Generic product searches like "bachelorette party decorations"
- Product types like "bridal party hangers" or "bachelorette sashes"
- The word "bachelorette" or "bridal" alone is NOT a theme

Every theme must pass the VISUAL IDENTITY TEST.
""",
    "aesthetic_motif_trends": """
DISCOVER AESTHETICS by looking for visual/mood concepts with distinct identities:

- STYLE WORDS: Look for adjectives that describe a visual vibe
  (gothic, boho, coastal, disco, coquette, preppy, cottagecore, Y2K)
- MASHUP AESTHETICS: Combinations create new themes (coastal + cowgirl, disco + bride)
- COLOR-DRIVEN: Some colors have their own aesthetic (blush, sage, terracotta)
- TEXTURE/PATTERN: Specific visual elements (mirrorball, velvet, leopard print)
- CULTURAL MOVEMENTS: Internet aesthetics, TikTok trends, subcultures

DISCOVER emerging aesthetics by finding visual style words paired with party contexts.
"Brain rot" is a 2024-2025 meme/internet culture trend, NOT horror or Halloween.
""",
    "other_misc_trends": """
DISCOVER NICHE THEMES that don't fit other categories:

- LIFE EVENTS: Retirement, farewell, housewarming, promotion, divorce
- ACTIVITY-BASED: Murder mystery, karaoke, game night, movie night
- FOOD-CENTERED: Pizza party, taco night, brunch, tea party
- HOBBY THEMES: Golf, fishing, gardening, book club

EACH distinct concept is its own theme - do NOT combine unrelated items.
DO NOT create catch-all groups like "Themed Party Decorations" or "Miscellaneous Themes".
""",
    "birthday_trends": """
DISCOVER BIRTHDAY THEMES by looking for:

- AGE MILESTONES: Look for age numbers with associated vibes (21st = party, 30 = "dirty thirty", 40 = over the hill or fabulous)
- ERA THEMES: Decades with distinct aesthetics (70s disco, 80s neon, 90s nostalgia, Y2K)
- ACTIVITY THEMES: What happens at the party (spa day, dance party, pool party)
- AESTHETIC THEMES: Visual styles applied to birthdays (boho, groovy, disco, glam)

DO NOT create generic "Birthday Party" or "Themed Birthday" catch-alls.
""",
    "kids_party_trends": """
DISCOVER KIDS THEMES by looking for:

- CREATURE THEMES: Animals/fantasy creatures kids love (dinosaur, unicorn, mermaid, safari animals)
- ACTIVITY THEMES: What kids DO at parties (art party, slime party, dance party, pool party)
- AGE MILESTONES: First birthday themes have their own aesthetic ("Wild One", "Onederland")
- INTEREST THEMES: What kids are into (space, pirates, princesses, superheroes - non-licensed)

Licensed IP (Disney, Paw Patrol, etc.) should be in licensed_ip_trends category, not here.
""",
    "color_story_trends": """
DISCOVER TRENDING COLORS - this category is straightforward:

- SPECIFIC COLORS: Look for color names that are trending (sage, terracotta, dusty rose, lavender)
- COLOR COMBINATIONS: Palettes people search for (pink and gold, blue and silver, rainbow)
- METALLICS: Gold, rose gold, silver, chrome, holographic
- NEUTRALS: Trending neutral tones (cream, beige, tan, nude)
- SEASONAL COLORS: Colors associated with seasons or holidays

Each color or color combination is its own trend.
DO NOT create generic "Colorful Party" catch-alls.
""",
    "licensed_ip_trends": """
IDENTIFY LICENSED PROPERTIES we cannot produce:

- CHARACTERS: Disney, Marvel, DC, Nickelodeon, cartoon characters
- SHOWS/MOVIES: Specific TV shows, movies, streaming content
- SPORTS: Team logos, league properties (NFL, NBA, etc.)
- GAMING: Video game characters (Mario, Pokemon, Minecraft)
- MUSIC: Artist merchandise, tour branding

For EACH licensed property, identify the ADJACENT producible theme:
- "Frozen" → ice princess, winter wonderland, snowflake
- "Bluey" → blue dog, cartoon puppy, Australian animals
- "Spider-Man" → generic superhero, comic book pop art
""",
    "general_party_trends": """
DISCOVER OCCASION-BASED THEMES:

- HOLIDAYS: Specific holiday themes (not generic "holiday party")
- LIFE EVENTS: Baby shower, graduation, retirement, housewarming
- SEASONAL: Summer party, fall harvest, winter celebration
- ADULT OCCASIONS: Cocktail party, game night, girls' night

Each occasion with a distinct visual identity is its own trend.
""",
    "emerging_new_trends": """
IDENTIFY TRULY NEW/EMERGING trends:

Look for keywords with [NEW] flag (no prior year data) that suggest:
- NEW PHRASES: Catchy sayings that just emerged
- NEW AESTHETICS: Visual styles gaining traction
- NEW POP CULTURE: Recent movies, shows, or viral moments
- MASHUP TRENDS: New combinations of existing concepts

These are potentially undiscovered opportunities - create trends even for single keywords if they show promise.
""",
}

# =============================================================================
# ANTI-CATCH-ALL RULES (Phase 2B v2)
# Injected into all prompts to prevent lazy grouping
# =============================================================================

ANTI_CATCHALL_RULES = """
CRITICAL GROUPING RULES:
1. NEVER create catch-all groups like "Themed Party Decorations" or "Party Essentials"
2. Each trend MUST be a SPECIFIC theme with a clear identity:
   ✓ "Murder Mystery Party" - specific theme
   ✓ "Retirement Celebration" - specific occasion
   ✓ "Cherry On Top Aesthetic" - specific motif
   ✗ "Themed Party Decorations" - lazy catch-all, FORBIDDEN
   ✗ "Party Essentials" - generic products, NOT a trend
   ✗ "Miscellaneous Themes" - catch-all, FORBIDDEN

3. If keywords don't share a SPECIFIC theme, put them in "uncategorized" array - do NOT force-group

4. Minimum specificity test: Could someone search this trend name and find a cohesive product line?
   "Disco Birthday" → YES (clear aesthetic, specific products)
   "Party Decorations" → NO (too generic, meaningless as a trend)
   "Themed Party" → NO (not a real theme)

5. FORBIDDEN TREND NAMES (never use these):
   - "Themed Party Decorations"
   - "Party Essentials"
   - "Party Supplies"
   - "Miscellaneous Themes"
   - "Other Party Themes"
   - "General Party"
   - "Various Themes"
   - "Cultural Fiesta"
   - "Cultural Celebration"
   - "Sports Party"

ADDITIONAL ANTI-CATCH-ALL RULES (Phase 2B v3):

6. CULTURAL THEMES MUST BE SEPARATE - Never combine these into one trend:
   - Luau / Hawaiian → separate "Luau Party" or "Hawaiian Party" trend
   - Fiesta / Mexican → separate "Fiesta Party" or "Mexican Fiesta" trend
   - Western / Cowboy → separate "Western Party" or "Cowboy Theme" trend
   - Nautical / Sailor → separate "Nautical Party" trend
   - Asian / Chinese New Year → separate trends per culture

   ✗ FORBIDDEN: "Cultural Fiesta" lumping luau + fiesta + western
   ✗ FORBIDDEN: "Cultural Celebration" as catch-all

7. EACH SPORT MUST BE ITS OWN TREND - Never combine sports:
   - Soccer → "Soccer Party"
   - Baseball → "Baseball Party"
   - Football → "Football Party"
   - Basketball → "Basketball Party"
   - Volleyball → "Volleyball Party"
   - Golf → "Golf Party"

   ✗ FORBIDDEN: "Sports Party" lumping multiple sports together
   ✗ FORBIDDEN: "Athletic Theme" as catch-all

8. Do NOT combine unrelated things just because they're in the same category.
   Every trend must pass the "cohesive product line" test.
"""

# =============================================================================
# THEME DISCOVERY RULES (Phase 2B v5 - Concept-Driven Discovery)
# Teaches AI to discover themes by understanding what makes them valuable
# =============================================================================

THEME_DISCOVERY_RULES = """
## THEME VS PRODUCT SEARCH DISTINCTION

A THEME is a creative concept that inspires product design with a cohesive visual identity.
A PRODUCT SEARCH is someone looking for an item - NOT a theme.

### THE VISUAL IDENTITY TEST:
Ask: "Could a designer create a mood board with distinct colors, patterns, and imagery?"
- "Witch Bachelorette" → YES (purples, blacks, moons, cauldrons, mystical)
- "Bachelorette Party Sashes" → NO (that's a product type, not a visual concept)
- "Final Fiesta" → YES (bright colors, cacti, sombreros, Mexican patterns)
- "Bridal Party Hangers" → NO (that's a specific product)

### THEME PATTERNS TO DISCOVER:

1. **CATCHY PHRASES & SAYINGS**
   - Puns, rhymes, play-on-words, memorable quotes
   - Patterns: "[word] before [word]", "last [X]", "final [X]", "[X] forever"
   - Examples: "Til Death Do Us Party", "Same Hole Forever", "Last Toast Before the Coast"

2. **POP CULTURE REFERENCES**
   - Movies, TV shows, songs, celebrities, memes, viral trends
   - People want the AESTHETIC, not just the IP
   - Examples: "Mamma Mia", "Love Island", "Eras Tour", "Bridgerton"

3. **AESTHETICS & VIBES**
   - Visual/mood concepts with distinct color palettes and imagery
   - Examples: Witch, Goth, Disco, Coquette, Boho, Cottagecore, Coastal Cowgirl

4. **ACTIVITIES & EXPERIENCES**
   - What the party INVOLVES or centers around
   - Examples: Camping, Wine Tour, Ski Trip, Spa Day, Pool Party, Golf

5. **DESTINATIONS & LOCATIONS**
   - WHERE the party happens, with location-specific vibes
   - Examples: Nashville ("Nash Bash"), Beach, Lake House, Mountain, Cabo

6. **ERA/DECADE THEMES**
   - Time periods with distinct aesthetics
   - Examples: 70s Disco, 80s Neon, 90s Throwback, Y2K

7. **FOOD/DRINK THEMES**
   - Specific items with visual identity
   - Examples: Bourbon, Taco, Strawberry, Champagne, Pizza, Espresso Martini

### REJECT AS THEMES (These are PRODUCT SEARCHES):

- **[Occasion] + [Generic Product]**: "bachelorette party sashes", "birthday party plates"
- **Generic Occasion Alone**: "bridal party", "bachelorette party", "birthday party"
- **Product Categories**: "party supplies", "decorations", "favors", "tableware"
- **Functional Items**: "serving trays", "cake stands", "tablecloths", "napkins"
- **Generic Product Types**: "party hangers", "bridal robes", "gift bags"

### DISCOVERY MINDSET:

Don't just match known themes - DISCOVER NEW ones by recognizing these patterns:
- New phrases/sayings that could be printed on products
- Emerging pop culture references people want to theme parties around
- New aesthetic mashups (like "Coastal Cowgirl" = beach + western)
- Activity-based themes gaining popularity
- Destination themes from trending party locations

If a keyword suggests a cohesive visual concept, it's a THEME.
If a keyword is just someone searching for an item to buy, it's a PRODUCT SEARCH.
"""
