"""
finder.py
Entry point for the Business-Without-Website Finder.

Usage (interactive):
    python finder.py

Usage (arguments):
    python finder.py --type "fontaneros" --city "Madrid"
    python finder.py -t "electricistas" -c "Barcelona" --max-pages 3 --output mis_resultados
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
import searcher as searcher_mod
import strategies
import exporter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _slug(text: str) -> str:
    """Convert text to a filename-safe ASCII slug."""
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_str = "".join(c for c in nfkd if not unicodedata.combining(c))
    lower = ascii_str.lower()
    return re.sub(r"[^\w]+", "_", lower).strip("_")


def _banner():
    print()
    print("=" * 58)
    print("   Buscador de Negocios Sin Página Web  (SerpAPI)")
    print("=" * 58)


def _print_summary(
    calls: int,
    raw: int,
    after_dedup: int,
    no_web: int,
    csv_path: str,
    xlsx_path: str,
):
    print()
    print("=" * 58)
    print("  BÚSQUEDA COMPLETADA")
    print("=" * 58)
    print(f"  Llamadas API realizadas : {calls}")
    print(f"  Resultados crudos       : {raw}")
    print(f"  Tras deduplicación      : {after_dedup}")
    print(f"  Sin página web          : {no_web}")
    print()
    if no_web > 0:
        print(f"  Exportado a:")
        print(f"    {csv_path}")
        print(f"    {xlsx_path}")
    else:
        print("  No se encontraron negocios sin página web.")
        print("  Intenta ampliar la búsqueda o usa otros términos.")
    print("=" * 58)
    print()


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="finder",
        description="Encuentra negocios locales sin página web usando Google Maps (SerpAPI).",
    )
    p.add_argument("-t", "--type",      metavar="TIPO",    help="Tipo de negocio (ej: 'fontaneros')")
    p.add_argument("-c", "--city",      metavar="CIUDAD",  help="Ciudad (ej: 'Madrid')")
    p.add_argument("-o", "--output",    metavar="NOMBRE",  help="Nombre base para el archivo de salida")
    p.add_argument("-k", "--key",       metavar="API_KEY", help="API key de SerpAPI (sobreescribe config.py)")
    p.add_argument("--max-pages",       type=int, default=config.MAX_PAGES_PER_QUERY,
                   metavar="N", help=f"Páginas por variante de búsqueda (default: {config.MAX_PAGES_PER_QUERY})")
    p.add_argument("--delay",           type=float, default=config.REQUEST_DELAY_SEC,
                   metavar="SEG", help=f"Segundos entre llamadas API (default: {config.REQUEST_DELAY_SEC})")
    p.add_argument("--no-synonyms",     action="store_true", help="Desactivar variantes con sinónimos")
    p.add_argument("--no-directional",  action="store_true", help="Desactivar variantes norte/sur")
    return p


# ---------------------------------------------------------------------------
# Interactive prompts
# ---------------------------------------------------------------------------

def _ask_interactive() -> tuple[str, str]:
    print()
    business_type = input("  Tipo de negocio (ej: empresas de climatización): ").strip()
    if not business_type:
        print("  [!] El tipo de negocio no puede estar vacío.")
        sys.exit(1)
    city = input("  Ciudad (ej: Tenerife): ").strip()
    if not city:
        print("  [!] La ciudad no puede estar vacía.")
        sys.exit(1)
    return business_type, city


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    _banner()

    parser = _build_parser()
    args = parser.parse_args()

    # Determine business type and city
    if args.type and args.city:
        business_type = args.type.strip()
        city = args.city.strip()
    else:
        business_type, city = _ask_interactive()

    # Override settings from CLI args
    api_key   = args.key if args.key else config.SERPAPI_KEY
    max_pages = args.max_pages
    delay     = args.delay

    # Output file base name
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if args.output:
        base_name = args.output
    else:
        base_name = f"{_slug(business_type)}_{_slug(city)}_{timestamp}"

    # Print search config
    print()
    print(f"  Tipo de negocio : {business_type}")
    print(f"  Ciudad          : {city}")
    print(f"  Páginas/variante: {max_pages}  (hasta {max_pages * 20} resultados por variante)")
    print(f"  Archivo salida  : output/{base_name}.[csv|xlsx]")

    # Build query variants
    variants = strategies.build_query_variants(business_type, city)

    # Filter variants if flags set
    if args.no_synonyms:
        variants = [v for v in variants if not any(
            syn in v.get("q", "").lower()
            for syns in config.SYNONYM_MAP.values() for syn in syns
        )]
    if args.no_directional:
        variants = [v for v in variants if not any(
            d in v.get("q", "").lower()
            for d in config.DIRECTIONAL_VARIANTS
        )]

    print(f"\n  Variantes de búsqueda generadas: {len(variants)}")
    for i, v in enumerate(variants, 1):
        print(f"    {i}. {v['q']}")
    print()

    # ------------------------------------------------------------------
    # Search with progress bars
    # ------------------------------------------------------------------
    searcher = searcher_mod.MapsSearcher(api_key=api_key, max_pages=max_pages, delay=delay)
    all_raw: list[dict] = []

    outer_bar = tqdm(
        total=len(variants),
        desc="  Estrategias",
        unit="variante",
        ncols=70,
        bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}]",
    )

    for idx, params in enumerate(variants):
        query = params.get("q", "")
        outer_bar.set_description(f"  [{idx+1}/{len(variants)}] {query[:40]}")

        inner_bar = tqdm(
            total=max_pages,
            desc="    Páginas",
            unit="pág",
            leave=False,
            ncols=70,
            bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt}",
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

        # Running subtotal
        dedup_so_far = len(processor.deduplicate(all_raw))
        no_web_so_far = len(processor.filter_no_website(processor.deduplicate(all_raw)))
        outer_bar.write(
            f"  -> Acumulado: {len(all_raw)} crudos | "
            f"{dedup_so_far} únicos | "
            f"{no_web_so_far} sin web"
        )

    outer_bar.close()

    # ------------------------------------------------------------------
    # Process + export
    # ------------------------------------------------------------------
    print("\n  Procesando resultados …")
    results, stats = processor.process(all_raw)

    if not results:
        _print_summary(searcher.calls_made, stats["raw"], stats["after_dedup"], 0, "", "")
        return

    print("  Exportando archivos …")
    csv_path, xlsx_path = exporter.save_results(results, base_name)

    _print_summary(
        searcher.calls_made,
        stats["raw"],
        stats["after_dedup"],
        stats["no_website"],
        csv_path,
        xlsx_path,
    )


if __name__ == "__main__":
    main()
