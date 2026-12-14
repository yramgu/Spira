# Spira

Spira is a desktop application for cataloguing a shell (seashell) collection.

Each shell gets a record with its family, species, variant, author, locality, size, storage place, prices, comments, a photo and a position on a world map. You can then:

- search the collection by family or species, or by any field with the advanced search
- view the photo full screen and see where the shell was found on the map
- add, edit and delete records, with an undo after a delete
- print a single record, or the whole collection as a catalogue (preview, printer or PDF)
- export the collection to Excel
- see collection statistics
- back up and restore the database (a few automatic backups are also kept)

The interface is in English or French (**Settings > Language**; English by default, and the choice is remembered in `config/config.json`). The built-in user manual opens in the same language with the **Help** button or **F1**.

![Spira main window](ui/manual/img_en/01_fenetre.jpg)

---

## For developers

### Project structure

```
spira.py      Entry point: main window, menus, wiring of all the features
class_db.py               SQLite access (Coquillages + Images tables), schema upgrades, backups
class_config.py           Reads config/config.json, resolves paths (script or frozen exe)
class_map.py              Vector world map (pyqtgraph), shell position, zone selection
class_image.py            Photo display
class_viewer.py           Full-screen photo viewer
class_entry_popup.py      Read-only pop-up of one record (opened from the statistics)
class_search.py           Advanced search dialog (Outils > Recherche avancée) and the list filters (incl. map zone)
class_worms.py            "Vérifier le nom": WoRMS web service lookup (background thread) and its dialog
class_stats.py            Statistics window (Outils > Statistiques)
class_print.py            Printable record and catalogue (preview, print, PDF)
class_export.py           Excel export
class_backup.py           List and restore database backups
geo.py                    Map projection and coordinate helpers (no Qt)
theme.py                  Palette, stylesheet, icons
i18n.py                   Interface language: tr() and the English texts (the French text in the code is the key)
testClass.py              Placeholder hook used by the main window for quick tests

config/config.json        User settings (database file name, interface language, log level, ...)
database/                 coquille_database.db (SQLite); automatic backups go to database/backups/
ui/ui_coquillages.ui      Qt Designer file for the main window
ui/ui_coquillages.py      Generated from the .ui file (do not edit by hand)
ui/world_map.json         World map outlines (Natural Earth)
ui/manual/                User manuals: manual_en.md + img_en/ (English), manuel.md + img/ (French); the .html pages are built
tools/build_manual.py     Builds manual_en.html and manuel.html from their .md
tools/manual_screenshots.py  Regenerates the manual screenshots on a demo collection, in each language
tools/build_exe.py        Builds the Windows application into release/spira/
divers/                   Sample shell photos
```

Photos are stored in the database as BLOBs (`Images` table, one per shell `Id`). There are no separate image files. The schema is upgraded automatically when the application opens an older database.

### Requirements

The app has been tested with Python 3.12. The pinned versions are in [requirements_py_3-12.txt](requirements_py_3-12.txt):

| Package    | Version | Used for                          |
|------------|---------|-----------------------------------|
| PyQt5      | 5.15.11 | GUI                               |
| pyqtgraph  | 0.14.0  | Map and image views, charts       |
| numpy      | 2.5.5   | Map geometry, image arrays        |
| pandas     | 3.1.1   | In-memory table of the collection |
| pillow     | 13.0.0  | Image loading / conversion        |
| openpyxl   | 3.1.5   | Excel export                      |
| markdown   | 3.7     | Only for `tools/build_manual.py`  |

Set up the environment:

```bash
python -m venv venv-shellfish
venv-shellfish\Scripts\activate          # Windows
pip install -r requirements_py_3-12.txt
```

You can also use a conda prefix env (`conda create -p ./venv-shellfish python=3.12`). Folders whose names contain `venv` are git-ignored.

### Launching

Run the app from the project folder:

```bash
python spira.py
```

The app opens the database named in `config/config.json` (`"db"`, looked up in `database/`). The interface language is `"language"` in the same file: `"en"` (default) or `"fr"`; **Settings > Language** changes it and offers to restart. The colour theme is `"theme"`: `"system"` (default, follows the Windows light/dark app mode), `"light"` or `"dark"`; **Settings > Theme** changes and saves it, and offers to restart. Printed sheets and catalogues always use the light colours. The currency of the prices is `"currency"`: any text, such as `"€"` (default), `"£"` or `"CHF"`; **Settings > Currency** changes and saves it, at once (no restart). It is shown in the statistics and read in the price fields (`"20 £"`, `"CHF 15"`, `"15 GBP"`). A price written in another currency can't be read and is left out of the totals. Logs are written to `debug.log`, which is overwritten at each start.

To add or change an interface text, write it in French inside `tr("...")` (or `trn(n, singular, plural)`) and add its English version to `EN` in [i18n.py](i18n.py). A French text without English is shown in French and logged once as a warning.

### Common tasks

After editing the main window in Qt Designer, regenerate its Python code:

```bash
pyuic5 -o ui/ui_coquillages.py ui/ui_coquillages.ui
```

Rebuild the user manuals (English and French; keep the two .md files in step when you change one):

```bash
python tools/manual_screenshots.py   # optional: refresh the screenshots (both languages; or add en / fr)
python tools/build_manual.py
```

Build the Windows application (needs `pyinstaller`, not in the requirements):

```bash
python tools/build_exe.py            # build, then zip
python tools/build_exe.py --no-zip   # build only
```

It makes a one-folder build (`Spira.exe` + `_internal/`), which starts faster than a one-file exe. The result goes to `release/spira/` (git-ignored), with `ui/` refreshed. `config/` and `database/` are copied there only if missing, so a rebuild keeps the release's settings and collection. Copy the whole folder to install the app.

The folder is then zipped to `release/spira_v<version>.zip` (version from `VERSION_MAJOR` / `VERSION_MINOR` in `spira.py`; an existing zip of the same version is replaced). The zip leaves out `database/backups/`, the `*.backup` files and `debug.log`, so the backups made when you test-run the release don't end up in it.

Back up `database/coquille_database.db` before testing database changes, or work on a copy of it.
