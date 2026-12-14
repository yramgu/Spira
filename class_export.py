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
import re

from i18n import tr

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

# (header, db column, width, kind)   kind: text | wrap | number; headers in French, translated when written
COLLECTION_COLUMNS = [
    ("Famille",     "Famille",     18, "text"),
    ("Espèce",      "Espece",      22, "text"),
    ("Variante",    "Variante",     9, "number"),
    ("Auteur",      "Auteur",      18, "text"),
    ("Localité",    "Localite",    32, "wrap"),
    ("Stockage",    "Stockage",    20, "text"),
    ("Taille",      "Taille",      10, "text"),
    ("Valeur estimée", "Prix_est",    12, "number"),
    ("Prix acheté", "Prix_rel",    12, "number"),
    ("Commentaire", "Commentaire", 40, "wrap"),
    ("Latitude",    "lat",         10, "number"),
    ("Longitude",   "lon",         10, "number"),
]

HEADER_FILL = "F8EDE6"      # theme.ACCENT_TINT


# All prices are in one currency, "currency" in config.json (any text: "€", "£", "CHF"...).
# The currency may be written in a price field and is ignored; another currency makes the
# field unreadable (it is not added to the totals).
DEFAULT_CURRENCY = "€"

# equivalent ways of writing a currency: symbol -> other spellings (case ignored).
# "currency" in config.json may be any of them ("EUR" works like "€"); all of them are then
# read in the price fields. A currency not listed here is read only as written in config.json.
CURRENCY_EQUIVALENTS = {
    "€":   ("EUR", "euro", "euros"),
    "£":   ("GBP", "pound", "pounds", "livre", "livres"),
    "$":   ("USD", "dollar", "dollars"),
    "CHF": ("Fr.", "Fr", "SFr.", "franc", "francs"),
}
# typed by mistake for the symbol, only accepted before a note: "10 e" for "10 €"
_CURRENCY_TYPOS = {"€": ("e",)}

# ...unless the note makes the number something else than the price: "25 € x 2", "10 € lot de 2"
_QUANTITY_NOTE = re.compile(r"^\s*(?:x\s*\d|lot\b)", re.IGNORECASE)

_currency = DEFAULT_CURRENCY
_CURRENCY = None            # currency written in a field (any of its spellings)
_PRICE_WITH_NOTE = None     # a price followed by a note: "20 € ?", "40 € ou plus", "96 €`", "10 e"


def _alternatives(names, word_start=True):
    """
    Regex matching any of `names`, whole words only for the alphabetic ends ("eur" not in "heure");
    word_start=False: may follow a digit ("10eur")
    """
    parts = []
    for name in sorted(set(names), key=len, reverse=True):     # longest first: "euros" before "euro"
        part = re.escape(name)
        if word_start and name[0].isalnum():
            part = r"\b" + part
        if name[-1].isalnum():
            part += r"\b"
        parts.append(part)
    return "|".join(parts)


def set_currency(text):
    """
    Currency of the prices ("currency" in config.json); empty or not a text -> the default
    """
    global _currency, _CURRENCY, _PRICE_WITH_NOTE
    if not isinstance(text, str) or not text.strip():
        if text is not None:
            logger.warning("Invalid currency %r, using %s", text, DEFAULT_CURRENCY)
        text = DEFAULT_CURRENCY
    _currency = text.strip()
    names = [_currency]
    typos = []
    symbol = currency_symbol(_currency)
    if symbol is not None:
        names += [symbol, *CURRENCY_EQUIVALENTS[symbol]]
        typos += _CURRENCY_TYPOS.get(symbol, ())
    _CURRENCY = re.compile(_alternatives(names), re.IGNORECASE)
    _PRICE_WITH_NOTE = re.compile(rf"^\s*(\d[\d\s]*(?:[.,]\d+)?)\s*(?:{_alternatives(names + typos, word_start=False)})(.*)$",
                                  re.IGNORECASE | re.DOTALL)
    logger.info("Currency: %s", _currency)


def currency():
    return _currency


def currency_symbol(text):
    """
    Symbol of CURRENCY_EQUIVALENTS written `text` ("EUR" / "euro" / "€" -> "€"), None if not listed
    """
    for symbol, others in CURRENCY_EQUIVALENTS.items():
        if str(text).strip().casefold() in (name.casefold() for name in (symbol, *others)):
            return symbol
    return None


set_currency(DEFAULT_CURRENCY)


def _to_number(text):
    """
    "1 200,5" -> 1200.5 (spaces, incl. non-breaking ones, are thousands separators), else None
    """
    try:
        number = float(re.sub(r"\s", "", text).replace(",", "."))
    except ValueError:
        return None
    return int(number) if number.is_integer() else number


def as_number(value):
    """
    "32.0" / "32,5" / "5 €" / "1 200 €" / "€5" / "5 EUR" / 3 -> float/int
    "20 € ?" / "40 € ou plus" / "24 €↑" / "10 e" -> the price, the note is ignored
    "10/20 €" / "70 à 100 €" / "25 € x 2" / "?" / anything else -> None
    (examples with the currency €; see set_currency)
    """
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return None if value != value else value     # NaN -> None
    number = _to_number(_CURRENCY.sub("", str(value)))
    if number is None:
        match = _PRICE_WITH_NOTE.match(str(value))
        if match and not _QUANTITY_NOTE.match(match.group(2)):
            number = _to_number(match.group(1))
    return number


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

    sheet.append([tr(col[0]) for col in columns])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor=HEADER_FILL)

    wrap = Alignment(vertical="top", wrap_text=True)
    for row in rows:
        values = []
        for _, key, _, kind in columns:
            value = row.get(key)
            number = as_number(value) if kind == "number" else None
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
