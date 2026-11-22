"""
# Name:        class_export
# Purpose:     export the collection to an Excel (.xlsx) file
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

Bold, frozen header row, column widths, filter buttons, numbers stored as numbers.
"""

#!usr/bin/env python

import os

import logging
logger = logging.getLogger(__name__)

try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
except ImportError:
    logger.exception("openpyxl import failed. Version 3.1.5 verified to work")
    os._exit(0)

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

# (header, db column, width, kind)   kind: text | wrap | number
COLLECTION_COLUMNS = [
    ("Famille",     "Famille",     18, "text"),
    ("Espèce",      "Espece",      22, "text"),
    ("Variante",    "Variante",     9, "number"),
    ("Auteur",      "Auteur",      18, "text"),
    ("Localité",    "Localite",    32, "wrap"),
    ("Stockage",    "Stockage",    20, "text"),
    ("Taille",      "Taille",      10, "text"),
    ("Prix estimé", "Prix_est",    12, "number"),
    ("Prix acheté", "Prix_rel",    12, "number"),
    ("Commentaire", "Commentaire", 40, "wrap"),
    ("Latitude",    "lat",         10, "number"),
    ("Longitude",   "lon",         10, "number"),
]

HEADER_FILL = "F8EDE6"      # theme.ACCENT_TINT


def _as_number(value):
    """
    "32.0" / "32,5" / 3 -> float/int, anything else -> None
    """
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return None if value != value else value     # NaN -> None
    try:
        number = float(str(value).strip().replace(",", "."))
    except ValueError:
        return None
    return int(number) if number.is_integer() else number


def _as_text(value):
    """
    db value -> text (None for empty, so the cell stays empty)
    """
    if value is None:
        return None
    try:
        if value != value:  # NaN
            return None
    except TypeError:
        pass
    text = str(value)
    return text if text != "" else None


def write_xlsx(path, rows, columns=COLLECTION_COLUMNS, sheet_name="Collection"):
    """
    Write `rows` (iterable of dicts keyed by db column) to an .xlsx file.
    `columns` is a list of (header, key, width, kind).
    """
    rows = list(rows)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_name

    sheet.append([col[0] for col in columns])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor=HEADER_FILL)

    wrap = Alignment(vertical="top", wrap_text=True)
    for row in rows:
        values = []
        for _, key, _, kind in columns:
            value = row.get(key)
            number = _as_number(value) if kind == "number" else None
            values.append(number if number is not None else _as_text(value))
        sheet.append(values)
        for (_, _, _, kind), cell in zip(columns, sheet[sheet.max_row]):
            if kind == "wrap":
                cell.alignment = wrap

    for index, col in enumerate(columns, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = col[2]
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{len(rows) + 1}"

    workbook.save(path)
    logger.info("Exported %s rows to %s", len(rows), path)

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
