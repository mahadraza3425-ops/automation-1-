"""
searcher.py
Handles all communication with SerpAPI's Google Maps engine, including
pagination and retry logic.
"""
from __future__ import annotations

import time
from typing import Any

from serpapi import GoogleSearch

import config


class MapsSearcher:
    def __init__(
        self,
        api_key: str = config.SERPAPI_KEY,
        max_pages: int = config.MAX_PAGES_PER_QUERY,
        delay: float = config.REQUEST_DELAY_SEC,
    ):
        self.api_key  = api_key
        self.max_pages = max_pages
        self.delay    = delay
        self.calls_made = 0

    # ------------------------------------------------------------------
    # Single page fetch
    # ------------------------------------------------------------------

    def fetch_page(self, base_params: dict[str, Any], start: int) -> dict[str, Any]:
        """Execute one SerpAPI call and return the raw response dict."""
        params = {
            **base_params,
            "engine":  "google_maps",
            "type":    "search",
            "start":   start,
            "api_key": self.api_key,
        }
        try:
            search = GoogleSearch(params)
            result = search.get_dict()
            self.calls_made += 1
            return result
        except Exception as exc:
            return {"error": str(exc)}

    # ------------------------------------------------------------------
    # Paginated fetch for one query variant
    # ------------------------------------------------------------------

    def fetch_all_pages(
        self,
        base_params: dict[str, Any],
        progress_callback: Any = None,
    ) -> list[dict[str, Any]]:
        """
        Iterate through pages (start=0,20,40,…) and collect all local_results.
        Stops early when there are no more results.
        Returns a flat list of raw place dicts.
        """
        records: list[dict[str, Any]] = []

        for page_num in range(self.max_pages):
            start = page_num * config.RESULTS_PER_PAGE

            if progress_callback:
                progress_callback(page_num + 1, self.max_pages)

            response = self.fetch_page(base_params, start)

            # -- Error handling --
            if "error" in response:
                error_msg = response["error"]
                # Rate-limit: wait longer and retry once
                if "rate" in error_msg.lower() or "429" in error_msg or "quota" in error_msg.lower():
                    print(f"\n  [!] Rate limit / quota: {error_msg}. Esperando {self.delay * 5:.0f}s …")
                    time.sleep(self.delay * 5)
                    response = self.fetch_page(base_params, start)
                    if "error" in response:
                        print(f"  [!] Reintento fallido: {response['error']}. Saltando página.")
                        break
                else:
                    print(f"\n  [!] Error de API: {error_msg}. Saltando variante.")
                    break

            # -- Collect results --
            page_results = response.get("local_results", [])
            records.extend(page_results)

            # -- Stop conditions --
            if len(page_results) == 0:
                break
            pagination = response.get("serpapi_pagination", {})
            if "next" not in pagination and page_num > 0:
                break

            # Polite delay before next call
            if page_num < self.max_pages - 1:
                time.sleep(self.delay)

        return records

    # ------------------------------------------------------------------
    # Run all strategy variants
    # ------------------------------------------------------------------

    def run_all_strategies(
        self,
        variants: list[dict[str, Any]],
        outer_callback: Any = None,
    ) -> list[dict[str, Any]]:
        """
        Iterate over all query variants, paginate each one, accumulate results.
        outer_callback(variant_index, total_variants, query_string) is called
        before each variant starts (for progress display).
        Returns a flat list of all raw place dicts.
        """
        all_records: list[dict[str, Any]] = []

        for idx, params in enumerate(variants):
            query = params.get("q", "?")
            if outer_callback:
                outer_callback(idx + 1, len(variants), query)

            page_records = self.fetch_all_pages(params)
            all_records.extend(page_records)

        return all_records
