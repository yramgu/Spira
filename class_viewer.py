"""
# Name:        class_viewer
# Purpose:     full screen photo viewer
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>
"""

#!usr/bin/env python

import io

import logging
logger = logging.getLogger(__name__)

from PyQt5.QtCore import Qt, QElapsedTimer, QSize
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout

import theme
from i18n import tr

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------


def pixmap_from_bytes(raw_image):
    """
    QPixmap from image bytes (falls back on PIL for formats Qt cannot read)
    """
    pixmap = QPixmap()
    if raw_image is None:
        return pixmap
    if pixmap.loadFromData(raw_image):
        return pixmap
    try:
        from PIL import Image
        buffer = io.BytesIO()
        Image.open(io.BytesIO(raw_image)).convert("RGB").save(buffer, format="PNG")
        pixmap.loadFromData(buffer.getvalue(), "PNG")
    except Exception:   # unreadable image: empty pixmap
        logger.exception("Cannot convert image for display")
    return pixmap


class PhotoViewer(QDialog):
    """
    Shows a photo as large as the screen allows.
    `raw_image` is one photo (bytes) or a list of photos; with several, the arrow buttons
    and the Left / Right keys go from one to the other, starting with photo `index`.
    Closes with the Fermer button, Escape, or a click anywhere.
    """
    def __init__(self, raw_image, caption="", parent=None, index=0):
        super().__init__(parent)
        photos = list(raw_image) if isinstance(raw_image, (list, tuple)) else [raw_image]
        photos = [photo for photo in photos if photo is not None] or [None]
        self.photos = photos
        self.pixmaps = [None] * len(photos)     # converted when first shown
        self.index = min(max(int(index), 0), len(photos) - 1)
        self.base_caption = caption
        self.setWindowTitle(caption or tr("Photo"))
        self.setObjectName("photoViewer")
        self.setStyleSheet(f"""
            QDialog#photoViewer {{ background: {theme.PHOTO_BG}; }}
            QLabel {{ color: #E7EEEC; background: transparent; }}
            QLabel#viewerCaption {{ font-size: 14pt; font-weight: 600; }}
            QLabel#viewerHint {{ color: #9FB0AD; font-size: 10pt; }}
            QPushButton {{ background: rgba(255,255,255,0.08); color: #FFFFFF; border: 1px solid rgba(255,255,255,0.35);
                           border-radius: 8px; padding: 0px 18px; min-height: 40px; font-size: 11pt; }}
            QPushButton:hover {{ background: rgba(255,255,255,0.18); }}
            QPushButton#viewerNav {{ min-width: 56px; max-width: 56px; min-height: 56px; max-height: 56px;
                                     border-radius: 28px; padding: 0px; }}
        """)
        self.pixmap = QPixmap()
        self.opened = QElapsedTimer()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(12)
        top = QHBoxLayout()
        self.title = QLabel(caption)
        self.title.setObjectName("viewerCaption")
        top.addWidget(self.title)
        top.addStretch(1)
        close = QPushButton(tr("Fermer"))
        close.setIcon(theme.svg_icon("close", "#FFFFFF"))
        close.setCursor(Qt.PointingHandCursor)
        close.setFocusPolicy(Qt.NoFocus)        # arrow keys go to the photos, not to the buttons
        close.clicked.connect(self.accept)
        top.addWidget(close)
        layout.addLayout(top)

        # photo, with the previous / next arrows on its sides when there are several
        middle = QHBoxLayout()
        middle.setSpacing(16)
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.image_label.setMinimumSize(1, 1)
        self.btn_prev = self._nav_button("prev", tr("Photo précédente (flèche gauche)"), -1)
        self.btn_next = self._nav_button("next", tr("Photo suivante (flèche droite)"), +1)
        middle.addWidget(self.btn_prev, 0, Qt.AlignVCenter)
        middle.addWidget(self.image_label, 1)
        middle.addWidget(self.btn_next, 0, Qt.AlignVCenter)
        layout.addLayout(middle, 1)
        several = len(self.photos) > 1
        self.btn_prev.setVisible(several)
        self.btn_next.setVisible(several)

        hint = QLabel(tr("Flèches ← → pour passer d'une photo à l'autre · cliquez n'importe où ou appuyez sur Échap pour fermer")
                      if several else tr("Cliquez n'importe où ou appuyez sur Échap pour fermer"))
        hint.setObjectName("viewerHint")
        hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint)

        self.show_photo(self.index)
        self.setWindowState(Qt.WindowMaximized)

    def _nav_button(self, icon, tooltip, step):
        button = QPushButton()
        button.setObjectName("viewerNav")
        button.setIcon(theme.svg_icon(icon, "#FFFFFF", 26))
        button.setIconSize(QSize(26, 26))
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.NoFocus)
        button.setToolTip(tooltip)
        button.clicked.connect(lambda: self.show_photo(self.index + step))
        return button

    def show_photo(self, index):
        """
        Display photo `index` (wraps around: after the last one comes the first)
        """
        self.index = index % len(self.photos)
        if self.pixmaps[self.index] is None:
            self.pixmaps[self.index] = pixmap_from_bytes(self.photos[self.index])
        self.pixmap = self.pixmaps[self.index]
        caption = self.base_caption
        if len(self.photos) > 1:
            values = {"index": self.index + 1, "count": len(self.photos)}
            caption = (tr("{caption} · photo {index}/{count}", caption=caption, **values) if caption
                       else tr("Photo {index}/{count}", **values))
        self.title.setText(caption)
        self.setWindowTitle(caption or tr("Photo"))
        if self.pixmap.isNull():
            self.image_label.clear()
            self.image_label.setText(tr("Impossible d'afficher cette photo"))
        else:
            self._rescale()

    def _rescale(self):
        if not self.pixmap.isNull():
            self.image_label.setPixmap(self.pixmap.scaled(self.image_label.size(), Qt.KeepAspectRatio,
                                                          Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale()

    def showEvent(self, event):
        super().showEvent(event)
        self._rescale()
        self.opened.start()

    def keyPressEvent(self, event):
        # Left / Right: previous / next photo (Escape is handled by QDialog)
        step = {Qt.Key_Left: -1, Qt.Key_Right: +1}.get(event.key())
        if step is not None and len(self.photos) > 1:
            self.show_photo(self.index + step)
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        # ignore the second click of a double-click that opened the viewer
        if self.opened.isValid() and self.opened.elapsed() < QApplication.doubleClickInterval():
            return
        self.accept()

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
