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

from PyQt5.QtCore import Qt, QElapsedTimer
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout

import theme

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
    Closes with the Fermer button, Escape, or a click anywhere.
    """
    def __init__(self, raw_image, caption="", parent=None):
        super().__init__(parent)
        self.setWindowTitle(caption or "Photo")
        self.setObjectName("photoViewer")
        self.setStyleSheet(f"""
            QDialog#photoViewer {{ background: {theme.PHOTO_BG}; }}
            QLabel {{ color: #E7EEEC; background: transparent; }}
            QLabel#viewerCaption {{ font-size: 14pt; font-weight: 600; }}
            QLabel#viewerHint {{ color: #9FB0AD; font-size: 10pt; }}
            QPushButton {{ background: rgba(255,255,255,0.08); color: #FFFFFF; border: 1px solid rgba(255,255,255,0.35);
                           border-radius: 8px; padding: 0px 18px; min-height: 40px; font-size: 11pt; }}
            QPushButton:hover {{ background: rgba(255,255,255,0.18); }}
        """)
        self.pixmap = pixmap_from_bytes(raw_image)
        self.opened = QElapsedTimer()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(12)
        top = QHBoxLayout()
        title = QLabel(caption)
        title.setObjectName("viewerCaption")
        top.addWidget(title)
        top.addStretch(1)
        close = QPushButton("Fermer")
        close.setIcon(theme.svg_icon("close", "#FFFFFF"))
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.accept)
        top.addWidget(close)
        layout.addLayout(top)

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.image_label.setMinimumSize(1, 1)
        if self.pixmap.isNull():
            self.image_label.setText("Impossible d'afficher cette photo")
        layout.addWidget(self.image_label, 1)

        hint = QLabel("Cliquez n'importe où ou appuyez sur Échap pour fermer")
        hint.setObjectName("viewerHint")
        hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint)

        self.setWindowState(Qt.WindowMaximized)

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
