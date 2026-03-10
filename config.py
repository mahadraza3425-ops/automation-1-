import os

# ---------------------------------------------------------------------------
# SerpAPI
# ---------------------------------------------------------------------------
SERPAPI_KEY = os.environ.get("SERPAPI_KEY", "304bdbfb9925e975613e6f9ca94eb54cfe1a0f6ed86361c4f0c12ae8bea35aab")

# ---------------------------------------------------------------------------
# Search behaviour
# ---------------------------------------------------------------------------
RESULTS_PER_PAGE   = 20   # Fixed by SerpAPI Google Maps engine
MAX_PAGES_PER_QUERY = 5   # 5 pages × 20 = up to 100 results per query variant
REQUEST_DELAY_SEC  = 1.5  # Seconds to wait between API calls
MAX_QUERY_VARIANTS = 8    # Cap on generated query variants

OUTPUT_DIR = "output"

# ---------------------------------------------------------------------------
# City coordinates lookup (lat, lng) for the Google Maps `ll` parameter
# Format: "@{lat},{lng},{zoom}z"
# ---------------------------------------------------------------------------
CITY_COORDS = {
    # Canarias
    "tenerife":                    (28.2916, -16.6291),
    "santa cruz de tenerife":      (28.4636, -16.2518),
    "las palmas de gran canaria":  (28.1235, -15.4363),
    "gran canaria":                (27.9202, -15.5474),
    "lanzarote":                   (29.0469, -13.5899),
    "fuerteventura":               (28.3587, -14.0537),
    "la palma":                    (28.6835, -17.7642),
    "la gomera":                   (28.0916, -17.1097),
    "el hierro":                   (27.7406, -18.0310),
    # Andalucía
    "sevilla":                     (37.3891, -5.9845),
    "malaga":                      (36.7196, -4.4200),
    "málaga":                      (36.7196, -4.4200),
    "granada":                     (37.1773, -3.5986),
    "cordoba":                     (37.8882, -4.7794),
    "córdoba":                     (37.8882, -4.7794),
    "cadiz":                       (36.5271, -6.2886),
    "cádiz":                       (36.5271, -6.2886),
    "almeria":                     (36.8340, -2.4637),
    "almería":                     (36.8340, -2.4637),
    "huelva":                      (37.2614, -6.9447),
    "jaen":                        (37.7796, -3.7849),
    "jaén":                        (37.7796, -3.7849),
    # Madrid
    "madrid":                      (40.4168, -3.7038),
    # Cataluña
    "barcelona":                   (41.3851, 2.1734),
    "girona":                      (41.9794, 2.8214),
    "tarragona":                   (41.1172, 1.2546),
    "lleida":                      (41.6148, 0.6270),
    # Comunidad Valenciana
    "valencia":                    (39.4699, -0.3763),
    "alicante":                    (38.3452, -0.4815),
    "castellon":                   (39.9864, -0.0513),
    "castellón":                   (39.9864, -0.0513),
    # País Vasco
    "bilbao":                      (43.2630, -2.9350),
    "san sebastian":               (43.3183, -1.9812),
    "donostia":                    (43.3183, -1.9812),
    "vitoria":                     (42.8469, -2.6726),
    "gasteiz":                     (42.8469, -2.6726),
    # Galicia
    "santiago de compostela":      (42.8782, -8.5448),
    "vigo":                        (42.2406, -8.7207),
    "coruña":                      (43.3623, -8.4115),
    "a coruña":                    (43.3623, -8.4115),
    "pontevedra":                  (42.4340, -8.6477),
    "ourense":                     (42.3362, -7.8640),
    "lugo":                        (43.0097, -7.5568),
    # Castilla y León
    "valladolid":                  (41.6523, -4.7245),
    "salamanca":                   (40.9701, -5.6635),
    "burgos":                      (42.3440, -3.6970),
    "leon":                        (42.5987, -5.5671),
    "león":                        (42.5987, -5.5671),
    "zamora":                      (41.5036, -5.7440),
    "segovia":                     (40.9429, -4.1088),
    "avila":                       (40.6566, -4.6814),
    "ávila":                       (40.6566, -4.6814),
    "palencia":                    (42.0096, -4.5288),
    "soria":                       (41.7640, -2.4651),
    # Aragón
    "zaragoza":                    (41.6488, -0.8891),
    "huesca":                      (42.1401, -0.4089),
    "teruel":                      (40.3456, -1.1065),
    # Murcia
    "murcia":                      (37.9922, -1.1307),
    "cartagena":                   (37.6065, -0.9865),
    # Baleares
    "palma":                       (39.5696, 2.6502),
    "palma de mallorca":           (39.5696, 2.6502),
    "mallorca":                    (39.6953, 3.0176),
    "ibiza":                       (38.9067, 1.4206),
    "menorca":                     (39.9497, 4.1104),
    # Asturias / Cantabria / Navarra / La Rioja
    "oviedo":                      (43.3614, -5.8496),
    "gijon":                       (43.5322, -5.6611),
    "gijón":                       (43.5322, -5.6611),
    "santander":                   (43.4623, -3.8099),
    "pamplona":                    (42.8125, -1.6458),
    "logrono":                     (42.4650, -2.4456),
    "logroño":                     (42.4650, -2.4456),
    # Extremadura
    "badajoz":                     (38.8794, -6.9706),
    "caceres":                     (39.4753, -6.3723),
    "cáceres":                     (39.4753, -6.3723),
    # Castilla-La Mancha
    "toledo":                      (39.8628, -4.0273),
    "albacete":                    (38.9943, -1.8585),
    "ciudad real":                 (38.9848, -3.9274),
    "cuenca":                      (40.0704, -2.1374),
    "guadalajara":                 (40.6326, -3.1670),
}

