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
    QButtonGroup, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget
)
import pyqtgraph as pg

import geo
import theme
import i18n
from i18n import tr, trn
from class_export import as_number, currency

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
        family = families.setdefault(key, {"names": [], "species": set(), "shells": 0,
                                           "value_est": None, "value_paid": None})
        family["names"].append(famille)
        family["species"].add(espece.upper())
        family["shells"] += 1
        # None while no shell of the family has a price: shown as "-" rather than 0
        for column, total in (("Prix_est", "value_est"), ("Prix_rel", "value_paid")):
            price = as_number(row.get(column))
            if price is not None:
                family[total] = (family[total] or 0) + price

    family_list = sorted(
        ({"name": _display_name(f["names"]), "shells": f["shells"], "species": len(f["species"]),
          "value_est": f["value_est"], "value_paid": f["value_paid"]}
         for f in families.values()),
        key=lambda f: (-f["shells"], f["name"].upper()))

    est = [as_number(r.get("Prix_est")) for r in rows]
    paid = [as_number(r.get("Prix_rel")) for r in rows]

    def most_valuable(prices):
        return sorted(
            ({"id": int(r["Id"]), "famille": _text(r.get("Famille")), "espece": _text(r.get("Espece")),
              "variante": _text(r.get("Variante")), "value": v}
             for r, v in zip(rows, prices) if v is not None),
            key=lambda item: -item["value"])[:TOP_VALUABLE]

    positions = [(float(r["lon"]), float(r["lat"])) for r in rows if geo.is_valid(r.get("lon"), r.get("lat"))]
    total = len(rows)
    # (label, filled count, key used to list the incomplete shells - see Window.show_missing);
    # labels in French, translated when shown
    completeness = [
        ("Photo",        sum(1 for r in rows if int(r["Id"]) in ids_with_image), "photo"),
        ("Position",     len(positions), "position"),
        ("Stockage",     sum(1 for r in rows if _text(r.get("Stockage"))), "Stockage"),
        ("Valeur estimée",  sum(1 for v in est if v is not None), "Prix_est"),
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
        "valuable":      most_valuable(est),     # by estimated price
        "valuable_paid": most_valuable(paid),    # by price paid
        "positions":    positions,
        "completeness": [(label, count, total, key) for label, count, key in completeness],
    }


def format_number(value, decimals=0):
    """
    1234.5 -> "1,234.5" in English, "1 234,5" in French (narrow no-break space)
    """
    text = f"{value:,.{decimals}f}" if decimals else f"{round(value):,}"
    if i18n.language() == "fr":
        text = text.replace(",", "\u202f").replace(".", ",")
    return text


def format_price(value):
    """
    1234.5 -> "€1,234.50" in English, "1 234,50 €" in French, in the currency of the prices
    (see class_export.set_currency): "£1,234.50", "CHF 1,234.50" / "1 234,50 CHF"; cents only when needed
    """
    decimals = 0 if float(value).is_integer() else 2
    number, symbol = format_number(value, decimals), currency()
    if i18n.language() == "fr":
        return f"{number}\u00a0{symbol}"
    # a code made of letters is set apart from the number: "CHF 12", but "£12"
    return f"{symbol}\u00a0{number}" if symbol[-1].isalnum() else f"{symbol}{number}"

#--------------------------------------------------------------------------------------------
#                                   Widgets
#--------------------------------------------------------------------------------------------


class Bar(QWidget):
    """
    Thin horizontal bar: track + filled part with a rounded end (square at the baseline)
    """
    def __init__(self, fraction, color=None, parent=None):
        super().__init__(parent)
        self.fraction = max(0.0, min(1.0, fraction))
        self.color = QColor(color or theme.ACCENT)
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


