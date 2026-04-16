import os

# ---------------------------------------------------------------------------
# SerpAPI
# ---------------------------------------------------------------------------
SERPAPI_KEY = os.environ.get("SERPAPI_KEY", "304bdbfb9925e975613e6f9ca94eb54cfe1a0f6ed86361c4f0c12ae8bea35aab")

# ---------------------------------------------------------------------------
# Search behaviour
# ---------------------------------------------------------------------------
RESULTS_PER_PAGE    = 20   # Fixed by SerpAPI Google Maps engine
MAX_PAGES_PER_QUERY = 5    # 5 pages × 20 = up to 100 results per variant
REQUEST_DELAY_SEC   = 1.5  # Seconds between API calls
MAX_QUERY_VARIANTS  = 8    # Cap on generated query variants
MAX_ENRICH          = 50   # Max companies to enrich with contact info

OUTPUT_DIR = "output"

# ---------------------------------------------------------------------------
# US city coordinates lookup (lat, lng)
# ---------------------------------------------------------------------------
CITY_COORDS = {
    # Alabama
    "birmingham":        (33.5186,  -86.8104),
    "montgomery":        (32.3668,  -86.2999),
    "huntsville":        (34.7304,  -86.5861),
    # Alaska
    "anchorage":         (61.2181, -149.9003),
    # Arizona
    "phoenix":           (33.4484, -112.0740),
    "tucson":            (32.2226, -110.9747),
    "scottsdale":        (33.4942, -111.9261),
    "mesa":              (33.4152, -111.8315),
    "chandler":          (33.3062, -111.8413),
    "tempe":             (33.4255, -111.9400),
    # Arkansas
    "little rock":       (34.7465,  -92.2896),
    # California
    "los angeles":       (34.0522, -118.2437),
    "san diego":         (32.7157, -117.1611),
    "san francisco":     (37.7749, -122.4194),
    "san jose":          (37.3382, -121.8863),
    "fresno":            (36.7378, -119.7871),
    "sacramento":        (38.5816, -121.4944),
    "long beach":        (33.7701, -118.1937),
    "oakland":           (37.8044, -122.2712),
    "bakersfield":       (35.3733, -119.0187),
    "anaheim":           (33.8366, -117.9143),
    "riverside":         (33.9806, -117.3755),
    "irvine":            (33.6846, -117.8265),
    # Colorado
    "denver":            (39.7392, -104.9903),
    "colorado springs":  (38.8339, -104.8214),
    "aurora":            (39.7294, -104.8319),
    # Connecticut
    "bridgeport":        (41.1865,  -73.1952),
    "hartford":          (41.7658,  -72.6851),
    "new haven":         (41.3083,  -72.9279),
    # Florida
    "miami":             (25.7617,  -80.1918),
    "orlando":           (28.5383,  -81.3792),
    "tampa":             (27.9506,  -82.4572),
    "jacksonville":      (30.3322,  -81.6557),
    "fort lauderdale":   (26.1224,  -80.1373),
    "st. petersburg":    (27.7676,  -82.6403),
    "hialeah":           (25.8576,  -80.2781),
    "boca raton":        (26.3683,  -80.1289),
    "sarasota":          (27.3364,  -82.5307),
    "cape coral":        (26.5629,  -81.9495),
    "fort myers":        (26.6406,  -81.8723),
    # Georgia
    "atlanta":           (33.7490,  -84.3880),
    "savannah":          (32.0809,  -81.0912),
    "augusta":           (33.4735,  -82.0105),
    # Hawaii
    "honolulu":          (21.3069, -157.8583),
    # Idaho
    "boise":             (43.6150, -116.2023),
    # Illinois
    "chicago":           (41.8781,  -87.6298),
    "naperville":        (41.7508,  -88.1535),
    "peoria":            (40.6936,  -89.5890),
    "rockford":          (42.2711,  -89.0940),
    # Indiana
    "indianapolis":      (39.7684,  -86.1581),
    "fort wayne":        (41.0793,  -85.1394),
    "evansville":        (37.9716,  -87.5711),
    # Iowa
    "des moines":        (41.5868,  -93.6250),
    # Kansas
    "wichita":           (37.6872,  -97.3301),
    "overland park":     (38.9822,  -94.6708),
    # Kentucky
    "louisville":        (38.2527,  -85.7585),
    "lexington":         (38.0406,  -84.5037),
    # Louisiana
    "new orleans":       (29.9511,  -90.0715),
    "baton rouge":       (30.4515,  -91.1871),
    "shreveport":        (32.5252,  -93.7502),
    # Maryland
    "baltimore":         (39.2904,  -76.6122),
    # Massachusetts
    "boston":            (42.3601,  -71.0589),
    "worcester":         (42.2626,  -71.8023),
    # Michigan
    "detroit":           (42.3314,  -83.0458),
    "grand rapids":      (42.9634,  -85.6681),
    "ann arbor":         (42.2808,  -83.7430),
    # Minnesota
    "minneapolis":       (44.9778,  -93.2650),
    "st. paul":          (44.9537,  -93.0900),
    # Mississippi
    "jackson":           (32.2988,  -90.1848),
    # Missouri
    "kansas city":       (39.0997,  -94.5786),
    "st. louis":         (38.6270,  -90.1994),
    # Montana
    "billings":          (45.7833, -108.5007),
    # Nebraska
    "omaha":             (41.2565,  -95.9345),
    "lincoln":           (40.8136,  -96.7026),
    # Nevada
    "las vegas":         (36.1699, -115.1398),
    "reno":              (39.5296, -119.8138),
    "henderson":         (36.0395, -114.9817),
    # New Hampshire
    "manchester":        (42.9956,  -71.4548),
    # New Jersey
    "newark":            (40.7357,  -74.1724),
    "jersey city":       (40.7178,  -74.0431),
    # New Mexico
    "albuquerque":       (35.0844, -106.6504),
    "santa fe":          (35.6870, -105.9378),
    # New York
    "new york city":     (40.7128,  -74.0060),
    "new york":          (40.7128,  -74.0060),
    "buffalo":           (42.8864,  -78.8784),
    "rochester":         (43.1566,  -77.6088),
    "albany":            (42.6526,  -73.7562),
    "yonkers":           (40.9312,  -73.8988),
    # North Carolina
    "charlotte":         (35.2271,  -80.8431),
    "raleigh":           (35.7796,  -78.6382),
    "greensboro":        (36.0726,  -79.7920),
    "durham":            (35.9940,  -78.8986),
    # Ohio
    "columbus":          (39.9612,  -82.9988),
    "cleveland":         (41.4993,  -81.6944),
    "cincinnati":        (39.1031,  -84.5120),
    "toledo":            (41.6528,  -83.5379),
    "akron":             (41.0814,  -81.5190),
    # Oklahoma
    "oklahoma city":     (35.4676,  -97.5164),
    "tulsa":             (36.1540,  -95.9928),
    # Oregon
    "portland":          (45.5051, -122.6750),
    "eugene":            (44.0521, -123.0868),
    # Pennsylvania
    "philadelphia":      (39.9526,  -75.1652),
    "pittsburgh":        (40.4406,  -79.9959),
    "allentown":         (40.6023,  -75.4714),
    # South Carolina
    "columbia":          (34.0007,  -81.0348),
    "charleston":        (32.7765,  -79.9311),
    "greenville":        (34.8526,  -82.3940),
    # Tennessee
    "nashville":         (36.1627,  -86.7816),
    "memphis":           (35.1495,  -90.0490),
    "knoxville":         (35.9606,  -83.9207),
    "chattanooga":       (35.0456,  -85.3097),
    # Texas
    "houston":           (29.7604,  -95.3698),
    "san antonio":       (29.4241,  -98.4936),
    "dallas":            (32.7767,  -96.7970),
    "austin":            (30.2672,  -97.7431),
    "fort worth":        (32.7555,  -97.3308),
    "el paso":           (31.7619, -106.4850),
    "arlington":         (32.7357,  -97.1081),
    "corpus christi":    (27.8006,  -97.3964),
    "plano":             (33.0198,  -96.6989),
    "lubbock":           (33.5779, -101.8552),
    # Utah
    "salt lake city":    (40.7608, -111.8910),
    "provo":             (40.2338, -111.6585),
    # Virginia
    "virginia beach":    (36.8529,  -75.9780),
    "norfolk":           (36.8508,  -76.2859),
    "richmond":          (37.5407,  -77.4360),
    "chesapeake":        (36.7682,  -76.2875),
    # Washington
    "seattle":           (47.6062, -122.3321),
    "spokane":           (47.6588, -117.4260),
    "tacoma":            (47.2529, -122.4443),
    "bellevue":          (47.6101, -122.2015),
    # Wisconsin
    "milwaukee":         (43.0389,  -87.9065),
    "madison":           (43.0731,  -89.4012),
    "green bay":         (44.5133,  -88.0133),
}

