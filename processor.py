"""
processor.py
Deduplication, enrichment, and filtering for US business leads.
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
    if not text:
        return ""
    nfkd      = unicodedata.normalize("NFKD", text)
    no_acc    = "".join(c for c in nfkd if not unicodedata.combining(c))
    no_punct  = re.sub(r"[^\w\s]", "", no_acc.lower())
    return re.sub(r"\s+", " ", no_punct).strip()


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

def deduplicate(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove duplicates. Primary key: place_id. Fallback: (name, address)."""
    seen_place_ids: set[str]               = set()
    seen_name_addr: set[tuple[str, str]]   = set()
    unique: list[dict[str, Any]]           = []

    for rec in records:
        place_id = rec.get("place_id") or rec.get("data_id") or ""
        if place_id:
            if place_id in seen_place_ids:
                continue
            seen_place_ids.add(place_id)
        else:
            key = (_norm(rec.get("title", "")), _norm(rec.get("address", "")))
            if key in seen_name_addr:
                continue
            seen_name_addr.add(key)
        unique.append(rec)

    return unique


# ---------------------------------------------------------------------------
# Enrichment (adds computed fields before contact enrichment)
# ---------------------------------------------------------------------------

def enrich(records: list[dict[str, Any]], found_at: str | None = None) -> list[dict[str, Any]]:
    """Add maps_url, found_at, and has_phone to each record."""
    if found_at is None:
        found_at = datetime.now().isoformat(timespec="seconds")

    enriched = []
    for rec in records:
        r = dict(rec)
        place_id   = r.get("place_id") or r.get("data_id") or ""
        r["maps_url"]  = (
            f"https://www.google.com/maps/place/?q=place_id:{place_id}"
            if place_id else r.get("link", "")
        )
        r["found_at"]  = found_at
        r["has_phone"] = bool(r.get("phone", "").strip())
        enriched.append(r)

    return enriched


# ---------------------------------------------------------------------------
# Filter by email presence
# ---------------------------------------------------------------------------

def filter_with_email(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only records where an email address was found."""
    return [r for r in records if r.get("email", "").strip()]


# ---------------------------------------------------------------------------
# Convenience pipeline (Maps results only — before contact enrichment)
# ---------------------------------------------------------------------------

def filter_no_website(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only records that have no website."""
    return [r for r in records if not r.get("website", "").strip()]


def process(raw_records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """
    Deduplicate, enrich, and filter raw Maps results to businesses without a website.
    Returns (records, stats). Contact enrichment happens separately via enricher.py.
    """
    stats: dict[str, int] = {"raw": len(raw_records)}
    unique = deduplicate(raw_records)
    stats["after_dedup"] = len(unique)
    result = enrich(unique)
    result = filter_no_website(result)
    stats["no_website"] = len(result)
    return result, stats
