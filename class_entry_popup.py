"""
# Name:        class_entry_popup
# Purpose:     read-only fiche of one shell in a pop-up window (e.g. from the statistics)
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>
"""

#!usr/bin/env python

import logging
logger = logging.getLogger(__name__)

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

import geo
import theme
from i18n import tr
from class_viewer import PhotoViewer, pixmap_from_bytes

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

# (label, db column); labels in French, translated when shown
FIELDS = [
    ("Auteur",      "Auteur"),
    ("Localité",    "Localite"),
    ("Stockage",    "Stockage"),
    ("Taille",      "Taille"),
    ("Valeur estimée", "Prix_est"),
    ("Prix acheté", "Prix_rel"),
    ("Commentaire", "Commentaire"),
]

PHOTO_W, PHOTO_H = 340, 255
PHOTO2_W = 220          # width of each photo when there are two, side by side

def dialog_style():
    """
    Stylesheet of the dialog, in the colours of the current theme
    """
    return f"""
QDialog#entryPopup {{ background: {theme.SURFACE}; }}
QLabel#popupEyebrow {{ color: {theme.ACCENT}; font-size: 9.5pt; font-weight: 600; }}
QLabel#popupTitle {{ font-size: 20pt; font-weight: 600; font-style: italic; }}
QLabel#popupVariant {{ color: {theme.MUTED}; }}
QLabel#popupLabel {{ color: {theme.MUTED}; }}
QLabel#popupValue {{ color: {theme.INK}; }}
QLabel#popupEmpty {{ color: {theme.DISABLED_TEXT}; }}
QFrame#popupPhoto {{ background: {theme.PHOTO_BG}; border-radius: 10px; }}
QLabel#popupPhotoHint {{ color: {theme.MUTED}; font-size: 8.5pt; }}
"""


def _text(value):
    if value is None:
        return ""
    try:
        if value != value:  # NaN
            return ""
    except TypeError:
        pass
    return str(value).strip()


class ClickableLabel(QLabel):
    clicked = pyqtSignal()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class EntryPopup(QDialog):
    """
    Fiche of one shell, read only. "Afficher dans la collection" emits show_in_collection.
    """
    show_in_collection = pyqtSignal(int)

    def __init__(self, row, raw_image, parent=None, raw_image2=None):
        super().__init__(parent)
        self.entry_id = int(row["Id"])
        self.raw_image = raw_image
        self.raw_image2 = raw_image2
        self.caption = tr("{famille} · {espece} · variante {variante}", famille=_text(row['Famille']),
                          espece=_text(row['Espece']), variante=_text(row['Variante']))
        self.setObjectName("entryPopup")
        self.setWindowTitle(tr("Fiche : {espece}", espece=_text(row['Espece'])))
        self.setStyleSheet(dialog_style())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 22)
        layout.setSpacing(18)

        # ---- name
        head = QVBoxLayout()
        head.setSpacing(2)
        eyebrow = QLabel(_text(row["Famille"]).upper())
        eyebrow.setObjectName("popupEyebrow")
        head.addWidget(eyebrow)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title = QLabel(_text(row["Espece"]))
        title.setObjectName("popupTitle")
        title_row.addWidget(title)
        variant = QLabel(tr("Variante {variante}", variante=_text(row['Variante'])))
        variant.setObjectName("popupVariant")
        title_row.addWidget(variant, 0, Qt.AlignBottom)
        title_row.addStretch(1)
        head.addLayout(title_row)
        layout.addLayout(head)

        # ---- photo + details
        body = QHBoxLayout()
        body.setSpacing(24)
        photo_box = QVBoxLayout()
        photo_box.setSpacing(6)
        # one photo, or two side by side when the shell has a second one
        pixmap2 = pixmap_from_bytes(raw_image2)
        two = not pixmap2.isNull()
        photos_row = QHBoxLayout()
        photos_row.setSpacing(8)
        pixmap = QPixmap()
        for slot, raw in ((1, raw_image), (2, raw_image2)) if two else ((1, raw_image),):
            width = PHOTO2_W if two else PHOTO_W
            frame = QFrame()
            frame.setObjectName("popupPhoto")
            frame.setFixedSize(width, PHOTO_H)
            frame_layout = QVBoxLayout(frame)
            frame_layout.setContentsMargins(0, 0, 0, 0)
            photo = ClickableLabel()
            photo.setAlignment(Qt.AlignCenter)
            shown = pixmap_from_bytes(raw)
            if slot == 1:
                pixmap, self.photo = shown, photo
            if shown.isNull():
                photo.setText(tr("Pas de photo"))
                photo.setStyleSheet(f"color: {theme.DISABLED_TEXT};")
            else:
                photo.setPixmap(shown.scaled(width, PHOTO_H, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                photo.setCursor(Qt.PointingHandCursor)
                photo.setToolTip(tr("Cliquez pour voir la photo en grand"))
                photo.clicked.connect(lambda s=slot: self.open_photo(s))
            frame_layout.addWidget(photo)
            photos_row.addWidget(frame)
        photo_box.addLayout(photos_row)
        if not pixmap.isNull() or two:
            hint = QLabel(tr("Cliquez sur une photo pour l'agrandir") if two else tr("Cliquez sur la photo pour l'agrandir"))
            hint.setObjectName("popupPhotoHint")
            hint.setAlignment(Qt.AlignCenter)
            photo_box.addWidget(hint)
        photo_box.addStretch(1)
        body.addLayout(photo_box)

        details = QGridLayout()
        details.setHorizontalSpacing(16)
        details.setVerticalSpacing(10)
        lon, lat = row["lon"] if "lon" in row else None, row["lat"] if "lat" in row else None
        position = geo.format_lonlat(float(lon), float(lat)) if geo.is_valid(lon, lat) else ""
        for index, (label, value) in enumerate([(label, _text(row[col]) if col in row else "") for label, col in FIELDS]
                                               + [("Position", position)]):
            name = QLabel(tr(label))
            name.setObjectName("popupLabel")
            details.addWidget(name, index, 0, Qt.AlignTop)
            text = QLabel(value or "—")
            text.setObjectName("popupValue" if value else "popupEmpty")
            text.setWordWrap(True)
            text.setMinimumWidth(260)
            details.addWidget(text, index, 1, Qt.AlignTop)
        details.setColumnStretch(1, 1)
        body.addLayout(details, 1)
        layout.addLayout(body)

        # ---- buttons
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        show = QPushButton(tr("Afficher dans la collection"))
        show.setIcon(theme.svg_icon("search", theme.INK))
        show.setCursor(Qt.PointingHandCursor)
        show.clicked.connect(self._show_in_collection)
        buttons.addWidget(show)
        close = QPushButton(tr("Fermer"))
        close.setProperty("variant", "primary")
        close.setIcon(theme.svg_icon("close", theme.SURFACE))
        close.setCursor(Qt.PointingHandCursor)
        close.setDefault(True)
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.btn_show, self.btn_close = show, close

    def open_photo(self, slot=1):
        photos = [self.raw_image, self.raw_image2]
        index = sum(1 for photo in photos[:slot - 1] if photo is not None)
        self.viewer = PhotoViewer(photos, self.caption, self, index=index)
        self.viewer.exec_()

    def _show_in_collection(self):
        self.show_in_collection.emit(self.entry_id)
        self.accept()

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
