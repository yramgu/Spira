"""
# Name:        class_search
# Purpose:     advanced search (Outils > Recherche avancée): one input per field
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

Matching rules (all filled fields must match):
    text fields   : "contains", ignoring case and accents ("ile maurice" finds "Île Maurice")
    Variante,
    prices        : 50 (exactly), >100, >=100, <20, <=20, 10-50 (from 10 to 50)
    photo/position: Tous / Avec / Sans
"""

#!usr/bin/env python

import re
import unicodedata

import logging
logger = logging.getLogger(__name__)

import pandas as pd
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLayout, QLineEdit, QPushButton, QVBoxLayout
)

import geo
import theme
from i18n import tr, trn
from class_export import as_number

#--------------------------------------------------------------------------------------------
#                                   Criteria
#--------------------------------------------------------------------------------------------

# (key, label, kind, placeholder)   kind: text | number | choice
# labels and placeholders in French, translated when shown (tr)
FIELDS = [
    ("Famille",     "Famille",     "text",   "ex. Conidae"),
    ("Espece",      "Espèce",      "text",   "ex. textile"),
    ("Variante",    "Variante",    "number", "ex. 2"),
    ("Auteur",      "Auteur",      "text",   ""),
    ("Localite",    "Localité",    "text",   "ex. philippines"),
    ("Stockage",    "Stockage",    "text",   "ex. vitrine"),
    ("Taille",      "Taille",      "text",   ""),
    ("Commentaire", "Commentaire", "text",   ""),
    ("Prix_est",    "Valeur estimée", "number", "ex. >100"),
    ("Prix_rel",    "Prix acheté", "number", "ex. 10-50"),
    ("photo",       "Photo",       "choice", ""),
    ("position",    "Position",    "choice", ""),
]
LABELS = {key: label for key, label, _, _ in FIELDS}
CHOICES = ["Tous", "Avec", "Sans"]     # criteria values (also when the interface is in English)
# Besides the fields above, criteria may hold {"missing": <text or number key>}: shells where
# that information is empty (used by Statistiques > Fiches à compléter). It has no input
# in the dialog. Photo and position use "photo" / "position": "Sans" instead.
# They may also hold {"zone": (lon_min, lat_min, lon_max, lat_max)}: shells placed inside
# that rectangle of the map (drawn with the Zone button of the map).


def is_missing(row, key):
    """
    True if the information `key` of a shell is not filled in (prices: no readable number)
    """
    kinds = {k: kind for k, _, kind, _ in FIELDS}
    if kinds.get(key) == "number":
        return as_number(row.get(key)) is None
    return normalize(row.get(key)) == ""

_NUMBER = r"(\d+(?:[.,]\d+)?)"
_RANGE = re.compile(rf"^{_NUMBER}\s*(?:-|à|a|to)\s*{_NUMBER}$")
_COMPARE = re.compile(rf"^(>=|<=|>|<|=)?\s*{_NUMBER}$")


def normalize(text):
    """
    "Île Maurice " -> "ile maurice" (no accents, lower case, trimmed)
    """
    if text is None:
        return ""
    try:
        if text != text:    # NaN
            return ""
    except TypeError:
        pass
    decomposed = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold().strip()


def contains_mask(series, text):
    """
    Boolean Series: the cells that contain `text` anywhere, ignoring case and accents
    ("plo" finds "plip plop"); an empty text matches every row
    """
    needle = normalize(text)
    if not needle:
        return pd.Series(True, index=series.index)
    return series.map(lambda value: needle in normalize(value)).astype(bool)


def parse_number_filter(text):
    """
    "  >100 " -> predicate(value) ; "" -> None ; unreadable -> raises ValueError
    """
    text = (text or "").strip().replace(" ", "")
    if text == "":
        return None
    match = _RANGE.match(text)
    if match:
        low, high = sorted(float(v.replace(",", ".")) for v in match.groups())
        return lambda value: low <= value <= high
    match = _COMPARE.match(text)
    if not match:
        raise ValueError(text)
    operator, number = match.group(1) or "=", float(match.group(2).replace(",", "."))
    return {
        ">":  lambda value: value > number,
        ">=": lambda value: value >= number,
        "<":  lambda value: value < number,
        "<=": lambda value: value <= number,
        "=":  lambda value: value == number,
    }[operator]


def clean_criteria(criteria):
    """
    Keep only the filled criteria ("Tous" and empty texts are dropped; the zone is kept as is)
    """
    cleaned = {}
    for key, value in (criteria or {}).items():
        if not isinstance(value, str):
            if value:
                cleaned[key] = value
        elif value.strip() and value.strip() != "Tous":
            cleaned[key] = value.strip()
    return cleaned


def in_zone(lon, lat, zone):
    """
    True if (lon, lat) is a position inside zone = (lon_min, lat_min, lon_max, lat_max)
    """
    if not geo.is_valid(lon, lat):
        return False
    lon_min, lat_min, lon_max, lat_max = zone
    return lon_min <= float(lon) <= lon_max and lat_min <= float(lat) <= lat_max