# ---------------------------------------------------------------------------
# English business type synonyms
# ---------------------------------------------------------------------------
SYNONYM_MAP = {
    "hvac":              ["heating and cooling", "air conditioning", "furnace repair", "AC repair"],
    "air conditioning":  ["HVAC", "AC repair", "cooling services", "heat pump repair"],
    "heating":           ["furnace repair", "HVAC", "boiler repair", "heat pump"],
    "plumbing":          ["plumber", "plumbing services", "drain cleaning", "pipe repair"],
    "roofing":           ["roofer", "roof repair", "roofing contractor", "roof replacement"],
    "electrical":        ["electrician", "electrical contractor", "wiring", "electrical repair"],
    "landscaping":       ["lawn care", "lawn service", "landscaper", "yard maintenance"],
    "painting":          ["painter", "painting contractor", "house painting"],
    "pest control":      ["exterminator", "pest removal", "termite control"],
    "cleaning":          ["cleaning service", "janitorial", "maid service"],
    "garage door":       ["garage door repair", "garage door installation"],
    "gutters":           ["gutter cleaning", "gutter installation", "gutter guard"],
    "insulation":        ["insulation contractor", "spray foam insulation", "attic insulation"],
    "flooring":          ["floor installation", "hardwood floors", "tile installation"],
    "remodeling":        ["home remodeling", "renovation contractor", "home improvement"],
}

# Directional variants appended to city name
DIRECTIONAL_VARIANTS = ["north", "south"]

# Action prefixes for US market
ACTION_PREFIXES = ["repair", "installation", "emergency"]

# Prefixes to strip when generating the shortened query variant
STRIP_PREFIXES = [
    "companies ", "company ", "businesses ", "business ",
    "services ", "service ", "contractors ", "contractor ",
    "professional ", "professionals ",
]

# Job titles used when searching for the business owner/founder
OWNER_TITLES = [
    "owner", "founder", "co-owner", "co-founder",
    "managing director", "president", "CEO", "principal",
]
