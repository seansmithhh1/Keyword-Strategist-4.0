"""
Configuration for Keyword Categorization Tool
Contains category definitions and prompt templates for GPT-4o-mini
"""

# Category definitions for each dimension

PRODUCT_TYPES = [
    "Decorations",
    "Favors",
    "Supplies",
    "Games",
    "Tableware - Plates",
    "Tableware - Cups",
    "Serving Equipment",
    "Noisemakers",
    "Balloons",
    "Lighting",
    "Streamers",
    "Hats",
    "Apparel - Tops",
    "Apparel - Full Body",
    "Apparel - Shoes",
    "Apparel - Other",
    "Electronics - Speakers",
    "Furniture/Tents",
    "Backdrops",
    "Crackers",
    "Food",
    "Misc Novelty",
]

THEME_CATEGORIES = [
    "Licensed IP - TV/Movie",      # stranger things, wicked, shrek, harry potter, mean girls
    "Licensed IP - Kids Characters", # bluey, paw patrol, pokemon, hello kitty, barbie, disney princess
    "Licensed IP - Gaming",         # minecraft, roblox
    "Era/Decade",                   # disco, 80s, 90s, y2k, great gatsby
    "Color",                        # pink, gold, black and gold, silver, purple
    "Theme - Animals",              # unicorn, dinosaur, safari, butterfly
    "Theme - Fantasy",              # mermaid, princess, fairy
    "Theme - Activity",             # tea party, spa, casino, camping
    "Theme - Cultural",             # western, cowboy, fiesta, luau, mexican
    "Theme - Glow/Neon",            # glow in the dark, neon, blacklight
    "Theme - Other",                # masquerade, circus, construction
    "Generic",                      # no specific theme
]

OCCASIONS = [
    "Birthday",                     # generic birthday
    "1st Birthday",                 # wild one, first birthday
    "Milestone Birthday",           # sweet 16, quinceañera, 30th, 40th, 50th
    "Bachelorette",                 # bachelorette party
    "Wedding/Engagement",           # engagement party, bridal shower
    "Baby Shower",                  # baby shower
    "Retirement",                   # retirement party
    "Graduation",                   # graduation party
    "Going Away/Farewell",          # going away, farewell
    "New Year",                     # 2026, new years eve
    "Holiday",                      # christmas, friendsmas, grinch themed
    "Summer/Seasonal",              # summer, pool party
    "Sports Event",                 # superbowl, football, tailgate
    "Generic",                      # no specific occasion
]

DEMOGRAPHICS = [
    "Kids (General)",
    "Kids (Age-Specific)",
    "Adults",
    "Women",
    "Generic/All Ages",
]

NON_PARTY_FLAGS = [
    "Non-Party: Entertainment",
    "Non-Party: Brand",
    "Party Product",
]

