"""
# Name:        manual_screenshots
# Purpose:     regenerate the screenshots of the user manuals (ui/manual/img and ui/manual/img_en)
#
# Usage (from the project folder, conda env venv-shellfish):
#     python tools/manual_screenshots.py          # both languages
#     python tools/manual_screenshots.py en       # English manual only (fr: French manual only)
#     python tools/build_manual.py
#
# The application is driven, in the manual's language, on a demo collection built in a
# temporary folder: the real database is only copied (for its structure), never modified.
"""

import os
import sys
import shutil
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# screenshots folder of each manual (see tools/build_manual.py)
IMAGE_FOLDERS = {"fr": os.path.join(ROOT, "ui", "manual", "img"),
                 "en": os.path.join(ROOT, "ui", "manual", "img_en")}
LANG = "fr"                     # language of this run (set in main)
OUT = IMAGE_FOLDERS[LANG]

from PyQt5.QtCore import Qt, QPoint, QRect, QRectF
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QApplication, QMessageBox, QDialog, QFileDialog

#--------------------------------------------------------------------------------------------
#                                   Demo collection
#--------------------------------------------------------------------------------------------

DEMO = [
    ("Conidae", "omaria", "Hwass, 1792", "Île Maurice, Flic en Flac", "Vitrine 1", "52 mm", "45", "30", "", 57.37, -20.28, "Conus_omaria_002.jpg"),
    ("Conidae", "pennaceus", "Born, 1778", "Madagascar, Tuléar", "Vitrine 1", "48 mm", "25", "18", "", 43.67, -23.35, "conus-pennaceus-1931.webp"),
    ("Conidae", "pennaceus", "Born, 1778", "Île Maurice, Grand Baie", "Boîte 2", "44 mm", "30", "20", "Trouvé en plongée", 57.58, -20.01, "CON02257.jpg"),
    ("Conidae", "pennaceus behelokensis", "Lauer, 1989", "Madagascar, côte sud-ouest", "", "49 mm", "60", "55", "", 44.0, -24.5, "Conus_pennaceus_behelokensis_1.jpg"),
    ("Cypraeidae", "mauritiana", "Linnaeus, 1758", "Île Maurice, Belle Mare", "Vitrine 2", "85 mm", "20", "12", "", 57.77, -20.19, "large.jpg"),
    ("Cypraeidae", "tigris", "Linnaeus, 1758", "Philippines, Cebu", "Vitrine 2", "90 mm", "15", "10", "Très beau spécimen", 123.9, 10.3, "Cypraea_tigris_01.JPG"),
    ("Strombidae", "scorpius indomaris", "Abbott, 1961", "Sri Lanka, Trincomalee", "", "120 mm", "40", "35", "", 81.2, 8.6, "Lambis_scorpius_indomaris_01.JPG"),
]
NEW_ENTRY = ("Conidae", "textile", "Linnaeus, 1758", "Philippines, Bohol", "Boîte 2", "70 mm", "35", "25", "", 124.1, 9.8, "unnamed.jpg")
# demo texts for the English manual (names of species and families are the same)
DEMO_EN = {
    "Île Maurice, Flic en Flac": "Mauritius, Flic en Flac",
    "Madagascar, Tuléar": "Madagascar, Toliara",
    "Île Maurice, Grand Baie": "Mauritius, Grand Baie",
    "Madagascar, côte sud-ouest": "Madagascar, south-west coast",
    "Île Maurice, Belle Mare": "Mauritius, Belle Mare",
    "Vitrine 1": "Cabinet 1", "Vitrine 2": "Cabinet 2", "Vitrine 3": "Cabinet 3", "Boîte 2": "Box 2",
    "Trouvé en plongée": "Found while diving",
    "Très beau spécimen": "Very fine specimen",
    "maurice": "mauritius",
    "C:/Users/Public/Documents/Collection coquillages.xlsx": "C:/Users/Public/Documents/Shell collection.xlsx",
}


def demo(text):
    """
    A demo text in the language of the manual
    """
    return DEMO_EN.get(text, text) if LANG == "en" else text
