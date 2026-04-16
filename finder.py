"""
finder.py
CLI entry point for the US Business Lead Finder.

Usage (interactive):
    python finder.py

Usage (arguments):
    python finder.py --type "HVAC" --city "Houston"
    python finder.py -t "plumbing" -c "Dallas" --max-pages 3
    python finder.py -t "HVAC" -c "Miami" --no-enrich
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import unicodedata
from datetime import datetime

from tqdm import tqdm

import config
import processor
import enricher as enricher_mod
import searcher as searcher_mod
import strategies
import exporter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _slug(text: str) -> str:
    nfkd     = unicodedata.normalize("NFKD", text)
    ascii_s  = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"[^\w]+", "_", ascii_s.lower()).strip("_")


def _banner():
    print()
    print("=" * 60)
    print("   US Business Lead Finder  (HVAC · Plumbing · Roofing …)")
    print("   Finds: email · LinkedIn · owner/founder contact info")
    print("=" * 60)


def _print_summary(
    calls: int,
    raw: int,
    after_dedup: int,
    enriched: int,
    with_email: int,
    csv_path: str,
    xlsx_path: str,
):
    print()
    print("=" * 60)
    print("  SEARCH COMPLETE")
    print("=" * 60)
    print(f"  API calls made       : {calls}")
    print(f"  Raw results          : {raw}")
    print(f"  After deduplication  : {after_dedup}")
    print(f"  Contact-enriched     : {enriched}")
    print(f"  Leads with email     : {with_email}")
    print()
    if with_email > 0:
        print("  Exported to:")
        print(f"    {csv_path}")
        print(f"    {xlsx_path}")
    else:
        print("  No leads with email addresses were found.")
        print("  Tip: try a larger city, more pages, or use --no-enrich")
        print("       to export all companies without email filtering.")
    print("=" * 60)
    print()


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="finder",
        description="Find US business leads with email and LinkedIn owner info.",
    )
    p.add_argument("-t", "--type",       metavar="TYPE",    help="Business type (e.g. 'HVAC', 'plumbing')")
    p.add_argument("-c", "--city",       metavar="CITY",    help="US city (e.g. 'Houston', 'Dallas')")
    p.add_argument("-o", "--output",     metavar="NAME",    help="Base name for output files")
    p.add_argument("-k", "--key",        metavar="API_KEY", help="SerpAPI key (overrides config.py)")
    p.add_argument("--max-pages",        type=int, default=config.MAX_PAGES_PER_QUERY,
                   metavar="N",          help=f"Pages per search variant (default: {config.MAX_PAGES_PER_QUERY})")
    p.add_argument("--delay",            type=float, default=config.REQUEST_DELAY_SEC,
                   metavar="SEC",        help=f"Seconds between API calls (default: {config.REQUEST_DELAY_SEC})")
    p.add_argument("--max-enrich",       type=int, default=config.MAX_ENRICH,
                   metavar="N",          help=f"Max companies to contact-enrich (default: {config.MAX_ENRICH})")
    p.add_argument("--no-enrich",        action="store_true",
                   help="Skip contact enrichment — export all companies without email/LinkedIn")
    p.add_argument("--all-results",      action="store_true",
                   help="Export all enriched leads, not just those with email")
    return p


# ---------------------------------------------------------------------------
# Interactive prompts
# ---------------------------------------------------------------------------

def _ask_interactive() -> tuple[str, str]:
    print()
    business_type = input("  Business type (e.g. HVAC, plumbing, roofing): ").strip()
    if not business_type:
        print("  [!] Business type cannot be empty.")
        sys.exit(1)
    city = input("  US city (e.g. Houston, Dallas, Miami): ").strip()
    if not city:
        print("  [!] City cannot be empty.")
        sys.exit(1)
    return business_type, city


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    _banner()

    parser = _build_parser()
    args   = parser.parse_args()

    if args.type and args.city:
        business_type = args.type.strip()
        city          = args.city.strip()
    else:
        business_type, city = _ask_interactive()

    api_key    = args.key if args.key else config.SERPAPI_KEY
    max_pages  = args.max_pages
    delay      = args.delay
    max_enrich = args.max_enrich
    do_enrich  = not args.no_enrich

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = args.output or f"{_slug(business_type)}_{_slug(city)}_{timestamp}"

    print()
    print(f"  Business type  : {business_type}")
    print(f"  City           : {city}")
    print(f"  Pages/variant  : {max_pages}  (up to {max_pages * 20} results per variant)")
    print(f"  Contact enrich : {'Yes (email + LinkedIn)' if do_enrich else 'No'}")
    print(f"  Output file    : output/{base_name}.[csv|xlsx]")

    # Build query variants
    variants = strategies.build_query_variants(business_type, city)
    print(f"\n  Search variants generated: {len(variants)}")
    for i, v in enumerate(variants, 1):
        print(f"    {i}. {v['q']}")
    print()

    # ------------------------------------------------------------------
    # Phase 1 — Google Maps search
    # ------------------------------------------------------------------
    searcher = searcher_mod.MapsSearcher(api_key=api_key, max_pages=max_pages, delay=delay)
    all_raw: list[dict] = []

    outer_bar = tqdm(
        total=len(variants),
        desc="  Searching Maps",
        unit="variant",
        ncols=72,
        bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}]",
    )

    for idx, params in enumerate(variants):
        query = params.get("q", "")
        outer_bar.set_description(f"  [{idx+1}/{len(variants)}] {query[:38]}")

        inner_bar = tqdm(
            total=max_pages,
            desc="    Pages",
            unit="pg",
            leave=False,
            ncols=72,
        )

        def page_cb(page_num, total, _bar=inner_bar):
            _bar.n = page_num - 1
            _bar.refresh()

        page_records = searcher.fetch_all_pages(params, progress_callback=page_cb)
        inner_bar.n = max_pages
        inner_bar.refresh()
        inner_bar.close()

        all_raw.extend(page_records)
        outer_bar.update(1)
        outer_bar.write(
            f"  -> Accumulated: {len(all_raw)} raw | "
            f"{len(processor.deduplicate(all_raw))} unique"
        )

    outer_bar.close()

    # ------------------------------------------------------------------
    # Phase 2 — Deduplicate + base enrichment
    # ------------------------------------------------------------------
    print("\n  Processing results …")
    results, stats = processor.process(all_raw)

    if not results:
        _print_summary(searcher.calls_made, stats["raw"], stats["after_dedup"], 0, 0, "", "")
        return

    # ------------------------------------------------------------------
    # Phase 3 — Contact enrichment (email + LinkedIn)
    # ------------------------------------------------------------------
    final_results = results
    enriched_count = 0

    if do_enrich:
        print(f"\n  Enriching up to {min(len(results), max_enrich)} companies with contact info …")
        print("  (This runs 2 Google searches per company — may take a few minutes)\n")

        enricher = enricher_mod.ContactEnricher(searcher=searcher, delay=delay)

        enrich_bar = tqdm(
            total=min(len(results), max_enrich),
            desc="  Enriching",
            unit="co.",
            ncols=72,
        )

        def enrich_cb(current, total, _bar=enrich_bar):
            _bar.n = current - 1
            _bar.refresh()

        enriched_results = enricher.enrich_all(
            results, max_count=max_enrich, callback=enrich_cb
        )
        enrich_bar.n = enrich_bar.total
        enrich_bar.refresh()
        enrich_bar.close()

        enriched_count = sum(1 for r in enriched_results if r.get("email") or r.get("linkedin_url"))

        if args.all_results:
            final_results = enriched_results
        else:
            final_results = processor.filter_with_email(enriched_results)
    else:
        # No enrichment — add empty contact fields so export columns are consistent
        for r in final_results:
            r.update({
                "first_name": "", "last_name": "", "job_title": "",
                "linkedin_url": "", "email": "",
            })

    if not final_results:
        _print_summary(
            searcher.calls_made, stats["raw"], stats["after_dedup"],
            enriched_count, 0, "", "",
        )
        return

    # ------------------------------------------------------------------
    # Phase 4 — Export
    # ------------------------------------------------------------------
    print("\n  Exporting files …")
    csv_path, xlsx_path = exporter.save_results(final_results, base_name)

    _print_summary(
        searcher.calls_made,
        stats["raw"],
        stats["after_dedup"],
        enriched_count,
        len(final_results),
        csv_path,
        xlsx_path,
    )


if __name__ == "__main__":
    main()
