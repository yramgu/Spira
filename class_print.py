"""
# Name:        class_print
# Purpose:     printable sheet of one shell and catalogue of the collection (preview, print, PDF)
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>
"""

#!usr/bin/env python

import html
from datetime import datetime

import logging
logger = logging.getLogger(__name__)

from PyQt5.QtCore import Qt, QCoreApplication, QPointF, QRectF, QSizeF, QUrl
from PyQt5.QtGui import (QColor, QFont, QFontMetricsF, QGuiApplication, QPageSize, QPainter, QPen,
                         QTextDocument)
from PyQt5.QtPrintSupport import QPrinter, QPrintPreviewDialog

import geo
import theme
from i18n import tr, trn
from class_viewer import pixmap_from_bytes

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

# (label, db column) printed under the photo; labels in French, translated when printed
SHEET_FIELDS = [
    ("Auteur",      "Auteur"),
    ("Localité",    "Localite"),
    ("Stockage",    "Stockage"),
    ("Taille",      "Taille"),
    ("Valeur estimée", "Prix_est"),
    ("Prix acheté", "Prix_rel"),
    ("Commentaire", "Commentaire"),
]

PHOTO_URL = QUrl("sheet://photo")
PHOTO2_URL = QUrl("sheet://photo2")
MAP_URL   = QUrl("sheet://map")
# printed map size (document pixels, 96 per inch): the full printable width of an A4 page
# (174 mm, see make_printer), height capped so the sheet stays on one page
MAP_WIDTH = 650
MAP_MAX_HEIGHT = 300
PHOTO_MAX_HEIGHT = 280          # photo height with a map (~7.4 cm), 380 without
DETAILS_PT = 9                  # font size of the details table (labels and values)


def layout_dpi():
    """
    Pixels per inch of a QTextDocument's layout (Qt's default dpi: the screen's logical dpi,
    e.g. 120 with Windows display scaling at 125%). Font point sizes are converted with it,
    while <img> sizes are taken as layout pixels as they are.
    """
    if QCoreApplication.testAttribute(Qt.AA_Use96Dpi):
        return 96
    screen = QGuiApplication.primaryScreen()
    return round(screen.logicalDotsPerInchX()) if screen else 96


def _text(value):
    """
    db value -> escaped html ("—" when empty)
    """
    if value is None:
        return "—"
    try:
        if value != value:  # NaN
            return "—"
    except TypeError:
        pass
    text = str(value).strip()
    return html.escape(text).replace("\n", "<br>") if text else "—"


