"""
exporter.py
Exports enriched US business lead records to CSV and Excel.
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
# Column definition — order matters for both CSV and Excel
# ---------------------------------------------------------------------------

COLUMNS: list[tuple[str, str]] = [
    ("first_name",   "First Name"),
    ("last_name",    "Last Name"),
    ("job_title",    "Job Title"),
    ("email",        "Email"),
    ("linkedin_url", "LinkedIn Profile"),
    ("title",        "Company Name"),
    ("phone",        "Phone"),
    ("address",      "Address"),
    ("website",      "Website"),
    ("type",         "Category"),
    ("rating",       "Rating"),
    ("reviews",      "Reviews"),
    ("maps_url",     "Google Maps URL"),
    ("found_at",     "Date Found"),
]

FIELD_KEYS    = [c[0] for c in COLUMNS]
FIELD_HEADERS = [c[1] for c in COLUMNS]


def _row(record: dict[str, Any]) -> list[Any]:
    values = []
    for key in FIELD_KEYS:
        val = record.get(key, "")
        if isinstance(val, bool):
            val = "Yes" if val else "No"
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

_HEADER_FONT = Font(bold=True, color="FFFFFF")
_HEADER_FILL = PatternFill("solid", fgColor="1B4F8A")
_ALT_FILL    = PatternFill("solid", fgColor="EEF2FA")
_CENTER      = Alignment(horizontal="center", vertical="center")
_NUMBER_FMT  = "0.0"
_TEXT_FMT    = "@"


def _build_workbook(records: list[dict[str, Any]]) -> openpyxl.Workbook:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "US Business Leads"

    # Header row
    ws.append(FIELD_HEADERS)
    for col_idx in range(1, len(FIELD_HEADERS) + 1):
        cell            = ws.cell(row=1, column=col_idx)
        cell.font       = _HEADER_FONT
        cell.fill       = _HEADER_FILL
        cell.alignment  = _CENTER
    ws.freeze_panes = "A2"

    # Data rows
    for row_idx, rec in enumerate(records, start=2):
        ws.append(_row(rec))
        if row_idx % 2 == 0:
            for col_idx in range(1, len(FIELD_KEYS) + 1):
                ws.cell(row=row_idx, column=col_idx).fill = _ALT_FILL

    # Column-level formatting
    for col_idx, key in enumerate(FIELD_KEYS, start=1):
        if key == "phone":
            for r in range(2, ws.max_row + 1):
                ws.cell(row=r, column=col_idx).number_format = _TEXT_FMT
        if key == "rating":
            for r in range(2, ws.max_row + 1):
                cell = ws.cell(row=r, column=col_idx)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = _NUMBER_FMT

    # Auto-fit column widths
    for col_idx, header in enumerate(FIELD_HEADERS, start=1):
        col_letter = get_column_letter(col_idx)
        max_len    = len(header)
        for r in range(2, ws.max_row + 1):
            val = ws.cell(row=r, column=col_idx).value
            if val:
                max_len = max(max_len, min(len(str(val)), 60))
        ws.column_dimensions[col_letter].width = max_len + 4

    # Summary row
    summary_row = ws.max_row + 2
    ws.cell(row=summary_row, column=1, value=f"Total leads found: {len(records)}")
    ws.cell(row=summary_row, column=1).font = Font(bold=True, italic=True)

    return wb


def to_excel(records: list[dict[str, Any]], path: str) -> None:
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    wb = _build_workbook(records)
    wb.save(path)


def to_excel_bytes(records: list[dict[str, Any]]) -> bytes:
    wb  = _build_workbook(records)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()


def to_csv_string(records: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(FIELD_HEADERS)
    for rec in records:
        writer.writerow(_row(rec))
    return "\ufeff" + buf.getvalue()


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def save_results(records: list[dict[str, Any]], base_name: str) -> tuple[str, str]:
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    csv_path  = os.path.join(config.OUTPUT_DIR, f"{base_name}.csv")
    xlsx_path = os.path.join(config.OUTPUT_DIR, f"{base_name}.xlsx")
    to_csv(records, csv_path)
    to_excel(records, xlsx_path)
    return csv_path, xlsx_path