def describe_zone(zone):
    """
    (40, -27, 66, -11) -> "zone 27° S – 11° S, 40° E – 66° E"
    """
    def lat_text(lat):
        return f"{abs(lat):.0f}° {'N' if lat >= 0 else 'S'}"

    def lon_text(lon):
        return f"{abs(lon):.0f}° {'E' if lon >= 0 else geo.west_letter()}"
    lon_min, lat_min, lon_max, lat_max = zone
    return tr("zone {lat_min} – {lat_max}, {lon_min} – {lon_max}", lat_min=lat_text(lat_min),
              lat_max=lat_text(lat_max), lon_min=lon_text(lon_min), lon_max=lon_text(lon_max))


def validate(criteria):
    """
    Labels (French, untranslated) of the number fields whose text cannot be read
    """
    invalid = []
    for key, label, kind, _ in FIELDS:
        if kind == "number" and key in criteria:
            try:
                parse_number_filter(criteria[key])
            except ValueError:
                invalid.append(label)
    return invalid


def filter_mask(data, criteria, ids_with_image=()):
    """
    Boolean Series (aligned on `data`) of the rows matching every criterion.
    Unreadable number criteria raise ValueError.
    """
    criteria = clean_criteria(criteria)
    if not criteria or len(data) == 0:
        return pd.Series(True, index=data.index)
    ids_with_image = set(ids_with_image)
    tests = []
    for key, label, kind, _ in FIELDS:
        if key not in criteria:
            continue
        value = criteria[key]
        if kind == "text":
            needle = normalize(value)
            tests.append(lambda row, k=key, n=needle: n in normalize(row.get(k)))
        elif kind == "number":
            predicate = parse_number_filter(value)
            tests.append(lambda row, k=key, p=predicate: (lambda v: v is not None and p(v))(as_number(row.get(k))))
        elif key == "photo":
            wanted = value == "Avec"
            tests.append(lambda row, w=wanted: (int(row["Id"]) in ids_with_image) == w)
        elif key == "position":
            wanted = value == "Avec"
            tests.append(lambda row, w=wanted: geo.is_valid(row.get("lon"), row.get("lat")) == w)
    if criteria.get("missing") in LABELS:
        tests.append(lambda row, k=criteria["missing"]: is_missing(row, k))
    if criteria.get("zone"):
        tests.append(lambda row, z=criteria["zone"]: in_zone(row.get("lon"), row.get("lat"), z))
    records = data.to_dict("records")
    return pd.Series([all(test(row) for test in tests) for row in records], index=data.index)


def describe(criteria):
    """
    Short human text of the active criteria, for the banner
    """
    parts = []
    for key, label, kind, _ in FIELDS:
        value = clean_criteria(criteria).get(key)
        if value is None:
            continue
        if kind == "text":
            parts.append(tr("{label} contient « {value} »", label=tr(label), value=value))
        elif kind == "number":
            parts.append(f"{tr(label)} {value}")
        elif value == "Avec":
            parts.append(tr("avec {label}", label=tr(label).lower()))
        else:
            parts.append(tr("sans {label}", label=tr(label).lower()))
    missing = clean_criteria(criteria).get("missing")
    if missing in LABELS:
        parts.append(tr("sans {label}", label=tr(LABELS[missing]).lower()))
    zone = clean_criteria(criteria).get("zone")
    if zone:
        parts.append(describe_zone(zone))
    return " · ".join(parts)

#--------------------------------------------------------------------------------------------
#                                   Dialog
#--------------------------------------------------------------------------------------------

def dialog_style():
    """
    Stylesheet of the dialog, in the colours of the current theme
    """
    return f"""
QDialog#searchDialog {{ background: {theme.SURFACE}; }}
QLabel#searchTitle {{ font-size: 16pt; font-weight: 700; }}
QLabel#resultCount {{ font-size: 12pt; font-weight: 600; }}
QLabel#resultCount[state="none"] {{ color: {theme.MUTED}; }}
QLabel#resultCount[state="error"] {{ color: {theme.DANGER}; }}
QLabel#fieldHint {{ color: {theme.MUTED}; font-size: 8.5pt; }}
QLineEdit[invalid="true"] {{ border: 1px solid {theme.DANGER}; }}
QFrame#resultBar {{ background: {theme.ACCENT_TINT}; border-radius: 10px; }}
"""