def build_sheet(data, raw_image=None, map_image=None, raw_image2=None):
    """
    QTextDocument of one shell: name, photo(s), details, location map.
    `data` is a db row (dict or pandas Series), `map_image` an optional QImage,
    `raw_image2` an optional second photo printed beside the first one.
    """
    document = QTextDocument()
    document.setDocumentMargin(0)
    photos = []         # (url, pixmap) of the readable photos
    for url, raw in ((PHOTO_URL, raw_image), (PHOTO2_URL, raw_image2)):
        pixmap = pixmap_from_bytes(raw)
        if not pixmap.isNull():
            document.addResource(QTextDocument.ImageResource, url, pixmap.toImage())
            photos.append((url, pixmap))
    if map_image is not None and not map_image.isNull():
        document.addResource(QTextDocument.ImageResource, MAP_URL, map_image)

    # image sizes below are in 96 dpi pixels; <img> sizes are in layout pixels
    k = layout_dpi() / 96

    # map on its own line under the details, as wide as the page (height capped)
    map_width = map_height = 0
    if map_image is not None and not map_image.isNull():
        map_scale = min(MAP_WIDTH / map_image.width(), MAP_MAX_HEIGHT / map_image.height())
        map_width, map_height = map_image.width() * map_scale, map_image.height() * map_scale

    # photos in at most 640 x 380 px (~17 x 10 cm), smaller with a map so that everything fits
    # on one page; two photos are put side by side at the same height
    photo_html = ""
    if photos:
        photo_max_height = PHOTO_MAX_HEIGHT if map_height else 380
        gap = 16 if len(photos) > 1 else 0
        ratios = [pixmap.width() / pixmap.height() for _, pixmap in photos]
        height = min(photo_max_height, (640 - gap) / sum(ratios), *(pixmap.height() for _, pixmap in photos))
        images = [f'<img src="{url.toString()}" width="{int(ratio * height * k)}" height="{int(height * k)}">'
                  for (url, _), ratio in zip(photos, ratios)]
        photo_html = '<p align="center">' + ("&nbsp;&nbsp;&nbsp;&nbsp;".join(images)) + '</p>'


    # details in a bordered table, two fields per row; a long comment gets a whole row.
    # Labels and values at the same size, labels told apart by their colour and background
    def cells(label, column, span=1):
        value = _text(data[column] if column in data else None)
        return (f'<td width="17%" valign="middle" bgcolor="{theme.PAPER.SURFACE_ALT}" '
                f'style="color:{theme.PAPER.MUTED}; font-size:{DETAILS_PT}pt;">{tr(label)}</td>'
                f'<td width="33%" valign="middle" colspan="{span}" style="font-size:{DETAILS_PT}pt;">{value}</td>')
    pairs = [field for field in SHEET_FIELDS if field[1] != "Commentaire"]
    rows = "".join(f'<tr>{cells(*pairs[k])}{cells(*pairs[k + 1]) if k + 1 < len(pairs) else "<td></td><td></td>"}</tr>'
                   for k in range(0, len(pairs), 2))
    rows += f'<tr>{cells("Commentaire", "Commentaire", span=3)}</tr>'
    # (the border as a style, not border="1", or Qt draws doubled cell borders)
    details_html = (f'<table width="100%" cellspacing="0" cellpadding="6" style="margin-top:6px; '
                    f'border-collapse:collapse; border-width:1px; border-style:solid; border-color:{theme.PAPER.BORDER_STRONG};">'
                    f'{rows}</table>')

    map_html = ""
    if map_height:
        width, height = int(map_width * k), int(map_height * k)
        lon = data["lon"] if "lon" in data else None
        lat = data["lat"] if "lat" in data else None
        coords = f" · {geo.format_lonlat(float(lon), float(lat))}" if geo.is_valid(lon, lat) else ""
        map_html = (
            f'<p style="color:{theme.PAPER.MUTED}; font-size:9pt; margin-top:18px; margin-bottom:6px;">{tr("LOCALISATION")}{coords}</p>'
            f'<p align="center" style="margin:0;"><img src="{MAP_URL.toString()}" width="{width}" height="{height}"></p>')

    document.setHtml(f"""
    <html><body style="font-family:'{theme.FONT_FAMILY}'; font-size:11pt; color:{theme.PAPER.INK};">
      <p style="color:{theme.PAPER.MUTED}; font-size:9pt;">SPIRA</p>
      <p style="color:{theme.PAPER.ACCENT}; font-size:10pt; font-weight:600; margin-top:12px; margin-bottom:0;">
        {_text(data["Famille"]).upper()}</p>
      <p style="font-size:24pt; font-weight:600; margin-top:0;"><i>{_text(data["Espece"])}</i>
        <span style="font-size:12pt; font-weight:400; color:{theme.PAPER.MUTED};">&nbsp;&nbsp;{tr("Variante {variante}", variante=_text(data["Variante"]))}</span></p>
      {photo_html}
      {details_html}
      {map_html}
      <p style="color:{theme.PAPER.MUTED}; font-size:8pt; margin-top:24px;">{tr("Imprimé le {date}", date=f"{datetime.now():%d/%m/%Y}")}</p>
    </body></html>""")
    return document


THUMB_PIXELS = (200, 150)       # stored thumbnail size (pixels, enough for print)


def make_thumbnail(raw_image):
    """
    Small QImage of a shell photo for the catalogue (None if there is no readable photo)
    """
    pixmap = pixmap_from_bytes(raw_image)
    if pixmap.isNull():
        return None
    return pixmap.scaled(*THUMB_PIXELS, Qt.KeepAspectRatio, Qt.SmoothTransformation).toImage()


