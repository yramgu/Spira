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


if __name__ == "__main__":

    INDEX = 7
    FAMILY = "test"
    ESPECE = "test"

    db      = sq.connect("./database/test.db")
    data    = pd.read_sql_query("SELECT * from Coquillages", db)

    # sort by Id
    data    = data.sort_values(by=["Id"]).reset_index(drop=True)
    print(data)

    # delete line
    data = data.drop(INDEX).reset_index(drop=True)
    print(data)

    # check number of variante
    subset = data[(data["Famille"]==FAMILY) & (data["Espece"]==ESPECE)]
    print(subset)
    print(subset.index)

    for i in enumerate(subset.index):
        data.at[i[1], "Variante"] = i[1]-subset.index[0]

    print(data)

    var = [0]*len(data)
    df  = pd.DataFrame(columns=["Variante"], data=var)
    print(df)

    #df.to_sql("Coquillages", db, if_exists="replace", index=False)

    #data    = pd.read_sql_query("SELECT * from Coquillages", db)
    #print(data)

    #cursor = db.cursor()
    #cursor.execute(f"""UPDATE Coquillages SET Variante {var}""")


    #num_variants = len(subset)
    #values = np.array([0,0])
