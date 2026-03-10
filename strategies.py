"""
strategies.py
Generates diverse query variants to maximise Google Maps search coverage.
"""
from __future__ import annotations

import unicodedata
from typing import Any

import config


def _normalise(text: str) -> str:
    """Lowercase + remove accents for dict lookups."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def _strip_prefix(business_type: str) -> str:
    """Remove common leading words (e.g. 'empresas de') to get the core noun."""
    bt = business_type.lower().strip()
    for prefix in config.STRIP_PREFIXES:
        if bt.startswith(prefix):
            return bt[len(prefix):].strip()
    return bt


def _get_city_coords(city: str) -> tuple[float, float] | None:
    """Return (lat, lng) for the city, or None if not found."""
    key = _normalise(city)
    return config.CITY_COORDS.get(key)


def _ll(coords: tuple[float, float] | None, zoom: int = 12) -> str | None:
    if coords is None:
        return None
    return f"@{coords[0]},{coords[1]},{zoom}z"


def _make_params(query: str, city: str, coords: tuple[float, float] | None) -> dict[str, Any]:
    params: dict[str, Any] = {"q": query, "hl": "es", "gl": "es"}
    ll = _ll(coords)
    if ll:
        params["ll"] = ll
    return params


def build_query_variants(business_type: str, city: str) -> list[dict[str, Any]]:
    """
    Return a list of SerpAPI parameter dicts (without engine/api_key/start).
    Each dict has at least 'q' and optionally 'll', 'hl', 'gl'.
    """
    coords = _get_city_coords(city)
    shortened = _strip_prefix(business_type)
    bt_norm = _normalise(business_type)
    shortened_norm = _normalise(shortened)

    seen_queries: set[str] = set()
    variants: list[dict[str, Any]] = []

    def add(query: str, city_str: str, coords_override: tuple[float, float] | None = None):
        q = query.strip()
        q_key = _normalise(q)
        if q_key in seen_queries:
            return
        seen_queries.add(q_key)
        variants.append(_make_params(q, city_str, coords_override or coords))

    # 1. BASE — direct user input
    add(f"{business_type} {city}", city)

    # 2. SHORTENED — strip "empresas de" etc.
    if shortened.lower() != business_type.lower():
        add(f"{shortened} {city}", city)

    # 3. SYNONYMS — from config.SYNONYM_MAP
    synonyms_used = 0
    for keyword, syns in config.SYNONYM_MAP.items():
        if keyword in bt_norm or keyword in shortened_norm:
            for syn in syns:
                if synonyms_used >= 2:
                    break
                add(f"{syn} {city}", city)
                synonyms_used += 1
            break  # Only first matching key

    # 4. CAPITAL CITY — use a well-known capital if the city maps to a region
    capital = _get_capital(city)
    if capital and _normalise(capital) != _normalise(city):
        capital_coords = _get_city_coords(capital)
        add(f"{business_type} {capital}", capital, capital_coords)

    # 5. DIRECTIONAL variants (north/south)
    for direction in config.DIRECTIONAL_VARIANTS:
        if len(variants) >= config.MAX_QUERY_VARIANTS:
            break
        directional_coords = _shift_coords(coords, direction)
        add(f"{shortened} {direction} {city}", city, directional_coords)

    # 6. ACTION PREFIX
    for prefix in config.ACTION_PREFIXES:
        if len(variants) >= config.MAX_QUERY_VARIANTS:
            break
        add(f"{prefix} {shortened} {city}", city)

    return variants[:config.MAX_QUERY_VARIANTS]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ISLAND_CAPITALS: dict[str, str] = {
    "tenerife":     "Santa Cruz de Tenerife",
    "gran canaria": "Las Palmas de Gran Canaria",
    "mallorca":     "Palma de Mallorca",
}

_REGION_CAPITALS: dict[str, str] = {
    "andalucia":    "Sevilla",
    "andalucía":    "Sevilla",
    "cataluña":     "Barcelona",
    "cataluna":     "Barcelona",
}


def _get_capital(city: str) -> str | None:
    key = _normalise(city)
    return _ISLAND_CAPITALS.get(key) or _REGION_CAPITALS.get(key)


def _shift_coords(
    coords: tuple[float, float] | None,
    direction: str,
    delta: float = 0.25,
) -> tuple[float, float] | None:
    """Shift coordinates slightly north or south to widen coverage."""
    if coords is None:
        return None
    lat, lng = coords
    if direction == "norte":
        return (lat + delta, lng)
    if direction == "sur":
        return (lat - delta, lng)
    if direction == "este":
        return (lat, lng + delta)
    if direction == "oeste":
        return (lat, lng - delta)
    return coords