# ---------------------------------------------------------------------------
# Synonym map (business type keywords → synonyms)
# Keys are lowercase Spanish keywords that may appear in user input
# ---------------------------------------------------------------------------
SYNONYM_MAP = {
    "climatización": ["aire acondicionado", "calefacción", "HVAC", "frío industrial"],
    "fontanería":    ["plomería", "instalaciones sanitarias", "fontanero"],
    "electricista":  ["instalaciones eléctricas", "electricidad", "instalador eléctrico"],
    "carpintería":   ["muebles a medida", "ebanistería", "carpintero"],
    "pintura":       ["pintores", "pintura y decoración", "pintor"],
    "reformas":      ["construcción", "obras", "rehabilitación", "reforma integral"],
    "cerrajería":    ["cerrajero", "seguridad puertas"],
    "jardinería":    ["jardines", "paisajismo", "jardinero"],
    "fontanero":     ["plomero", "instalaciones sanitarias"],
    "mudanzas":      ["empresa de mudanzas", "transporte y mudanzas"],
    "peluqueria":    ["peluquería", "salón de belleza", "barbería"],
    "peluquería":    ["salón de belleza", "barbería", "estilista"],
    "limpieza":      ["empresa de limpieza", "servicio de limpieza", "limpiezas"],
    "albañilería":   ["albañil", "construcción", "obras"],
    "soldadura":     ["soldador", "metalurgia", "taller de soldadura"],
    "cerrajero":     ["cerrajería", "apertura de puertas"],
    "cristalería":   ["cristalero", "vidriería"],
    "tapicería":     ["tapicero", "tapizado"],
    "reparacion":    ["reparaciones", "servicio técnico", "mantenimiento"],
    "reparación":    ["reparaciones", "servicio técnico", "mantenimiento"],
}

# Directional variants appended to city name
DIRECTIONAL_VARIANTS = ["norte", "sur"]

# Action prefixes prepended to business type
ACTION_PREFIXES = ["instalación", "reparación", "servicio de"]

# Prefixes to strip when generating the "shortened" query variant
STRIP_PREFIXES = [
    "empresas de ", "empresa de ", "negocio de ", "negocios de ",
    "servicio de ", "servicios de ", "taller de ", "talleres de ",
]
