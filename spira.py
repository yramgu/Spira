"""
# Name:        coquilles_explorer
# Purpose:     main
#
#
# Author:      Yannish RAMGULAM
#
# Created:     14/08/2024
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

GUI update:
pyuic5 -o ui/ui_coquillages.py ui/ui_coquillages.ui
"""

#!usr/bin/env python

import os

import sys
import traceback
from datetime import datetime
# setup logging
import logging

logging.basicConfig(format='%(asctime)s [%(levelname)8s]: %(module)-20s%(funcName)-30s %(message)s',datefmt='%d/%m/%Y %H:%M:%S', level=logging.INFO, filename = 'debug.log', filemode='w')
logger = logging.getLogger(__name__)
logging.disable(logging.DEBUG)

try:
    os.environ["PYQTGRAPH_QT_LIB"] = "PyQt5"
    from PyQt5 import QtGui, QtWidgets
    from PyQt5.QtWidgets import (
        QApplication, QMainWindow, QMessageBox, QTableWidgetItem
    )
    from PyQt5 import QtCore
    from PyQt5.QtCore import  QTimer, QEventLoop, Qt, QStandardPaths, QUrl
    from ui.ui_coquillages import Ui_MainWindow
except ImportError:
    logger.exception("pyQT5 import failed. Version 5.15.9 verified to work")
    os._exit(0)

try:
    import pyqtgraph as pg
except ImportError:
    logger.exception("pyqtgraph import failed. Version 0.12.4 verified to work")
    os._exit(0)

# classes
from class_db           import Db, DbError, KEEP
from class_map          import MapPlot
from class_image        import ImagePlot
from testClass          import testClass
from class_config       import Config
from class_viewer       import PhotoViewer
import class_print
import class_export
import class_stats
import class_entry_popup
import class_search
import class_backup
import class_worms
import shutil
import geo
import theme
import i18n
from i18n import tr, trn


#######################################################################################
#
#######################################################################################

VERSION_MAJOR = 2
VERSION_MINOR = 1

# shown in the About box (GPL v3 legal notices)
SOURCE_URL  = "https://github.com/yramgu/Spira"
LICENSE_URL = "https://www.gnu.org/licenses/gpl-3.0.html"

AUTO_BACKUPS  = 5           # automatic backups kept in database/backups ("auto_backups" in config.json)
UNDO_DELAY_MS = 20000       # how long "Annuler la suppression" stays available

#######################################################################################
#
#######################################################################################

def exit():
    """
    Used for debugging, forces exiting the script
    """
    os._exit(0)