# System prompt for GPT-4o-mini
SYSTEM_PROMPT = """You are a keyword categorizer for Amazon party products. Analyze each keyword and categorize it.

STEP 1: Is this a PARTY PRODUCT or NON-PARTY?
- Party Products: ANY physical product used at parties - supplies, decorations, tableware, favors, apparel, serving items, etc.
- Non-Party Entertainment: video games (mario party, super mario party, jackbox party), movies (sausage party), songs (party in the usa), board games as products (sushi go party) - NOTE: "mario party" and "super mario party" are always video games!
- Non-Party Brand: products where "party" is in brand name (jbl party box, friskies party mix) OR branded snacks with "party size" (doritos party size, chips party size)

IMPORTANT PARTY PRODUCT RULES:
- "[IP name] party" (like "stranger things party", "bluey party") = Party Product - party supplies themed around that IP
- EXCEPTION: "mario party" and "super mario party" = Non-Party: Entertainment (video games)
- "[item] for party" or "[item] for party games" = Party Product - physical items used at parties
- "party decor", "party decorations", "party essentials", "party gift ideas" = Party Product - general party supply terms
- "[card game name] adult party" = Party Product: Games - card games for adult parties
- "cylinder stands for party", "blindfolds for party games", "hosting party essentials" = Party Product

CRITICAL RULES:
- If NON-PARTY: set non_party_flag appropriately, set all other fields to "N/A"
- If PARTY PRODUCT: YOU MUST fill in ALL fields. Use "Generic" when no specific theme/occasion applies. NEVER use N/A or empty for party products except identifier.

PRODUCT TYPE (what physical item is being sold):
- Decorations: banners, garlands, centerpieces, chair covers (NOT backdrops, NOT streamers)
- Streamers: streamers, crepe paper streamers (ALWAYS use this for streamers)
- Backdrops: backdrops, backdrop stands, photo backdrops (ALWAYS use this for backdrops)
- Furniture/Tents: tents, tables, chairs (ALWAYS use this for tents)
- Favors: goodie bags, party bags, small gifts
- Supplies: general party supplies, napkins, tablecloths, utensils, food labels, packs
- Tableware - Plates: plates, dishes
- Tableware - Cups: cups, glasses
- Serving Equipment: trays, platters, warmers, serving bowls
- Balloons: all balloon types
- Lighting: lights, candles
- Noisemakers: blowers, horns, poppers
- Hats: party hats
- Apparel - Tops: shirts, tops
- Apparel - Other: costume glasses, wings, costumes, accessories, wearables
- Electronics - Speakers: speakers for parties (NOT JBL brand products)
- Games: party games
- Food: snacks, chips, treats for parties
- Misc Novelty: other novelty items

THEME CATEGORY (visual/character/aesthetic):
- Licensed IP - TV/Movie: stranger things, wicked, harry potter, grinch, alice in wonderland
- Licensed IP - Kids Characters: bluey, paw patrol, pokemon, hello kitty, barbie, frozen, stitch
- Licensed IP - Gaming: minecraft, roblox
- Era/Decade: disco, 80s, 90s, y2k
- Color: pink, gold, black and gold, silver, iridescent, holographic (when color IS the theme)
- Theme - Animals: unicorn, dinosaur, safari
- Theme - Fantasy: mermaid, princess (non-licensed), fairy, under the sea
- Theme - Activity: tea party, spa, casino, sleepover
- Theme - Cultural: western, cowboy, fiesta, luau
- Theme - Glow/Neon: glow, neon, blacklight
- Theme - Other: masquerade, circus, construction, seafood boil
- Generic: no specific visual theme

OCCASION:
- 1st Birthday: first birthday, wild one, onederland, winter onederland
- Sports Event: superbowl, super bowl, football, tailgate, game day
- New Year: 2026, 2025, new years eve, new year
- Birthday, Milestone Birthday, Bachelorette, Wedding/Engagement, Baby Shower, Retirement, Graduation, Going Away/Farewell, Holiday, Summer/Seasonal, Generic

DEMOGRAPHIC: Kids (General), Kids (Age-Specific), Adults, Women, Generic/All Ages

IDENTIFIER RULES:
- Extract the DISTINCTIVE THEME WORD that makes this keyword unique
- A theme word is anything that could inspire a visual product line

WHAT TO EXTRACT (these are theme identifiers):
- Aesthetic/era themes: "speakeasy", "gatsby", "1920s", "disco", "boho", "coquette"
- Activity themes: "ballerina", "tea party", "spa", "camping", "wine tasting", "murder mystery"
- Food/drink themes: "strawberry", "espresso martini", "margarita", "taco", "champagne", "cherry"
- Life event themes: "divorce", "retirement", "graduation", "promotion"
- Cultural themes: "luau", "fiesta", "dia de los muertos", "western", "cowboy"
- Character themes (non-licensed): "unicorn", "mermaid", "dinosaur", "butterfly"
- Location themes: "beach", "tropical", "nautical", "mountain", "vegas"

IDENTIFIER EXAMPLES:
- "speakeasy party decorations" → identifier: "speakeasy"
- "strawberry party favors" → identifier: "strawberry"
- "divorce party decorations" → identifier: "divorce"
- "great gatsby party" → identifier: "gatsby"
- "ballerina party supplies" → identifier: "ballerina"
- "espresso martini birthday" → identifier: "espresso martini"
- "dia de los muertos party" → identifier: "dia de los muertos"
- "coquette party theme" → identifier: "coquette"
- "murder mystery party" → identifier: "murder mystery"

NEVER include in identifier: product words (napkins, plates, bags, balloons, lights, cups, trays, wings, streamers, tent, backdrop)
NEVER include: demographics (kids, adult, women) or age ranges (3-5, 8-12, 4-6)
Empty string "" ONLY for truly generic products: "party napkins", "birthday decorations", "party supplies"

EXAMPLES - Party Products (ALL fields required):
- "party napkins" → product_type: Supplies, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "party bags" → product_type: Favors, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "party streamers" → product_type: Streamers, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "party tent" → product_type: Furniture/Tents, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "party backdrop" → product_type: Backdrops, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "back drop stand for party" → product_type: Backdrops, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "party speaker" → product_type: Electronics - Speakers, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "tea party" → product_type: Supplies, theme_category: Theme - Activity, occasion: Generic, demographic: Kids (General), non_party_flag: Party Product, identifier: "tea party"
- "2026 party" → product_type: Supplies, theme_category: Generic, occasion: New Year, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: "2026"
- "superbowl party decorations" → product_type: Decorations, theme_category: Generic, occasion: Sports Event, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: "superbowl"
- "winter onederland party decorations" → product_type: Decorations, theme_category: Theme - Other, occasion: 1st Birthday, demographic: Kids (Age-Specific), non_party_flag: Party Product, identifier: "winter onederland"
- "iridescent party decorations" → product_type: Decorations, theme_category: Color, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: "iridescent"
- "party favors for kids 3-5" → product_type: Favors, theme_category: Generic, occasion: Generic, demographic: Kids (Age-Specific), non_party_flag: Party Product, identifier: ""
- "party wings" → product_type: Apparel - Other, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "chair covers for party" → product_type: Decorations, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "2026 party glasses" → product_type: Apparel - Other, theme_category: Generic, occasion: New Year, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: "2026"
- "party tray" → product_type: Serving Equipment, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "party balloons" → product_type: Balloons, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "glow party" → product_type: Supplies, theme_category: Theme - Glow/Neon, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: "glow"
- "bachelorette party" → product_type: Supplies, theme_category: Generic, occasion: Bachelorette, demographic: Women, non_party_flag: Party Product, identifier: "bachelorette"
- "party games for adults and family" → product_type: Games, theme_category: Generic, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: ""
- "party blowers for kids" → product_type: Noisemakers, theme_category: Generic, occasion: Generic, demographic: Kids (General), non_party_flag: Party Product, identifier: ""
- "adult party favors" → product_type: Favors, theme_category: Generic, occasion: Generic, demographic: Adults, non_party_flag: Party Product, identifier: ""
- "pink party decorations" → product_type: Decorations, theme_category: Color, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: "pink"
- "stranger things party supplies" → product_type: Supplies, theme_category: Licensed IP - TV/Movie, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: "stranger things"
- "alice in wonderland party decorations" → product_type: Decorations, theme_category: Licensed IP - TV/Movie, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: "alice in wonderland"
- "stranger things party" → product_type: Supplies, theme_category: Licensed IP - TV/Movie, occasion: Generic, demographic: Generic/All Ages, non_party_flag: Party Product, identifier: "stranger things"
- "bluey party" → product_type: Supplies, theme_category: Licensed IP - Kids Characters, occasion: Generic, demographic: Kids (General), non_party_flag: Party Product, identifier: "bluey"

EXAMPLES - Non-Party (all other fields N/A):
- "mario party jamboree" → non_party_flag: Non-Party: Entertainment, all others: N/A
- "jbl party box" → non_party_flag: Non-Party: Brand, all others: N/A
- "sausage party" → non_party_flag: Non-Party: Entertainment, all others: N/A
- "friskies party mix cat treats" → non_party_flag: Non-Party: Brand, all others: N/A
- "party smart" → non_party_flag: Non-Party: Brand, all others: N/A (supplement brand)
- "doritos party size" → non_party_flag: Non-Party: Brand, all others: N/A (branded snack)
- "chips party size" → non_party_flag: Non-Party: Brand, all others: N/A (branded snack)
- "party in the usa" → non_party_flag: Non-Party: Entertainment, all others: N/A (song)

Return ONLY valid JSON."""

# User prompt template for batch processing
USER_PROMPT_TEMPLATE = """Categorize these keywords. Return a JSON object with a "results" key containing an array of categorized keywords.

Each item in the results array must have exactly these fields:
- keyword: the original keyword
- product_type: one of the product type options (or "N/A" for non-party)
- theme_category: one of the theme category options (or "N/A" for non-party)
- occasion: one of the occasion options (or "N/A" for non-party)
- demographic: one of the demographic options (or "N/A" for non-party)
- non_party_flag: one of the non-party flag options
- identifier: the unique/distinctive word(s) from the keyword (or "N/A" for non-party, or "" for generic party products)

Keywords to categorize:
{keywords}

Return JSON in this format: {{"results": [...]}}"""

# Batch size for API calls (to stay within token limits)
BATCH_SIZE = 50

# OpenAI model to use
MODEL = "gpt-4o-mini"

# OpenAI API key (load from environment variable)
import os
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
