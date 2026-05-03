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
    from PyQt5.QtCore import  QTimer, QEventLoop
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
from class_db           import Db
from class_map          import MapPlot
from class_image        import ImagePlot
from testClass          import testClass
from class_config       import Config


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

        # Enable antialias for prettier plots
        pg.setConfigOptions(antialias=True)
        # set font settings for plot
        self.labelStyle = {'color': '#000000', 'font-size': '11pt'}
        self.tickfont = QtGui.QFont()
        self.tickfont.setPixelSize(14)
        self.markerfont = pg.QtGui.QFont("Arial", 12)

        # mode VIEW, EDIT or CREATE
        self.mode = "VIEW"

        # Instanciate DB
        self.db  = Db()
        self.db.open_db(self.config.path + "/database/" + self.user_config["db"])
        self.db.get_data()
        self.update_db_summary()
        self.update_table(self.db.data)

        # Instanciate map
        self.map = MapPlot(self.plt_map)
        self.map.load_image(raw_image=self.db.get_map())

        # Instanciate image
        self.image = ImagePlot(self.plt_image)

        # instanciate test
        self.test = testClass(self)

        # lock description section
        self.lock_gui()

        # enable callback
        self.connect_callbacks()

        # flags and variable
        self.coquille_selected = False
        self.selected_coquille_index = 0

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
        if self.coquille_selected:
            msg = QMessageBox()
            msg.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
            msg.buttonClicked.connect(self.delete_entry)
            msg.setIcon(QMessageBox.Warning)
            msg.setText("Are you sure you want to delete this entry? Deleting is irreversible!")
            msg.setWindowTitle("Warning")
            msg.exec_()
        else:
            pass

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

    def lock_gui(self):
        """
        Deactivate gui sections
        """
        self.btn_save.setEnabled(False)
        self.desc_famille.setReadOnly(True)
        self.desc_famille.setStyleSheet('''QLineEdit{background-color: white; font-size: 10pt}''')
        self.desc_espece.setReadOnly(True)
        self.desc_espece.setStyleSheet('''QLineEdit{background-color: white; font-size: 10pt}''')
        self.desc_auteur.setReadOnly(True)
        self.desc_auteur.setStyleSheet('''QLineEdit{background-color: white; font-size: 10pt}''')
        self.desc_localite.setReadOnly(True)
        self.desc_localite.setStyleSheet('''QTextEdit{background-color: white; font-size: 10pt}''')
        self.desc_taille.setReadOnly(True)
        self.desc_taille.setStyleSheet('''QLineEdit{background-color: white; font-size: 10pt}''')
        self.desc_est_price.setReadOnly(True)
        self.desc_est_price.setStyleSheet('''QLineEdit{background-color: white; font-size: 10pt}''')
        self.desc_real_price.setReadOnly(True)
        self.desc_real_price.setStyleSheet('''QLineEdit{background-color: white; font-size: 10pt}''')
        self.desc_comment.setReadOnly(True)
        self.desc_comment.setStyleSheet('''QTextEdit{background-color: white; font-size: 10pt}''')
        self.desc_variante.setReadOnly(True)
        self.desc_variante.setStyleSheet('''QLineEdit{background-color: white; font-size: 10pt}''')

    def unlock_gui(self):
        """
        Activate gui sections
        """
        self.btn_save.setEnabled(True)
        self.desc_famille.setReadOnly(False)
        self.desc_famille.setStyleSheet('''QLineEdit{background-color: rgb(255,229,204); font-size: 10pt}''')
        self.desc_espece.setReadOnly(False)
        self.desc_espece.setStyleSheet('''QLineEdit{background-color: rgb(255,229,204); font-size: 10pt}''')
        self.desc_auteur.setReadOnly(False)
        self.desc_auteur.setStyleSheet('''QLineEdit{background-color: rgb(255,229,204); font-size: 10pt}''')
        self.desc_localite.setReadOnly(False)
        self.desc_localite.setStyleSheet('''QTextEdit{background-color: rgb(255,229,204); font-size: 10pt}''')
        self.desc_taille.setReadOnly(False)
        self.desc_taille.setStyleSheet('''QLineEdit{background-color: rgb(255,229,204); font-size: 10pt}''')
        self.desc_est_price.setReadOnly(False)
        self.desc_est_price.setStyleSheet('''QLineEdit{background-color: rgb(255,229,204); font-size: 10pt}''')
        self.desc_real_price.setReadOnly(False)
        self.desc_real_price.setStyleSheet('''QLineEdit{background-color: rgb(255,229,204); font-size: 10pt}''')
        self.desc_comment.setReadOnly(False)
        self.desc_comment.setStyleSheet('''QTextEdit{background-color: rgb(255,229,204); font-size: 10pt}''')
        self.desc_variante.setReadOnly(True)
        self.desc_variante.setStyleSheet('''QLineEdit{background-color: white; font-size: 10pt}''')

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
        #self.btn_cancel_edit.clicked.connect(self.edit_entry)
        self.btn_save.clicked.connect(self.edit_entry)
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
        self.lbl_maj.setText(update)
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
        for index, row in data.iterrows():
            #print(row)
            self.table.setItem(index, 0, QTableWidgetItem(str(row["Famille"])))
            self.table.setItem(index, 1, QTableWidgetItem(str(row["Espece"])))
            self.table.setItem(index, 2, QTableWidgetItem(str(row["Variante"])))
        self.table.setSortingEnabled(True)
        self.lbl_search_results.setText(str(len(data)))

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
        # relock gui
        self.lock_gui()
        self.mode = "VIEW"

        self.coquille_selected = True
        famille  = self.table.item(row, 0).text()
        espece   = self.table.item(row, 1).text()
        variante = self.table.item(row, 2).text()

        if len(self.db.data) >1:
            coquillage = self.db.data[(self.db.data["Famille"]==famille)
                                    &
                                    (self.db.data["Espece"]==espece)
                                    &
                                    (self.db.data["Variante"]==variante)]
        else:
            coquillage = self.db.data

        logger.info("Displaying item: Famille: %s, Espece: %s, Variante: %s at index %s", famille, espece, variante, coquillage["Id"].values[0])
        self.fill_decription_from_table(coquillage)

    def delete_entry(self, source):
        """
        delete a db entry
        """
        if self.coquille_selected and source.text()=="OK":
            logger.info("Deleting entry at index %s", self.selected_coquille_index)
            # backup the db
            logger.info("Backing up db")
            self.db.backup_db(source = self.config.path + "/database/" + self.user_config["db"],
                              target = self.config.path + "/database/" + self.user_config["db"] + ".backup")
            # delete
            self.db.delete_entry(idx=self.selected_coquille_index)
            # reload db
            self.db.get_data()
            self.update_table(self.db.data)
            self.update_db_summary()
            self.filter_db()
        else:
            logger.info("Cancel delete request for entry at index %s", self.selected_coquille_index)

    #--------------------------------------------------
    #              Description
    #--------------------------------------------------

    def fill_decription_from_table(self, data):
        """
        Fill the description fields from table selection
        """
        # fill fields
        self.desc_famille.setText(data["Famille"].values[0])
        self.desc_espece.setText(data["Espece"].values[0])
        self.desc_variante.setText(str(data["Variante"].values[0]))
        self.desc_famille.setText(data["Famille"].values[0])
        self.desc_auteur.setText(data["Auteur"].values[0])
        self.desc_localite.setText(data["Localite"].values[0])
        self.desc_taille.setText(data["Taille"].values[0])
        self.desc_est_price.setText(data["Prix_est"].values[0])
        self.desc_real_price.setText(data["Prix_rel"].values[0])
        self.desc_comment.setText(data["Commentaire"].values[0])

        # load image
        self.selected_coquille_index = data["Id"].values[0]
        self.image.load_image(self.db.get_image(self.selected_coquille_index))

        # Update position
        self.map.update_position(x=data["map_x"].values[0], y=data["map_y"].values[0])

    def edit_entry(self):
        """
        edit an existing entry
        """
        sender = self.sender()
        name = str(sender.objectName())

        if self.coquille_selected and name=="btn_editer":
            self.mode = "EDIT"
            self.unlock_gui()
            logger.info("Entering mode %s", self.mode)

        if name == "btn_new_entry":
            self.mode = "CREATE"
            self.unlock_gui()
            self.clear_fields()
            logger.info("Entering mode %s", self.mode)

        if name == "btn_cancel_edit":
            self.mode = "VIEW"
            self.lock_gui()

        if name == "btn_save":
            # save data
            data = {
                "Famille"   : self.desc_famille.text(),
                "Espece"    : self.desc_espece.text(),
                "Id"        : self.selected_coquille_index,
                "Auteur"    : self.desc_auteur.text(),
                "Variante"  : self.desc_variante.text(),
                "Localite"  : self.desc_localite.toPlainText(),
                "Taille"    : self.desc_taille.text(),
                "Commentaire": self.desc_comment.toPlainText(),
                "Prix_est"  : self.desc_est_price.text(),
                "Prix_rel"  : self.desc_real_price.text(),
                "map_x"     : self.map.posx,
                "map_y"     : self.map.posy
            }

            if self.mode == "EDIT":
                logger.info("Saving modified entry")
                self.db.update_coquillage(data)
            elif self.mode == "CREATE":
                logger.info("Saving new entry")
                self.db.add_entry(data, self.image.raw_image)

            # lock gui
            self.display_info("Entry Saved")
            self.mode = "VIEW"
            self.lock_gui()

            # reload db
            self.db.get_data()
            self.update_table(self.db.data)
            self.update_db_summary()
            self.filter_db()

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
        self.desc_taille.clear()
        self.image.clear_image()
        self.map.update_position(0,0)

    #--------------------------------------------------
    #              Images
    #--------------------------------------------------

    def imageClickEvent(self, event):
        """
        image clicked
        """
        if self.mode=="EDIT" or self.mode=="CREATE" and int(event[0].button())==1:
            # open dialog
            filename = QtWidgets.QFileDialog.getOpenFileName(self,
                                                             'Open File',
                                                               self.config.path,
                                                                'Image files (*.JPG; *.PNG; *.BMP; *.jpg; *.png; *.bmp)')[0]
            if filename != "":
                logger.info("Opening Image %s", filename)
                with open(filename, 'rb') as f:
                    f = f.read()
                self.image.load_image(f)
        else:
            pass

    def mapClickEvent(self, event):
        """
        map clicked
        """
        if self.mode=="EDIT" or self.mode=="CREATE" and int(event[0].button())==1:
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
        else:
            pass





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
        app.setStyle('Breeze')
        win = Window()
        win.showMaximized()
        sys.exit(app.exec())
    except Exception:
        logger.exception(traceback.format_exc())
        input()