class Catalogue():
    """
    Printed catalogue of the collection, grouped by family, one row per shell with a photo.
    Drawn page by page (not HTML) so a row is never split across two pages and a family
    that continues on a new page repeats its heading. Has print_(printer) like QTextDocument.
    """
    # columns: (title, width fraction, db key); titles in French, translated when printed
    COLUMNS = [("", 0.15, None), ("ESPÈCE", 0.27, "Espece"), ("LOCALITÉ", 0.27, "Localite"),
               ("STOCKAGE", 0.14, "Stockage"), ("TAILLE", 0.08, "Taille"), ("PRIX EST.", 0.09, "Prix_est")]
    THUMB_W, THUMB_H = 64, 48        # points
    PAD = 5                          # points

    def __init__(self, rows, thumbnails=None, note=""):
        self.rows = list(rows)
        self.thumbnails = thumbnails or {}
        self.note = note
        self.families = []
        for row in self.rows:
            name = str(row.get("Famille") or "").strip()
            if not self.families or self.families[-1][0].upper() != name.upper():
                self.families.append((name, []))
            self.families[-1][1].append(row)

    #---------------------------------------------------------------- text

    def subtitle(self):
        count, families = len(self.rows), len(self.families)
        return (f"{trn(count, '{n} coquillage', '{n} coquillages')} · {trn(families, '{n} famille', '{n} familles')}"
                f" · {tr('imprimé le {date}', date=f'{datetime.now():%d/%m/%Y}')}")

    @staticmethod
    def cell_text(row, key):
        text = _plain(row.get(key))
        if key == "Espece":
            text = f"{text}  var. {_plain(row.get('Variante'))}"
        return text

    def toPlainText(self):
        """
        Text content (used by tests and for a quick check)
        """
        lines = ["SPIRA", tr("Catalogue de la collection"), self.subtitle()]
        if self.note:
            lines.append(tr("Sélection : {note}", note=self.note))
        for name, members in self.families:
            lines.append(f"{name.upper()} · {len(members)}")
            for row in members:
                lines.append(" | ".join(self.cell_text(row, key) for _, _, key in self.COLUMNS if key))
        return "\n".join(lines)

    #---------------------------------------------------------------- drawing

    def print_(self, printer):
        painter = QPainter()
        if not painter.begin(printer):
            logger.error("Cannot start printing")
            return
        try:
            self._paint(painter, printer)
        finally:
            painter.end()

    def _fonts(self, printer):
        def font(size, bold=False, italic=False):
            f = QFont(theme.FONT_FAMILY)
            f.setPointSizeF(size)
            f.setBold(bold)
            f.setItalic(italic)
            return f, QFontMetricsF(f, printer)
        return {"small": font(8), "head": font(7.5, bold=True), "body": font(9.5), "italic": font(9.5, italic=True),
                "family": font(11, bold=True), "title": font(20, bold=True), "subtitle": font(10)}

    def _paint(self, painter, printer):
        unit = printer.resolution() / 72.0                 # points -> device pixels
        page = printer.pageRect(QPrinter.DevicePixel)
        width, bottom = page.width(), page.height()
        fonts = self._fonts(printer)
        pad = self.PAD * unit
        col_x, x = [], 0.0
        for _, fraction, _ in self.COLUMNS:
            col_x.append((x, fraction * width))
            x += fraction * width

        def text_height(text, font_key, w):
            _, metrics = fonts[font_key]
            return metrics.boundingRect(QRectF(0, 0, max(w - 2 * pad, 1), 10 ** 6), Qt.TextWordWrap, text).height()

        def row_height(row):
            heights = [self.THUMB_H * unit]
            for (title, _, key), (_, w) in zip(self.COLUMNS, col_x):
                if key:
                    heights.append(text_height(self.cell_text(row, key), "body", w))
            if _plain(row.get("Auteur")):
                heights[1] += 0       # author shares the species cell (counted below)
                heights.append(text_height(self.cell_text(row, "Espece"), "body", col_x[1][1])
                               + fonts["small"][1].height() + 2 * unit)
            return max(heights) + 2 * pad

        family_h = fonts["family"][1].height() + 10 * unit
        header_h = fonts["head"][1].height() + 2 * pad
        footer_h = fonts["small"][1].height() + 6 * unit
        usable = bottom - footer_h

        # ---- pagination: list of pages, each a list of (kind, y, payload)
        pages, items, y = [], [], 0.0
        title_h = fonts["title"][1].height() + fonts["subtitle"][1].height() + 18 * unit
        if self.note:
            title_h += fonts["subtitle"][1].height() + 2 * unit
        items.append(("title", y, None)); y += title_h
        for name, members in self.families:
            for index, row in enumerate(members):
                h = row_height(row)
                need_head = index == 0
                if y + (family_h + header_h if need_head else 0) + h > usable and items:
                    pages.append(items); items, y = [], 0.0
                    need_head = True
                if need_head:
                    items.append(("family", y, (name, len(members), index > 0))); y += family_h
                    items.append(("header", y, None)); y += header_h
                items.append(("row", y, (row, h, index))); y += h
        pages.append(items)

        # ---- painting
        for number, items in enumerate(pages, start=1):
            if number > 1:
                printer.newPage()
            painter.save()
            for kind, y, payload in items:
                if kind == "title":
                    self._paint_title(painter, fonts, unit, width, y)
                elif kind == "family":
                    name, count, continued = payload
                    painter.setFont(fonts["family"][0]); painter.setPen(QColor(theme.PAPER.ACCENT))
                    label = name.upper() + (tr("  (suite)") if continued else "")
                    painter.drawText(QRectF(0, y + 6 * unit, width, family_h), Qt.AlignLeft | Qt.AlignTop, label)
                    offset = fonts["family"][1].horizontalAdvance(label + "  ")
                    painter.setFont(fonts["subtitle"][0]); painter.setPen(QColor(theme.PAPER.MUTED))
                    painter.drawText(QRectF(offset, y + 7 * unit, width - offset, family_h), Qt.AlignLeft | Qt.AlignTop,
                                     f"· {count}")
                elif kind == "header":
                    painter.setFont(fonts["head"][0]); painter.setPen(QColor(theme.PAPER.MUTED))
                    for (title, _, key), (cx, cw) in zip(self.COLUMNS, col_x):
                        align = Qt.AlignRight if key == "Prix_est" else Qt.AlignLeft
                        painter.drawText(QRectF(cx + pad, y, cw - 2 * pad, header_h), align | Qt.AlignVCenter, tr(title))
                    painter.setPen(QPen(QColor(theme.PAPER.BORDER), 0.7 * unit))
                    painter.drawLine(QPointF(0, y + header_h), QPointF(width, y + header_h))
                else:
                    self._paint_row(painter, fonts, unit, width, col_x, pad, y, *payload)
            # footer
            painter.setFont(fonts["small"][0]); painter.setPen(QColor(theme.PAPER.MUTED))
            painter.drawText(QRectF(0, bottom - footer_h, width, footer_h), Qt.AlignLeft | Qt.AlignBottom,
                             "Spira · " + tr("Catalogue de la collection"))
            painter.drawText(QRectF(0, bottom - footer_h, width, footer_h), Qt.AlignRight | Qt.AlignBottom,
                             tr("page {number} / {total}", number=number, total=len(pages)))
            painter.restore()

    def _paint_title(self, painter, fonts, unit, width, y):
        painter.setFont(fonts["small"][0]); painter.setPen(QColor(theme.PAPER.MUTED))
        painter.drawText(QRectF(0, y, width, 20 * unit), Qt.AlignLeft | Qt.AlignTop, "SPIRA")
        y += fonts["small"][1].height() + 4 * unit
        painter.setFont(fonts["title"][0]); painter.setPen(QColor(theme.PAPER.INK))
        painter.drawText(QRectF(0, y, width, 40 * unit), Qt.AlignLeft | Qt.AlignTop, tr("Catalogue de la collection"))
        y += fonts["title"][1].height()
        painter.setFont(fonts["subtitle"][0]); painter.setPen(QColor(theme.PAPER.MUTED))
        painter.drawText(QRectF(0, y, width, 20 * unit), Qt.AlignLeft | Qt.AlignTop, self.subtitle())
        if self.note:
            y += fonts["subtitle"][1].height() + 2 * unit
            painter.setPen(QColor(theme.PAPER.INK_SOFT))
            painter.drawText(QRectF(0, y, width, 40 * unit), Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap,
                             tr("Sélection : {note}", note=self.note))

    def _paint_row(self, painter, fonts, unit, width, col_x, pad, y, row, height, index):
        if index % 2:
            painter.fillRect(QRectF(0, y, width, height), QColor(theme.PAPER.SURFACE_ALT))
        # photo
        image = self.thumbnails.get(int(row["Id"]))
        cx, cw = col_x[0]
        if image is not None and not image.isNull():
            scale = min(self.THUMB_W * unit / image.width(), self.THUMB_H * unit / image.height())
            w, h = image.width() * scale, image.height() * scale
            painter.drawImage(QRectF(cx + pad, y + pad, w, h), image)
        else:
            painter.setFont(fonts["small"][0]); painter.setPen(QColor(theme.PAPER.DISABLED_TEXT))
            painter.drawText(QRectF(cx + pad, y + pad, cw - 2 * pad, self.THUMB_H * unit),
                             Qt.AlignLeft | Qt.AlignVCenter, tr("sans photo"))
        # species (italic) + variant, author underneath
        cx, cw = col_x[1]
        painter.setFont(fonts["italic"][0]); painter.setPen(QColor(theme.PAPER.INK))
        species = _plain(row.get("Espece"))
        rect = QRectF(cx + pad, y + pad, cw - 2 * pad, height)
        painter.drawText(rect, Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, species)
        used = fonts["italic"][1].boundingRect(rect, Qt.AlignLeft | Qt.TextWordWrap, species)
        painter.setFont(fonts["body"][0]); painter.setPen(QColor(theme.PAPER.MUTED))
        variant = f"var. {_plain(row.get('Variante'))}"
        line_y = used.bottom()
        if used.width() + fonts["body"][1].horizontalAdvance("  " + variant) < cw - 2 * pad:
            painter.drawText(QRectF(used.right() + fonts["body"][1].horizontalAdvance("  "), used.top(), cw, used.height()),
                             Qt.AlignLeft | Qt.AlignBottom, variant)
        else:
            painter.drawText(QRectF(cx + pad, line_y, cw - 2 * pad, height), Qt.AlignLeft | Qt.AlignTop, variant)
            line_y += fonts["body"][1].height()
        auteur = _plain(row.get("Auteur"))
        if auteur:
            painter.setFont(fonts["small"][0])
            painter.drawText(QRectF(cx + pad, line_y + 2 * unit, cw - 2 * pad, height), Qt.AlignLeft | Qt.AlignTop, auteur)
        # other columns
        painter.setFont(fonts["body"][0]); painter.setPen(QColor(theme.PAPER.INK))
        for (title, _, key), (cx, cw) in list(zip(self.COLUMNS, col_x))[2:]:
            align = Qt.AlignRight if key == "Prix_est" else Qt.AlignLeft
            painter.drawText(QRectF(cx + pad, y + pad, cw - 2 * pad, height - 2 * pad),
                             align | Qt.AlignTop | Qt.TextWordWrap, _plain(row.get(key)) or "—")


