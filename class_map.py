"""
# Name:        class_map
# Purpose:     display the world map (vector, Natural Earth data) and the shell position
#
#
# Author:      Yannish RAMGULAM
#
# Created:     14/08/2024
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

The map is drawn from ui/world_map.json (Natural Earth 1:50m countries, public domain)
with the Miller projection (see geo.py). Positions are longitude / latitude in degrees.
"""

#!usr/bin/env python

import os
import json

# setup logging
import logging
logger = logging.getLogger(__name__)

try:
    import numpy as np
except ImportError:
    logger.exception("Numpy import failed. Version 1.23.3 verified to work")
    os._exit(0)

try:
    from PyQt5.QtCore import Qt, QRectF
    from PyQt5.QtGui import QBrush, QColor, QFont, QPainterPath, QPen, QTransform
    from PyQt5.QtWidgets import QGraphicsPathItem
except ImportError:
    logger.exception("pyQT5 import failed. Version 5.15.9 verified to work")
    os._exit(0)

try:
    import pyqtgraph as pg
except ImportError:
    logger.exception("pyqtgraph import failed. Version 0.12.4 verified to work")
    os._exit(0)

import geo

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

# view shown at start and after a double-click (Antarctica mostly hidden)
DEFAULT_LAT_RANGE = (-58, 84)

# (text, lon, lat, is_ocean)
LABELS = [
    ("Amérique du Nord", -102, 46, False),
    ("Amérique du Sud",   -60, -14, False),
    ("Europe",             16, 51, False),
    ("Afrique",            19, 6, False),
    ("Asie",               92, 50, False),
    ("Océanie",           134, -25, False),
    ("Océan Pacifique",  -140, 5, True),
    ("Océan Atlantique",  -32, 18, True),
    ("Océan Indien",       72, -33, True),
    ("Océan Arctique",     30, 79, True),
]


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


def load_land_path(map_file):
    """
    One QPainterPath with every land ring of the map file, already projected
    """
    with open(map_file, encoding="utf-8") as f:
        rings = json.load(f)["rings"]
    xs, ys = [], []
    for ring in rings:
        lon = np.asarray(ring[0::2], dtype=float)
        lat = np.asarray(ring[1::2], dtype=float)
        x, y = geo.project_arrays(lon, lat)
        xs.extend((x, [np.nan]))      # NaN separates the rings
        ys.extend((y, [np.nan]))
    path = pg.arrayToQPath(np.concatenate(xs), np.concatenate(ys), connect="finite")
    path.setFillRule(Qt.OddEvenFill)
    return path, len(rings)


class MapPlot():
    def __init__(self, plot_widget, map_file, ocean="#D6EAF5", land="#E9E4D6", border="#FFFFFF",
                 marker_color="r", label_color="#55635F", ocean_label_color="#3F6C88"):
        """
        Display world map
        """
        self.plot              = plot_widget
        self.ocean             = ocean
        self.land              = land
        self.border            = border
        self.marker_color      = marker_color
        self.label_color       = label_color
        self.ocean_label_color = ocean_label_color
        self.land_item         = None
        # position of the shell (None = not set)
        self.lon               = None
        self.lat               = None
        # optional callback(lon, lat) called whenever the position changes
        self.position_changed  = None

        self.create_plot()
        self.load_map(map_file)

    def create_plot(self):
        """
        create plot
        """
        plot_item = self.plot.getPlotItem()
        self.plot.setBackground(self.ocean)
        self.plot.setAspectLocked(True)
        plot_item.hideAxis('bottom')
        plot_item.hideAxis('left')
        plot_item.hideButtons()
        self.plot.setMenuEnabled(False)          # double-click resets the view instead
        view = self.plot.getViewBox()
        view.setMouseMode(pg.ViewBox.RectMode)
        _, y_min = geo.project(0, -geo.LAT_LIMIT)
        _, y_max = geo.project(0, geo.LAT_LIMIT)
        view.setLimits(xMin=-200, xMax=200, yMin=y_min - 5, yMax=y_max + 5, minXRange=2, minYRange=1)
        #
        # marker showing the shell position
        #
        self.position = pg.ScatterPlotItem()
        self.position.setSymbol(pin_symbol())
        self.position.setSize(64)
        self.position.setPen(pg.mkPen('w', width=1.5))
        self.position.setBrush(pg.mkBrush(self.marker_color))
        self.position.setZValue(10)
        self.position.setData(x=[], y=[])
        self.plot.addItem(self.position)

    def load_map(self, map_file):
        """
        Draw the land shapes and the continent / ocean names
        """
        try:
            path, count = load_land_path(map_file)
        except (OSError, ValueError, KeyError):
            logger.exception("Cannot load world map %s", map_file)
            return
        logger.info("Loaded world map: %s rings", count)
        self.land_item = QGraphicsPathItem(path)
        self.land_item.setBrush(QBrush(QColor(self.land)))
        pen = QPen(QColor(self.border))
        pen.setCosmetic(True)                    # same thin line at every zoom level
        pen.setWidthF(0.8)
        self.land_item.setPen(pen)
        self.plot.addItem(self.land_item)

        for text, lon, lat, is_ocean in LABELS:
            label = pg.TextItem(text, color=self.ocean_label_color if is_ocean else self.label_color, anchor=(0.5, 0.5))
            font = QFont()
            font.setPointSizeF(8.5)
            font.setItalic(is_ocean)
            label.setFont(font)
            label.setPos(*geo.project(lon, lat))
            label.setZValue(5)
            self.plot.addItem(label)
        self.reset_view()

    def reset_view(self):
        """
        Zoom out to show the whole world
        """
        _, y0 = geo.project(0, DEFAULT_LAT_RANGE[0])
        _, y1 = geo.project(0, DEFAULT_LAT_RANGE[1])
        self.plot.getViewBox().setRange(xRange=(-180, 180), yRange=(y0, y1), padding=0.01)

    def view_to_lonlat(self, x, y):
        """
        Map coordinates (from a click) -> (lon, lat), or None outside the world
        """
        if not -180 <= x <= 180:
            return None
        lon, lat = geo.unproject(x, y)
        if not -geo.LAT_LIMIT <= lat <= geo.LAT_LIMIT:
            return None
        return round(lon, 3), round(lat, 3)

    @staticmethod
    def has_position(lon, lat):
        """
        True if (lon, lat) is a real position (None = not set)
        """
        return geo.is_valid(lon, lat)

    def update_position(self, lon, lat):
        """
        Show the pin at (lon, lat); None hides it
        """
        if self.has_position(lon, lat):
            self.lon, self.lat = float(lon), float(lat)
            x, y = geo.project(self.lon, self.lat)
            self.position.setData(x=[x], y=[y])
        else:
            self.lon, self.lat = None, None
            self.position.setData(x=[], y=[])
        if self.position_changed is not None:
            self.position_changed(self.lon, self.lat)

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
