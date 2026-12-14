"""
# Name:        class_db
# Purpose:     database handling
#
#
# Author:      Yannish RAMGULAM
#
# Created:     14/08/2024
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

Data model (schema version 1.1):
    Coquillages.Id is an INTEGER PRIMARY KEY: it is assigned by SQLite on insert
    and NEVER changes afterwards (no renumbering on delete).
    Images.Id references Coquillages.Id with ON DELETE CASCADE, so a shell and
    its images are always created/deleted together.
    Images.Image is the main photo, Images.Image2 an optional second one (schema 1.4).
    Every add/edit/delete runs in a single transaction: either everything is
    written or nothing is.
"""

#!usr/bin/env python

import os
import filecmp
import sqlite3 as sq
import shutil
from datetime import datetime

# setup logging
import logging
logger = logging.getLogger(__name__)

try:
    import pandas as pd
except ImportError:
    logger.exception("Pandas import failed. Version 3.1.1 verified to work")
    os._exit(0)

from class_config import Config
import geo

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

# schema version written in the Version table once the db has been upgraded
SCHEMA_MAJOR = 1
SCHEMA_MINOR = 4

# columns of the Coquillages table that can be written from the GUI
EDITABLE_COLUMNS = ["Famille", "Espece", "Auteur", "Localite", "Taille",
                    "Prix_est", "Prix_rel", "lon", "lat", "Commentaire", "Stockage"]

# columns added after schema 1.1: name -> SQL type (added with ALTER TABLE on open)
#   lon / lat (schema 1.3): position in degrees, replacing the old map_x / map_y pixels
#   (kept untouched in the table). They are NOT in CREATE_COQUILLAGES on purpose, so that
#   adding them always runs the conversion from map_x / map_y.
ADDED_COLUMNS = {"Stockage": "TEXT", "lon": "REAL", "lat": "REAL"}

# columns added to the Images table: Image2 (schema 1.4) is the optional second photo
ADDED_IMAGE_COLUMNS = {"Image2": "BLOB"}

# update_coquillage(): leave the second photo as it is
KEEP = object()

# columns that had another name in older databases: old name -> current name
# (the 1.0 databases in use store the storage place in "Storage")
RENAMED_COLUMNS = {"Storage": "Stockage"}

# how upgrade_db copies some columns from the old table ({} is the old column name)
UPGRADE_EXPRESSIONS = {"Famille": 'TRIM("{}")', "Espece": 'TRIM("{}")', "Variante": 'CAST("{}" AS INTEGER)'}

CREATE_COQUILLAGES = """
CREATE TABLE "Coquillages" (
    "Id"          INTEGER PRIMARY KEY,
    "Famille"     TEXT NOT NULL,
    "Espece"      TEXT NOT NULL,
    "Variante"    INTEGER NOT NULL,
    "Auteur"      TEXT,
    "Localite"    TEXT,
    "Taille"      TEXT,
    "Prix_est"    TEXT,
    "Prix_rel"    TEXT,
    "map_x"       REAL,
    "map_y"       REAL,
    "Commentaire" TEXT,
    "Stockage"    TEXT
)"""

CREATE_IMAGES = """
CREATE TABLE "Images" (
    "Id"    INTEGER PRIMARY KEY REFERENCES "Coquillages"("Id") ON DELETE CASCADE,
    "Image" BLOB
)"""


class DbError(Exception):
    """
    Raised when a db operation fails. Nothing has been written when it is raised.
    """