def _plain(value):
    """
    db value -> plain text ("" for empty)
    """
    if value is None:
        return ""
    try:
        if value != value:  # NaN
            return ""
    except TypeError:
        pass
    return str(value).strip()


def build_catalogue(rows, thumbnails=None, note=""):
    """
    Printable catalogue (rows sorted by Famille / Espece / Variante; thumbnails {Id: QImage})
    """
    return Catalogue(rows, thumbnails, note)


def make_printer():
    """
    A4 printer (the dialog lets the user pick any printer, including "Microsoft Print to PDF")
    """
    printer = QPrinter(QPrinter.HighResolution)
    printer.setPageSize(QPageSize(QPageSize.A4))
    printer.setPageMargins(18, 16, 18, 16, QPrinter.Millimeter)
    return printer


def print_preview(document, parent=None):
    """
    Show the print preview; the user prints (or saves as PDF) from there
    """
    printer = make_printer()
    preview = QPrintPreviewDialog(printer, parent)
    preview.setWindowTitle(tr("Aperçu avant impression"))
    preview.paintRequested.connect(lambda printer: _print(document, printer))
    preview.setWindowState(Qt.WindowMaximized)
    return preview.exec_()


def _print(document, printer):
    """
    Print a sheet (QTextDocument) or a catalogue on `printer`.
    A QTextDocument without a page size is printed by Qt with 2 cm margins of its own, added
    to the printer's: the sheet is given the printer's page instead, so it uses the whole
    printable area. The page is in layout pixels (layout_dpi() per inch) so that fonts print
    at their point size.
    """
    if isinstance(document, QTextDocument):
        page = printer.pageRect(QPrinter.Point).size()      # points (72 per inch)
        dpi = layout_dpi()
        document.setPageSize(QSizeF(page.width() * dpi / 72, page.height() * dpi / 72))
    document.print_(printer)


def save_pdf(document, path):
    """
    Write the sheet straight to a PDF file (used by tests)
    """
    printer = make_printer()
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(path)
    _print(document, printer)

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
