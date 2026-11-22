"""
# Name:        class_image
# Purpose:     display shellfish image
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
import io

# setup logging
import logging
logger = logging.getLogger(__name__)

try:
    import numpy as np
except ImportError:
    logger.exception("Numpy import failed. Version 1.23.3 verified to work")
    os._exit(0)

try:
    from PyQt5 import QtWidgets
    from PyQt5.QtCore import QRect
except ImportError:
    logger.exception("pyQT5 import failed. Version 5.15.9 verified to work")
    os._exit(0)

try:
    import pyqtgraph as pg
except ImportError:
    logger.exception("pyqtgraph import failed. Version 0.12.4 verified to work")
    os._exit(0)

try:
    from PIL import Image, UnidentifiedImageError
except ImportError:
    logger.exception("PIL (Pillow) import failed. Version 9.2.0 verified to work")
    os._exit(0)

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

class ImagePlot():
    """
        Display shellfish image
    """
    def __init__(self, plot_widget, background='w'):

        self.plot       = plot_widget
        self.image      = None
        self.raw_image  = None
        self.background = background

        self.create_plot()

    def create_plot(self):
        """
        create plot
        """
        #
        # set main plot
        #
        self.plot.setBackground(self.background)
        self.plot.getPlotItem().hideButtons()
        # no zoom/pan in the small panel: clicking opens the full screen viewer instead
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.setMenuEnabled(False)
        self.plot.getViewBox().setMouseMode(pg.ViewBox.RectMode)
        self.plot.setAspectLocked()
        self.plot.getPlotItem().hideAxis('bottom')
        self.plot.getPlotItem().hideAxis('left')

    def clear_image(self):
        """
        clear the assembly
        """
        if self.image is not None:
            self.plot.removeItem(self.image)
            self.image = None
        self.raw_image = None

    def load_image(self, raw_image):
        """
        Load the shellfish image. Returns True if the image could be displayed.
        """
        self.clear_image()
        if raw_image is None:
            logger.warning("No image to display")
            return False
        logger.info("Opening image")
        try:
            img_pil     = Image.open(io.BytesIO(raw_image))
            self.image  = pg.ImageItem(np.rot90(np.asarray(img_pil), 3))
            self.plot.addItem(self.image)
        except (UnidentifiedImageError, OSError, TypeError, ValueError):
            logger.exception("Cannot open image:")
            return False
        self.raw_image = raw_image
        return True



#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