WIDTH, HEIGHT = 1360, 860
ACCENT = QColor("#B54708")


def photo(name):
    with open(os.path.join(ROOT, "divers", name), "rb") as f:
        return f.read()


def photo_crop(name, box):
    """
    Part of a demo photo (left, top, right, bottom in pixels) as JPEG bytes: the second photo
    of a shell is cut out of its main one, e.g. a close-up of the underside
    """
    import io
    from PIL import Image
    buffer = io.BytesIO()
    Image.open(os.path.join(ROOT, "divers", name)).crop(box).convert("RGB").save(buffer, "JPEG", quality=92)
    return buffer.getvalue()


# second photo of tigris for the two-photo screenshots: the underside, top right of its photo
TIGRIS_PHOTO2 = ("Cypraea_tigris_01.JPG", (670, 30, 990, 480))


def make_demo_app():
    """
    Temporary application folder with a demo collection
    """
    import class_config
    tmp = tempfile.mkdtemp(prefix="spira_manual_")
    shutil.copytree(os.path.join(ROOT, "config"), os.path.join(tmp, "config"))
    # the application in the language of the manual
    config_file = os.path.join(tmp, "config", "config.json")
    config = class_config.Config().load_config(config_file)
    config["User_Settings"]["language"] = LANG
    config["User_Settings"]["theme"] = "light"      # the manual shows the light theme
    config["User_Settings"]["currency"] = "€"       # the demo prices are in euro
    class_config.Config().save_config(config_file, config)
    os.makedirs(os.path.join(tmp, "ui"))
    for name in ("icon.ico", "world_map.json"):
        shutil.copy(os.path.join(ROOT, "ui", name), os.path.join(tmp, "ui", name))
    db_name = class_config.Config().load_config(os.path.join(ROOT, "config", "config.json"))["User_Settings"]["db"]
    os.makedirs(os.path.join(tmp, "database"))
    db_path = os.path.join(tmp, "database", db_name)
    shutil.copy(os.path.join(ROOT, "database", db_name), db_path)

    from class_db import Db
    db = Db()
    db.open_db(db_path)
    with db.db:
        db.db.execute("DELETE FROM Images")
        db.db.execute("DELETE FROM Coquillages")
    db.db.execute("VACUUM")
    db.get_data()
    for entry in DEMO:
        db.add_entry(as_dict(entry), photo(entry[-1]))
    db.close()
    return tmp


def as_dict(entry):
    keys = ["Famille", "Espece", "Auteur", "Localite", "Stockage", "Taille", "Prix_est", "Prix_rel", "Commentaire", "lon", "lat"]
    return {key: demo(value) if isinstance(value, str) else value for key, value in zip(keys, entry[:11])}

#--------------------------------------------------------------------------------------------
#                                   Capture helpers
#--------------------------------------------------------------------------------------------


def rect_of(widget, window):
    return QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())


def annotate(pixmap, marks):
    """
    Amber outline + numbered badge around each (QRect, number)
    """
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    font = QFont("Segoe UI")
    font.setPixelSize(17)
    font.setBold(True)
    painter.setFont(font)
    for rect, number in marks:
        painter.setPen(QPen(ACCENT, 3))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(rect.adjusted(-4, -4, 4, 4)), 9, 9)
        if number is None:
            continue
        cx = min(max(rect.left() - 4, 17), pixmap.width() - 17)
        cy = min(max(rect.top() - 4, 17), pixmap.height() - 17)
        painter.setPen(QPen(QColor("white"), 2))
        painter.setBrush(ACCENT)
        painter.drawEllipse(QRectF(cx - 15, cy - 15, 30, 30))
        painter.setPen(QColor("white"))
        painter.drawText(QRectF(cx - 15, cy - 15, 30, 30), Qt.AlignCenter, str(number))
    painter.end()
    return pixmap


def save(pixmap, name, crop=None):
    if crop is not None:
        pixmap = pixmap.copy(crop.intersected(pixmap.rect()))
    path = os.path.join(OUT, name + ".jpg")
    pixmap.toImage().save(path, "JPG", 90)
    print("  ", name)


