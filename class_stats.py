"""
# Name:        class_stats
# Purpose:     statistics window (Outils > Statistiques)
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

compute_stats() does the counting (no Qt, testable); StatsDialog shows it:
headline tiles, families as ranked bars, a map of the collection, the most
valuable shells and how complete the records are.
Families are compared with ranked horizontal bars (one hue) rather than a pie:
bars on one baseline are easier to compare, and stay readable with many families.
"""

#!usr/bin/env python

from collections import Counter

import logging
logger = logging.getLogger(__name__)

from PyQt5.QtCore import Qt, QEvent, QRectF, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetrics, QPainter, QPainterPath
from PyQt5.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget
)
import pyqtgraph as pg

import geo
import theme
from class_export import as_number

#--------------------------------------------------------------------------------------------
#                                   Counting
#--------------------------------------------------------------------------------------------

TOP_VALUABLE = 5


def _text(value):
    if value is None:
        return ""
    try:
        if value != value:  # NaN
            return ""
    except TypeError:
        pass
    return str(value).strip()


def _display_name(names):
    """
    Most frequent spelling of a name written with different cases ("Conidae" / "conidae")
    """
    return Counter(names).most_common(1)[0][0]


def compute_stats(rows, ids_with_image=()):
    """
    rows: iterable of dicts (one per shell, db columns); ids_with_image: Ids that have a photo.
    Returns a dict used by StatsDialog.
    """
    rows = list(rows)
    ids_with_image = set(ids_with_image)
    families = {}
    for row in rows:
        famille, espece = _text(row.get("Famille")), _text(row.get("Espece"))
        key = famille.upper()
        family = families.setdefault(key, {"names": [], "species": set(), "shells": 0, "value": 0.0})
        family["names"].append(famille)
        family["species"].add(espece.upper())
        family["shells"] += 1
        family["value"] += as_number(row.get("Prix_est")) or 0

    family_list = sorted(
        ({"name": _display_name(f["names"]), "shells": f["shells"], "species": len(f["species"]), "value": f["value"]}
         for f in families.values()),
        key=lambda f: (-f["shells"], f["name"].upper()))

    est = [as_number(r.get("Prix_est")) for r in rows]
    paid = [as_number(r.get("Prix_rel")) for r in rows]
    valuable = sorted(
        ({"id": int(r["Id"]), "famille": _text(r.get("Famille")), "espece": _text(r.get("Espece")),
          "variante": _text(r.get("Variante")), "value": v}
         for r, v in zip(rows, est) if v is not None),
        key=lambda item: -item["value"])[:TOP_VALUABLE]

    positions = [(float(r["lon"]), float(r["lat"])) for r in rows if geo.is_valid(r.get("lon"), r.get("lat"))]
    total = len(rows)
    # (label, filled count, key used to list the incomplete shells - see Window.show_missing)
    completeness = [
        ("Photo",        sum(1 for r in rows if int(r["Id"]) in ids_with_image), "photo"),
        ("Position",     len(positions), "position"),
        ("Stockage",     sum(1 for r in rows if _text(r.get("Stockage"))), "Stockage"),
        ("Prix estimé",  sum(1 for v in est if v is not None), "Prix_est"),
        ("Prix acheté",  sum(1 for v in paid if v is not None), "Prix_rel"),
        ("Auteur",       sum(1 for r in rows if _text(r.get("Auteur"))), "Auteur"),
    ]
    return {
        "total":        total,
        "families":     family_list,
        "n_families":   len(family_list),
        "n_species":    len({(_text(r.get("Famille")).upper(), _text(r.get("Espece")).upper()) for r in rows}),
        "value_est":    sum(v for v in est if v is not None),
        "value_paid":   sum(v for v in paid if v is not None),
        "n_est":        sum(1 for v in est if v is not None),
        "n_paid":       sum(1 for v in paid if v is not None),
        "valuable":     valuable,
        "positions":    positions,
        "completeness": [(label, count, total, key) for label, count, key in completeness],
    }


def format_number(value, decimals=0):
    """
    1234.5 -> "1 234,5" (French separators, narrow no-break space)
    """
    text = f"{value:,.{decimals}f}" if decimals else f"{round(value):,}"
    return text.replace(",", " ").replace(".", ",")


def format_euro(value):
    """
    1234.5 -> "1 234,50 €" (all prices are in euro; cents only when needed)
    """
    decimals = 0 if float(value).is_integer() else 2
    return f"{format_number(value, decimals)} €"

#--------------------------------------------------------------------------------------------
#                                   Widgets
#--------------------------------------------------------------------------------------------


