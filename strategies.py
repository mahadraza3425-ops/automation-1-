"""
strategies.py
Generates diverse query variants to maximise Google Maps search coverage
for US-based businesses.
"""
from __future__ import annotations

import unicodedata
from typing import Any

import config


def _normalise(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def _strip_prefix(business_type: str) -> str:
    """Remove common leading words (e.g. 'contractor') to get the core noun."""
    bt = business_type.lower().strip()
    for prefix in config.STRIP_PREFIXES:
        if bt.startswith(prefix):
            return bt[len(prefix):].strip()
    return bt


def _get_city_coords(city: str) -> tuple[float, float] | None:
    key = _normalise(city)
    return config.CITY_COORDS.get(key)


def _ll(coords: tuple[float, float] | None, zoom: int = 12) -> str | None:
    if coords is None:
        return None
    return f"@{coords[0]},{coords[1]},{zoom}z"


def _make_params(query: str, city: str, coords: tuple[float, float] | None) -> dict[str, Any]:
    params: dict[str, Any] = {"q": query, "hl": "en", "gl": "us"}
    ll = _ll(coords)
    if ll:
        params["ll"] = ll
    return params


def build_query_variants(business_type: str, city: str) -> list[dict[str, Any]]:
    """
    Return a list of SerpAPI parameter dicts for US-focused Google Maps searches.
    Each dict has at least 'q', 'hl', 'gl', and optionally 'll'.
    """
    coords = _get_city_coords(city)
    shortened = _strip_prefix(business_type)
    bt_norm = _normalise(business_type)
    shortened_norm = _normalise(shortened)

    seen_queries: set[str] = set()
    variants: list[dict[str, Any]] = []

    def add(query: str, coords_override: tuple[float, float] | None = None):
        q = query.strip()
        q_key = _normalise(q)
        if q_key in seen_queries:
            return
        seen_queries.add(q_key)
        variants.append(_make_params(q, city, coords_override or coords))

    # 1. BASE — direct user input
    add(f"{business_type} {city}")

    # 2. SHORTENED — strip leading words
    if _normalise(shortened) != bt_norm:
        add(f"{shortened} {city}")

    # 3. SYNONYMS — from config.SYNONYM_MAP
    synonyms_used = 0
    for keyword, syns in config.SYNONYM_MAP.items():
        if keyword in bt_norm or keyword in shortened_norm:
            for syn in syns:
                if synonyms_used >= 2:
                    break
                add(f"{syn} {city}")
                synonyms_used += 1
            break

    # 4. NEAR / LOCAL prefix variants
    add(f"{shortened} near {city}")
    add(f"best {shortened} in {city}")

    # 5. DIRECTIONAL variants (north/south)
    for direction in config.DIRECTIONAL_VARIANTS:
        if len(variants) >= config.MAX_QUERY_VARIANTS:
            break
        shifted = _shift_coords(coords, direction)
        add(f"{shortened} {direction} {city}", shifted)

    # 6. ACTION PREFIX variants
    for prefix in config.ACTION_PREFIXES:
        if len(variants) >= config.MAX_QUERY_VARIANTS:
            break
        add(f"{prefix} {shortened} {city}")

    return variants[:config.MAX_QUERY_VARIANTS]


def _shift_coords(
    coords: tuple[float, float] | None,
    direction: str,
    delta: float = 0.25,
) -> tuple[float, float] | None:
    if coords is None:
        return None
    lat, lng = coords
    if direction == "north":
        return (lat + delta, lng)
    if direction == "south":
        return (lat - delta, lng)
    if direction == "east":
        return (lat, lng + delta)
    if direction == "west":
        return (lat, lng - delta)
    return coords
