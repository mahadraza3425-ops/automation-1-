"""
searcher.py
Handles all communication with SerpAPI — Google Maps for business discovery
and regular Google Search for contact enrichment.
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
        self.api_key   = api_key
        self.max_pages = max_pages
        self.delay     = delay
        self.calls_made = 0

    # ------------------------------------------------------------------
    # Google Maps — single page
    # ------------------------------------------------------------------

    def fetch_page(self, base_params: dict[str, Any], start: int) -> dict[str, Any]:
        params = {
            **base_params,
            "engine":  "google_maps",
            "type":    "search",
            "start":   start,
            "api_key": self.api_key,
        }
        try:
            result = GoogleSearch(params).get_dict()
            self.calls_made += 1
            return result
        except Exception as exc:
            return {"error": str(exc)}

    # ------------------------------------------------------------------
    # Google Maps — paginated fetch for one query variant
    # ------------------------------------------------------------------

    def fetch_all_pages(
        self,
        base_params: dict[str, Any],
        progress_callback: Any = None,
    ) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []

        for page_num in range(self.max_pages):
            start = page_num * config.RESULTS_PER_PAGE

            if progress_callback:
                progress_callback(page_num + 1, self.max_pages)

            response = self.fetch_page(base_params, start)

            if "error" in response:
                error_msg = response["error"]
                if "rate" in error_msg.lower() or "429" in error_msg or "quota" in error_msg.lower():
                    print(f"\n  [!] Rate limit: {error_msg}. Waiting {self.delay * 5:.0f}s …")
                    time.sleep(self.delay * 5)
                    response = self.fetch_page(base_params, start)
                    if "error" in response:
                        print(f"  [!] Retry failed: {response['error']}. Skipping page.")
                        break
                else:
                    print(f"\n  [!] API error: {error_msg}. Skipping variant.")
                    break

            page_results = response.get("local_results", [])
            records.extend(page_results)

            if len(page_results) == 0:
                break
            pagination = response.get("serpapi_pagination", {})
            if "next" not in pagination and page_num > 0:
                break

            if page_num < self.max_pages - 1:
                time.sleep(self.delay)

        return records

    # ------------------------------------------------------------------
    # Google Maps — run all strategy variants
    # ------------------------------------------------------------------

    def run_all_strategies(
        self,
        variants: list[dict[str, Any]],
        outer_callback: Any = None,
    ) -> list[dict[str, Any]]:
        all_records: list[dict[str, Any]] = []
        for idx, params in enumerate(variants):
            query = params.get("q", "?")
            if outer_callback:
                outer_callback(idx + 1, len(variants), query)
            page_records = self.fetch_all_pages(params)
            all_records.extend(page_records)
        return all_records

    # ------------------------------------------------------------------
    # Regular Google Search — used for contact enrichment
    # ------------------------------------------------------------------

    def search_google(self, query: str, num: int = 10) -> list[dict[str, Any]]:
        """Run a Google web search (not Maps) and return organic results."""
        params = {
            "engine":  "google",
            "q":       query,
            "api_key": self.api_key,
            "hl":      "en",
            "gl":      "us",
            "num":     num,
        }
        try:
            result = GoogleSearch(params).get_dict()
            self.calls_made += 1
            return result.get("organic_results", [])
        except Exception:
            return []
