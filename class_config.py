"""
# Name:        class_config
# Purpose:    config handling
#              
#
# Author:      Yannish RAMGULAM
#
# Created:     14/08/2024
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>
"""

import os
import sys
import logging
import json

logger = logging.getLogger(__name__)


#--------------------------------------------------------------------------------------------
#
#                                Main class
#
#--------------------------------------------------------------------------------------------

class Config():
    """
    config management
    """
    def __init__(self):
        self.path = self.get_app_path()

    def load_config(self, file=None):
        """
        read a given user JSON file
        """
        # open json file
        if file is None:
            return {}
        with open(file, encoding="utf-8") as f:
            config = json.load(f)
        logger.info('config file: %s:\n%s', file, json.dumps(config, indent=4))
        return config

    def save_config(self, file=None, data=None):
        """
        Save a given user JSON file
        """
        if file is not None:
            with open(f"{file}", "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)     # "€" stays readable
        else:
            pass

    def get_app_path(self):
        """
        Determine if application is a script file or frozen exe
        and get the proper path to fetch files
        otherwise when we create an exe the paths are borken by pyInstaller
        """
        if getattr(sys, 'frozen', False):
            application_path = os.path.dirname(sys.executable)
        elif __file__:
            application_path = os.path.dirname(__file__)
        return application_path


#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == "__main__":
    pass
