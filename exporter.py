"""
exporter.py
Exports enriched business records to CSV and Excel.
"""
from __future__ import annotations

import csv
import io
import os
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import config


# ---------------------------------------------------------------------------
# Column definition (order + friendly headers)
# ---------------------------------------------------------------------------

COLUMNS: list[tuple[str, str]] = [
    ("title",     "Nombre"),
    ("address",   "Dirección"),
    ("phone",     "Teléfono"),
    ("has_phone", "Tiene Teléfono"),
    ("rating",    "Valoración"),
    ("reviews",   "Nº Reseñas"),
    ("type",      "Categoría"),
    ("maps_url",  "URL Google Maps"),
    ("found_at",  "Fecha Búsqueda"),
]

FIELD_KEYS    = [c[0] for c in COLUMNS]
FIELD_HEADERS = [c[1] for c in COLUMNS]


def _row(record: dict[str, Any]) -> list[Any]:
    values = []
    for key in FIELD_KEYS:
        val = record.get(key, "")
        if isinstance(val, bool):
            val = "Sí" if val else "No"
        if val is None:
            val = ""
        values.append(val)
    return values


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

def to_csv(records: list[dict[str, Any]], path: str) -> None:
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(FIELD_HEADERS)
        for rec in records:
            writer.writerow(_row(rec))


# ---------------------------------------------------------------------------
# Excel export
# ---------------------------------------------------------------------------

_HEADER_FONT  = Font(bold=True, color="FFFFFF")
_HEADER_FILL  = PatternFill("solid", fgColor="2E5FA3")
_ALT_FILL     = PatternFill("solid", fgColor="EEF2FA")
_CENTER       = Alignment(horizontal="center", vertical="center")
_WRAP         = Alignment(wrap_text=True, vertical="top")
_NUMBER_FMT   = "0.0"
_TEXT_FMT     = "@"


def to_excel(records: list[dict[str, Any]], path: str) -> None:
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Negocios Sin Web"

    # -- Header row --
    ws.append(FIELD_HEADERS)
    for col_idx, header in enumerate(FIELD_HEADERS, start=1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font  = _HEADER_FONT
        cell.fill  = _HEADER_FILL
        cell.alignment = _CENTER

    ws.freeze_panes = "A2"

    # -- Data rows --
    for row_idx, rec in enumerate(records, start=2):
        row_data = _row(rec)
        ws.append(row_data)
        # Alternating row fill
        if row_idx % 2 == 0:
            for col_idx in range(1, len(FIELD_KEYS) + 1):
                ws.cell(row=row_idx, column=col_idx).fill = _ALT_FILL

    # -- Column formatting --
    for col_idx, key in enumerate(FIELD_KEYS, start=1):
        col_letter = get_column_letter(col_idx)
        # Phone: text format to preserve leading + / 0
        if key == "phone":
            for row_idx in range(2, ws.max_row + 1):
                ws.cell(row=row_idx, column=col_idx).number_format = _TEXT_FMT
        # Rating: one decimal
        if key == "rating":
            for row_idx in range(2, ws.max_row + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = _NUMBER_FMT

    # -- Auto-fit column widths --
    for col_idx, header in enumerate(FIELD_HEADERS, start=1):
        col_letter = get_column_letter(col_idx)
        max_len = len(header)
        for row_idx in range(2, ws.max_row + 1):
            cell_val = ws.cell(row=row_idx, column=col_idx).value
            if cell_val:
                max_len = max(max_len, min(len(str(cell_val)), 60))
        ws.column_dimensions[col_letter].width = max_len + 4

    # -- Summary row --
    summary_row = ws.max_row + 2
    ws.cell(row=summary_row, column=1, value=f"Total negocios encontrados: {len(records)}")
    ws.cell(row=summary_row, column=1).font = Font(bold=True, italic=True)

    wb.save(path)


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def save_results(records: list[dict[str, Any]], base_name: str) -> tuple[str, str]:
    """
    Save records to both CSV and Excel inside config.OUTPUT_DIR.
    Returns (csv_path, xlsx_path).
    """
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    csv_path  = os.path.join(config.OUTPUT_DIR, f"{base_name}.csv")
    xlsx_path = os.path.join(config.OUTPUT_DIR, f"{base_name}.xlsx")
    to_csv(records, csv_path)
    to_excel(records, xlsx_path)
    return csv_path, xlsx_path


def to_csv_string(records: list[dict[str, Any]]) -> str:
    """Return CSV content as a UTF-8 string (with BOM for Excel compatibility)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(FIELD_HEADERS)
    for rec in records:
        writer.writerow(_row(rec))
    return "\ufeff" + buf.getvalue()  # BOM prefix


def to_excel_bytes(records: list[dict[str, Any]]) -> bytes:
    """Generate Excel workbook in memory and return raw bytes."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Negocios Sin Web"

    ws.append(FIELD_HEADERS)
    for col_idx in range(1, len(FIELD_HEADERS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font  = _HEADER_FONT
        cell.fill  = _HEADER_FILL
        cell.alignment = _CENTER
    ws.freeze_panes = "A2"

    for row_idx, rec in enumerate(records, start=2):
        ws.append(_row(rec))
        if row_idx % 2 == 0:
            for col_idx in range(1, len(FIELD_KEYS) + 1):
                ws.cell(row=row_idx, column=col_idx).fill = _ALT_FILL

    for col_idx, key in enumerate(FIELD_KEYS, start=1):
        col_letter = get_column_letter(col_idx)
        if key == "phone":
            for r in range(2, ws.max_row + 1):
                ws.cell(row=r, column=col_idx).number_format = _TEXT_FMT
        if key == "rating":
            for r in range(2, ws.max_row + 1):
                cell = ws.cell(row=r, column=col_idx)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = _NUMBER_FMT
        max_len = len(FIELD_HEADERS[col_idx - 1])
        for r in range(2, ws.max_row + 1):
            v = ws.cell(row=r, column=col_idx).value
            if v:
                max_len = max(max_len, min(len(str(v)), 60))
        ws.column_dimensions[col_letter].width = max_len + 4

    summary_row = ws.max_row + 2
    ws.cell(row=summary_row, column=1, value=f"Total negocios encontrados: {len(records)}")
    ws.cell(row=summary_row, column=1).font = Font(bold=True, italic=True)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()
