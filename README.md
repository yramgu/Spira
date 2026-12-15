# Spira

> [!NOTE]
> 🇫🇷 Description française disponible [plus bas](#présentation-).

Spira is a desktop application for cataloguing a seashell collection. Interface and user manual in **English and French** 🇬🇧 🇫🇷.

![Spira main window: the collection list, the selected record, its photo and where it was found](docs/screenshots/main_window.jpg)

*The main window: the collection list, the chosen record, its photo and where it was found.*

- **One record per shell**: family, species, locality, size, storage place, value, comments, two photos and where it was found on a world map
- **Quick search** by typing part of a family or species name
- **Add, edit and delete** records, with undo after a delete
- **Photos full screen** and the find location on the map
- **Print** a record or a full catalogue with photos (printer or PDF), **export** to Excel
- **Automatic backups**, and restore in a few clicks
- **Statistics**: totals, families, map of the collection, most valuable shells, records still to complete
- **Advanced search** on any field, price ranges included (`>100`, `10-50`), or by drawing a zone on the map
- **Name check** against [WoRMS](https://www.marinespecies.org/), the World Register of Marine Species (online)
- **User manual** accessible through **help button** or pressing **F1**

![Spira statistics window: totals, families, map of the collection, records to complete, most valuable shells](docs/screenshots/statistics.jpg)

*Tools > Statistics: an overview of the whole collection. Click a family, a shell or an incomplete field to go to those records.*

## Download

Ready-to-use Windows versions are on the **[Releases page](https://github.com/yramgu/Spira/releases)**: no Python needed.

1. Download `spira_v<version>.zip` from the latest release.
2. Unzip it anywhere, for example in your Documents.
3. Open the `spira` folder and double-click `Spira.exe`.

Nothing is installed on the computer: the collection, its backups and the settings stay in the `spira` folder, next to `Spira.exe`. To move Spira to another computer, copy the whole folder.

## Présentation 🇫🇷

Spira est une application de bureau pour cataloguer une collection de coquillages. Interface et manuel d'utilisation en **anglais et en français** 🇬🇧 🇫🇷.

![Fenêtre principale de Spira : la liste de la collection, la fiche sélectionnée, sa photo et son lieu de découverte](docs/screenshots/main_window.jpg)

*La fenêtre principale : la liste de la collection, la fiche choisie, sa photo et son lieu de découverte.*

- **Une fiche par coquillage** : famille, espèce, localité, taille, lieu de rangement, valeur, commentaires, deux photos et lieu de découverte sur une carte du monde
- **Recherche rapide** en tapant une partie du nom de famille ou d'espèce
- **Ajout, modification et suppression** de fiches, avec annulation après une suppression
- **Photos en plein écran** et lieu de découverte sur la carte
- **Impression** d'une fiche ou d'un catalogue complet avec photos (imprimante ou PDF), **export** vers Excel
- **Sauvegardes automatiques**, et restauration en quelques clics
- **Statistiques** : totaux, familles, carte de la collection, coquillages les plus précieux, fiches à compléter
- **Recherche avancée** sur n'importe quel champ, fourchettes de prix comprises (`>100`, `10-50`), ou en dessinant une zone sur la carte
- **Vérification des noms** auprès de [WoRMS](https://www.marinespecies.org/), le registre mondial des espèces marines (en ligne)
- **Manuel d'utilisation** accessible par le **bouton d'aide** ou la touche **F1**

![Fenêtre des statistiques de Spira : totaux, familles, carte de la collection, fiches à compléter, coquillages les plus précieux](docs/screenshots/statistics.jpg)

*Outils > Statistiques : une vue d'ensemble de toute la collection. Cliquez sur une famille, un coquillage ou un champ incomplet pour accéder aux fiches correspondantes.*

### Téléchargement

Des versions Windows prêtes à l'emploi sont disponibles sur la **[page Releases](https://github.com/yramgu/Spira/releases)** : Python n'est pas nécessaire.

1. Téléchargez `spira_v<version>.zip` depuis la dernière version publiée.
2. Décompressez-le où vous voulez, par exemple dans vos Documents.
3. Ouvrez le dossier `spira` et double-cliquez sur `Spira.exe`.

Rien n'est installé sur l'ordinateur : la collection, ses sauvegardes et les réglages restent dans le dossier `spira`, à côté de `Spira.exe`. Pour déplacer Spira sur un autre ordinateur, copiez le dossier entier.

## License

Copyright © 2026 yramgu

Spira is free software, released under the **[GNU General Public License v3.0](LICENSE)**. You may use it, study it, share it and change it. If you distribute Spira, or a version you changed, you must do so under the same license and make its source code available: nobody can turn it into closed-source software.

Spira uses PyQt5 (GPL v3) and other libraries under their own licenses, listed in [Requirements](#requirements).

---

## For developers

### Project structure

```
spira.py                  Entry point: main window, menus, wiring of all the features
class_db.py               SQLite access (Coquillages + Images tables), schema upgrades, backups
class_config.py           Reads config/config.json, resolves paths (script or frozen exe)
class_map.py              Vector world map (pyqtgraph), shell position, zone selection
class_image.py            Photo display
class_viewer.py           Full-screen photo viewer
class_entry_popup.py      Read-only pop-up of one record (opened from the statistics)
class_search.py           Advanced search dialog (Tools > Advanced search) and the list filters (incl. map zone)
class_worms.py            "Check name": WoRMS web service lookup (background thread) and its dialog
class_stats.py            Statistics window (Tools > Statistics)
class_print.py            Printable record and catalogue (preview, print, PDF)
class_export.py           Excel export
class_backup.py           List and restore database backups
geo.py                    Map projection and coordinate helpers (no Qt)
theme.py                  Palette, stylesheet, icons
i18n.py                   Interface language: tr() and the English texts (the French text in the code is the key)
testClass.py              Placeholder hook used by the main window for quick tests

config/config.json        User settings (database file name, language, theme, currency, ...)
database/                 SQLite databases (git-ignored, except the small sample coquille_database_test.db);
                          automatic backups go to database/backups/
ui/icon.ico               Application icon
ui/ui_coquillages.ui      Qt Designer file for the main window
ui/ui_coquillages.py      Generated from the .ui file (do not edit by hand)
ui/world_map.json         World map outlines (Natural Earth)
ui/manual/                User manuals: manual_en.md + img_en/ (English), manuel.md + img/ (French); the .html pages are built
tools/build_manual.py     Builds manual_en.html and manuel.html from their .md
tools/manual_screenshots.py  Regenerates the manual screenshots on a demo collection, in each language
tools/build_exe.py        Builds the Windows application into release/spira/
divers/                   Sample shell photos (used by tools/manual_screenshots.py)
docs/screenshots/         Screenshots shown in this README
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
python -m venv venv-seashell
venv-seashell\Scripts\activate          # Windows
pip install -r requirements_py_3-12.txt
```

You can also use a conda prefix env (`conda create -p ./venv-seashell python=3.12`). Folders whose names contain `venv` are git-ignored.

### Launching

Run the app from the project folder:

```bash
python spira.py
```

The app opens the database named in `config/config.json` (`"db"`, looked up in `database/`). If that file does not exist, an empty database is created there and the app says so: the committed config names `shell_database.db`, which is not in git, so a fresh clone starts with an empty collection. To try the app with a few records, set `"db"` to `coquille_database_test.db` (7 sample shells, with photos).

The other settings in the same file: the interface language is `"language"`: `"en"` or `"fr"` (English if the key is missing; the committed config has `"fr"`); **Settings > Language** changes it and offers to restart. The colour theme is `"theme"`: `"system"` (default, follows the Windows light/dark app mode), `"light"` or `"dark"`; **Settings > Theme** changes and saves it, and offers to restart. Printed sheets and catalogues always use the light colours. The currency of the prices is `"currency"`: any text, such as `"€"` (default), `"£"` or `"CHF"`; **Settings > Currency** changes and saves it, at once (no restart). It is shown in the statistics and read in the price fields (`"20 £"`, `"CHF 15"`, `"15 GBP"`). A price written in another currency can't be read and is left out of the totals. `"auto_backups"` is the number of automatic backups kept in `database/backups/` (default 5). Logs are written to `debug.log` in the current folder, which is overwritten at each start.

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

It makes a one-folder build (`Spira.exe` + `_internal/`), which starts faster than a one-file exe. The result goes to `release/spira/` (git-ignored), with `ui/` and `LICENSE` refreshed. `config/` is copied there only if missing, so a rebuild keeps the release's settings. `database/` is created empty (Spira creates the database at its first start): the project's databases are never copied into a release, and a rebuild keeps the collection of an existing release. Copy the whole folder to install the app.

The folder is then zipped to `release/spira_v<version>.zip` (version from `VERSION_MAJOR` / `VERSION_MINOR` in `spira.py`; an existing zip of the same version is replaced). In the zip, `database/` is always empty, and the `*.backup` files and `debug.log` are left out, so the collection and backups made when you test-run the release never end up in it.

Back up your database file before testing database changes, or work on a copy of it.
