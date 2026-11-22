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
    from PyQt5.QtCore import  QTimer, QEventLoop, Qt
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
from class_db           import Db, DbError
from class_map          import MapPlot
from class_image        import ImagePlot
from testClass          import testClass
from class_config       import Config
import theme


#######################################################################################
#
#######################################################################################

VERSION_MAJOR = 1
VERSION_MINOR = 0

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
        self.user_config = self.config.load_config(file=self.config.path + "/config/config.json")["User_Settings"]

        # set icon
        self.icon = self.config.path + '/ui/icon.ico'
        self.setWindowIcon(QtGui.QIcon(self.icon))

        # Get logger
        logging.getLogger().setLevel(logging.DEBUG)

        #
        # set UI
        #
        self.setupUi(self)
        self.setWindowTitle(f"Coquille Explorer v{self.VERSION_MAJOR}.{self.VERSION_MINOR}")
        # modern layout (header, cards, status bar) built from the Designer widgets
        theme.apply_window_skin(self)
        self.status_timer = QTimer(self)
        self.status_timer.setSingleShot(True)
        self.status_timer.timeout.connect(self.update_status)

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
        self.image_changed = False

        # Instanciate DB (upgrades the schema on first run with this version)
        self.db  = Db()
        try:
            self.db.open_db(self.config.path + "/database/" + self.user_config["db"])
        except DbError as error:
            self.display_error(str(error))
            os._exit(0)
        self.db.get_data()
        self.update_db_summary()
        self.update_table(self.db.data)

        # Instanciate map
        self.map = MapPlot(self.plt_map, background=theme.MAP_BG, marker_color=theme.ACCENT)
        self.map.position_changed = self.update_map_hint
        self.map.load_image(raw_image=self.db.get_map())

        # Instanciate image
        self.image = ImagePlot(self.plt_image, background=theme.PHOTO_BG)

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
        msg.setWindowTitle("Error")
        msg.exec_()

    def display_warning(self, message):
        """
        Display a warning popup window
        """
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Warning)
        msg.setText(message)
        msg.setWindowTitle("Warning")
        msg.exec_()

    def display_info(self, message):
        """
        Display an info popup window
        """
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Information)
        msg.setText(message)
        msg.setWindowTitle("Info")
        msg.exec_()

    def about(self):
        """
        Display tool information
        """
        msg = QMessageBox()
        msg.setIconPixmap(QtGui.QPixmap(self.icon))
        msg.setText(f"(c) Y.RAMGULAM - 2024 \n Coquille Explorer V{self.VERSION_MAJOR}.{self.VERSION_MINOR}")
        msg.setWindowTitle("About")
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
            msg.setText("Are you sure you want to delete this entry? Deleting is irreversible!")
            msg.setWindowTitle("Warning")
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

    def _set_fields_editable(self, editable):
        """
        Toggle the description fields; their look comes from the [readOnly] stylesheet rules
        """
        self.btn_save.setEnabled(editable)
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

        self.badge.setText({"VIEW": "Lecture", "EDIT": "Édition", "CREATE": "Nouvelle"}[mode])
        self.badge.setProperty("mode", "edit" if editing else "view")
        theme.repolish(self.badge)

        for frame in (self.frame, self.frame_2):
            frame.setProperty("editing", editing)
            theme.repolish(frame)
        self.btn_save.setVisible(editing)
        self.btn_cancel_edit.setVisible(editing)
        self.btn_editer.setEnabled(mode == "VIEW" and self.coquille_selected)
        self.btn_delete_entry.setEnabled(mode == "VIEW" and self.coquille_selected)

        if editing:
            self.lbl_footer_hint.setText("Photo et carte : cliquez pour modifier.")
        elif self.coquille_selected:
            self.lbl_footer_hint.setText("Cliquez sur Modifier pour éditer cette fiche.")
        else:
            self.lbl_footer_hint.setText("Sélectionnez un coquillage dans la collection.")
        self.update_map_hint(self.map.posx, self.map.posy)
        self.update_photo_placeholder()
        self.update_status()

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
                self.status_text.setText("Mode édition — modifications non enregistrées")
            elif self.mode == "CREATE":
                self.status_dot.setProperty("status", "edit")
                self.status_text.setText("Nouvelle entrée — pas encore enregistrée")
            else:
                self.status_dot.setProperty("status", "ok")
                self.status_text.setText(f"Prêt · {len(self.db.data)} coquillages dans la base")
        theme.repolish(self.status_dot)

    def update_map_hint(self, x, y):
        """
        Coordinates shown above the map (called by MapPlot when the position changes)
        """
        if not hasattr(self, "lbl_map_hint"):
            return
        editing = self.mode in ("EDIT", "CREATE")
        if self.map.has_position(x, y):
            coords = f"x {int(x)} · y {int(y)}"
            self.lbl_map_hint.setText(f"Cliquez pour déplacer · {coords}" if editing else coords)
        else:
            self.lbl_map_hint.setText("Cliquez sur la carte pour placer" if editing else "Position non définie")

    def update_photo_placeholder(self):
        """
        Text shown in the photo area when there is no image
        """
        editing = self.mode in ("EDIT", "CREATE")
        self.lbl_photo_hint.setVisible(editing and self.image.raw_image is not None)
        if self.image.raw_image is not None:
            self.lbl_photo_empty.hide()
            return
        if self.mode in ("EDIT", "CREATE"):
            self.lbl_photo_empty.setText("Cliquez ici pour ajouter une photo")
        elif self.coquille_selected:
            self.lbl_photo_empty.setText("Pas de photo")
        else:
            self.lbl_photo_empty.setText("")
        self.lbl_photo_empty.show()

    def update_description_header(self, data=None):
        """
        Card title: family (eyebrow), species (title) and variant of the displayed shell
        """
        if data is not None:
            self.lbl_eyebrow.setText(self.as_text(data["Famille"]).upper())
            self.lbl_title.setText(self.as_text(data["Espece"]))
            self.lbl_title.setProperty("role", "title")
            self.lbl_variant_hint.setText(f"Variante {self.as_text(data['Variante'])}")
        else:
            self.lbl_eyebrow.setText("")
            self.lbl_title.setText("Nouvelle entrée" if self.mode == "CREATE" else "Aucune sélection")
            self.lbl_title.setProperty("role", "titleEmpty")
            self.lbl_variant_hint.setText("")
        theme.repolish(self.lbl_title)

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
        self.btn_new_entry.clicked.connect(self.edit_entry)
        self.btn_delete_entry.clicked.connect(self.display_warning_delete)
        # images
        self.image_clicked = pg.SignalProxy(self.plt_image.scene().sigMouseClicked,
                                            rateLimit=50,
                                            slot=self.imageClickEvent)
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
        self.lbl_search_results.setText(f"{count} résultat{'s' if count > 1 else ''}")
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
        self.db.subset_data = self.db.data
        self.db.subset_data = self.db.data[self.db.data["Famille"].str.upper().str.startswith(self.search_famille.text().upper())
                                           &
                                           self.db.data["Espece"].str.upper().str.startswith(self.search_espece.text().upper())]
        self.db.subset_data = self.db.subset_data.reset_index(drop=True)
        self.update_table(self.db.subset_data)

    def table_clicked(self, row, col):
        """
        table has been clicked
        """
        item = self.table.item(row, 0)
        if item is None or item.data(Qt.UserRole) is None:
            return
        entry_id   = int(item.data(Qt.UserRole))
        coquillage = self.db.get_entry(entry_id)
        if coquillage is None:
            logger.error("No entry with Id %s", entry_id)
            self.clear_selection()
            return

        logger.info("Displaying item: Famille: %s, Espece: %s, Variante: %s, Id %s",
                    coquillage["Famille"], coquillage["Espece"], coquillage["Variante"], entry_id)
        self.fill_decription_from_table(coquillage)
        self.set_mode("VIEW")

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
            self.db.delete_entry(self.selected_coquille_index)
        except DbError as error:
            self.display_error(str(error))
            return
        finally:
            self.reload_db()
        # the deleted shell must not stay selected
        self.clear_selection()
        self.update_status("Fiche supprimée", temporary=True)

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
    def as_float(value):
        """
        Convert a db coordinate to float (NULL/NaN/garbage -> 0)
        """
        try:
            value = float(value)
        except (TypeError, ValueError):
            return 0.0
        return 0.0 if value != value else value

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

        # remember which shell is displayed (db Id, never a row position)
        self.selected_coquille_index = int(data["Id"])
        self.coquille_selected = True

        # load image
        self.image.load_image(self.db.get_image(self.selected_coquille_index))
        self.image_changed = False

        # Update position
        self.map.update_position(x=self.as_float(data["map_x"]), y=self.as_float(data["map_y"]))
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
        Save the description fields (EDIT or CREATE mode)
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
            "map_x"     : self.map.posx,
            "map_y"     : self.map.posy
        }

        # validation
        if data["Famille"] == "" or data["Espece"] == "":
            self.display_warning("Famille and Espece are mandatory")
            return
        if self.mode == "CREATE" and self.image.raw_image is None:
            self.display_warning("Please add an image (click on the image area)")
            return
        if self.mode == "EDIT" and self.selected_coquille_index is None:
            self.display_error("No entry selected")
            return

        try:
            if self.mode == "EDIT":
                logger.info("Saving modified entry Id %s", self.selected_coquille_index)
                image = self.image.raw_image if self.image_changed else None
                self.db.update_coquillage(data, image=image)
                saved_id = self.selected_coquille_index
            elif self.mode == "CREATE":
                logger.info("Saving new entry")
                saved_id = self.db.add_entry(data, self.image.raw_image)
            else:
                return
        except DbError as error:
            # nothing was written: stay in edit mode so the user can retry
            self.display_error(str(error))
            return

        # reload db and display the saved shell (variant may have changed)
        self.mode = "VIEW"
        self.reload_db()
        self.show_entry(saved_id)
        self.set_mode("VIEW")
        self.update_status("Fiche enregistrée", temporary=True)
        self.display_info("Entry Saved")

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
        self.image_changed = False
        self.map.update_position(0,0)
        self.update_description_header(None)

    #--------------------------------------------------
    #              Images
    #--------------------------------------------------

    def imageClickEvent(self, event):
        """
        image clicked
        """
        if self.mode in ("EDIT", "CREATE") and event[0].button() == Qt.LeftButton:
            # open dialog
            filename = QtWidgets.QFileDialog.getOpenFileName(self,
                                                             'Open File',
                                                               self.config.path,
                                                                'Image files (*.JPG; *.PNG; *.BMP; *.jpg; *.png; *.bmp)')[0]
            if filename != "":
                logger.info("Opening Image %s", filename)
                with open(filename, 'rb') as f:
                    raw_image = f.read()
                if self.image.load_image(raw_image):
                    self.image_changed = True
                else:
                    self.display_error(f"Cannot open image {filename}")
                self.update_photo_placeholder()
        else:
            pass

    def mapClickEvent(self, event):
        """
        map clicked
        """
        if self.mode in ("EDIT", "CREATE") and event[0].button() == Qt.LeftButton:
            # get cursor position
            pos = event[0].scenePos()
            mouse_point = self.plt_map.mapToView(pos)
            x, y = int(mouse_point.x()), int(mouse_point.y())
            # boundary check
            if 0 <= x <= self.map.image_size_x and 0 <= y <= self.map.image_size_y:
                self.map.update_position(x=x, y=y)
                logger.info("setting position to (%s, %s)", x, y)
        else:
            pass

    #--------------------------------------------------
    #             backup db
    #--------------------------------------------------

    def backup_db(self):
        """
        Backup the db
        """
        # open dialog
        filename = QtWidgets.QFileDialog.getSaveFileName(self,
                                                        'Save File',
                                                        self.config.path + "/database/",
                                                        'DB files (*.db)')[0]
        if filename != "":
            self.db.backup_db(source = self.config.path + "/database/" + self.user_config["db"],
                              target = filename)
            self.update_status("Base sauvegardée", temporary=True)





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
    logger.info("*              Coquille Explorer             *")
    logger.info("*              Y.Ramgulam - 2024             *")
    logger.info("*                    V%s.%s                    *"%(VERSION_MAJOR, VERSION_MINOR))
    logger.info("**********************************************\n")

    try:
        app = QApplication(sys.argv)
        theme.apply_app_theme(app)
        win = Window()
        win.showMaximized()
        sys.exit(app.exec())
    except Exception:
        logger.exception(traceback.format_exc())
        input()