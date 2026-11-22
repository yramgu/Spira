# Spira

Spira is a desktop application for cataloguing a shell (seashell) collection. It was formerly called *coquille-explorer*.

Each shell gets a record with its family, species, variant, author, locality, size, storage place, prices, comments, a photo and a position on a world map. You can then:

- search the collection by family or species, or by any field with the advanced search
- view the photo full screen and see where the shell was found on the map
- add, edit and delete records, with an undo after a delete
- print a single record, or the whole collection as a catalogue (preview, printer or PDF)
- export the collection to Excel
- see collection statistics
- back up and restore the database (a few automatic backups are also kept)

The interface is in French, and the built-in user manual opens with the **Aide** button or **F1**.

![Spira main window](ui/manual/img/01_fenetre.jpg)

---

## For developers

### Project structure

```
coquille_explorer.py      Entry point: main window, menus, wiring of all the features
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
testClass.py              Placeholder hook used by the main window for quick tests

config/config.json        User settings (database file name, log level, ...)
database/                 coquille_database.db (SQLite); automatic backups go to database/backups/
ui/ui_coquillages.ui      Qt Designer file for the main window
ui/ui_coquillages.py      Generated from the .ui file (do not edit by hand)
ui/world_map.json         World map outlines (Natural Earth)
ui/manual/                User manual: manuel.md (source), manuel.html (built), img/
tools/build_manual.py     Builds ui/manual/manuel.html from manuel.md
tools/manual_screenshots.py  Regenerates the manual screenshots on a demo collection
tools/build_exe.py        Builds the Windows application into release/coquille_explorer/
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
python coquille_explorer.py
```

The app opens the database named in `config/config.json` (`"db"`, looked up in `database/`). Logs are written to `debug.log`, which is overwritten at each start.

### Common tasks

After editing the main window in Qt Designer, regenerate its Python code:

```bash
pyuic5 -o ui/ui_coquillages.py ui/ui_coquillages.ui
```

Rebuild the user manual:

```bash
python tools/manual_screenshots.py   # optional: refresh the screenshots
python tools/build_manual.py
```

Build the Windows application (needs `pyinstaller`, not in the requirements):

```bash
python tools/build_exe.py
```

It makes a one-folder build (`Spira.exe` + `_internal/`), which starts faster than a one-file exe. The result goes to `release/coquille_explorer/` (git-ignored), with `ui/` refreshed. `config/` and `database/` are copied there only if missing, so a rebuild keeps the release's settings and collection. Copy the whole folder to install the app.

Back up `database/coquille_database.db` before testing database changes, or work on a copy of it.