class Bar(QWidget):
    """
    Thin horizontal bar: track + filled part with a rounded end (square at the baseline)
    """
    def __init__(self, fraction, color=theme.ACCENT, parent=None):
        super().__init__(parent)
        self.fraction = max(0.0, min(1.0, fraction))
        self.color = QColor(color)
        self.setFixedHeight(12)
        self.setMinimumWidth(60)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        h = 10
        y = (self.height() - h) / 2
        track = QPainterPath()
        track.addRoundedRect(QRectF(0, y, self.width(), h), 4, 4)
        painter.fillPath(track, QColor(theme.BORDER_SOFT))
        width = self.width() * self.fraction
        if width >= 1:
            radius = min(4, width / 2)
            fill = QPainterPath()
            fill.addRoundedRect(QRectF(0, y, width, h), radius, radius)
            fill.addRect(QRectF(0, y, min(radius, width), h))    # square end on the baseline side
            fill.setFillRule(Qt.WindingFill)
            painter.fillPath(fill.simplified(), self.color)
        painter.end()


class ClickableRow(QFrame):
    """
    A row that highlights on hover and emits clicked()
    """
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statRow")
        self.setAttribute(Qt.WA_Hover)
        self.setCursor(Qt.PointingHandCursor)

    def childEvent(self, event):
        # labels (rich text ones especially) would keep the click for themselves:
        # let every child pass the mouse through so a click anywhere on the row works
        if event.type() == QEvent.ChildAdded and isinstance(event.child(), QWidget):
            event.child().setAttribute(Qt.WA_TransparentForMouseEvents)
        super().childEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


def _label(text, role=None, name=None, align=None):
    label = QLabel(text)
    if role:
        label.setProperty("role", role)
    if name:
        label.setObjectName(name)
    if align is not None:
        label.setAlignment(align)
    return label


def _card(title, subtitle=""):
    """
    White card with a title row; returns (card, content layout)
    """
    card = QFrame()
    card.setObjectName("statCard")
    box = QVBoxLayout(card)
    box.setContentsMargins(20, 18, 20, 18)
    box.setSpacing(12)
    head = QHBoxLayout()
    head.addWidget(_label(title, "cardTitle"))
    head.addStretch(1)
    if subtitle:
        head.addWidget(_label(subtitle, "muted"))
    box.addLayout(head)
    return card, box


def _tile(value, label, note=""):
    tile = QFrame()
    tile.setObjectName("statTile")
    box = QVBoxLayout(tile)
    box.setContentsMargins(18, 14, 18, 14)
    box.setSpacing(2)
    box.addWidget(_label(value, name="tileValue"))
    box.addWidget(_label(label, "muted"))
    if note:
        box.addWidget(_label(note, name="tileNote"))
    return tile


DIALOG_STYLE = f"""
QDialog#statsDialog, QWidget#statsBody {{ background: {theme.GROUND}; }}
QScrollArea {{ border: none; background: transparent; }}
QWidget#familyList {{ background: transparent; }}
QFrame#statCard, QFrame#statTile {{ background: {theme.SURFACE}; border: 1px solid {theme.BORDER}; border-radius: 14px; }}
QLabel#tileValue {{ font-size: 20pt; font-weight: 600; }}
QLabel#tileNote {{ color: {theme.DISABLED_TEXT}; font-size: 8.5pt; }}
QLabel#statsTitle {{ font-size: 17pt; font-weight: 700; }}
QFrame#statRow {{ border-radius: 8px; background: transparent; }}
QFrame#statRow:hover {{ background: {theme.SURFACE_ALT}; }}
QLabel#figure {{ color: {theme.INK_SOFT}; }}
QLabel#completeAction {{ color: {theme.ACCENT}; font-weight: 600; }}
QLabel#completeDone {{ color: {theme.MUTED}; }}
QLabel#emptyNote {{ color: {theme.MUTED}; padding: 12px 0; }}
"""