class AdvancedSearchDialog(QDialog):
    """
    One input per field; live count of the matching shells
    """
    def __init__(self, data, ids_with_image, criteria=None, parent=None):
        super().__init__(parent)
        self.data = data
        self.ids_with_image = list(ids_with_image)
        self.inputs = {}
        # the map zone has no input here; the window keeps it, so the count includes it
        self.zone = (criteria or {}).get("zone")
        self.setObjectName("searchDialog")
        self.setWindowTitle(tr("Recherche avancée"))
        self.setStyleSheet(dialog_style())
        self.setMinimumWidth(720)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(16)
        layout.setSizeConstraint(QLayout.SetMinimumSize)     # never squeeze the fields together
        title = QLabel(tr("Recherche avancée"))
        title.setObjectName("searchTitle")
        layout.addWidget(title)
        intro = QLabel(tr("Remplissez un ou plusieurs champs. Seules les fiches qui correspondent "
                          "à tous les champs remplis seront affichées. Majuscules et accents sont ignorés."))
        intro.setProperty("role", "muted")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(12)
        for index, (key, label, kind, placeholder) in enumerate(FIELDS):
            cell = QVBoxLayout()
            cell.setSpacing(5)
            caption = QLabel(tr(label))
            if kind == "number" and key != "Variante":
                # help on the label line (a separate hint line under the field gets squeezed by Qt)
                help_text = tr("· plus de &gt;100 · moins de &lt;20 · entre 10-50")
                caption.setText(f'{tr(label)} <span style="color:{theme.DISABLED_TEXT};">{help_text}</span>')
                caption.setTextFormat(Qt.RichText)
            caption.setProperty("role", "fieldLabel")
            cell.addWidget(caption)
            if kind == "choice":
                widget = QComboBox()
                for choice in CHOICES:          # shown translated, the value stays CHOICES
                    widget.addItem(tr(choice), choice)
                widget.setCursor(Qt.PointingHandCursor)
                widget.currentIndexChanged.connect(self.refresh)
            else:
                widget = QLineEdit()
                widget.setPlaceholderText(tr(placeholder))
                widget.setClearButtonEnabled(True)
                widget.textChanged.connect(self.refresh)
            cell.addWidget(widget)
            self.inputs[key] = widget
            grid.addLayout(cell, index // 2, index % 2)
        layout.addLayout(grid)

        bar = QFrame()
        bar.setObjectName("resultBar")
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(16, 10, 16, 10)
        self.result_label = QLabel("")
        self.result_label.setObjectName("resultCount")
        bar_layout.addWidget(self.result_label, 1)
        layout.addWidget(bar)

        buttons = QHBoxLayout()
        self.btn_clear = QPushButton(tr("Effacer les champs"))
        self.btn_clear.setCursor(Qt.PointingHandCursor)
        self.btn_clear.clicked.connect(self.clear)
        buttons.addWidget(self.btn_clear)
        buttons.addStretch(1)
        cancel = QPushButton(tr("Annuler"))
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.btn_apply = QPushButton(tr("Afficher dans la collection"))
        self.btn_apply.setProperty("variant", "primary")
        self.btn_apply.setIcon(theme.svg_icon("search", theme.SURFACE))
        self.btn_apply.setCursor(Qt.PointingHandCursor)
        self.btn_apply.setDefault(True)
        self.btn_apply.clicked.connect(self.accept)
        buttons.addWidget(self.btn_apply)
        layout.addLayout(buttons)

        self.set_criteria(criteria or {})
        self.refresh()
        self.inputs["Famille"].setFocus()

    def criteria(self):
        """
        Filled criteria {key: text}
        """
        values = {}
        for key, widget in self.inputs.items():
            values[key] = widget.currentData() if isinstance(widget, QComboBox) else widget.text()
        return clean_criteria(values)

    def set_criteria(self, criteria):
        for key, widget in self.inputs.items():
            value = criteria.get(key, "")
            if isinstance(widget, QComboBox):
                widget.setCurrentIndex(CHOICES.index(value) if value in CHOICES else 0)
            else:
                widget.setText(value)

    def clear(self):
        self.set_criteria({})
        self.inputs["Famille"].setFocus()

    def refresh(self, *args):
        """
        Mark unreadable price fields and update the live count
        """
        criteria = self.criteria()
        invalid = validate(criteria)
        for key, label, kind, _ in FIELDS:
            if kind == "number":
                widget = self.inputs[key]
                widget.setProperty("invalid", label in invalid)
                theme.repolish(widget)
        if invalid:
            self._set_result(tr("Format non reconnu : {fields}", fields=", ".join(tr(label) for label in invalid)), "error")
            self.btn_apply.setEnabled(False)
            return
        counted = dict(criteria, zone=self.zone) if self.zone else criteria
        count = int(filter_mask(self.data, counted, self.ids_with_image).sum())
        if not criteria and self.zone:
            self._set_result(tr("Aucun champ rempli : les {count} fiches de la zone de la carte seront affichées",
                                count=count), "none")
        elif not criteria:
            self._set_result(tr("Aucun champ rempli : les {count} fiches seront affichées", count=len(self.data)), "none")
        elif count == 0:
            self._set_result(tr("Aucun coquillage ne correspond"), "none")
        else:
            self._set_result(trn(count, "{n} coquillage trouvé", "{n} coquillages trouvés"), "ok")
        self.btn_apply.setEnabled(count > 0 or not criteria)

    def _set_result(self, text, state):
        self.result_label.setText(text)
        self.result_label.setProperty("state", state)
        theme.repolish(self.result_label)

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
