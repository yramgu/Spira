"""
# Name:        class_backup
# Purpose:     list the database backups and pick one to restore (Outils > Restaurer)
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>
"""

#!usr/bin/env python

import os
import re
import sqlite3 as sq
from datetime import datetime

import logging
logger = logging.getLogger(__name__)

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout
)

import theme
from i18n import tr, trn

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

_DATE_IN_NAME = re.compile(r"_(\d{4}-\d{2}-\d{2})_(\d{6})")


def backups_folder(db_path):
    return os.path.join(os.path.dirname(db_path), "backups")


def inspect_db(path):
    """
    Number of shells in a db file (read only), or None if it is not a valid collection
    """
    try:
        connection = sq.connect(f"file:{path}?mode=ro", uri=True)
        try:
            return connection.execute("SELECT COUNT(*) FROM Coquillages").fetchone()[0]
        finally:
            connection.close()
    except sq.Error:
        return None


def list_backups(db_path):
    """
    Backups of the collection, newest first: [{"path", "when", "label", "count"}]
    """
    found = []
    folder = backups_folder(db_path)
    stem = os.path.splitext(os.path.basename(db_path))[0]
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            if not (name.startswith(stem + "_") and name.endswith(".db")):
                continue
            path = os.path.join(folder, name)
            match = _DATE_IN_NAME.search(name)
            when = (datetime.strptime("".join(match.groups()), "%Y-%m-%d%H%M%S") if match
                    else datetime.fromtimestamp(os.path.getmtime(path)))
            label = tr("Avant une restauration") if "avant-restauration" in name else tr("Sauvegarde automatique (au démarrage)")
            found.append({"path": path, "when": when, "label": label})
    for suffix, label in ((".backup", tr("Avant la dernière suppression")),
                          (".pre-upgrade.backup", tr("Avant la mise à jour de la base"))):
        path = db_path + suffix
        if os.path.isfile(path):
            found.append({"path": path, "when": datetime.fromtimestamp(os.path.getmtime(path)), "label": label})
    for item in found:
        item["count"] = inspect_db(item["path"])
    found = [item for item in found if item["count"] is not None]
    return sorted(found, key=lambda item: item["when"], reverse=True)


def safety_copy_path(db_path):
    """
    Where the current collection is saved just before a restore
    """
    stem = os.path.splitext(os.path.basename(db_path))[0]
    base = os.path.join(backups_folder(db_path), f"{stem}_{datetime.now():%Y-%m-%d_%H%M%S}_avant-restauration")
    # never reuse a name: two restores within the same second must not overwrite each other
    path, counter = base + ".db", 2
    while os.path.exists(path):
        path, counter = f"{base}-{counter}.db", counter + 1
    return path

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

def dialog_style():
    """
    Stylesheet of the dialog, in the colours of the current theme
    """
    return f"""
QDialog#restoreDialog {{ background: {theme.SURFACE}; }}
QLabel#restoreTitle {{ font-size: 16pt; font-weight: 700; }}
QListWidget {{ border: 1px solid {theme.BORDER}; border-radius: 10px; padding: 4px; outline: 0; }}
QListWidget::item {{ padding: 10px 12px; border-radius: 8px; margin: 2px 0px; }}
QListWidget::item:hover {{ background: {theme.SURFACE_ALT}; }}
QListWidget::item:selected {{ background: {theme.ACCENT_TINT}; color: {theme.INK}; }}
"""


def format_when(when):
    return tr("{date} à {time}", date=f"{when:%d/%m/%Y}", time=f"{when:%H:%M}")


class RestoreDialog(QDialog):
    """
    Pick a backup; chosen_path is set when accepted
    """
    def __init__(self, backups, current_count, parent=None):
        super().__init__(parent)
        self.chosen_path = None
        self.chosen_count = None
        self.setObjectName("restoreDialog")
        self.setWindowTitle(tr("Restaurer une sauvegarde"))
        self.setStyleSheet(dialog_style())
        self.resize(640, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)
        title = QLabel(tr("Restaurer une sauvegarde"))
        title.setObjectName("restoreTitle")
        layout.addWidget(title)
        intro = QLabel(tr("Choisissez la version de la collection à remettre en place. La collection actuelle ({count}) "
                          "sera d'abord sauvegardée : vous pourrez revenir en arrière.",
                          count=trn(current_count, "{n} coquillage", "{n} coquillages")))
        intro.setProperty("role", "muted")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.list = QListWidget()
        for backup in backups:
            count = backup["count"]
            item = QListWidgetItem(f"{format_when(backup['when'])}   ·   {trn(count, '{n} coquillage', '{n} coquillages')}\n{backup['label']}")
            item.setData(Qt.UserRole, backup)
            self.list.addItem(item)
        if not backups:
            item = QListWidgetItem(tr("Aucune sauvegarde trouvée."))
            item.setFlags(Qt.NoItemFlags)
            self.list.addItem(item)
        self.list.itemSelectionChanged.connect(self._selection_changed)
        self.list.itemDoubleClicked.connect(lambda item: self._choose(item.data(Qt.UserRole)))
        layout.addWidget(self.list, 1)

        buttons = QHBoxLayout()
        other = QPushButton(tr("Choisir un autre fichier…"))
        other.setCursor(Qt.PointingHandCursor)
        other.clicked.connect(self._choose_file)
        buttons.addWidget(other)
        buttons.addStretch(1)
        cancel = QPushButton(tr("Annuler"))
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.btn_restore = QPushButton(tr("Restaurer"))
        self.btn_restore.setProperty("variant", "primary")
        self.btn_restore.setIcon(theme.svg_icon("restore", theme.SURFACE))
        self.btn_restore.setCursor(Qt.PointingHandCursor)
        self.btn_restore.setEnabled(False)
        self.btn_restore.clicked.connect(lambda: self._choose(self.list.currentItem().data(Qt.UserRole)))
        buttons.addWidget(self.btn_restore)
        layout.addLayout(buttons)

    def _selection_changed(self):
        item = self.list.currentItem()
        self.btn_restore.setEnabled(item is not None and item.data(Qt.UserRole) is not None)

    def _choose(self, backup):
        if backup is None:
            return
        self.chosen_path = backup["path"]
        self.chosen_count = backup["count"]
        self.accept()

    def _choose_file(self):
        """
        Restore from a copy made with Fichier > Sauvegarder la base (anywhere on disk)
        """
        path = QFileDialog.getOpenFileName(self, tr("Choisir une sauvegarde"), "",
                                           f"{tr('Base Spira')} (*.db *.backup);;{tr('Tous les fichiers')} (*)")[0]
        if not path:
            return
        count = inspect_db(path)
        if count is None:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(self, tr("Fichier non reconnu"),
                                tr("Ce fichier n'est pas une sauvegarde de collection Spira."))
            return
        self._choose({"path": path, "count": count})

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