class Window(QMainWindow, Ui_MainWindow):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.VERSION_MAJOR = VERSION_MAJOR
        self.VERSION_MINOR = VERSION_MINOR

        #
        # Read Config file
        #
        self.config = Config()
        self.config_file = self.config.path + "/config/config.json"
        self.config_data = self.config.load_config(file=self.config_file)
        self.user_config = self.config_data["User_Settings"]

        # interface language ("language" in config.json), before any text is created
        i18n.set_language(self.user_config.get("language", i18n.DEFAULT_LANGUAGE))
        i18n.install_qt_translator(QtWidgets.QApplication.instance())
        # currency of the prices ("currency" in config.json: "€", "£", "CHF"...), read in the price fields
        class_export.set_currency(self.user_config.get("currency", class_export.DEFAULT_CURRENCY))
        # colour theme ("theme" in config.json: system, light or dark), before any widget is built
        self.applied_theme = theme.set_theme(self.user_config.get("theme", theme.DEFAULT_THEME))
        theme.apply_app_theme(QtWidgets.QApplication.instance())
        logger.info("Theme: %s (%s)", self.user_config.get("theme", theme.DEFAULT_THEME), self.applied_theme)

        # set icon
        self.icon = self.config.path + '/ui/icon.ico'
        self.setWindowIcon(QtGui.QIcon(self.icon))
        # application icon: every dialog and message box shows it too (not only the main window)
        QtWidgets.QApplication.instance().setWindowIcon(QtGui.QIcon(self.icon))

        # Get logger
        logging.getLogger().setLevel(logging.DEBUG)

        #
        # set UI
        #
        self.setupUi(self)
        self.setWindowTitle(f"Spira v{self.VERSION_MAJOR}.{self.VERSION_MINOR}")
        # modern layout (header, cards, status bar) built from the Designer widgets
        theme.apply_window_skin(self)
        for name in self.FIELD_EXAMPLES:      # their examples are written in italic
            theme.track_empty(getattr(self, name))
        self.status_timer = QTimer(self)
        self.status_timer.setSingleShot(True)
        self.status_timer.timeout.connect(self.update_status)
        # undo of the last delete stays available for UNDO_DELAY_MS
        self.last_deleted = None
        self.undo_timer = QTimer(self)
        self.undo_timer.setSingleShot(True)
        self.undo_timer.timeout.connect(self.expire_undo)
        self.add_menu_actions()
        # the menus never fold behind a "»" button: the header figures make room instead (fit_header)
        self.menubar.setMinimumWidth(self.menubar.sizeHint().width())

        # Enable antialias for prettier plots
        pg.setConfigOptions(antialias=True)
        # set font settings for plot
        self.labelStyle = {'color': '#000000', 'font-size': '11pt'}
        self.tickfont = QtGui.QFont()
        self.tickfont.setPixelSize(14)
        self.markerfont = pg.QtGui.QFont("Arial", 12)

        # mode VIEW, EDIT or CREATE
        self.mode = "VIEW"

        # flags and variable
        #   selected_coquille_index is the db Id of the displayed shell (None if none)
        self.coquille_selected = False
        self.selected_coquille_index = None
        self.image_changed = False      # main photo
        self.image2_changed = False     # second photo (added, replaced or removed)
        # field values when edit/create started, to detect unsaved changes
        self.edit_snapshot = None
        # Outils > Recherche avancée criteria applied to the list ({} = none), and where they
        # come from: "search" (advanced search) or "completeness" (Statistiques > Fiches à compléter)
        self.advanced_criteria = {}
        self.filter_origin = None

        # automatic backup of the db before anything touches it
        db_path = self.config.path + "/database/" + self.user_config["db"]
        if os.path.exists(db_path):     # first use: no db yet, nothing to back up
            try:
                Db.auto_backup(db_path, keep=int(self.user_config.get("auto_backups", AUTO_BACKUPS)))
            except (OSError, ValueError):
                logger.exception("Automatic backup failed")

        # Instanciate DB (upgrades the schema on first run with this version,
        # creates an empty one on first use)
        self.db  = Db()
        try:
            created = self.db.open_db(db_path, create_if_missing=True)
        except (DbError, OSError) as error:
            self.display_error(str(error))
            os._exit(0)
        if created:
            self.display_info(tr("Base de données initialisée.\n\nUne nouvelle base vide a été créée :\n{path}",
                                 path=os.path.normpath(db_path)))
        self.db.get_data()
        self.update_db_summary()
        self.update_table(self.db.data)

        # Instanciate map
        self.map = MapPlot(self.plt_map, self.config.path + "/ui/world_map.json",
                           ocean=theme.MAP_OCEAN, land=theme.MAP_LAND, border=theme.MAP_BORDER,
                           marker_color=theme.ACCENT, label_color=theme.MAP_LABEL,
                           ocean_label_color=theme.MAP_OCEAN_LABEL)
        self.map.position_changed = self.update_map_hint
        self.map.zone_selected = self.apply_map_zone

        # WoRMS name check (background lookups; worms_request = id of the one awaited)
        self.worms = class_worms.WormsLookup(self)
        self.worms.finished.connect(self.worms_result)
        self.worms_request = None

        # Instanciate images: main photo, and the optional second one shown beside it
        self.image = ImagePlot(self.plt_image, background=theme.PHOTO_BG)
        self.image2 = ImagePlot(self.plt_image2, background=theme.PHOTO_BG)

        # instanciate test
        self.test = testClass(self)

        # nothing selected yet: lock description section
        self.clear_fields()
        self.set_mode("VIEW")

        # enable callback
        self.connect_callbacks()

    #--------------------------------------------------
    #               GENERAL FUNCTIONS
    #--------------------------------------------------
    def debug(self):
        """
        Used only in DEBUG mode
        It's a callback to the DEBUG button
        """
        logger.info("DEBUG CALLBACK")
        self.test.my_test_function()

    def closeEvent(self, event):
        """
        Event raised when closing the window. Allows to gracefully close everything
        """
        if not self.confirm_leave_edit():
            event.ignore()
            return
        logger.info("Closing program")
        try:
            self.db.close()
        except:
            pass
        event.accept()
        os._exit(0)

    def display_error(self, message):
        """
        Display an error popup window
        """
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Critical)
        msg.setText(message)
        msg.setWindowTitle(tr("Erreur"))
        msg.exec_()

    def display_warning(self, message):
        """
        Display a warning popup window
        """
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Warning)
        msg.setText(message)
        msg.setWindowTitle(tr("Avertissement"))
        msg.exec_()

    def display_info(self, message):
        """
        Display an info popup window
        """
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Information)
        msg.setText(message)
        msg.setWindowTitle(tr("Information"))
        msg.exec_()

    def about(self):
        """
        Display tool information
        """
        msg = QMessageBox(self)
        msg.setIconPixmap(QtGui.QIcon(self.icon).pixmap(115, 115))
        msg.setTextFormat(Qt.RichText)
        msg.setText(f"<b>Spira V{self.VERSION_MAJOR}.{self.VERSION_MINOR}</b><br>© Y. RAMGULAM – 2026")
        # GPL v3, section 5(d): the legal notices of an interactive program
        source = SOURCE_URL.split("://")[1]
        msg.setInformativeText(
            tr("Spira est un logiciel libre, distribué sous la licence publique générale GNU, version 3.")
            + "<br>" + tr("Il est fourni SANS AUCUNE GARANTIE.") + "<br><br>"
            + tr("Code source :") + f' <a href="{SOURCE_URL}">{source}</a><br>'
            + tr("Licence :") + f' <a href="{LICENSE_URL}">GNU GPL v3</a><br>'
            + tr("Le texte de la licence est aussi dans le fichier LICENSE, dans le dossier de Spira."))
        # wide enough for the source code link on one line, in every language
        info = msg.findChild(QtWidgets.QLabel, "qt_msgbox_informativelabel")
        if info is not None:
            info.setMinimumWidth(info.fontMetrics().horizontalAdvance(tr("Code source :") + " " + source) + 12)
        msg.setWindowTitle(tr("À propos de Spira"))
        msg.exec_()

    def display_warning_delete(self):
        """
        Display a warning popup window
        """
        if self.coquille_selected and self.mode == "VIEW":
            msg = QMessageBox()
            msg.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
            msg.setDefaultButton(QMessageBox.Cancel)
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle(tr("Supprimer"))
            msg.setText(tr("Supprimer la fiche « {espece} » (variante {variante}) ?",
                           espece=self.desc_espece.text(), variante=self.desc_variante.text()))
            msg.setInformativeText(tr("Vous pourrez annuler la suppression pendant quelques secondes."))
            msg.button(QMessageBox.Ok).setText(tr("Supprimer"))
            msg.button(QMessageBox.Cancel).setText(tr("Annuler"))
            # compare the standard button, not its (locale dependent) text
            if msg.exec_() == QMessageBox.Ok:
                self.delete_entry()
            else:
                logger.info("Cancel delete request for entry with Id %s", self.selected_coquille_index)

    def sleep_ms(self, delay):
        """
        Sleep for <delay> ms
        """
        loop = QEventLoop()
        timer = QTimer()
        timer.setInterval(delay)
        timer.setSingleShot(True)
        timer.timeout.connect(loop.quit)
        timer.start()
        loop.exec()

    # fields the user can type in while editing (Variante is always computed by the app)
    EDITABLE_FIELDS = ("desc_famille", "desc_espece", "desc_auteur", "desc_localite", "desc_stockage",
                       "desc_taille", "desc_est_price", "desc_real_price", "desc_comment")

    # example shown in grey italic in an empty field while editing ({currency}: the prices' currency)
    FIELD_EXAMPLES = {
        "desc_famille":    "ex. Cypraeidae",
        "desc_espece":     "ex. Cypraea tigris",
        "desc_variante":   "Automatique",
        "desc_auteur":     "ex. Linnaeus, 1758",
        "desc_localite":   "ex. Philippines, Cebu, plage, 2 m de fond",
        "desc_stockage":   "ex. Boîte 3, tiroir 2",
        "desc_taille":     "ex. 65 mm",
        "desc_est_price":  "ex. 25 {currency}",
        "desc_real_price": "ex. 15 {currency}",
        "desc_comment":    "ex. Trouvée vivante, belles couleurs, petit défaut au bord",
    }

    def _set_fields_editable(self, editable):
        """
        Toggle the description fields; their look comes from the [readOnly] stylesheet rules.
        The examples of FIELD_EXAMPLES show in the empty fields only while editing: in a record
        being read they would look like its data.
        """
        self.btn_save.setEnabled(editable)
        for name, example in self.FIELD_EXAMPLES.items():
            getattr(self, name).setPlaceholderText(
                tr(example, currency=class_export.currency()) if editable else "")
        for name in self.EDITABLE_FIELDS:
            widget = getattr(self, name)
            widget.setReadOnly(not editable)
            theme.repolish(widget)
        self.desc_variante.setReadOnly(True)
        self.desc_variante.setProperty("locked", editable)
        theme.repolish(self.desc_variante)

    def lock_gui(self):
        """
        Deactivate gui sections
        """
        self._set_fields_editable(False)

    def unlock_gui(self):
        """
        Activate gui sections
        """
        self._set_fields_editable(True)

    def set_mode(self, mode):
        """
        Switch between VIEW, EDIT and CREATE and update every mode-dependent visual
        """
        self.mode = mode
        editing = mode in ("EDIT", "CREATE")
        self._set_fields_editable(editing)

        self.badge.setText(tr({"VIEW": "Lecture", "EDIT": "Édition", "CREATE": "Nouvelle"}[mode]))
        self.badge.setProperty("mode", "edit" if editing else "view")
        theme.repolish(self.badge)

        for frame in (self.frame, self.frame_2):
            frame.setProperty("editing", editing)
            theme.repolish(frame)
        self.btn_save.setVisible(editing)
        self.btn_cancel_edit.setVisible(editing)
        self.btn_check_name.setVisible(editing)
        if not editing:
            self.cancel_name_check()
        # map clicks place the pin while editing: no zone drawing then
        self.btn_map_zone.setEnabled(not editing)
        if editing and self.btn_map_zone.isChecked():
            self.btn_map_zone.setChecked(False)
        self.btn_print.setVisible(mode == "VIEW" and self.coquille_selected)
        self.action_print.setEnabled(mode == "VIEW" and self.coquille_selected)
        self.btn_editer.setEnabled(mode == "VIEW" and self.coquille_selected)
        self.btn_delete_entry.setEnabled(mode == "VIEW" and self.coquille_selected)
        # remember the form as it is now, to know later if the user changed something
        self.edit_snapshot = self.form_state() if editing else None

        if editing:
            self.lbl_footer_hint.setText(tr("Photo et carte : cliquez pour modifier."))
        elif self.coquille_selected:
            self.lbl_footer_hint.setText(tr("Cliquez sur Modifier pour éditer."))
        else:
            self.lbl_footer_hint.setText(tr("Sélectionnez un coquillage dans la collection."))
        self.update_map_hint(self.map.lon, self.map.lat)
        self.update_photo_placeholder()
        self.update_status()

    #--------------------------------------------------
    #               unsaved changes
    #--------------------------------------------------

    def form_state(self):
        """
        Everything the user can change while editing
        """
        return (self.desc_famille.text(), self.desc_espece.text(), self.desc_auteur.text(),
                self.desc_localite.toPlainText(), self.desc_stockage.text(), self.desc_taille.text(),
                self.desc_est_price.text(), self.desc_real_price.text(), self.desc_comment.toPlainText(),
                self.map.lon, self.map.lat)

    def has_unsaved_changes(self):
        """
        True if a field, a photo or the position changed since edit/create started
        """
        if self.mode not in ("EDIT", "CREATE") or self.edit_snapshot is None:
            return False
        return self.image_changed or self.image2_changed or self.form_state() != self.edit_snapshot

    def confirm_leave_edit(self):
        """
        Called before leaving EDIT/CREATE (other shell, new entry, closing).
        Asks what to do with unsaved changes. Returns True if the caller may continue.
        """
        if not self.has_unsaved_changes():
            return True
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Question)
        msg.setWindowTitle(tr("Modifications non enregistrées"))
        msg.setText(tr("Voulez-vous enregistrer les modifications de cette fiche ?"))
        msg.setStandardButtons(QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        msg.setDefaultButton(QMessageBox.Save)
        msg.button(QMessageBox.Save).setText(tr("Enregistrer"))
        msg.button(QMessageBox.Discard).setText(tr("Ne pas enregistrer"))
        msg.button(QMessageBox.Cancel).setText(tr("Continuer l'édition"))
        answer = msg.exec_()
        if answer == QMessageBox.Save:
            return self.save_entry()        # stays in edit mode if saving failed
        if answer == QMessageBox.Discard:
            logger.info("Unsaved changes discarded")
            return True
        return False

    def update_status(self, message=None, temporary=False):
        """
        Status bar: mode description, or a temporary confirmation message (4 s)
        """
        if temporary and message:
            self.status_dot.setProperty("status", "ok")
            self.status_text.setText(message)
            self.status_timer.start(4000)
        else:
            self.status_timer.stop()
            if self.mode == "EDIT":
                self.status_dot.setProperty("status", "edit")
                self.status_text.setText(tr("Mode édition — modifications non enregistrées"))
            elif self.mode == "CREATE":
                self.status_dot.setProperty("status", "edit")
                self.status_text.setText(tr("Nouvelle entrée — pas encore enregistrée"))
            else:
                self.status_dot.setProperty("status", "ok")
                self.status_text.setText(trn(len(self.db.data), "Prêt · {n} coquillage dans la base",
                                             "Prêt · {n} coquillages dans la base"))
        theme.repolish(self.status_dot)

    def update_map_hint(self, lon, lat):
        """
        Coordinates shown above the map (called by MapPlot when the position changes)
        """
        if not hasattr(self, "lbl_map_hint"):
            return
        editing = self.mode in ("EDIT", "CREATE")
        if self.map.has_position(lon, lat):
            coords = geo.format_lonlat(lon, lat)
            self.lbl_map_hint.setText(tr("Cliquez pour déplacer · {coords}", coords=coords) if editing else coords)
        else:
            self.lbl_map_hint.setText(tr("Cliquez sur la carte pour placer") if editing else tr("Position non définie"))

    def update_photo_placeholder(self):
        """
        Photo card: split view when there is a second photo, the button that adds /
        removes it (edit modes), and the text shown in the photo area when there is no image
        """
        editing = self.mode in ("EDIT", "CREATE")
        has_second = self.image2.raw_image is not None
        self.plt_image2.setVisible(has_second)
        # a second photo only comes with a first one
        self.btn_photo2.setVisible(editing and (has_second or self.image.raw_image is not None))
        if has_second:
            self.btn_photo2.setText(tr("Retirer la 2e"))
            self.btn_photo2.setIcon(theme.svg_icon("close", theme.INK, 14))
            self.btn_photo2.setToolTip(tr("Retirer la deuxième photo"))
        else:
            self.btn_photo2.setText(tr("2e photo"))
            self.btn_photo2.setIcon(theme.svg_icon("plus", theme.INK, 14))
            self.btn_photo2.setToolTip(tr("Ajouter une deuxième photo, affichée à côté de la première\n"
                                          "(par exemple l'autre face du coquillage)"))
        if editing:
            self.lbl_photo_hint.setText(tr("Cliquez sur une photo pour la remplacer") if has_second else tr("Cliquez pour remplacer"))
        else:
            self.lbl_photo_hint.setText(tr("Cliquez sur une photo pour l'agrandir") if has_second else tr("Cliquez pour agrandir"))
        self.lbl_photo_hint.setVisible(self.image.raw_image is not None)
        if self.image.raw_image is not None:
            self.lbl_photo_empty.hide()
            return
        if self.mode in ("EDIT", "CREATE"):
            self.lbl_photo_empty.setText(tr("Cliquez ici pour ajouter une photo"))
        elif self.coquille_selected:
            self.lbl_photo_empty.setText(tr("Pas de photo"))
        else:
            self.lbl_photo_empty.setText("")
        self.lbl_photo_empty.show()

    def update_description_header(self, data=None):
        """
        Card title: family (eyebrow), species (title) and variant of the displayed shell
        """
        self.lbl_title.setToolTip("")
        if data is not None:
            self.lbl_eyebrow.setText(self.as_text(data["Famille"]).upper())
            self.lbl_variant_hint.setText(tr("Variante {variante}", variante=self.as_text(data['Variante'])))
            self.set_title(self.as_text(data["Espece"]))
        else:
            self.title_full = None
            self.lbl_eyebrow.setText("")
            self.lbl_title.setText(tr("Nouvelle entrée") if self.mode == "CREATE" else tr("Aucune sélection"))
            self.lbl_title.setProperty("role", "titleEmpty")
            self.lbl_variant_hint.setText("")
            theme.repolish(self.lbl_title)

    def resizeEvent(self, event):
        """
        Re-fit the header and the species name when the window size changes
        """
        super().resizeEvent(event)
        self.fit_header(event.size().width())
        if getattr(self, "title_full", None):
            self.set_title(self.title_full)

    def fit_header(self, width):
        """
        Header narrower than its content (small screen, longer French menus): hide the
        least useful figures first - database version, then last update, then entries
        """
        layout = self.app_header.layout()
        optional = (self.header_version, self.header_update, self.header_entries)
        for widget in optional:
            widget.setVisible(True)
        for widget in optional:
            layout.invalidate()
            if layout.sizeHint().width() <= width:
                break
            widget.setVisible(False)

    def set_title(self, name):
        """
        Species name on one line: smaller font for a long name, "…" if still too long
        """
        self.title_full = name
        if not self.groupBox_2.isVisible():         # not laid out yet: nothing to fit
            self.lbl_title.setProperty("role", "title")
            theme.repolish(self.lbl_title)
            self.lbl_title.setText(name)
            return
        available = self.groupBox_2.width() - 48 - self.lbl_variant_hint.sizeHint().width() - self.badge.sizeHint().width() - 40
        for role in ("title", "titleLong"):
            self.lbl_title.setProperty("role", role)
            theme.repolish(self.lbl_title)
            metrics = self.lbl_title.fontMetrics()
            if metrics.horizontalAdvance(name) <= available:
                self.lbl_title.setText(name)
                return
        self.lbl_title.setText(metrics.elidedText(name, Qt.ElideRight, max(available, 60)))
        self.lbl_title.setToolTip(name)

    def connect_callbacks(self):
        """
        link callbacks with widgets
        """
        # menu bar
        self.actionAbout.triggered.connect(self.about)
        self.actionBackup_Database.triggered.connect(self.backup_db)
        # DB search
        self.search_famille.textChanged.connect(self.filter_db)
        self.search_espece.textChanged.connect(self.filter_db)
        self.table.cellClicked.connect(self.table_clicked)
        self.btn_editer.clicked.connect(self.edit_entry)
        self.btn_cancel_edit.clicked.connect(self.edit_entry)
        self.btn_save.clicked.connect(self.edit_entry)
        self.btn_backup.clicked.connect(self.backup_db)
        self.btn_print.clicked.connect(self.print_entry)
        self.action_print.triggered.connect(self.print_entry)
        self.action_export.triggered.connect(self.export_excel)
        self.action_stats.triggered.connect(self.open_stats)
        self.action_search.triggered.connect(self.open_advanced_search)
        self.action_catalogue.triggered.connect(self.print_catalogue)
        self.action_restore.triggered.connect(self.restore_backup)
        self.action_backups_folder.triggered.connect(self.open_backups_folder)
        self.btn_clear_search.clicked.connect(self.clear_advanced_search)
        self.btn_help.clicked.connect(self.open_manual)
        self.action_manual.triggered.connect(self.open_manual)
        self.btn_undo.clicked.connect(self.undo_delete)
        self.btn_check_name.clicked.connect(self.check_name)
        self.btn_map_zone.toggled.connect(self.toggle_zone_mode)
        self.btn_new_entry.clicked.connect(self.edit_entry)
        self.btn_delete_entry.clicked.connect(self.display_warning_delete)
        # images
        self.image_clicked = pg.SignalProxy(self.plt_image.scene().sigMouseClicked,
                                            rateLimit=50,
                                            slot=lambda event: self.imageClickEvent(event, 1))
        self.image2_clicked = pg.SignalProxy(self.plt_image2.scene().sigMouseClicked,
                                             rateLimit=50,
                                             slot=lambda event: self.imageClickEvent(event, 2))
        self.btn_photo2.clicked.connect(self.toggle_second_photo)
        self.map_clicked = pg.SignalProxy(self.plt_map.scene().sigMouseClicked,
                                            rateLimit=50,
                                            slot=self.mapClickEvent)

    def disconnect_callbacks(self):
        """
        unlink callbacks from widgets
        """
        # menu bar
        # nope
        # DB search
        self.search_famille.textChanged.disconnect(self.filter_db)
        self.search_espece.textChanged.disconnect(self.filter_db)

    #--------------------------------------------------
    #               SEARCH DATABASE
    #--------------------------------------------------

    def update_db_summary(self):
        """
        display db version and last update
        """
        major = self.db.version["Major"].values[0]
        minor = self.db.version["Minor"].values[0]
        update = self.db.summary["last_updated"].values[0]

        self.lbl_version.setText(f"{major}.{minor}")
        try:
            update = datetime.strptime(str(update), "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
        except ValueError:
            pass
        self.lbl_maj.setText(str(update))
        self.lbl_num_entries.setText(str(len(self.db.data)))

    def update_table(self, data):
        """
        update table content
        """
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        numrows = len(data)
        numcols = 3
        self.table.setRowCount(numrows)
        self.table.setColumnCount(numcols)
        italic = QtGui.QFont(self.table.font())
        italic.setItalic(True)     # species names are written in italics
        for index, (_, row) in enumerate(data.iterrows()):
            entry_id = int(row["Id"])
            famille  = QTableWidgetItem(str(row["Famille"]))
            espece   = QTableWidgetItem(str(row["Espece"]))
            espece.setFont(italic)
            variante = QTableWidgetItem()
            variante.setData(Qt.DisplayRole, int(row["Variante"]))   # numeric sort (2 < 10)
            # store the db Id in every cell so a click never depends on the displayed text
            for item in (famille, espece, variante):
                item.setData(Qt.UserRole, entry_id)
            self.table.setItem(index, 0, famille)
            self.table.setItem(index, 1, espece)
            self.table.setItem(index, 2, variante)
        self.table.setSortingEnabled(True)
        count = len(data)
        self.lbl_search_results.setText(trn(count, "{n} résultat", "{n} résultats"))
        # keep the displayed shell highlighted after a reload / filter
        if self.selected_coquille_index is not None:
            for r in range(self.table.rowCount()):
                if self.table.item(r, 0).data(Qt.UserRole) == self.selected_coquille_index:
                    self.table.selectRow(r)
                    break

    def filter_db(self):
        """
        filter db results based on search
        """
        data = self.db.data
        mask = (class_search.contains_mask(data["Famille"], self.search_famille.text())
                & class_search.contains_mask(data["Espece"], self.search_espece.text()))
        if self.advanced_criteria:
            mask &= class_search.filter_mask(data, self.advanced_criteria, self.db.ids_with_image())
        self.db.subset_data = data[mask].reset_index(drop=True)
        self.update_table(self.db.subset_data)
        self.update_search_banner()
        self.update_map_zone()

    def table_clicked(self, row, col):
        """
        table has been clicked
        """
        item = self.table.item(row, 0)
        if item is None or item.data(Qt.UserRole) is None:
            return
        # read the Id first: saving below reloads the table and changes the rows
        entry_id   = int(item.data(Qt.UserRole))
        if not self.confirm_leave_edit():
            self.reselect_current()
            return
        coquillage = self.db.get_entry(entry_id)
        if coquillage is None:
            logger.error("No entry with Id %s", entry_id)
            self.clear_selection()
            return

        logger.info("Displaying item: Famille: %s, Espece: %s, Variante: %s, Id %s",
                    coquillage["Famille"], coquillage["Espece"], coquillage["Variante"], entry_id)
        self.fill_decription_from_table(coquillage)
        self.set_mode("VIEW")

    def reselect_current(self):
        """
        Highlight the row of the displayed shell again (or nothing)
        """
        self.table.clearSelection()
        if self.selected_coquille_index is None:
            return
        for r in range(self.table.rowCount()):
            if self.table.item(r, 0).data(Qt.UserRole) == self.selected_coquille_index:
                self.table.selectRow(r)
                return

    def clear_selection(self):
        """
        Nothing selected anymore: empty the description so it cannot be edited/deleted
        """
        self.coquille_selected = False
        self.selected_coquille_index = None
        self.mode = "VIEW"
        self.clear_fields()
        self.table.clearSelection()
        self.set_mode("VIEW")

    def reload_db(self):
        """
        Reload data from the db and refresh the table (keeping the search filter)
        """
        self.db.get_data()
        self.update_db_summary()
        self.filter_db()

    def delete_entry(self):
        """
        delete the selected db entry
        """
        if not self.coquille_selected or self.selected_coquille_index is None:
            return
        logger.info("Deleting entry with Id %s", self.selected_coquille_index)
        # backup the db
        logger.info("Backing up db")
        self.db.backup_db(source = self.config.path + "/database/" + self.user_config["db"],
                          target = self.config.path + "/database/" + self.user_config["db"] + ".backup")
        try:
            snapshot = self.db.delete_entry(self.selected_coquille_index)
        except DbError as error:
            self.display_error(str(error))
            return
        finally:
            self.reload_db()
        # the deleted shell must not stay selected
        self.clear_selection()
        # offer to undo (only the last delete can be undone)
        self.last_deleted = snapshot
        self.btn_undo.show()
        self.undo_timer.start(UNDO_DELAY_MS)
        self.update_status(tr("Fiche « {espece} » supprimée", espece=snapshot['row']['Espece']), temporary=True)

    def undo_delete(self):
        """
        Put back the last deleted shell and display it
        """
        if self.last_deleted is None:
            return
        if not self.confirm_leave_edit():
            return
        try:
            restored_id = self.db.restore_entry(self.last_deleted)
        except DbError as error:
            self.display_error(str(error))
            return
        self.expire_undo()
        self.reload_db()
        self.show_entry(restored_id)
        self.set_mode("VIEW")
        self.reselect_current()
        self.update_status(tr("Fiche restaurée"), temporary=True)

    def expire_undo(self):
        """
        The undo of the last delete is no longer offered
        """
        self.undo_timer.stop()
        self.last_deleted = None
        self.btn_undo.hide()

    #--------------------------------------------------
    #              Description
    #--------------------------------------------------

    @staticmethod
    def as_text(value):
        """
        Convert a db value to text for a Qt field (NULL/NaN -> "")
        """
        if value is None:
            return ""
        try:
            if value != value:  # NaN
                return ""
        except TypeError:
            pass
        return str(value)

    @staticmethod
    def as_coord(value):
        """
        Convert a db coordinate to float (NULL/NaN/garbage -> None = not set)
        """
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
        return None if value != value else value

    def fill_decription_from_table(self, data):
        """
        Fill the description fields from a db row (pandas Series) and select it
        """
        # fill fields
        self.desc_famille.setText(self.as_text(data["Famille"]))
        self.desc_espece.setText(self.as_text(data["Espece"]))
        self.desc_variante.setText(self.as_text(data["Variante"]))
        self.desc_auteur.setText(self.as_text(data["Auteur"]))
        self.desc_localite.setText(self.as_text(data["Localite"]))
        self.desc_stockage.setText(self.as_text(data["Stockage"]))
        self.desc_taille.setText(self.as_text(data["Taille"]))
        self.desc_est_price.setText(self.as_text(data["Prix_est"]))
        self.desc_real_price.setText(self.as_text(data["Prix_rel"]))
        self.desc_comment.setText(self.as_text(data["Commentaire"]))
        # long values: show their beginning, not their end
        for field in (self.desc_famille, self.desc_espece, self.desc_variante, self.desc_auteur,
                      self.desc_stockage, self.desc_taille, self.desc_est_price, self.desc_real_price):
            field.setCursorPosition(0)

        # remember which shell is displayed (db Id, never a row position)
        self.selected_coquille_index = int(data["Id"])
        self.coquille_selected = True

        # load images
        image, image2 = self.db.get_images(self.selected_coquille_index)
        self.image.load_image(image)
        self.image2.load_image(image2)
        self.image_changed = False
        self.image2_changed = False
        self.update_photo_placeholder()

        # Update position
        self.map.update_position(lon=self.as_coord(data["lon"]), lat=self.as_coord(data["lat"]))
        self.update_description_header(data)

    def show_entry(self, entry_id):
        """
        Display the shell with the given db Id
        """
        coquillage = self.db.get_entry(entry_id)
        if coquillage is None:
            self.clear_selection()
        else:
            self.fill_decription_from_table(coquillage)

    def edit_entry(self):
        """
        edit an existing entry
        """
        sender = self.sender()
        name = str(sender.objectName())

        # Edit only applies to the displayed shell, never in the middle of a creation
        if name == "btn_editer" and self.coquille_selected and self.mode == "VIEW":
            self.set_mode("EDIT")
            logger.info("Entering mode %s for Id %s", self.mode, self.selected_coquille_index)

        if name == "btn_new_entry":
            if not self.confirm_leave_edit():
                return
            # the previously displayed shell is no longer the target of Edit/Delete
            self.coquille_selected = False
            self.selected_coquille_index = None
            self.table.clearSelection()
            self.mode = "CREATE"
            self.clear_fields()
            self.set_mode("CREATE")
            self.desc_famille.setFocus()
            logger.info("Entering mode %s", self.mode)

        if name == "btn_cancel_edit":
            self.cancel_edit()

        if name == "btn_save":
            self.save_entry()

    def cancel_edit(self):
        """
        Leave EDIT/CREATE without saving: restore the displayed shell from the db
        """
        logger.info("Cancel %s", self.mode)
        if self.mode == "EDIT" and self.selected_coquille_index is not None:
            self.show_entry(self.selected_coquille_index)   # reverts fields, image and position
            self.set_mode("VIEW")
        else:
            self.clear_selection()

    def save_entry(self):
        """
        Save the description fields (EDIT or CREATE mode).
        Returns True if the entry was saved.
        """
        data = {
            "Famille"   : self.desc_famille.text().strip(),
            "Espece"    : self.desc_espece.text().strip(),
            "Id"        : self.selected_coquille_index,
            "Auteur"    : self.desc_auteur.text(),
            "Localite"  : self.desc_localite.toPlainText(),
            "Stockage"  : self.desc_stockage.text(),
            "Taille"    : self.desc_taille.text(),
            "Commentaire": self.desc_comment.toPlainText(),
            "Prix_est"  : self.desc_est_price.text(),
            "Prix_rel"  : self.desc_real_price.text(),
            "lon"       : self.map.lon,
            "lat"       : self.map.lat
        }

        # validation
        if data["Famille"] == "" or data["Espece"] == "":
            self.display_warning(tr("La famille et l'espèce sont obligatoires."))
            return False
        if self.mode == "CREATE" and self.image.raw_image is None:
            self.display_warning(tr("Ajoutez une photo (cliquez sur la zone de la photo)."))
            return False
        if self.mode == "EDIT" and self.selected_coquille_index is None:
            self.display_error(tr("Aucune fiche sélectionnée."))
            return False

        try:
            if self.mode == "EDIT":
                logger.info("Saving modified entry Id %s", self.selected_coquille_index)
                image = self.image.raw_image if self.image_changed else None
                image2 = self.image2.raw_image if self.image2_changed else KEEP
                self.db.update_coquillage(data, image=image, image2=image2)
                saved_id = self.selected_coquille_index
            elif self.mode == "CREATE":
                logger.info("Saving new entry")
                saved_id = self.db.add_entry(data, self.image.raw_image, self.image2.raw_image)
            else:
                return False
        except DbError as error:
            # nothing was written: stay in edit mode so the user can retry
            self.display_error(str(error))
            return False

        # reload db and display the saved shell (variant may have changed)
        self.mode = "VIEW"
        self.reload_db()
        self.show_entry(saved_id)
        self.set_mode("VIEW")
        self.update_status(tr("Fiche enregistrée"), temporary=True)
        self.display_info(tr("Fiche enregistrée"))
        return True

    def clear_fields(self):
        """
        Clear all fields for a new entry
        """
        self.desc_famille.clear()
        self.desc_espece.clear()
        self.desc_auteur.clear()
        self.desc_variante.clear()
        self.desc_localite.clear()
        self.desc_comment.clear()
        self.desc_real_price.clear()
        self.desc_est_price.clear()
        self.desc_stockage.clear()
        self.desc_taille.clear()
        self.image.clear_image()
        self.image2.clear_image()
        self.image_changed = False
        self.image2_changed = False
        self.update_photo_placeholder()
        self.map.update_position(None, None)
        self.update_description_header(None)

    #--------------------------------------------------
    #              Images
    #--------------------------------------------------

    def imageClickEvent(self, event, slot=1):
        """
        photo clicked (slot 1: main photo, 2: second photo):
        enlarged in VIEW mode, replaced by another file while editing
        """
        if event[0].button() != Qt.LeftButton or event[0].double():
            return
        plot = self.image if slot == 1 else self.image2
        if self.mode == "VIEW":
            # enlarge the photo
            if plot.raw_image is not None:
                caption = tr("{famille} · {espece} · variante {variante}", famille=self.desc_famille.text(),
                             espece=self.desc_espece.text(), variante=self.desc_variante.text())
                # both photos in the viewer (arrows go from one to the other), starting with the clicked one
                photos = [self.image.raw_image, self.image2.raw_image]
                index = sum(1 for photo in photos[:slot - 1] if photo is not None)
                self.photo_viewer = PhotoViewer(photos, caption, self, index=index)
                self.photo_viewer.exec_()
            return
        if self.mode in ("EDIT", "CREATE"):
            self.choose_photo(slot)

    def choose_photo(self, slot):
        """
        Pick an image file for photo `slot` (1 or 2), each one replaced on its own.
        Returns True if a new photo was loaded.
        """
        filename = QtWidgets.QFileDialog.getOpenFileName(self,
                                                         tr("Choisir une photo"),
                                                         self.config.path,
                                                         tr("Images") + " (*.JPG; *.PNG; *.BMP; *.jpg; *.png; *.bmp)")[0]
        if filename == "":
            return False
        logger.info("Opening Image %s for photo %s", filename, slot)
        with open(filename, 'rb') as f:
            raw_image = f.read()
        plot = self.image if slot == 1 else self.image2
        previous = plot.raw_image
        if plot.load_image(raw_image):
            if slot == 1:
                self.image_changed = True
            else:
                self.image2_changed = True
            loaded = True
        else:
            self.display_error(tr("Impossible d'ouvrir l'image {filename}", filename=filename))
            plot.load_image(previous)       # keep the photo that was there
            loaded = False
        self.update_photo_placeholder()
        return loaded

    def toggle_second_photo(self):
        """
        "2e photo" button (edit modes): add a second photo, or remove the one there is
        """
        if self.mode not in ("EDIT", "CREATE"):
            return
        if self.image2.raw_image is None:
            self.choose_photo(2)
        else:
            self.image2.clear_image()
            self.image2_changed = True
            self.update_photo_placeholder()

    def mapClickEvent(self, event):
        """
        map clicked: double-click shows the whole map again, a click places the pin (edit modes)
        """
        if event[0].button() == Qt.LeftButton and event[0].double():
            self.map.reset_view()
            return
        if self.mode in ("EDIT", "CREATE") and event[0].button() == Qt.LeftButton:
            # get cursor position
            pos = event[0].scenePos()
            mouse_point = self.plt_map.getViewBox().mapSceneToView(pos)
            position = self.map.view_to_lonlat(mouse_point.x(), mouse_point.y())
            if position is not None:
                self.map.update_position(*position)
                logger.info("setting position to lon %s, lat %s", *position)

    #--------------------------------------------------
    #             WoRMS name check
    #--------------------------------------------------

    def check_name(self):
        """
        Vérifier le nom: look the family / species up in WoRMS, in the background
        """
        if self.mode not in ("EDIT", "CREATE") or self.worms_request is not None:
            return
        espece = self.desc_espece.text().strip()
        if not espece:
            self.show_name_message(tr("Écrivez d'abord le nom de l'espèce, puis cliquez sur « Vérifier le nom »."))
            return
        self.worms_request = self.worms.start(self.desc_famille.text(), espece)
        self.btn_check_name.setEnabled(False)
        self.btn_check_name.setText(tr("Recherche…"))
        logger.info("WoRMS lookup %s: %s / %s", self.worms_request, self.desc_famille.text(), espece)

    def cancel_name_check(self):
        """
        Forget the awaited lookup (its result will be ignored)
        """
        self.worms_request = None
        self.btn_check_name.setEnabled(True)
        self.btn_check_name.setText(tr("Vérifier le nom"))

    def worms_result(self, request_id, result):
        """
        Answer of WoRMS (GUI thread): propose the changes
        """
        if request_id != self.worms_request:            # cancelled, or another fiche meanwhile
            return
        self.cancel_name_check()
        if self.mode not in ("EDIT", "CREATE"):
            return
        if result.error:
            self.show_name_message(result.error, QMessageBox.Warning)
            return
        if not result.candidates:
            hint = ("" if result.with_genus or len(result.espece.split()) > 1 else
                    tr("\n\nAstuce : écrivez aussi le genre (par exemple « Cypraea tigris ») : "
                       "WoRMS pourra alors corriger l'orthographe."))
            family = tr(" dans la famille {famille}", famille=result.famille) if result.famille else ""
            self.show_name_message(tr("WoRMS ne connaît pas l'espèce « {espece} »{family}.{hint}",
                                      espece=result.espece, family=family, hint=hint))
            return
        current = {"Famille": self.desc_famille.text(), "Espece": self.desc_espece.text(),
                   "Auteur": self.desc_auteur.text()}
        dialog = class_worms.WormsDialog(result, current, self)
        self.worms_dialog = dialog
        if dialog.exec_() != QtWidgets.QDialog.Accepted:
            return
        changes = dialog.changes()
        fields = {"Famille": self.desc_famille, "Espece": self.desc_espece, "Auteur": self.desc_auteur}
        for key, value in changes.items():
            fields[key].setText(value)
        if changes:
            logger.info("WoRMS changes applied: %s", changes)
            self.update_status(tr("Fiche mise à jour d'après WoRMS : pensez à enregistrer"), temporary=True)

    def show_name_message(self, text, icon=QMessageBox.Information):
        msg = QMessageBox(self)
        msg.setIcon(icon)
        msg.setWindowTitle(tr("Vérifier le nom"))
        msg.setText(text)
        msg.exec_()

    #--------------------------------------------------
    #             backup db
    #--------------------------------------------------

    def backup_db(self):
        """
        Backup the db
        """
        # open dialog
        filename = QtWidgets.QFileDialog.getSaveFileName(self,
                                                        tr("Sauvegarder la base"),
                                                        self.config.path + "/database/",
                                                        tr("Base Spira") + " (*.db)")[0]
        if filename != "":
            self.db.backup_db(source = self.config.path + "/database/" + self.user_config["db"],
                              target = filename)
            self.update_status(tr("Base sauvegardée"), temporary=True)

    #--------------------------------------------------
    #             print / export
    #--------------------------------------------------

    def add_menu_actions(self):
        """
        Fichier menu: print sheet, print catalogue, export to Excel, then the existing backup action
        """
        self.action_print = QtWidgets.QAction(theme.svg_icon("print", theme.INK), tr("Imprimer la fiche…"), self)
        self.action_print.setShortcut(QtGui.QKeySequence.Print)
        self.action_catalogue = QtWidgets.QAction(theme.svg_icon("book", theme.INK), tr("Imprimer le catalogue…"), self)
        self.action_export = QtWidgets.QAction(theme.svg_icon("table", theme.INK), tr("Exporter la collection vers Excel…"), self)
        self.actionBackup_Database.setIcon(theme.svg_icon("download", theme.INK))
        self.menuFile.insertAction(self.actionBackup_Database, self.action_print)
        self.menuFile.insertAction(self.actionBackup_Database, self.action_catalogue)
        self.menuFile.insertAction(self.actionBackup_Database, self.action_export)
        self.menuFile.insertSeparator(self.actionBackup_Database)

        # Outils menu, between Fichier and À propos
        self.menuTools = QtWidgets.QMenu(tr("Outils"), self.menubar)
        self.menubar.insertMenu(self.menuAbout.menuAction(), self.menuTools)
        self.action_stats = QtWidgets.QAction(theme.svg_icon("chart", theme.INK), tr("Statistiques…"), self)
        self.action_search = QtWidgets.QAction(theme.svg_icon("search", theme.INK), tr("Recherche avancée…"), self)
        self.action_search.setShortcut(QtGui.QKeySequence.Find)
        self.action_restore =QtWidgets.QAction(theme.svg_icon("restore", theme.INK), tr("Restaurer une sauvegarde…"), self)
        self.action_backups_folder = QtWidgets.QAction(theme.svg_icon("folder", theme.INK), tr("Ouvrir le dossier des sauvegardes"), self)
        self.menuTools.addAction(self.action_stats)
        self.menuTools.addAction(self.action_search)
        self.menuTools.addSeparator()
        self.menuTools.addAction(self.action_restore)
        self.menuTools.addAction(self.action_backups_folder)

        # À propos menu: user manual (F1), also behind the Aide button of the header
        self.action_manual = QtWidgets.QAction(theme.svg_icon("help", theme.INK), tr("Manuel d'utilisation"), self)
        self.action_manual.setShortcut(QtGui.QKeySequence.HelpContents)
        self.menuAbout.insertAction(self.actionAbout, self.action_manual)
        self.addAction(self.action_manual)          # F1 works anywhere in the window

        # Paramètres menu, between Outils and À propos: Langue > English / Français
        self.menuSettings = QtWidgets.QMenu(tr("Paramètres"), self.menubar)
        self.menubar.insertMenu(self.menuAbout.menuAction(), self.menuSettings)
        self.menuLanguage = self.menuSettings.addMenu(theme.svg_icon("language", theme.INK), tr("Langue"))
        self.language_group = QtWidgets.QActionGroup(self)
        self.language_group.setExclusive(True)
        self.language_actions = {}
        for code, name in i18n.LANGUAGES.items():       # each language under its own name
            action = QtWidgets.QAction(name, self, checkable=True)
            action.setChecked(code == self.user_config.get("language", i18n.DEFAULT_LANGUAGE))
            action.triggered.connect(lambda checked, code=code: self.change_language(code))
            self.language_group.addAction(action)
            self.menuLanguage.addAction(action)
            self.language_actions[code] = action

        # Paramètres > Thème > Système / Clair / Sombre
        self.menuTheme = self.menuSettings.addMenu(theme.svg_icon("theme", theme.INK), tr("Thème"))
        self.theme_group = QtWidgets.QActionGroup(self)
        self.theme_group.setExclusive(True)
        self.theme_actions = {}
        current = self.user_config.get("theme", theme.DEFAULT_THEME)
        if current not in theme.THEMES:
            current = theme.DEFAULT_THEME
        for code, name in zip(theme.THEMES, ("Système", "Clair", "Sombre")):
            action = QtWidgets.QAction(tr(name), self, checkable=True)
            action.setChecked(code == current)
            action.triggered.connect(lambda checked, code=code: self.change_theme(code))
            self.theme_group.addAction(action)
            self.menuTheme.addAction(action)
            self.theme_actions[code] = action

        # Paramètres > Devise > € / £ / $ / CHF / Autre… (any text, asked for)
        self.menuCurrency = self.menuSettings.addMenu(theme.svg_icon("currency", theme.INK), tr("Devise"))
        self.currency_group = QtWidgets.QActionGroup(self)
        self.currency_group.setExclusive(True)
        self.currency_actions = {}
        for symbol, name in (("€", "Euro (€)"), ("£", "Livre sterling (£)"),
                             ("$", "Dollar ($)"), ("CHF", "Franc suisse (CHF)")):
            action = QtWidgets.QAction(tr(name), self, checkable=True)
            action.triggered.connect(lambda checked, symbol=symbol: self.change_currency(symbol))
            self.currency_group.addAction(action)
            self.menuCurrency.addAction(action)
            self.currency_actions[symbol] = action
        self.menuCurrency.addSeparator()
        self.action_currency_other = QtWidgets.QAction(tr("Autre…"), self, checkable=True)
        self.action_currency_other.triggered.connect(self.ask_currency)
        self.currency_group.addAction(self.action_currency_other)
        self.menuCurrency.addAction(self.action_currency_other)
        self.check_currency()

    #--------------------------------------------------
    #             Paramètres: language
    #--------------------------------------------------

    def change_language(self, code):
        """
        Paramètres > Langue: save the language in config.json; it applies at the next start,
        so offer to restart now. The question is asked in the chosen language.
        """
        if code == self.user_config.get("language", i18n.DEFAULT_LANGUAGE):
            return
        self.user_config["language"] = code
        try:
            self.config.save_config(self.config_file, self.config_data)
        except OSError as error:
            logger.exception("Cannot save the language in %s", self.config_file)
            self.display_error(str(error))
            return
        logger.info("Language set to %s in config", code)
        if code == i18n.language():             # back to the language already shown
            return
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Question)
        msg.setWindowTitle(i18n.tr_for(code, "Langue"))
        msg.setText(i18n.tr_for(code, "Spira doit redémarrer pour changer de langue. Redémarrer maintenant ?"))
        msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        msg.setDefaultButton(QMessageBox.Yes)
        msg.button(QMessageBox.Yes).setText(i18n.tr_for(code, "Redémarrer maintenant"))
        msg.button(QMessageBox.No).setText(i18n.tr_for(code, "Plus tard"))
        if msg.exec_() == QMessageBox.Yes and self.confirm_leave_edit():
            self.restart()
        else:
            self.update_status(i18n.tr_for(code, "La langue sera changée au prochain démarrage de Spira"), temporary=True)

    #--------------------------------------------------
    #             Paramètres: theme
    #--------------------------------------------------

    def change_theme(self, code):
        """
        Paramètres > Thème: save the theme in config.json (remembered for the next starts);
        it applies at start-up, so offer to restart now when the colours would change
        """
        if code == self.user_config.get("theme", theme.DEFAULT_THEME):
            return
        self.user_config["theme"] = code
        try:
            self.config.save_config(self.config_file, self.config_data)
        except OSError as error:
            logger.exception("Cannot save the theme in %s", self.config_file)
            self.display_error(str(error))
            return
        logger.info("Theme set to %s in config", code)
        if theme.resolve_theme(code) == self.applied_theme:     # same colours (e.g. System = Clair)
            return
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Question)
        msg.setWindowTitle(tr("Thème"))
        msg.setText(tr("Spira doit redémarrer pour changer de thème. Redémarrer maintenant ?"))
        msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        msg.setDefaultButton(QMessageBox.Yes)
        msg.button(QMessageBox.Yes).setText(tr("Redémarrer maintenant"))
        msg.button(QMessageBox.No).setText(tr("Plus tard"))
        if msg.exec_() == QMessageBox.Yes and self.confirm_leave_edit():
            self.restart(tr("Spira n'a pas pu redémarrer. Relancez-le pour changer de thème."))
        else:
            self.update_status(tr("Le thème sera changé au prochain démarrage de Spira"), temporary=True)

    #--------------------------------------------------
    #             Paramètres: currency
    #--------------------------------------------------

    def check_currency(self):
        """
        Tick the Devise entry of the current currency: one of the list ("EUR" ticks Euro),
        else Autre, which then shows it
        """
        current = class_export.currency()
        symbol = class_export.currency_symbol(current)
        if symbol in self.currency_actions:
            self.currency_actions[symbol].setChecked(True)
            self.action_currency_other.setText(tr("Autre…"))
        else:
            self.action_currency_other.setChecked(True)
            self.action_currency_other.setText(tr("Autre ({currency})…", currency=current))

    def change_currency(self, text):
        """
        Paramètres > Devise: use the currency `text` for the prices from now on (no restart:
        the price fields are read again each time) and save it in config.json
        """
        if text == class_export.currency():
            self.check_currency()
            return
        self.user_config["currency"] = text
        try:
            self.config.save_config(self.config_file, self.config_data)
        except OSError as error:
            logger.exception("Cannot save the currency in %s", self.config_file)
            self.display_error(str(error))
        class_export.set_currency(text)
        self.check_currency()
        logger.info("Currency set to %s in config", text)
        self.update_status(tr("Devise des prix : {currency}", currency=class_export.currency()), temporary=True)

    def ask_currency(self):
        """
        Paramètres > Devise > Autre…: any symbol or code ("¥", "JPY"...)
        """
        current = class_export.currency()
        text, ok = QtWidgets.QInputDialog.getText(
            self, tr("Devise"), tr("Symbole ou code de la devise des prix (ex. ¥, JPY) :"),
            QtWidgets.QLineEdit.Normal, "" if class_export.currency_symbol(current) else current)
        if ok and text.strip():
            self.change_currency(text.strip())
        else:
            self.check_currency()       # cancelled: tick the current currency again

    def restart(self, failure_message=None):
        """
        Start a new Spira (same program and arguments) and quit this one
        """
        logger.info("Restarting")
        self.db.close()                         # the new instance backs up and opens the db
        if getattr(sys, "frozen", False):       # Spira.exe
            program, arguments = sys.executable, sys.argv[1:]
        else:                                   # python spira.py
            program, arguments = sys.executable, [os.path.abspath(sys.argv[0])] + sys.argv[1:]
        started = QtCore.QProcess.startDetached(program, arguments, os.getcwd())
        if isinstance(started, tuple):          # PyQt5 gives (ok, pid) for this overload
            started = started[0]
        if not started:
            logger.error("Could not start %s %s", program, arguments)
            self.db.open_db(self.db.path)
            self.display_error(failure_message or tr("Spira n'a pas pu redémarrer. Relancez-le pour changer de langue."))
            return
        os._exit(0)

    def open_stats(self):
        """
        Outils > Statistiques: overview of the whole collection
        """
        stats = class_stats.compute_stats(self.db.data.to_dict("records"), self.db.ids_with_image())
        self.stats_dialog = class_stats.StatsDialog(stats, self.config.path + "/ui/world_map.json", self)
        self.stats_dialog.family_selected.connect(self.show_family)
        self.stats_dialog.missing_selected.connect(self.show_missing)
        self.stats_dialog.entry_selected.connect(lambda entry_id: self.open_entry_popup(entry_id, self.stats_dialog))
        self.pending_entry = None
        self.stats_dialog.exec_()
        # windows are closed one after the other (pop-up, then statistics) before the shell
        # is shown: closing a window under an open pop-up sent Windows to another application
        if self.pending_entry is not None:
            entry_id, self.pending_entry = self.pending_entry, None
            self.show_entry_from_stats(entry_id)
        self.bring_to_front()

    def bring_to_front(self):
        """
        Make sure Spira is the active window again after closing dialogs
        """
        self.raise_()
        self.activateWindow()

    def open_entry_popup(self, entry_id, over):
        """
        Fiche of one shell in a pop-up window over `over` (the statistics window)
        """
        row = self.db.get_entry(entry_id)
        if row is None:
            return
        image, image2 = self.db.get_images(entry_id)
        popup = class_entry_popup.EntryPopup(row, image, over, raw_image2=image2)
        self.entry_popup = popup
        requested = []
        popup.show_in_collection.connect(requested.append)
        popup.exec_()                           # the pop-up is closed when exec_ returns
        if requested:
            self.pending_entry = requested[0]
            over.accept()                       # then close the statistics (open_stats shows the shell)

    def show_family(self, famille):
        """
        Filter the collection on one family (from the statistics window)
        """
        self.advanced_criteria = {}
        self.filter_origin = None
        self.search_espece.clear()
        self.search_famille.setText(famille)
        self.update_status(tr("Collection filtrée sur la famille {famille}", famille=famille), temporary=True)

    def show_entry_from_stats(self, entry_id):
        """
        Display one shell (from the statistics window)
        """
        if not self.confirm_leave_edit():
            return
        self.advanced_criteria = {}
        self.filter_origin = None
        self.search_famille.clear()
        self.search_espece.clear()
        self.filter_db()
        self.show_entry(entry_id)
        self.set_mode("VIEW")
        self.reselect_current()

    #--------------------------------------------------
    #             Outils: advanced search
    #--------------------------------------------------

    def open_advanced_search(self):
        """
        Outils > Recherche avancée: one input per field, applied to the list
        """
        dialog = class_search.AdvancedSearchDialog(self.db.data, self.db.ids_with_image(), self.advanced_criteria, self)
        self.search_dialog = dialog
        if dialog.exec_() != QtWidgets.QDialog.Accepted:
            return
        criteria = dialog.criteria()
        for key in ("missing", "zone"):                 # filters with no input in the dialog: kept
            if key in self.advanced_criteria:
                criteria[key] = self.advanced_criteria[key]
        self.advanced_criteria = criteria
        self.filter_origin = "search" if set(criteria) - {"zone"} else ("zone" if criteria else None)
        self.filter_db()
        if self.advanced_criteria:
            self.update_status(trn(len(self.db.subset_data), "Recherche avancée : {n} résultat",
                                   "Recherche avancée : {n} résultats"), temporary=True)

    def clear_advanced_search(self):
        self.advanced_criteria = {}
        self.filter_origin = None
        self.filter_db()
        self.update_status(tr("Recherche effacée : toute la collection est affichée"), temporary=True)

    def show_missing(self, key):
        """
        Statistiques > Fiches à compléter: list the shells where `key` is not filled in,
        so they can be completed one by one (each completed shell leaves the list)
        """
        if not self.confirm_leave_edit():
            return
        if key == "photo":
            self.advanced_criteria = {"photo": "Sans"}
        elif key == "position":
            self.advanced_criteria = {"position": "Sans"}
        else:
            self.advanced_criteria = {"missing": key}
        self.filter_origin = "completeness"
        for search in (self.search_famille, self.search_espece):
            search.blockSignals(True)
            search.clear()
            search.blockSignals(False)
        self.filter_db()
        count = len(self.db.subset_data)
        if count:
            self.table.selectRow(0)
            self.table_clicked(0, 0)        # first shell ready for "Modifier"
        self.update_status(trn(count, "{n} fiche à compléter", "{n} fiches à compléter"), temporary=True)

    def update_search_banner(self):
        """
        Banner in the collection card while an advanced search (or a "fiches à compléter" list) is active
        """
        if not hasattr(self, "search_banner"):
            return
        if not self.advanced_criteria:
            self.search_banner.hide()
            return
        description = class_search.describe(self.advanced_criteria)
        if self.filter_origin == "completeness":
            count = len(self.db.subset_data)
            if count:
                self.search_banner_text.setText(tr("Fiches à compléter : {description} ({count}). "
                                                   "Choisissez une fiche, puis cliquez sur Modifier.",
                                                   description=description, count=count))
            else:
                self.search_banner_text.setText(tr("Bravo ! Il n'y a plus de fiche {description}.",
                                                   description=description))
        elif self.filter_origin == "zone":
            count = len(self.db.subset_data)
            self.search_banner_text.setText(trn(count, "Carte : {n} coquillage dans la {description}",
                                                "Carte : {n} coquillages dans la {description}",
                                                description=description))
        else:
            self.search_banner_text.setText(tr("Recherche avancée : {description}", description=description))
        self.search_banner.show()

    #--------------------------------------------------
    #             map zone
    #--------------------------------------------------

    def toggle_zone_mode(self, checked):
        """
        Zone button of the map: the next drag on the map draws the zone
        """
        self.map.enable_zone_selection(checked)
        if checked:
            self.update_status(tr("Tracez un rectangle sur la carte (cliquez, glissez, relâchez)"), temporary=True)

    def apply_map_zone(self, bounds):
        """
        A zone was drawn on the map: list the shells placed inside it
        """
        self.btn_map_zone.blockSignals(True)
        self.btn_map_zone.setChecked(False)
        self.btn_map_zone.blockSignals(False)
        if self.filter_origin == "completeness":        # leave the "fiches à compléter" list
            self.advanced_criteria = {}
        self.advanced_criteria = dict(self.advanced_criteria, zone=bounds)
        self.filter_origin = "search" if set(self.advanced_criteria) - {"zone"} else "zone"
        logger.info("Map zone %s", bounds)
        self.filter_db()
        count = len(self.db.subset_data)
        self.update_status(trn(count, "{n} coquillage dans la zone", "{n} coquillages dans la zone"), temporary=True)

    def update_map_zone(self):
        """
        Zone rectangle and a dot per listed shell on the map while a zone filters the list
        """
        zone = self.advanced_criteria.get("zone")
        self.map.show_zone(zone)
        positions = []
        if zone:
            positions = [(float(r["lon"]), float(r["lat"])) for r in self.db.subset_data.to_dict("records")
                         if geo.is_valid(r.get("lon"), r.get("lat"))]
        self.map.set_points(positions)

    def list_is_filtered(self):
        return bool(self.advanced_criteria or self.search_famille.text() or self.search_espece.text())

    def filter_note(self):
        """
        Text describing the current list filters (for the printed catalogue)
        """
        parts = []
        if self.search_famille.text():
            parts.append(tr("famille « {text}… »", text=self.search_famille.text()))
        if self.search_espece.text():
            parts.append(tr("espèce « {text}… »", text=self.search_espece.text()))
        if self.advanced_criteria:
            parts.append(class_search.describe(self.advanced_criteria))
        return " · ".join(parts)

    #--------------------------------------------------
    #             Outils: catalogue
    #--------------------------------------------------

    def print_catalogue(self):
        """
        Outils > Imprimer le catalogue: the whole collection (or the listed shells) with photos
        """
        rows, note = self.db.data, ""
        if self.list_is_filtered() and len(self.db.subset_data) != len(self.db.data):
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Question)
            msg.setWindowTitle(tr("Imprimer le catalogue"))
            msg.setText(tr("La liste affiche une sélection. Que voulez-vous imprimer ?"))
            msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            msg.button(QMessageBox.Yes).setText(tr("Toute la collection ({count})", count=len(self.db.data)))
            msg.button(QMessageBox.No).setText(tr("La liste affichée ({count})", count=len(self.db.subset_data)))
            msg.button(QMessageBox.Cancel).setText(tr("Annuler"))
            answer = msg.exec_()
            if answer == QMessageBox.Cancel:
                return
            if answer == QMessageBox.No:
                rows, note = self.db.subset_data, self.filter_note()
        rows = rows.sort_values(by=["Famille", "Espece", "Variante"]).to_dict("records")
        if not rows:
            self.display_info(tr("La collection est vide : rien à imprimer."))
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            thumbnails = {int(r["Id"]): class_print.make_thumbnail(self.db.get_image(int(r["Id"]))) for r in rows}
            document = class_print.build_catalogue(rows, thumbnails, note)
        finally:
            QApplication.restoreOverrideCursor()
        self.catalogue_document = document
        class_print.print_preview(document, self)

    #--------------------------------------------------
    #             Outils: backups
    #--------------------------------------------------

    def open_manual(self):
        """
        Aide (F1): open the user manual of the interface language in the web browser
        (ui/manual/manual_en.html or manuel.html); the other language's if it is missing
        """
        folder = os.path.join(self.config.path, "ui", "manual")
        names = [i18n.MANUALS[i18n.language()]] + [name for name in i18n.MANUALS.values()
                                                   if name != i18n.MANUALS[i18n.language()]]
        path = next((os.path.join(folder, name) for name in names if os.path.isfile(os.path.join(folder, name))), None)
        if path is None:
            self.display_error(tr("Le manuel d'utilisation est introuvable."))
            return
        QtGui.QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        self.update_status(tr("Manuel ouvert dans le navigateur"), temporary=True)

    def open_backups_folder(self):
        """
        Show the automatic backups in the Windows file explorer
        """
        folder = class_backup.backups_folder(self.db.path)
        os.makedirs(folder, exist_ok=True)
        QtGui.QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def restore_backup(self):
        """
        Outils > Restaurer une sauvegarde. The current collection is saved first,
        so a restore can itself be undone.
        """
        if not self.confirm_leave_edit():
            return
        dialog = class_backup.RestoreDialog(class_backup.list_backups(self.db.path), len(self.db.data), self)
        self.restore_dialog = dialog
        if dialog.exec_() != QtWidgets.QDialog.Accepted or not dialog.chosen_path:
            return
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Warning)
        msg.setWindowTitle(tr("Restaurer une sauvegarde"))
        msg.setText(tr("Remplacer la collection actuelle ({current} coquillages) "
                       "par cette sauvegarde ({chosen} coquillages) ?",
                       current=len(self.db.data), chosen=dialog.chosen_count))
        msg.setInformativeText(tr("La collection actuelle sera d'abord sauvegardée : vous pourrez la retrouver "
                                  "dans Outils > Restaurer une sauvegarde."))
        msg.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
        msg.setDefaultButton(QMessageBox.Cancel)
        msg.button(QMessageBox.Ok).setText(tr("Restaurer"))
        msg.button(QMessageBox.Cancel).setText(tr("Annuler"))
        if msg.exec_() != QMessageBox.Ok:
            return

        db_path = self.db.path
        safety = class_backup.safety_copy_path(db_path)
        try:
            os.makedirs(os.path.dirname(safety), exist_ok=True)
            self.db.close()
            shutil.copy2(db_path, safety)
            shutil.copy2(dialog.chosen_path, db_path)
            self.db.open_db(db_path)            # upgrades an older backup if needed
        except (OSError, DbError) as error:
            logger.exception("Restore failed")
            # put the collection back as it was
            try:
                if os.path.exists(safety):
                    shutil.copy2(safety, db_path)
                self.db.open_db(db_path)
            except (OSError, DbError):
                logger.exception("Could not reopen the collection after a failed restore")
            self.display_error(tr("La restauration a échoué :\n{error}", error=error))
            return
        logger.info("Restored %s (current collection saved as %s)", dialog.chosen_path, safety)
        self.expire_undo()
        self.advanced_criteria = {}
        self.filter_origin = None
        self.search_famille.clear()
        self.search_espece.clear()
        self.reload_db()
        self.clear_selection()
        self.update_status(trn(len(self.db.data), "Sauvegarde restaurée : {n} coquillage",
                               "Sauvegarde restaurée : {n} coquillages"), temporary=True)

    def print_entry(self):
        """
        Print preview of the displayed shell (print, or save as PDF with "Microsoft Print to PDF")
        """
        if not self.coquille_selected or self.mode != "VIEW":
            return
        data = self.db.get_entry(self.selected_coquille_index)
        if data is None:
            return
        map_image = None
        if self.map.has_position(self.map.lon, self.map.lat):
            # capture the map as displayed (with the pin) at 2x resolution for a sharper print
            size = self.plt_map.viewport().size()
            pixmap = QtGui.QPixmap(size * 2)
            pixmap.setDevicePixelRatio(2)
            pixmap.fill(Qt.white)
            # the sheet is printed on white paper: capture the map in the light colours
            screen_colors = self.map.colors()
            paper = theme.PAPER
            self.map.set_colors(ocean=paper.MAP_OCEAN, land=paper.MAP_LAND, border=paper.MAP_BORDER,
                                marker_color=paper.ACCENT, label_color=paper.MAP_LABEL,
                                ocean_label_color=paper.MAP_OCEAN_LABEL)
            painter = QtGui.QPainter(pixmap)
            painter.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.SmoothPixmapTransform)
            # pyqtgraph's view renders through a painter; target in logical (1x) coordinates
            self.plt_map.render(painter, QtCore.QRectF(0, 0, size.width(), size.height()),
                                self.plt_map.viewport().rect())
            painter.end()
            self.map.set_colors(**screen_colors)
            map_image = pixmap.toImage()
        document = class_print.build_sheet(data, self.image.raw_image, map_image, self.image2.raw_image)
        class_print.print_preview(document, self)

    def export_excel(self):
        """
        Export the whole collection to an .xlsx file and offer to open it
        """
        folder = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or self.config.path
        suggested = os.path.join(folder, tr("Collection coquillages {date}", date=f"{datetime.now():%Y-%m-%d}") + ".xlsx")
        filename = QtWidgets.QFileDialog.getSaveFileName(self, tr("Exporter la collection"), suggested,
                                                         tr("Classeur Excel") + " (*.xlsx)")[0]
        if filename == "":
            return
        if not filename.lower().endswith(".xlsx"):
            filename += ".xlsx"
        rows = self.db.data.sort_values(by=["Famille", "Espece", "Variante"]).to_dict("records")
        try:
            class_export.write_xlsx(filename, rows)
        except OSError as error:
            # typically: the file is open in Excel
            self.display_error(tr("Impossible d'enregistrer le fichier :\n{error}\n\n"
                                  "S'il est ouvert dans Excel, fermez-le et réessayez.", error=error))
            return
        self.update_status(tr("Collection exportée : {name}", name=os.path.basename(filename)), temporary=True)
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle(tr("Exportation terminée"))
        msg.setText(trn(len(rows), "{n} coquillage exporté dans :\n{filename}",
                        "{n} coquillages exportés dans :\n{filename}", filename=filename))
        msg.setInformativeText(tr("Voulez-vous ouvrir le fichier maintenant ?"))
        msg.setStandardButtons(QMessageBox.Open | QMessageBox.Close)
        msg.button(QMessageBox.Open).setText(tr("Ouvrir"))
        msg.button(QMessageBox.Close).setText(tr("Fermer"))
        if msg.exec_() == QMessageBox.Open:
            QtGui.QDesktopServices.openUrl(QUrl.fromLocalFile(filename))





#######################################################################################
#
#######################################################################################

if __name__ == "__main__":

    logging.getLogger().setLevel(logging.INFO)
    logger = logging.getLogger(__name__)

    # Display messages in console at DEBUG level
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG)
    logger.addHandler(ch)

    logger.info("**********************************************")
    logger.info("*                    Spira                   *")
    logger.info("*              Y.Ramgulam - 2024             *")
    logger.info("*                    V%s.%s                    *"%(VERSION_MAJOR, VERSION_MINOR))
    logger.info("**********************************************\n")

    try:
        app = QApplication(sys.argv)
        win = Window()
        win.showMaximized()
        sys.exit(app.exec())
    except Exception:
        logger.exception(traceback.format_exc())
        input()