class Db():
    """
    db handling
    """
    def __init__(self):
        self.db          = None
        self.path        = None
        self.summary     = pd.DataFrame()
        self.version     = pd.DataFrame()
        self.data        = pd.DataFrame()
        self.subset_data = self.data
        self.config      = Config()

    @staticmethod
    def create_db(path):
        """
        Create a new empty db with the current schema (first use: no db file yet).
        Tables are created at schema 1.1; open_db() then adds the later columns
        (add_missing_columns), so the schema is defined in one place only.
        """
        logger.info("Creating new empty database %s", path)
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        db = sq.connect(path)
        try:
            with db:
                db.execute('CREATE TABLE "Version" ("Major" INTEGER, "Minor" INTEGER)')
                db.execute('CREATE TABLE "Summary" ("last_updated" TEXT)')
                db.execute('CREATE TABLE "Map" ("map" BLOB)')
                db.execute(CREATE_COQUILLAGES)
                db.execute(CREATE_IMAGES)
                db.execute("INSERT INTO Version (Major, Minor) VALUES (1, 1)")
                db.execute("INSERT INTO Summary (last_updated) VALUES (?)",
                           (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
        except sq.Error as error:
            db.close()
            os.remove(path)     # do not leave a half-created db behind
            logger.exception("Could not create database %s", path)
            raise DbError(f"Could not create database {path}: {error}") from error
        db.close()

    def open_db(self, path, create_if_missing=False):
        """
        open the db, and upgrade its schema if needed.
        If create_if_missing, a missing db is created empty first.
        Returns True if the db was created.
        """
        created = False
        if create_if_missing and not os.path.exists(path):
            self.create_db(path)
            created = True
        if os.path.exists(path):
            # open db
            logger.info("Opening database %s", path)
            self.path = path
            self.db = sq.connect(path)
            self.db.execute("PRAGMA foreign_keys = ON")
            if self.needs_upgrade():
                self.upgrade_db()
            self.add_missing_columns()
        else:
            logger.error("Cannot find database %s", path)
            os._exit(0)
        return created

    def get_data(self):
        """
        Get main data
        """
        logger.info("Loading data from DB")
        self.summary = pd.read_sql_query("SELECT * from Summary", self.db)
        self.version = pd.read_sql_query("SELECT * from Version", self.db)
        self.data    = pd.read_sql_query("SELECT * from Coquillages", self.db)
        self.data    = self.data.sort_values(by=["Famille", "Espece", "Variante"]).reset_index(drop=True) # sort in alphabetical order

    def get_entry(self, entry_id):
        """
        Return the row (pandas Series) of the shell with the given Id, or None
        """
        rows = self.data[self.data["Id"] == entry_id]
        if len(rows) == 0:
            return None
        return rows.iloc[0]

    def get_map(self):
        """
        Get the map image
        """
        row = self.db.execute("SELECT map FROM Map").fetchone()
        return row[0] if row is not None else None

    def ids_with_image(self):
        """
        Ids of the shells that have a photo
        """
        return [row[0] for row in self.db.execute("SELECT Id FROM Images WHERE Image IS NOT NULL").fetchall()]

    def get_image(self, entry_id):
        """
        Get the image of the shell with the given Id, or None if it has none
        """
        row = self.db.execute("SELECT Image FROM Images WHERE Id = ?", (int(entry_id),)).fetchone()
        return row[0] if row is not None else None

    def get_images(self, entry_id):
        """
        (main photo, second photo) of the shell with the given Id, None for a missing one
        """
        row = self.db.execute("SELECT Image, Image2 FROM Images WHERE Id = ?", (int(entry_id),)).fetchone()
        return (row[0], row[1]) if row is not None else (None, None)

    #--------------------------------------------------
    #               variant handling
    #--------------------------------------------------

    @staticmethod
    def _group_key(famille, espece):
        """
        Family/species comparison is case-insensitive and ignores surrounding spaces
        """
        return famille.strip().upper(), espece.strip().upper()

    def _next_variant(self, cursor, famille, espece, exclude_id=None):
        """
        Next free variant number in a family/species group
        """
        key = self._group_key(famille, espece)
        query = """SELECT MAX(Variante) FROM Coquillages
                   WHERE UPPER(TRIM(Famille)) = ? AND UPPER(TRIM(Espece)) = ?"""
        params = list(key)
        if exclude_id is not None:
            query += " AND Id != ?"
            params.append(int(exclude_id))
        current_max = cursor.execute(query, params).fetchone()[0]
        return 1 if current_max is None else int(current_max) + 1

    def _renumber_variants(self, cursor, famille, espece):
        """
        Make the variants of a family/species group contiguous (1..n), keeping their order
        """
        key = self._group_key(famille, espece)
        ids = [row[0] for row in cursor.execute(
            """SELECT Id FROM Coquillages
               WHERE UPPER(TRIM(Famille)) = ? AND UPPER(TRIM(Espece)) = ?
               ORDER BY CAST(Variante AS INTEGER), Id""", key).fetchall()]
        for variant, entry_id in enumerate(ids, start=1):
            cursor.execute("UPDATE Coquillages SET Variante = ? WHERE Id = ?", (variant, entry_id))

    #--------------------------------------------------
    #               add / update / delete
    #--------------------------------------------------

    @staticmethod
    def _clean(data):
        """
        Keep only the writable columns, strip family/species
        """
        values = {key: data.get(key) for key in EDITABLE_COLUMNS}
        values["Famille"] = (values["Famille"] or "").strip()
        values["Espece"]  = (values["Espece"] or "").strip()
        if values["Famille"] == "" or values["Espece"] == "":
            raise DbError("Famille and Espece cannot be empty")
        return values

    def add_entry(self, data, image, image2=None):
        """
        Add a new coquillage (and its photos: image, optional image2) to the db.
        Returns the Id of the new entry.
        """
        values = self._clean(data)
        try:
            with self.db:   # single transaction: commit on success, rollback on error
                cursor = self.db.cursor()
                values["Variante"] = self._next_variant(cursor, values["Famille"], values["Espece"])
                columns = list(values.keys())
                cursor.execute(
                    f"INSERT INTO Coquillages ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
                    [values[c] for c in columns])
                new_id = cursor.lastrowid
                cursor.execute("INSERT INTO Images (Id, Image, Image2) VALUES (?, ?, ?)", (new_id, image, image2))
                self._update_timestamp(cursor)
        except sq.Error as error:
            logger.exception("Error while adding entry")
            raise DbError(f"Could not add entry: {error}") from error

        logger.info("Added entry Famille: %s - Espece: %s - Variante: %s - Id: %s",
                    values["Famille"], values["Espece"], values["Variante"], new_id)
        return new_id

    def update_coquillage(self, data, image=None, image2=KEEP):
        """
        Update a coquillage in the DB.
        If the family/species changes, the entry gets the next variant of its new group
        and the variants of its old group are renumbered.
        If image is not None, the main photo is replaced too.
        image2 replaces the second photo (None removes it); KEEP leaves it as it is.
        """
        entry_id = int(data["Id"])
        values = self._clean(data)
        logger.info("Updating entry with Id %s", entry_id)
        try:
            with self.db:
                cursor = self.db.cursor()
                row = cursor.execute("SELECT Famille, Espece FROM Coquillages WHERE Id = ?", (entry_id,)).fetchone()
                if row is None:
                    raise DbError(f"No entry with Id {entry_id}")
                old_famille, old_espece = row
                group_changed = self._group_key(old_famille, old_espece) != self._group_key(values["Famille"], values["Espece"])
                if group_changed:
                    values["Variante"] = self._next_variant(cursor, values["Famille"], values["Espece"], exclude_id=entry_id)

                columns = list(values.keys())
                cursor.execute(
                    f"UPDATE Coquillages SET {', '.join(c + ' = ?' for c in columns)} WHERE Id = ?",
                    [values[c] for c in columns] + [entry_id])

                if group_changed:
                    self._renumber_variants(cursor, old_famille, old_espece)
                # upserts, not INSERT OR REPLACE: that would delete the other photo of the row
                if image is not None:
                    cursor.execute("""INSERT INTO Images (Id, Image) VALUES (?, ?)
                                      ON CONFLICT(Id) DO UPDATE SET Image = excluded.Image""", (entry_id, image))
                if image2 is not KEEP:
                    cursor.execute("""INSERT INTO Images (Id, Image2) VALUES (?, ?)
                                      ON CONFLICT(Id) DO UPDATE SET Image2 = excluded.Image2""", (entry_id, image2))
                self._update_timestamp(cursor)
        except sq.Error as error:
            logger.exception("Error while updating entry")
            raise DbError(f"Could not update entry: {error}") from error

    def delete_entry(self, entry_id):
        """
        Delete a coquillage (and its photos) from the db.
        Ids of the other entries are NOT changed.
        Returns a snapshot {"row": {...}, "image": bytes|None, "image2": bytes|None}
        that restore_entry() can put back.
        """
        entry_id = int(entry_id)
        try:
            with self.db:
                cursor = self.db.cursor()
                cursor.execute("SELECT * FROM Coquillages WHERE Id = ?", (entry_id,))
                values = cursor.fetchone()
                if values is None:
                    raise DbError(f"No entry with Id {entry_id}")
                row = dict(zip([col[0] for col in cursor.description], values))
                images = cursor.execute("SELECT Image, Image2 FROM Images WHERE Id = ?", (entry_id,)).fetchone()
                # image is removed by ON DELETE CASCADE, explicit delete kept as a safety net
                cursor.execute("DELETE FROM Images WHERE Id = ?", (entry_id,))
                cursor.execute("DELETE FROM Coquillages WHERE Id = ?", (entry_id,))
                self._renumber_variants(cursor, row["Famille"], row["Espece"])
                self._update_timestamp(cursor)
        except sq.Error as error:
            logger.exception("Error while deleting entry")
            raise DbError(f"Could not delete entry: {error}") from error
        logger.info("Deleted entry with Id %s", entry_id)
        images = images if images is not None else (None, None)
        return {"row": row, "image": images[0], "image2": images[1]}

    def restore_entry(self, snapshot):
        """
        Put back an entry deleted by delete_entry() (undo).
        It gets its old Id back if still free, and its old variant number
        (the other variants of its group move up to make room).
        Returns the Id of the restored entry.
        """
        row = dict(snapshot["row"])
        try:
            with self.db:
                cursor = self.db.cursor()
                if cursor.execute("SELECT 1 FROM Coquillages WHERE Id = ?", (row["Id"],)).fetchone():
                    row.pop("Id")   # Id reused meanwhile: let SQLite pick a new one
                key = self._group_key(row["Famille"], row["Espece"])
                cursor.execute("""UPDATE Coquillages SET Variante = Variante + 1
                                  WHERE UPPER(TRIM(Famille)) = ? AND UPPER(TRIM(Espece)) = ?
                                  AND Variante >= ?""", (key[0], key[1], int(row["Variante"])))
                columns = list(row.keys())
                cursor.execute(
                    f"INSERT INTO Coquillages ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
                    [row[c] for c in columns])
                new_id = row.get("Id", cursor.lastrowid)
                if snapshot.get("image") is not None or snapshot.get("image2") is not None:
                    cursor.execute("INSERT INTO Images (Id, Image, Image2) VALUES (?, ?, ?)",
                                   (new_id, snapshot.get("image"), snapshot.get("image2")))
                self._renumber_variants(cursor, row["Famille"], row["Espece"])
                self._update_timestamp(cursor)
        except sq.Error as error:
            logger.exception("Error while restoring entry")
            raise DbError(f"Could not restore entry: {error}") from error
        logger.info("Restored entry with Id %s", new_id)
        return new_id

    def _update_timestamp(self, cursor):
        """
        Update db timestamp (inside the caller's transaction)
        """
        date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("UPDATE Summary SET last_updated = ?", (date,))

    #--------------------------------------------------
    #               backup / upgrade
    #--------------------------------------------------

    def backup_db(self, source=None, target=None):
        """
        Backup the db
        """
        if source is not None and target is not None:
            shutil.copy(source, target)

    @staticmethod
    def auto_backup(path, keep=5):
        """
        Copy the db file to <db folder>/backups/<name>_<date>.db and keep the `keep` newest copies.
        Nothing is copied if the db is identical to the newest backup, so opening the
        app several times without changes does not push older versions out.
        Returns the backup path, or None if no copy was needed.
        """
        folder = os.path.join(os.path.dirname(path), "backups")
        os.makedirs(folder, exist_ok=True)
        stem = os.path.splitext(os.path.basename(path))[0]
        existing = sorted(f for f in os.listdir(folder) if f.startswith(stem + "_") and f.endswith(".db"))
        if existing and filecmp.cmp(path, os.path.join(folder, existing[-1]), shallow=False):
            logger.info("Database unchanged since last automatic backup %s", existing[-1])
            return None
        target = os.path.join(folder, f"{stem}_{datetime.now():%Y-%m-%d_%H%M%S}.db")
        shutil.copy2(path, target)
        existing.append(os.path.basename(target))
        for old in sorted(existing)[:-keep] if keep > 0 else []:
            os.remove(os.path.join(folder, old))
            logger.info("Removed old automatic backup %s", old)
        logger.info("Automatic backup saved as %s", target)
        return target

    def needs_upgrade(self):
        """
        True if the db still uses the old schema (Id without PRIMARY KEY)
        """
        columns = self.db.execute('PRAGMA table_info("Coquillages")').fetchall()
        # row format: (cid, name, type, notnull, default, pk)
        return not any(col[1] == "Id" and col[5] == 1 for col in columns)

    def add_missing_columns(self):
        """
        Add the columns introduced after schema 1.1 (e.g. Stockage, Images.Image2).
        ALTER TABLE ADD COLUMN keeps all existing data; new column is NULL for existing rows.
        """
        existing = {col[1] for col in self.db.execute('PRAGMA table_info("Coquillages")').fetchall()}
        renamed = {old: new for old, new in RENAMED_COLUMNS.items() if old in existing and new not in existing}
        existing |= set(renamed.values())
        missing = {name: sql_type for name, sql_type in ADDED_COLUMNS.items() if name not in existing}
        existing_images = {col[1] for col in self.db.execute('PRAGMA table_info("Images")').fetchall()}
        missing_images = {name: sql_type for name, sql_type in ADDED_IMAGE_COLUMNS.items() if name not in existing_images}
        if not missing and not renamed and not missing_images:
            return
        try:
            with self.db:
                self.db.execute("BEGIN")    # DDL does not open a transaction implicitly
                for old, new in renamed.items():
                    logger.info("Renaming column %s to %s in Coquillages", old, new)
                    self.db.execute(f'ALTER TABLE "Coquillages" RENAME COLUMN "{old}" TO "{new}"')
                for name, sql_type in missing.items():
                    logger.info("Adding column %s to Coquillages", name)
                    self.db.execute(f'ALTER TABLE "Coquillages" ADD COLUMN "{name}" {sql_type}')
                for name, sql_type in missing_images.items():
                    logger.info("Adding column %s to Images", name)
                    self.db.execute(f'ALTER TABLE "Images" ADD COLUMN "{name}" {sql_type}')
                if "lon" in missing:
                    self._convert_legacy_positions()
                self.db.execute("UPDATE Version SET Major = ?, Minor = ?", (SCHEMA_MAJOR, SCHEMA_MINOR))
        except sq.Error as error:
            added = list(missing) + list(missing_images)
            logger.exception("Could not add columns %s / rename %s", added, renamed)
            raise DbError(f"Could not add columns {added} / rename {renamed}: {error}") from error

    def _convert_legacy_positions(self):
        """
        Fill lon / lat from the pixel position on the old raster map (approximate, see geo.py)
        """
        rows = self.db.execute("SELECT Id, map_x, map_y FROM Coquillages").fetchall()
        for entry_id, map_x, map_y in rows:
            try:
                position = geo.legacy_pixel_to_lonlat(float(map_x), float(map_y))
            except (TypeError, ValueError):
                position = None
            if position is not None:
                self.db.execute("UPDATE Coquillages SET lon = ?, lat = ? WHERE Id = ?", (position[0], position[1], entry_id))
                logger.info("Id %s: map (%s, %s) -> lon %s, lat %s", entry_id, map_x, map_y, *position)

    def upgrade_db(self):
        """
        Upgrade the db to schema 1.1 (then 1.2 via add_missing_columns):
            - Coquillages.Id becomes an INTEGER PRIMARY KEY
            - Images.Id becomes a foreign key with ON DELETE CASCADE
            - Variante becomes an INTEGER, renumbered 1..n per family/species
        Existing Ids are kept, so every shell keeps its image.
        A copy of the db is saved as <db>.pre-upgrade.backup first.
        """
        backup = self.path + ".pre-upgrade.backup"
        logger.info("Upgrading database schema, backup saved as %s", backup)
        self.db.close()
        self.backup_db(source=self.path, target=backup)
        self.db = sq.connect(self.path, isolation_level=None)  # manual transaction control for DDL
        cursor = self.db.cursor()

        # sanity checks: refuse to guess if the existing data is inconsistent
        problems = []
        dup_coq = cursor.execute("SELECT Id FROM Coquillages GROUP BY Id HAVING COUNT(*) > 1").fetchall()
        dup_img = cursor.execute("SELECT Id FROM Images GROUP BY Id HAVING COUNT(*) > 1").fetchall()
        orphan  = cursor.execute("SELECT Id FROM Images WHERE Id NOT IN (SELECT Id FROM Coquillages)").fetchall()
        noimg   = cursor.execute("SELECT Id FROM Coquillages WHERE Id NOT IN (SELECT Id FROM Images)").fetchall()
        if dup_coq: problems.append(f"duplicate Coquillages Ids {[r[0] for r in dup_coq]}")
        if dup_img: problems.append(f"duplicate Images Ids {[r[0] for r in dup_img]}")
        if orphan:  problems.append(f"images without shell {[r[0] for r in orphan]}")
        if noimg:   logger.warning("Shells without image (allowed): %s", [r[0] for r in noimg])
        if problems:
            self.db.close()
            message = "Cannot upgrade database: " + "; ".join(problems)
            logger.error(message)
            raise DbError(message)
        old_columns = cursor.execute('PRAGMA table_info("Coquillages")').fetchall()
        old_names = {col[1] for col in old_columns}

        try:
            cursor.execute("BEGIN")
            cursor.execute('ALTER TABLE "Coquillages" RENAME TO "Coquillages_old"')
            cursor.execute('ALTER TABLE "Images" RENAME TO "Images_old"')
            cursor.execute(CREATE_COQUILLAGES)
            cursor.execute(CREATE_IMAGES)
            # copy every old column, so no data is dropped: renamed ones go to their
            # current name, columns the new table does not know are added to it as they are
            new_names = {col[1] for col in cursor.execute('PRAGMA table_info("Coquillages")').fetchall()}
            targets, sources = [], []
            for _, name, sql_type, *_ in old_columns:
                target = RENAMED_COLUMNS.get(name, name)
                if target != name and target in old_names:
                    target = name   # old and current name both present: keep both columns
                if target not in new_names:
                    logger.info("Keeping extra column %s", target)
                    cursor.execute(f'ALTER TABLE "Coquillages" ADD COLUMN "{target}" {sql_type}')
                    new_names.add(target)
                targets.append(f'"{target}"')
                sources.append(UPGRADE_EXPRESSIONS.get(target, '"{}"').format(name))
            cursor.execute(f"""INSERT INTO Coquillages ({', '.join(targets)})
                               SELECT {', '.join(sources)} FROM Coquillages_old""")
            cursor.execute("INSERT INTO Images (Id, Image) SELECT Id, Image FROM Images_old")
            cursor.execute('DROP TABLE "Coquillages_old"')
            cursor.execute('DROP TABLE "Images_old"')
            # make variants contiguous in every group
            groups = cursor.execute("SELECT DISTINCT Famille, Espece FROM Coquillages").fetchall()
            for famille, espece in groups:
                self._renumber_variants(cursor, famille, espece)
            cursor.execute("UPDATE Version SET Major = ?, Minor = ?", (SCHEMA_MAJOR, SCHEMA_MINOR))
            cursor.execute("COMMIT")
        except sq.Error:
            cursor.execute("ROLLBACK")
            self.db.close()
            logger.exception("Database upgrade failed, nothing was changed")
            raise
        cursor.execute("VACUUM")

        # reopen with default transaction handling
        self.db.close()
        self.db = sq.connect(self.path)
        self.db.execute("PRAGMA foreign_keys = ON")
        logger.info("Database upgraded to schema %s.%s", SCHEMA_MAJOR, SCHEMA_MINOR)

    def close(self):
        """
        close the db
        """
        self.db.close()

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