def settle(app, rounds=3):
    for _ in range(rounds):
        app.processEvents()


def grab_window(app, w, marks=()):
    settle(app)
    return annotate(w.grab(), marks)


def grab_dialog(app, dialog, size=None):
    dialog.setAttribute(Qt.WA_DontShowOnScreen)
    dialog.setWindowState(Qt.WindowNoState)
    if size:
        dialog.resize(*size)
    else:
        dialog.adjustSize()
    dialog.show()
    settle(app)
    pixmap = dialog.grab()
    dialog.hide()
    return pixmap


PAGE_W, PAGE_H = 794, 1123            # A4 at 96 dpi
MARGIN_X, MARGIN_Y = 68, 60           # 18 x 16 mm, as class_print.make_printer()


class ImagePages(QImage):
    """
    Stand-in for a QPrinter: pages are drawn one under the other on one image.
    It is itself a (tiny, 96 dpi) image so that font metrics can be measured on it.
    """
    GAP = 24

    def __init__(self, painter):
        super().__init__(8, 8, QImage.Format_RGB32)
        self.painter = painter
        self.pages = 1

    def resolution(self):
        return 96

    def pageRect(self, unit=None):
        return QRectF(0, 0, PAGE_W - 2 * MARGIN_X, PAGE_H - 2 * MARGIN_Y)

    def newPage(self):
        self.pages += 1
        self.painter.translate(0, PAGE_H + self.GAP)
        return True


