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
"""

#!usr/bin/env python

import os
import sqlite3 as sq
import shutil
from datetime import datetime

# setup logging
import logging
logger = logging.getLogger(__name__)

try:
    import numpy as np
except ImportError:
    logger.exception("Numpy import failed. Version 1.23.3 verified to work")
    os._exit(0)

try:
    import pandas as pd
except ImportError:
    logger.exception("Pandas import failed. Version 1.4.4 verified to work")
    os._exit(0)

from class_config import Config

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

class Db():
    """
    db handling
    """
    def __init__(self):
        self.db          = None
        self.summary     = pd.DataFrame()
        self.version     = pd.DataFrame()
        self.data        = pd.DataFrame()
        self.index       = 0
        self.subset_data = self.data
        self.config      = Config()

    def open_db(self, path):
        """
        open the db
        """
        if os.path.exists(path):
            # open db
            logger.info("Opening database %s", path)
            self.db = sq.connect(path)
        else:
            logger.error("Cannot find database %s", path)
            os._exit(0)

    def get_data(self):
        """
        Get main data
        """
        logger.info("Loading data from DB")
        self.summary = pd.read_sql_query("SELECT * from Summary", self.db)
        self.version = pd.read_sql_query("SELECT * from Version", self.db)
        self.data    = pd.read_sql_query("SELECT * from Coquillages", self.db)
        self.data    = self.data.sort_values(by=["Famille", "Espece", "Variante"]).reset_index(drop=True) # sort in alphabetical order

    def get_map(self):
        """
        Get the map image
        """
        mcu = self.db.cursor()
        world_map = mcu.execute("SELECT map FROM Map").fetchall()[0][0]
        return world_map

    def get_image(self, index):
        """
        Get a shellfish image at a certain index
        """
        mcu = self.db.cursor()
        shellfish_image = mcu.execute(f"SELECT Image FROM Images WHERE Id={index}").fetchall()[0][0]
        return shellfish_image

    def update_coquillage(self, data):
        """
        Update a coquillage in the DB
        """
        # update data
        index = data["Id"]
        logger.info("Updating entry at Index %s", index)
        for key in data:
            if key != "Id":
                self.sql_update_entry(table_name="Coquillages",
                                column_to_update=key,
                                new_value=data[key],
                                condition_column="Id",
                                condition_value=index)

        # update timestamp
        self.update_timestamp()

    def sql_update_entry(self, table_name, column_to_update, new_value, condition_column=None, condition_value=None):
        """
        Update an entry if it was modified
        """
        cursor = self.db.cursor()

        # Prepare the UPDATE statement
        if condition_column is not None and condition_value is not None:
            sql_update_query = f"""
            UPDATE {table_name}
            SET {column_to_update} = \"{new_value}\"
            WHERE {condition_column} = {condition_value}"""
        else:
            sql_update_query = f"""
            UPDATE {table_name}
            SET {column_to_update} = \"{new_value}\""""

        try:
            # Execute the UPDATE statement with parameter substitution
            logger.info("Executing: %s", sql_update_query)
            cursor.execute(sql_update_query)
            # Commit the changes to the database
            self.db.commit()
            logger.info("Record updated successfully in table %s column %s", table_name, column_to_update)

        except sq.Error as error:
            logger.error("Error while updating entry: %s", error)

    def sql_delete(self, table_name, id):
        """
        SQL delete command
        """
        cursor = self.db.cursor()

        sql_delete_query = f"""
        DELETE FROM {table_name}
        WHERE id = {id}"""

        try:
            cursor.execute(sql_delete_query)
            self.db.commit()
            logger.info("Successfully deleted line %s in table %s", id, table_name)
        except sq.Error as error:
            logger.error("Error while deleting: %s", error)

    def add_entry(self, data, image):
        """
        Add a new coquillage to the db
        """
        # check if we need to add a variant
        subset = self.data[(self.data["Famille"].str.upper()==data["Famille"].upper())
                            &
                            (self.data["Espece"].str.upper()==data["Espece"].upper())]
        #if len(subset) > 0:
            # we already have a variant, increase Variant index
        data["Variante"] = len(subset)+1

        # define ID
        data["Id"] = len(self.data)

        # create dataframes
        df = pd.DataFrame(columns=["Id", "Famille", "Espece", "Variante", "Auteur", "Localite",
                                   "Taille", "Prix_est", "Prix_rel", "map_x", "map_y", "Commentaire"],
                          data=[[data["Id"], data["Famille"], data["Espece"], data["Variante"], data["Auteur"],
                                 data["Localite"], data["Taille"], data["Prix_est"], data["Prix_rel"],
                                 data["map_x"], data["map_y"], data["Commentaire"]]])
        df_image = pd.DataFrame(columns=["Id", "Image"],
                                data=[[data["Id"], image]])
        # write in db
        try:
            df.to_sql("Coquillages", self.db, if_exists="append", index=False)
            df_image.to_sql("Images", self.db, if_exists="append", index=False)
        except sq.Error as error:
            logger.exception("Error occured: %s", error)

        # update time
        self.update_timestamp()

        logger.info("Added entry Famille: %s - Espece: %s - Index: %s", data["Famille"], data["Espece"], data["Id"])

    def update_timestamp(self):
        """
        Update db timestamp
        """
        # update timestamp
        date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.sql_update_entry(table_name="Summary",
                          column_to_update="last_updated",
                          new_value=date)

    def delete_entry(self, idx):
        """
        Delete a coquillage from the db
        """
        # sort by Id
        self.data       = self.data.sort_values(by=["Id"]).reset_index(drop=True)

        # find family and species to reset variant index later
        famille         = self.data.iloc[idx]["Famille"]
        espece          = self.data.iloc[idx]["Espece"]

        # drop line and reset index from data
        self.data       = self.data.drop(idx).reset_index(drop=True)
        self.data["Id"] = self.data.index
        # reset variant
        subset          = self.data[(self.data["Famille"].str.upper()==famille.upper())
                                    &
                                    (self.data["Espece"].str.upper()==espece.upper())]
        for i, line_idx in enumerate(subset.index):
            self.data.at[line_idx, "Variante"] = i+1

        # process image table
        # GOOD CODE
        #df_image        = pd.read_sql_query("SELECT * FROM Images", self.db)
        #df_image        = df_image.sort_values(by=["Id"]).reset_index(drop=True)
        #df_image        = df_image.drop(idx).reset_index(drop=True)
        #df_image["Id"]  = df_image.index

        # process image table
        #   done this way instead of with pandas to avoid havig to load
        #   entire table in memory

        # delete entry
        self.sql_delete(table_name="Images", id=idx)
        # update "Id" col
        cursor = self.db.cursor()
        cursor.execute("SELECT Id FROM Images")
        for i, row in enumerate(cursor):
            self.sql_update_entry(table_name="Images",
                              column_to_update="Id",
                              new_value=i,
                              condition_column="Id",
                              condition_value=row[0])

        # rewrite in db
        self.data.to_sql("Coquillages", self.db, if_exists="replace", index=False)
        #df_image.to_sql("Images", self.db, if_exists="replace", index=False)

    def backup_db(self, source=None, target=None):
        """
        Backup the db
        """
        if source is not None and target is not None:
            shutil.copy(source, target)

    def upgrade_db(self, filename):
        """
        Upgrade the db
        """
        # Placeholder do nothing for now
        ...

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
