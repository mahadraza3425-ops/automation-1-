"""
processor.py
Deduplication, filtering (no website), and result enrichment.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Any


# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------

def _norm(text: str) -> str:
    """Lowercase, remove accents, collapse whitespace, strip punctuation."""
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    no_accents = "".join(c for c in nfkd if not unicodedata.combining(c))
    lower = no_accents.lower()
    no_punct = re.sub(r"[^\w\s]", "", lower)
    return re.sub(r"\s+", " ", no_punct).strip()


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

def deduplicate(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Remove duplicate entries.
    Primary key:  place_id (Google's stable identifier).
    Fallback key: normalised (title, address) tuple.
    First occurrence wins.
    """
    seen_place_ids: set[str] = set()
    seen_name_addr: set[tuple[str, str]] = set()
    unique: list[dict[str, Any]] = []

    for rec in records:
        place_id = rec.get("place_id") or rec.get("data_id") or ""
        if place_id:
            if place_id in seen_place_ids:
                continue
            seen_place_ids.add(place_id)
        else:
            # Fallback to name + address
            key = (_norm(rec.get("title", "")), _norm(rec.get("address", "")))
            if key in seen_name_addr:
                continue
            seen_name_addr.add(key)

        unique.append(rec)

    return unique


# ---------------------------------------------------------------------------
# Website filter
# ---------------------------------------------------------------------------

_GOOGLE_URL_PATTERNS = re.compile(
    r"(maps\.google\.|google\.com/maps|goo\.gl|g\.co/)", re.IGNORECASE
)


def _is_real_website(url: str | None) -> bool:
    """Return True only if url looks like an actual business website."""
    if not url:
        return False
    url = url.strip()
    if not url.startswith("http"):
        return False
    # Google-owned redirect / Maps URLs don't count as a business website
    if _GOOGLE_URL_PATTERNS.search(url):
        return False
    return True


def filter_no_website(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only records where the business has no real website."""
    return [r for r in records if not _is_real_website(r.get("website"))]


# ---------------------------------------------------------------------------
# Enrichment
# ---------------------------------------------------------------------------

def enrich(records: list[dict[str, Any]], found_at: str | None = None) -> list[dict[str, Any]]:
    """
    Add computed fields:
      - maps_url      : direct Google Maps URL for the place
      - found_at      : ISO 8601 timestamp of the search run
      - has_phone     : bool, True if phone is non-empty
    """
    if found_at is None:
        found_at = datetime.now().isoformat(timespec="seconds")

    enriched = []
    for rec in records:
        r = dict(rec)  # shallow copy

        # maps_url
        place_id = r.get("place_id") or r.get("data_id") or ""
        if place_id:
            r["maps_url"] = f"https://www.google.com/maps/place/?q=place_id:{place_id}"
        else:
            # Fallback: use the link field if present
            r["maps_url"] = r.get("link", "")

        r["found_at"] = found_at
        r["has_phone"] = bool(r.get("phone", "").strip())

        enriched.append(r)

    return enriched


# ---------------------------------------------------------------------------
# Convenience pipeline
# ---------------------------------------------------------------------------

def process(raw_records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """
    Full pipeline: deduplicate → filter_no_website → enrich.
    Returns (enriched_records, stats_dict).
    """
    stats: dict[str, int] = {"raw": len(raw_records)}

    unique = deduplicate(raw_records)
    stats["after_dedup"] = len(unique)

    no_web = filter_no_website(unique)
    stats["no_website"] = len(no_web)

    result = enrich(no_web)
    return result, stats
