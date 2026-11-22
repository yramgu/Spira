"""
# Name:        class_map
# Purpose:     display world map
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
    from PyQt5.QtCore import QRect, QRectF
    from PyQt5.QtGui import QPainterPath, QTransform
except ImportError:
    logger.exception("pyQT5 import failed. Version 5.15.9 verified to work")
    os._exit(0)

try:
    import pyqtgraph as pg
except ImportError:
    logger.exception("pyqtgraph import failed. Version 0.12.4 verified to work")
    os._exit(0)

try:
    from PIL import Image
except ImportError:
    logger.exception("PIL (Pillow) import failed. Version 9.2.0 verified to work")
    os._exit(0)

try:
    from scipy.interpolate import RegularGridInterpolator
except ImportError:
    logger.exception("scipy import failed. Version 1.9.1 verified to work")
    os._exit(0)


#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

def pin_symbol():
    """
    Map-pin marker for pyqtgraph: the tip is at (0, 0) so the pin points at the position.
    Symbol coordinates must fit in [-0.5, 0.5] (y grows downwards).
    """
    path = QPainterPath()
    path.moveTo(0, 0)
    path.cubicTo(-0.15, -0.25, -0.38, -0.45, -0.38, -0.68)
    path.arcTo(QRectF(-0.38, -1.06, 0.76, 0.76), 180, -180)
    path.cubicTo(0.38, -0.45, 0.15, -0.25, 0, 0)
    path.closeSubpath()
    path.addEllipse(QRectF(-0.14, -0.82, 0.28, 0.28))   # hole in the head of the pin
    return QTransform().scale(0.47, 0.47).map(path)


class MapPlot():
    def __init__(self, plot_widget, background='w', marker_color='r'):
        """
        Display world map
        """
        self.plot           = plot_widget
        self.image          = None
        self.image_size_x   = 0
        self.image_size_y   = 0
        self.posx           = 0
        self.posy           = 0
        self.background     = background
        self.marker_color   = marker_color
        # optional callback(x, y) called whenever the position changes
        self.position_changed = None

        self.create_plot()

    def create_plot(self):
        """
        create plot
        """
        #
        # set main plot
        #
        self.plot.setBackground(self.background)
        self.plot.getViewBox().setMouseMode(pg.ViewBox.RectMode)
        self.plot.setAspectLocked()
        self.plot.getPlotItem().hideAxis('bottom')
        self.plot.getPlotItem().hideAxis('left')
        self.plot.getPlotItem().hideButtons()
        #
        # create scatter plot to display probe position
        #
        self.position = pg.ScatterPlotItem()
        self.position.setSymbol(pin_symbol())
        self.position.setSize(64)
        self.position.setPen(pg.mkPen('w', width=1.5))
        self.position.setBrush(pg.mkBrush(self.marker_color))
        self.position.setZValue(1)
        self.position.setData(x=[0],y=[0])
        self.plot.addItem(self.position)

    def clear_image(self):
        """
        clear the assembly
        """
        if self.image is not None:
            self.image.clear()

    def load_image(self, raw_image):
        """
        Load the map
        """
        self.clear_image()
        logger.info("Opening map")
        img_pil     = Image.open(io.BytesIO(raw_image))
        self.image  = pg.ImageItem(np.rot90(np.asarray(img_pil), 3))
        self.plot.addItem(self.image)
        self.image_size_x = img_pil.size[0]
        self.image_size_y = img_pil.size[1]

    def reset_view(self):
        """
        Zoom out to show the whole map
        """
        if self.image is not None:
            self.plot.getViewBox().autoRange(items=[self.image], padding=0.02)
        else:
            self.plot.getViewBox().autoRange()

    @staticmethod
    def has_position(x, y):
        """
        True if (x, y) is a real position ((0, 0) is the "not set" value)
        """
        return not (x == 0 and y == 0)

    def update_position(self, x, y):
        """
        Set currently known probe position
        """
        # (0, 0) means "no position": hide the pin instead of drawing it in the corner
        if self.has_position(x, y):
            self.position.setData(x=[x],y=[y])
        else:
            self.position.setData(x=[],y=[])
        self.posx = x
        self.posy = y
        if self.position_changed is not None:
            self.position_changed(x, y)

    """ def high_res_mode(self, roi, heatmap, x, y, z):

        # build interpolator
        interp = RegularGridInterpolator((x, y), z, bounds_error=False, fill_value=None)

        # calculate x and y lengths to get a maximum of 1 million points
        # this is to avoid slowing down the gui
        ratio           = len(x)/len(y)
        total_points    = 1e6
        lx              = int(np.sqrt(total_points*ratio))
        ly              = int(np.sqrt(total_points/ratio))

        #interpolate
        xx = np.linspace(np.nanmin(x), np.nanmax(x), lx)
        yy = np.linspace(np.nanmin(y), np.nanmax(y), ly)
        X, Y = np.meshgrid(xx, yy, indexing='ij')

        Z = interp((X,Y))

        self.update_heatmap(heatmap, Z)
        self.set_heatmap_rect(heatmap, roi)

        return {"hdata": Z, "xratio": len(xx)/len(x), "yratio": len(yy)/len(y)} # {"xx": X, "yy": Y, "zz": Z, "xratio": len(xx)/len(x), "yratio": len(yy)/len(y)}
    """


#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
