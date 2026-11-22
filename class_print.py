"""
# Name:        class_print
# Purpose:     printable sheet of one shell (print preview, print or save as PDF)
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

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QPageSize, QTextDocument
from PyQt5.QtPrintSupport import QPrinter, QPrintPreviewDialog

import geo
import theme
from class_viewer import pixmap_from_bytes

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

# (label, db column) printed under the photo
SHEET_FIELDS = [
    ("Auteur",      "Auteur"),
    ("Localité",    "Localite"),
    ("Stockage",    "Stockage"),
    ("Taille",      "Taille"),
    ("Prix estimé", "Prix_est"),
    ("Prix acheté", "Prix_rel"),
    ("Commentaire", "Commentaire"),
]

PHOTO_URL = QUrl("sheet://photo")
MAP_URL   = QUrl("sheet://map")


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


def build_sheet(data, raw_image=None, map_image=None):
    """
    QTextDocument of one shell: name, photo, details, location map.
    `data` is a db row (dict or pandas Series), `map_image` an optional QImage.
    """
    document = QTextDocument()
    document.setDocumentMargin(0)
    photo = pixmap_from_bytes(raw_image)
    if not photo.isNull():
        document.addResource(QTextDocument.ImageResource, PHOTO_URL, photo.toImage())
    if map_image is not None and not map_image.isNull():
        document.addResource(QTextDocument.ImageResource, MAP_URL, map_image)

    # photo at most 640 px wide and 380 px high (document pixels, ~17 x 10 cm)
    photo_html = ""
    if not photo.isNull():
        scale = min(640 / photo.width(), 380 / photo.height(), 1.0)
        photo_html = (f'<p align="center"><img src="{PHOTO_URL.toString()}" '
                      f'width="{int(photo.width() * scale)}" height="{int(photo.height() * scale)}"></p>')

    rows = "".join(
        f'<tr><td style="color:{theme.MUTED}; padding:5px 14px 5px 0;">{label}</td>'
        f'<td style="padding:5px 0;">{_text(data[column] if column in data else None)}</td></tr>'
        for label, column in SHEET_FIELDS)
    details_html = f'<table cellspacing="0">{rows}</table>'

    # details and map side by side so the sheet fits on one page
    if map_image is not None and not map_image.isNull():
        width = 260
        height = int(width * map_image.height() / map_image.width())
        lon = data["lon"] if "lon" in data else None
        lat = data["lat"] if "lat" in data else None
        coords = f" · {geo.format_lonlat(float(lon), float(lat))}" if geo.is_valid(lon, lat) else ""
        details_html = (
            '<table width="100%" cellspacing="0" style="margin-top:12px;"><tr>'
            f'<td width="58%" style="vertical-align: top;">{details_html}</td>'
            '<td width="42%" style="vertical-align: top;">'
            f'<p style="color:{theme.MUTED}; font-size:9pt; margin-top:5px; margin-bottom:6px;">LOCALISATION{coords}</p>'
            f'<p style="margin:0;"><img src="{MAP_URL.toString()}" width="{width}" height="{height}"></p></td>'
            '</tr></table>')

    document.setHtml(f"""
    <html><body style="font-family:'{theme.FONT_FAMILY}'; font-size:11pt; color:{theme.INK};">
      <p style="color:{theme.MUTED}; font-size:9pt;">COQUILLE EXPLORER</p>
      <p style="color:{theme.ACCENT}; font-size:10pt; font-weight:600; margin-top:12px; margin-bottom:0;">
        {_text(data["Famille"]).upper()}</p>
      <p style="font-size:24pt; font-weight:600; margin-top:0;"><i>{_text(data["Espece"])}</i>
        <span style="font-size:12pt; font-weight:400; color:{theme.MUTED};">&nbsp;&nbsp;Variante {_text(data["Variante"])}</span></p>
      {photo_html}
      {details_html}
      <p style="color:{theme.MUTED}; font-size:8pt; margin-top:24px;">Imprimé le {datetime.now():%d/%m/%Y}</p>
    </body></html>""")
    return document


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
    preview.setWindowTitle("Aperçu avant impression")
    preview.paintRequested.connect(document.print_)
    preview.setWindowState(Qt.WindowMaximized)
    return preview.exec_()


def save_pdf(document, path):
    """
    Write the sheet straight to a PDF file (used by tests)
    """
    printer = make_printer()
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(path)
    document.print_(printer)

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