def dialog_style():
    """
    Stylesheet of the dialog, in the colours of the current theme
    """
    return f"""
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
QLabel#columnHead {{ color: {theme.MUTED}; font-size: 8.5pt; }}
QLabel#priceNone {{ color: {theme.DISABLED_TEXT}; }}
QPushButton#segment {{ padding: 3px 12px; border: 1px solid {theme.BORDER_STRONG}; border-radius: 0;
                       background: {theme.SURFACE}; color: {theme.INK_SOFT}; }}
QPushButton#segment[side="left"] {{ border-top-left-radius: 8px; border-bottom-left-radius: 8px; }}
QPushButton#segment[side="right"] {{ border-top-right-radius: 8px; border-bottom-right-radius: 8px; border-left: none; }}
QPushButton#segment:hover {{ background: {theme.SURFACE_ALT}; }}
QPushButton#segment:checked {{ background: {theme.ACCENT_TINT}; border-color: {theme.ACCENT}; color: {theme.ACCENT_HOVER}; }}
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
        self.setWindowTitle(tr("Statistiques de la collection"))
        self.setStyleSheet(dialog_style())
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
        titles.addWidget(_label(tr("Statistiques de la collection"), name="statsTitle"))
        titles.addWidget(_label(tr("Calculées sur les {count} fiches de la base", count=stats['total']), "muted"))
        head.addLayout(titles, 1)
        close = QPushButton(tr("Fermer"))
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
        # equal columns: the family rows carry counts and two prices, the map adapts to any width
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(0, 1)
        page.addLayout(grid, 1)

    #---------------------------------------------------------------- sections

    def _tiles(self):
        s = self.stats
        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(_tile(format_number(s["total"]), tr("coquillages")))
        row.addWidget(_tile(format_number(s["n_families"]), tr("familles")))
        row.addWidget(_tile(format_number(s["n_species"]), tr("espèces")))
        missing_est = s["total"] - s["n_est"]
        row.addWidget(_tile(format_price(s["value_est"]), tr("valeur estimée"),
                            trn(missing_est, "{n} fiche sans prix", "{n} fiches sans prix") if missing_est else ""))
        missing_paid = s["total"] - s["n_paid"]
        row.addWidget(_tile(format_price(s["value_paid"]), tr("total acheté"),
                            trn(missing_paid, "{n} fiche sans prix", "{n} fiches sans prix") if missing_paid else ""))
        return row

    def _families_card(self):
        families = self.stats["families"]
        card, box = _card(tr("Familles"), tr("cliquez pour afficher dans la collection"))
        if not families:
            box.addWidget(_label(tr("Aucune fiche dans la base."), name="emptyNote"))
            box.addStretch(1)
            return card
        largest = max(f["shells"] for f in families)
        figures = [self._family_figure(f) for f in families]
        est_texts = [self._price_text(f["value_est"]) for f in families]
        paid_texts = [self._price_text(f["value_paid"]) for f in families]
        metrics = QFontMetrics(self.font())
        name_width = min(260, max(metrics.horizontalAdvance(f["name"]) for f in families) + 16)
        figure_width = max(metrics.horizontalAdvance(text) for text in figures) + 12
        est_width = max(metrics.horizontalAdvance(t) for t in est_texts + [tr("estimé")]) + 12
        paid_width = max(metrics.horizontalAdvance(t) for t in paid_texts + [tr("acheté")]) + 12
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
        # column titles above the two price columns (same margins and widths as the rows)
        header = QGridLayout()
        header.setContentsMargins(8, 0, 8, 0)
        header.setHorizontalSpacing(12)
        for column, (text, width) in enumerate(((tr("estimé"), est_width), (tr("acheté"), paid_width)), start=3):
            head = _label(text, name="columnHead", align=Qt.AlignRight | Qt.AlignVCenter)
            head.setFixedWidth(width)
            header.addWidget(head, 0, column)
        header.setColumnStretch(1, 1)
        rows.addLayout(header)
        for family, figure_text, est_text, paid_text in zip(families, figures, est_texts, paid_texts):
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
            for column, (text, width, value) in enumerate(((est_text, est_width, family["value_est"]),
                                                           (paid_text, paid_width, family["value_paid"])), start=3):
                price = _label(text, "strong" if value is not None else None,
                               name=None if value is not None else "priceNone",
                               align=Qt.AlignRight | Qt.AlignVCenter)
                price.setFixedWidth(width)
                line.addWidget(price, 0, column)
            line.setColumnStretch(1, 1)
            tip = tr("{name} : {shells} coquillage(s), {species} espèce(s)",
                     name=family['name'], shells=shells, species=species)
            if family["value_est"] is not None:
                tip += tr(", valeur estimée {value}", value=format_price(family['value_est']))
            if family["value_paid"] is not None:
                tip += tr(", acheté {value}", value=format_price(family['value_paid']))
            row.setToolTip(tip + tr("\nCliquez pour afficher cette famille dans la collection"))
            row.clicked.connect(lambda name=family["name"]: self._pick_family(name))
            rows.addWidget(row)
        rows.addStretch(1)
        box.addWidget(scroll, 1)
        return card

    @staticmethod
    def _family_figure(family):
        shells, species = family["shells"], family["species"]
        return f"{trn(shells, '{n} coquillage', '{n} coquillages')} · {trn(species, '{n} espèce', '{n} espèces')}"

    @staticmethod
    def _price_text(value):
        return "–" if value is None else format_price(value)

    def _map_card(self, map_file):
        positions = self.stats["positions"]
        card, box = _card(tr("Carte de la collection"),
                          trn(len(positions), "{n} fiche localisée sur {total}", "{n} fiches localisées sur {total}",
                              total=self.stats['total']))
        from class_map import MapPlot      # local import: heavy, only needed here
        self.map_widget = pg.PlotWidget()
        self.map_widget.setMinimumHeight(280)
        self.map_widget.setToolTip(tr("Glissez pour zoomer · double-cliquez pour revoir toute la carte"))
        self.map = MapPlot(self.map_widget, map_file, ocean=theme.MAP_OCEAN, land=theme.MAP_LAND,
                           border=theme.MAP_BORDER, marker_color=theme.ACCENT,
                           label_color=theme.MAP_LABEL, ocean_label_color=theme.MAP_OCEAN_LABEL)
        self.map.set_points(positions)
        self.map_widget.scene().sigMouseClicked.connect(
            lambda event: self.map.reset_view() if event.double() else None)
        box.addWidget(self.map_widget, 1)
        return card

    def _valuable_card(self):
        """
        Top shells by estimated price or by price paid (two-button toggle in the title row)
        """
        card, box = _card(tr("Les plus précieux"))
        head = box.itemAt(0).layout()
        toggle = QHBoxLayout()
        toggle.setSpacing(0)
        group = QButtonGroup(card)
        for side, (key, text) in zip(("left", "right"), (("valuable", tr("Valeur estimée")),
                                                         ("valuable_paid", tr("Prix acheté")))):
            button = QPushButton(text)
            button.setObjectName("segment")
            button.setProperty("side", side)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(tr("Classer selon la valeur estimée") if key == "valuable"
                              else tr("Classer selon le prix acheté"))
            button.toggled.connect(lambda checked, key=key: checked and self._fill_valuable(key))
            group.addButton(button)
            toggle.addWidget(button)
        head.addLayout(toggle)
        self.valuable_rows = QVBoxLayout()
        self.valuable_rows.setSpacing(0)
        box.addLayout(self.valuable_rows)
        box.addStretch(1)
        group.buttons()[0].setChecked(True)
        return card

    def _fill_valuable(self, key):
        """
        (Re)build the rows of the "most valuable" card from stats[key]
        """
        while self.valuable_rows.count():
            widget = self.valuable_rows.takeAt(0).widget()
            if widget:
                widget.setParent(None)      # off the card now; deleteLater only runs on the next loop pass
                widget.deleteLater()
        valuable = self.stats[key]
        if not valuable:
            empty = tr("Aucune valeur estimée n'est renseignée.") if key == "valuable" \
                else tr("Aucun prix acheté n'est renseigné.")
            self.valuable_rows.addWidget(_label(empty, name="emptyNote"))
            return
        for rank, item in enumerate(valuable, start=1):
            row = ClickableRow()
            line = QHBoxLayout(row)
            line.setContentsMargins(8, 3, 8, 3)
            line.setSpacing(10)
            line.addWidget(_label(f"{rank}.", "muted"))
            name = _label(f"{item['famille']} · <i>{item['espece']}</i> · var. {item['variante']}")
            name.setTextFormat(Qt.RichText)
            line.addWidget(name, 1)
            line.addWidget(_label(format_price(item["value"]), "strong", align=Qt.AlignRight | Qt.AlignVCenter))
            row.setToolTip(tr("Cliquez pour afficher ce coquillage"))
            row.clicked.connect(lambda entry_id=item["id"]: self._pick_entry(entry_id))
            self.valuable_rows.addWidget(row)

    def _completeness_card(self):
        card, box = _card(tr("Fiches à compléter"), tr("cliquez pour voir les fiches incomplètes"))
        metrics = QFontMetrics(self.font())
        completeness = self.stats["completeness"]
        name_width = max(metrics.horizontalAdvance(tr(label)) for label, _, _, _ in completeness) + 16
        figure_width = max(metrics.horizontalAdvance(f"{c} / {t}") for _, c, t, _ in completeness) + 12
        action_width = max(metrics.horizontalAdvance(self._action_text(t - c)) for _, c, t, _ in completeness) + 12
        for label, count, total, key in completeness:
            missing = total - count
            # incomplete lines are clickable: they list the shells to complete in the main window
            row = ClickableRow() if missing else QFrame()
            line = QGridLayout(row)
            line.setContentsMargins(8, 4, 8, 4)
            line.setHorizontalSpacing(12)
            name = _label(tr(label))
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
                row.setToolTip(trn(missing, "Cliquez pour afficher la fiche sans {label} dans la collection",
                                   "Cliquez pour afficher les {n} fiches sans {label} dans la collection",
                                   label=tr(label).lower()))
                row.clicked.connect(lambda key=key: self._pick_missing(key))
            else:
                row.setToolTip(tr("{label} : toutes les fiches sont complètes", label=tr(label)))
            box.addWidget(row)
        return card

    @staticmethod
    def _action_text(missing):
        if not missing:
            return tr("Complet")
        return trn(missing, "Voir la {n} ›", "Voir les {n} ›")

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