class StatsDialog(QDialog):
    """
    Outils > Statistiques
    """
    family_selected = pyqtSignal(str)     # user clicked a family: filter the collection on it
    missing_selected = pyqtSignal(str)    # user clicked an incomplete line: list the shells to complete
    entry_selected  = pyqtSignal(int)     # user clicked a shell: show its fiche in a pop-up

    def __init__(self, stats, map_file, parent=None):
        super().__init__(parent)
        self.stats = stats
        self.setObjectName("statsDialog")
        self.setWindowTitle("Statistiques de la collection")
        self.setStyleSheet(DIALOG_STYLE)
        self.resize(1200, 820)
        self.setWindowState(Qt.WindowMaximized)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("statsBody")
        scroll.setWidget(body)
        outer.addWidget(scroll)

        page = QVBoxLayout(body)
        page.setContentsMargins(28, 22, 28, 22)
        page.setSpacing(18)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(_label("Statistiques de la collection", name="statsTitle"))
        titles.addWidget(_label(f"Calculées sur les {stats['total']} fiches de la base", "muted"))
        head.addLayout(titles, 1)
        close = QPushButton("Fermer")
        close.setIcon(theme.svg_icon("close", theme.INK))
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.accept)
        head.addWidget(close, 0, Qt.AlignTop)
        page.addLayout(head)

        page.addLayout(self._tiles())

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(18)
        grid.addWidget(self._families_card(), 0, 0)
        grid.addWidget(self._completeness_card(), 1, 0)
        grid.addWidget(self._map_card(map_file), 0, 1)
        grid.addWidget(self._valuable_card(), 1, 1)
        grid.setColumnStretch(0, 5)
        grid.setColumnStretch(1, 6)
        grid.setRowStretch(0, 1)
        page.addLayout(grid, 1)

    #---------------------------------------------------------------- sections

    def _tiles(self):
        s = self.stats
        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(_tile(format_number(s["total"]), "coquillages"))
        row.addWidget(_tile(format_number(s["n_families"]), "familles"))
        row.addWidget(_tile(format_number(s["n_species"]), "espèces"))
        missing_est = s["total"] - s["n_est"]
        row.addWidget(_tile(format_euro(s["value_est"]), "valeur estimée",
                            f"{missing_est} fiche{'s' if missing_est > 1 else ''} sans prix" if missing_est else ""))
        missing_paid = s["total"] - s["n_paid"]
        row.addWidget(_tile(format_euro(s["value_paid"]), "total acheté",
                            f"{missing_paid} fiche{'s' if missing_paid > 1 else ''} sans prix" if missing_paid else ""))
        return row

    def _families_card(self):
        families = self.stats["families"]
        card, box = _card("Familles", "cliquez pour afficher dans la collection")
        if not families:
            box.addWidget(_label("Aucune fiche dans la base.", name="emptyNote"))
            box.addStretch(1)
            return card
        largest = max(f["shells"] for f in families)
        figures = [self._family_figure(f) for f in families]
        metrics = QFontMetrics(self.font())
        name_width = min(260, max(metrics.horizontalAdvance(f["name"]) for f in families) + 16)
        figure_width = max(metrics.horizontalAdvance(text) for text in figures) + 12
        # the rows scroll inside the card: with many families the card would otherwise
        # grow past the screen and make the whole window scroll
        scroll = QScrollArea()
        scroll.setObjectName("familyScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setMinimumHeight(180)
        scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        holder = QWidget()
        holder.setObjectName("familyList")
        scroll.setWidget(holder)
        scroll.viewport().setAutoFillBackground(False)
        rows = QVBoxLayout(holder)
        rows.setContentsMargins(0, 0, 6, 0)    # room for the scrollbar
        rows.setSpacing(2)
        for family, figure_text in zip(families, figures):
            row = ClickableRow()
            line = QGridLayout(row)
            line.setContentsMargins(8, 6, 8, 6)
            line.setHorizontalSpacing(12)
            name = _label(family["name"])
            name.setFixedWidth(name_width)
            line.addWidget(name, 0, 0)
            line.addWidget(Bar(family["shells"] / largest), 0, 1)
            shells = family["shells"]
            species = family["species"]
            figure = _label(figure_text, name="figure", align=Qt.AlignRight | Qt.AlignVCenter)
            figure.setFixedWidth(figure_width)
            line.addWidget(figure, 0, 2)
            line.setColumnStretch(1, 1)
            tip = f"{family['name']} : {shells} coquillage(s), {species} espèce(s)"
            if family["value"]:
                tip += f", valeur estimée {format_euro(family['value'])}"
            row.setToolTip(tip + "\nCliquez pour afficher cette famille dans la collection")
            row.clicked.connect(lambda name=family["name"]: self._pick_family(name))
            rows.addWidget(row)
        rows.addStretch(1)
        box.addWidget(scroll, 1)
        return card

    @staticmethod
    def _family_figure(family):
        shells, species = family["shells"], family["species"]
        return f"{shells} coquillage{'s' if shells > 1 else ''} · {species} espèce{'s' if species > 1 else ''}"

    def _map_card(self, map_file):
        positions = self.stats["positions"]
        card, box = _card("Carte de la collection",
                          f"{len(positions)} fiche{'s' if len(positions) > 1 else ''} localisée{'s' if len(positions) > 1 else ''} sur {self.stats['total']}")
        from class_map import MapPlot      # local import: heavy, only needed here
        self.map_widget = pg.PlotWidget()
        self.map_widget.setMinimumHeight(280)
        self.map_widget.setToolTip("Glissez pour zoomer · double-cliquez pour revoir toute la carte")
        self.map = MapPlot(self.map_widget, map_file, ocean=theme.MAP_OCEAN, land=theme.MAP_LAND,
                           border=theme.MAP_BORDER, marker_color=theme.ACCENT,
                           label_color=theme.MAP_LABEL, ocean_label_color=theme.MAP_OCEAN_LABEL)
        self.map.set_points(positions)
        self.map_widget.scene().sigMouseClicked.connect(
            lambda event: self.map.reset_view() if event.double() else None)
        box.addWidget(self.map_widget, 1)
        return card

    def _valuable_card(self):
        card, box = _card("Les plus précieux", "selon le prix estimé")
        valuable = self.stats["valuable"]
        if not valuable:
            box.addWidget(_label("Aucun prix estimé n'est renseigné.", name="emptyNote"))
            return card
        for rank, item in enumerate(valuable, start=1):
            row = ClickableRow()
            line = QHBoxLayout(row)
            line.setContentsMargins(8, 3, 8, 3)
            line.setSpacing(10)
            line.addWidget(_label(f"{rank}.", "muted"))
            name = _label(f"{item['famille']} · <i>{item['espece']}</i> · var. {item['variante']}")
            name.setTextFormat(Qt.RichText)
            line.addWidget(name, 1)
            line.addWidget(_label(format_euro(item["value"]), "strong", align=Qt.AlignRight | Qt.AlignVCenter))
            row.setToolTip("Cliquez pour afficher ce coquillage")
            row.clicked.connect(lambda entry_id=item["id"]: self._pick_entry(entry_id))
            box.addWidget(row)
        return card

    def _completeness_card(self):
        card, box = _card("Fiches à compléter", "cliquez pour voir les fiches incomplètes")
        metrics = QFontMetrics(self.font())
        completeness = self.stats["completeness"]
        name_width = max(metrics.horizontalAdvance(label) for label, _, _, _ in completeness) + 16
        figure_width = max(metrics.horizontalAdvance(f"{c} / {t}") for _, c, t, _ in completeness) + 12
        action_width = max(metrics.horizontalAdvance(self._action_text(t - c)) for _, c, t, _ in completeness) + 12
        for label, count, total, key in completeness:
            missing = total - count
            # incomplete lines are clickable: they list the shells to complete in the main window
            row = ClickableRow() if missing else QFrame()
            line = QGridLayout(row)
            line.setContentsMargins(8, 4, 8, 4)
            line.setHorizontalSpacing(12)
            name = _label(label)
            name.setFixedWidth(name_width)
            line.addWidget(name, 0, 0)
            line.addWidget(Bar(count / total if total else 0), 0, 1)
            figure = _label(f"{count} / {total}", name="figure", align=Qt.AlignRight | Qt.AlignVCenter)
            figure.setFixedWidth(figure_width)
            line.addWidget(figure, 0, 2)
            action = _label(self._action_text(missing), name="completeAction" if missing else "completeDone",
                            align=Qt.AlignRight | Qt.AlignVCenter)
            action.setFixedWidth(action_width)
            line.addWidget(action, 0, 3)
            line.setColumnStretch(1, 1)
            if missing:
                row.setToolTip(f"Cliquez pour afficher les {missing} fiche{'s' if missing > 1 else ''} "
                               f"sans {label.lower()} dans la collection")
                row.clicked.connect(lambda key=key: self._pick_missing(key))
            else:
                row.setToolTip(f"{label} : toutes les fiches sont complètes")
            box.addWidget(row)
        return card

    @staticmethod
    def _action_text(missing):
        if not missing:
            return "Complet"
        return f"Voir {'la' if missing == 1 else 'les'} {missing} ›"

    #---------------------------------------------------------------- actions

    def _pick_family(self, name):
        self.family_selected.emit(name)
        self.accept()

    def _pick_missing(self, key):
        self.missing_selected.emit(key)
        self.accept()

    def _pick_entry(self, entry_id):
        # the fiche opens in a pop-up over the statistics, which stay open
        self.entry_selected.emit(entry_id)

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