def render_pages(document, pages=1):
    """
    Printed pages of a sheet (QTextDocument) or catalogue as an image, on a grey desk
    """
    from PyQt5.QtGui import QImage
    from PyQt5.QtCore import QPointF, QSizeF
    count = 8
    desk = 28
    image = QImage(PAGE_W + 2 * desk, desk + count * (PAGE_H + ImagePages.GAP), QImage.Format_RGB32)
    image.fill(QColor("#E6EAE8"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    for k in range(count):
        top = desk + k * (PAGE_H + ImagePages.GAP)
        painter.fillRect(QRect(desk + 3, top + 3, PAGE_W, PAGE_H), QColor("#C9D3D1"))   # shadow
        painter.fillRect(QRect(desk, top, PAGE_W, PAGE_H), QColor("white"))
    painter.translate(desk + MARGIN_X, desk + MARGIN_Y)
    if hasattr(document, "drawContents"):            # print sheet (QTextDocument), one page
        # laid out in layout pixels, as class_print._print does, then scaled to 96 dpi
        import class_print
        k = class_print.layout_dpi() / 96
        page = QSizeF((PAGE_W - 2 * MARGIN_X) * k, (PAGE_H - 2 * MARGIN_Y) * k)
        document.setPageSize(page)
        painter.scale(1 / k, 1 / k)
        document.drawContents(painter, QRectF(QPointF(0, 0), page))
    else:                                            # catalogue
        document._paint(painter, ImagePages(painter))
    painter.end()
    height = desk + pages * (PAGE_H + ImagePages.GAP)
    return QPixmap.fromImage(image.copy(0, 0, image.width(), height))


def menu_shot(app, w, menu):
    """
    Window header with a menu opened under its title
    """
    geometry = w.menubar.actionGeometry(menu.menuAction())
    anchor = w.menubar.mapTo(w, geometry.bottomLeft())
    menu.setAttribute(Qt.WA_DontShowOnScreen)
    menu.popup(w.mapToGlobal(anchor))
    settle(app)
    menu_pixmap = menu.grab()
    menu.hide()
    base = w.grab()
    painter = QPainter(base)
    painter.drawPixmap(anchor, menu_pixmap)
    painter.end()
    annotate(base, [(QRect(anchor, menu_pixmap.size()), None), (QRect(w.menubar.mapTo(w, geometry.topLeft()), geometry.size()), 1)])
    return base.copy(QRect(0, 0, min(base.width(), anchor.x() + menu_pixmap.width() + 260),
                           anchor.y() + menu_pixmap.height() + 40))


def submenu_shot(app, w, menu, action):
    """
    Window header with a menu opened under its title and the submenu of `action` beside it
    """
    geometry = w.menubar.actionGeometry(menu.menuAction())
    anchor = w.menubar.mapTo(w, geometry.bottomLeft())
    menu.setAttribute(Qt.WA_DontShowOnScreen)
    menu.popup(w.mapToGlobal(anchor))
    settle(app)
    menu.setActiveAction(action)
    menu_pixmap = menu.grab()
    item = menu.actionGeometry(action)
    submenu = action.menu()
    sub_anchor = anchor + QPoint(menu_pixmap.width() - 4, item.top())
    submenu.setAttribute(Qt.WA_DontShowOnScreen)
    submenu.popup(w.mapToGlobal(sub_anchor))
    settle(app)
    sub_pixmap = submenu.grab()
    submenu.hide()
    menu.hide()
    base = w.grab()
    painter = QPainter(base)
    painter.drawPixmap(anchor, menu_pixmap)
    painter.drawPixmap(sub_anchor, sub_pixmap)
    painter.end()
    annotate(base, [(QRect(w.menubar.mapTo(w, geometry.topLeft()), geometry.size()), 1),
                    (QRect(anchor + item.topLeft(), item.size()), 2),
                    (QRect(sub_anchor, sub_pixmap.size()), 3)])
    return base.copy(QRect(0, 0, min(base.width(), sub_anchor.x() + sub_pixmap.width() + 200),
                           max(anchor.y() + menu_pixmap.height(), sub_anchor.y() + sub_pixmap.height()) + 40))

#--------------------------------------------------------------------------------------------
#                                   Scenario
#--------------------------------------------------------------------------------------------


def main():
    global LANG, OUT
    languages = sys.argv[1:] or list(IMAGE_FOLDERS)
    if any(lang not in IMAGE_FOLDERS for lang in languages):
        sys.exit(f"usage: python tools/manual_screenshots.py [{' | '.join(IMAGE_FOLDERS)}]")
    if len(languages) > 1:
        # one process per language: the interface language is chosen when the window opens
        for lang in languages:
            subprocess.run([sys.executable, os.path.abspath(__file__), lang], check=True)
        return
    LANG = languages[0]
    OUT = IMAGE_FOLDERS[LANG]
    os.makedirs(OUT, exist_ok=True)
    app = QApplication(sys.argv)
    tmp = make_demo_app()
    import class_config
    class_config.Config.get_app_path = lambda self: tmp
    import spira as ce
    import class_print, class_search, class_backup, class_stats
    from class_viewer import PhotoViewer
    from i18n import tr
    ce.theme.apply_app_theme(app)

    # dialogs: grab them instead of waiting for a click; answers by window title
    captures, answers = {}, {}

    def fake_exec(self):
        title = self.windowTitle()
        if title in captures:
            save(grab_dialog(app, self), captures.pop(title))
        queue = answers.get(title)
        return queue.pop(0) if queue else QMessageBox.Ok
    QMessageBox.exec_ = fake_exec

    w = ce.Window()
    w.resize(WIDTH, HEIGHT)
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    settle(app)

    def select(espece, variante=None):
        for row in range(w.table.rowCount()):
            if w.table.item(row, 1).text() == espece and (variante is None or w.table.item(row, 2).text() == str(variante)):
                w.table.selectRow(row)
                w.table_clicked(row, 0)
                settle(app)
                return row
        raise ValueError(espece)

    def row_rect(row):
        rect = w.table.visualRect(w.table.model().index(row, 0))
        rect.setWidth(w.table.viewport().width())
        return QRect(w.table.viewport().mapTo(w, rect.topLeft()), rect.size())

    print(f"Screenshots ({LANG}):")
    # ---- overview
    select("tigris")
    save(grab_window(app, w, [(rect_of(w.groupBox, w), 1), (rect_of(w.groupBox_2, w), 2), (rect_of(w.frame, w), 3),
                              (rect_of(w.frame_2, w), 4), (rect_of(w.menubar, w), 5), (rect_of(w.btn_help, w), 6)]),
         "01_fenetre")
    save(grab_window(app, w, [(rect_of(w.btn_help, w), None)]), "02_bouton_aide",
         crop=QRect(w.width() - 620, 0, 620, 70))

    # ---- search
    w.search_famille.setText("cyp")
    settle(app)
    left = rect_of(w.groupBox, w)
    results = rect_of(w.table, w)
    results.setBottom(row_rect(w.table.rowCount() - 1).bottom())      # header + the matching rows
    save(grab_window(app, w, [(rect_of(w.search_famille, w), 1), (results, 2)]),
         "03_recherche", crop=left.adjusted(-12, -12, 12, 12))
    w.search_famille.clear()

    # ---- choose a shell
    row = select("tigris")
    save(grab_window(app, w, [(row_rect(row), 1), (rect_of(w.groupBox_2, w), 2)]), "04_choisir")

    # ---- photo
    save(grab_window(app, w, [(rect_of(w.frame, w), 1)]), "05_photo", crop=rect_of(w.frame, w).adjusted(-14, -14, 14, 14))
    caption = tr("{famille} · {espece} · variante {variante}", famille="Cypraeidae", espece="tigris", variante=1)
    viewer = PhotoViewer(w.image.raw_image, caption, w)
    save(grab_dialog(app, viewer, (1100, 720)), "06_photo_grande")
    # two photos: arrows on the sides of the viewer
    viewer = PhotoViewer([w.image.raw_image, photo_crop(*TIGRIS_PHOTO2)], caption, w, index=1)
    pixmap = grab_dialog(app, viewer, (1100, 720))
    save(annotate(pixmap, [(rect_of(viewer.btn_prev, viewer), None), (rect_of(viewer.btn_next, viewer), None)]),
         "06b_deux_photos_fleches")

    # ---- map
    save(grab_window(app, w, [(rect_of(w.frame_2, w), None)]), "07_carte", crop=rect_of(w.frame_2, w).adjusted(-14, -14, 14, 14))
    view = w.plt_map.getViewBox()
    import geo
    view.setRange(xRange=(38, 66), yRange=(geo.project(0, -27)[1], geo.project(0, -11)[1]), padding=0)
    select("mauritiana")
    view.setRange(xRange=(38, 66), yRange=(geo.project(0, -27)[1], geo.project(0, -11)[1]), padding=0)
    save(grab_window(app, w), "08_carte_zoom", crop=rect_of(w.frame_2, w).adjusted(-14, -14, 14, 14))
    w.map.reset_view()

    # ---- map zone (the drawn rectangle is applied directly, as at the end of the drag)
    w.apply_map_zone((40.0, -28.0, 66.0, -10.0))
    view.setRange(xRange=(18, 88), yRange=(geo.project(0, -40)[1], geo.project(0, 4)[1]), padding=0)
    row = select("omaria")
    results = rect_of(w.table, w)
    results.setBottom(row_rect(w.table.rowCount() - 1).bottom())
    save(grab_window(app, w, [(rect_of(w.btn_map_zone, w), 1), (rect_of(w.plt_map, w), 2),
                              (rect_of(w.search_banner, w).united(results), 3)]), "08b_carte_zone")
    w.btn_clear_search.click()
    w.map.reset_view()
    settle(app)

    # ---- new shell
    w.btn_new_entry.click()
    settle(app)
    save(grab_window(app, w, [(rect_of(w.btn_new_entry, w), 1), (rect_of(w.groupBox_2, w), 2)]), "09_nouvelle_vide")
    entry = as_dict(NEW_ENTRY)
    w.desc_famille.setText(entry["Famille"]); w.desc_espece.setText(entry["Espece"])
    w.desc_auteur.setText(entry["Auteur"]); w.desc_localite.setText(entry["Localite"])
    w.desc_stockage.setText(entry["Stockage"]); w.desc_taille.setText(entry["Taille"])
    w.desc_est_price.setText(entry["Prix_est"]); w.desc_real_price.setText(entry["Prix_rel"])
    settle(app)
    save(grab_window(app, w, [(rect_of(w.desc_famille, w).united(rect_of(w.desc_real_price, w)), 1),
                              (rect_of(w.frame, w), 2), (rect_of(w.frame_2, w), 3)]), "10_nouvelle_champs")
    w.image.load_image(photo(NEW_ENTRY[-1])); w.image_changed = True; w.update_photo_placeholder()
    w.map.update_position(entry["lon"], entry["lat"])
    settle(app)
    save(grab_window(app, w, [(rect_of(w.btn_save, w), 1)]), "11_nouvelle_enregistrer")
    w.btn_save.click()
    settle(app)

    # ---- edit
    select("tigris")
    save(grab_window(app, w, [(rect_of(w.btn_editer, w), 1)]), "12_modifier_bouton", crop=left.adjusted(-12, -12, 12, 12))
    w.btn_editer.click()
    w.desc_stockage.setText(demo("Vitrine 3"))
    w.desc_stockage.setFocus()
    settle(app)                     # let the layout settle before measuring the outlines
    save(grab_window(app, w, [(rect_of(w.badge, w), 1), (rect_of(w.desc_stockage, w), 2),
                              (rect_of(w.btn_cancel_edit, w).united(rect_of(w.btn_save, w)), 3)]), "13_modifier")

    # ---- WoRMS name check: fixed answer, so that this tool works offline
    import class_worms
    from PyQt5.QtWidgets import QFrame
    w.desc_espece.setText("Tigris")
    w.desc_auteur.setText("")
    result = class_worms.Result(famille="Cypraeidae", espece="Tigris", candidates=[
        class_worms.Candidate(aphia_id=216843, name="Cypraea tigris", authority="Linnaeus, 1758",
                              family="Cypraeidae", note=tr("Nom accepté"), family_match=True, accepted=True)])
    base = grab_window(app, w, [(rect_of(w.btn_check_name, w), 1)])
    dialog = class_worms.WormsDialog(result, {"Famille": "Cypraeidae", "Espece": "Tigris", "Auteur": ""}, w)
    dialog_pixmap = grab_dialog(app, dialog)
    changes = [rect_of(check, dialog) for check, _ in dialog.checks.values()]
    annotate(dialog_pixmap, [(rect_of(dialog.findChild(QFrame, "wormsCard"), dialog), 2),
                             (changes[0].united(changes[-1]), 3)])
    painter = QPainter(base)
    dx, dy = base.width() - dialog_pixmap.width() - 40, 96
    painter.fillRect(QRect(dx + 4, dy + 4, dialog_pixmap.width(), dialog_pixmap.height()), QColor(0, 0, 0, 40))
    painter.drawPixmap(dx, dy, dialog_pixmap)
    painter.setPen(QPen(QColor("#C9D3D1"), 1))
    painter.drawRect(QRect(dx, dy, dialog_pixmap.width() - 1, dialog_pixmap.height() - 1))
    painter.end()
    save(base, "13b_verifier_nom")
    w.desc_espece.setText("tigris")
    w.desc_auteur.setText("Linnaeus, 1758")

    # ---- second photo (still editing tigris; the edit is cancelled below)
    frame = rect_of(w.frame, w)
    save(grab_window(app, w, [(rect_of(w.btn_photo2, w), 1)]), "13c_ajouter_photo2", crop=frame.adjusted(-14, -14, 14, 14))
    w.image2.load_image(photo_crop(*TIGRIS_PHOTO2)); w.image2_changed = True; w.update_photo_placeholder()
    settle(app)
    save(grab_window(app, w, [(rect_of(w.plt_image, w), 1), (rect_of(w.plt_image2, w), 2), (rect_of(w.btn_photo2, w), 3)]),
         "13d_deux_photos", crop=frame.adjusted(-14, -14, 14, 14))

    # ---- forgot to save
    captures[tr("Modifications non enregistrées")] = "14_question_enregistrer"
    answers[tr("Modifications non enregistrées")] = [QMessageBox.Cancel]
    w.table_clicked(select_row_index(w, "omaria"), 0)
    w.btn_cancel_edit.click()
    settle(app)

    # ---- delete + undo
    select("omaria")
    captures[tr("Supprimer")] = "15_supprimer"
    w.btn_delete_entry.click()
    settle(app)
    status = rect_of(w.statusbar, w)
    save(grab_window(app, w, [(rect_of(w.btn_undo, w), 1)]), "16_annuler_suppression",
         crop=QRect(w.width() - 620, status.top() - 150, 620, status.height() + 150))
    w.btn_undo.click()
    settle(app)

    # ---- print sheet
    select("tigris")
    save(grab_window(app, w, [(rect_of(w.btn_print, w), 1)]), "17_imprimer_bouton",
         crop=rect_of(w.groupBox_2, w).adjusted(-12, -12, 12, 12))

    # the print preview window needs the Windows printing system, which may be missing where
    # this tool runs: the printed page is drawn into an image with the same drawing code instead
    documents = []
    class_print.print_preview = lambda document, parent=None: documents.append(document)
    w.btn_print.click()
    save(render_pages(documents[-1], pages=1), "18_apercu_fiche")

    # ---- menus
    save(menu_shot(app, w, w.menuFile), "19_menu_fichier")
    save(menu_shot(app, w, w.menuTools), "20_menu_outils")
    save(submenu_shot(app, w, w.menuSettings, w.menuLanguage.menuAction()), "27_menu_parametres")
    save(submenu_shot(app, w, w.menuSettings, w.menuCurrency.menuAction()), "28_menu_devise")

    # ---- statistics
    stats = class_stats.compute_stats(w.db.data.to_dict("records"), w.db.ids_with_image())
    dialog = class_stats.StatsDialog(stats, os.path.join(tmp, "ui", "world_map.json"), w)
    save(grab_dialog(app, dialog, (WIDTH, 900)), "21_statistiques")
    import class_entry_popup
    top_id = stats["valuable"][0]["id"]
    popup = class_entry_popup.EntryPopup(w.db.get_entry(top_id), w.db.get_image(top_id), w)
    save(grab_dialog(app, popup), "21b_fiche_popup")
    w.show_missing("Stockage")          # Fiches à compléter > Stockage
    settle(app)
    save(grab_window(app, w, [(rect_of(w.search_banner, w), 1), (rect_of(w.table, w), 2), (rect_of(w.btn_editer, w), 3)]),
         "21c_completer")
    w.clear_advanced_search()

    # ---- advanced search
    search = class_search.AdvancedSearchDialog(w.db.data, w.db.ids_with_image(), {}, w)
    search.inputs["Localite"].setText(demo("maurice"))
    search.inputs["Prix_est"].setText(">20")
    save(annotate(grab_dialog(app, search), []), "22_recherche_avancee")
    w.advanced_criteria = search.criteria()
    w.filter_db()
    select("omaria")
    save(grab_window(app, w, [(rect_of(w.search_banner, w), 1), (rect_of(w.btn_clear_search, w), 2)]),
         "23_recherche_bandeau", crop=left.adjusted(-12, -12, 12, 12))
    w.clear_advanced_search()

    # ---- catalogue
    w.action_catalogue.trigger()
    save(render_pages(documents[-1], pages=1), "24_apercu_catalogue")

    # ---- export
    # neutral path in the message, and nothing written
    import class_export
    class_export.write_xlsx = lambda path, rows, *a, **k: None
    target = demo("C:/Users/Public/Documents/Collection coquillages.xlsx")
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (target, ""))
    captures[tr("Exportation terminée")] = "25_export"
    answers[tr("Exportation terminée")] = [QMessageBox.Close]
    w.action_export.trigger()

    # ---- restore
    restore = class_backup.RestoreDialog(class_backup.list_backups(w.db.path), len(w.db.data), w)
    restore.list.setCurrentRow(0)
    save(grab_dialog(app, restore), "26_restaurer")

    w.db.close()
    shutil.rmtree(tmp, ignore_errors=True)
    print("done:", OUT)
    os._exit(0)


def select_row_index(w, espece):
    for row in range(w.table.rowCount()):
        if w.table.item(row, 1).text() == espece:
            return row
    raise ValueError(espece)


if __name__ == "__main__":
    main()
