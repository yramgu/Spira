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
    from PyQt5.QtWidgets import QGraphicsPathItem, QGraphicsRectItem
except ImportError:
    logger.exception("pyQT5 import failed. Version 5.15.9 verified to work")
    os._exit(0)

try:
    import pyqtgraph as pg
except ImportError:
    logger.exception("pyqtgraph import failed. Version 0.12.4 verified to work")
    os._exit(0)

import geo
from i18n import tr

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

# view shown at start and after a double-click (Antarctica mostly hidden)
DEFAULT_LAT_RANGE = (-58, 84)

# (French text, lon, lat, is_ocean); the text is translated when drawn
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


_LAND_CACHE = {}


def load_land_path(map_file):
    """
    One QPainterPath with every land ring of the map file, already projected
    (cached: the statistics window reuses the path built for the main window)
    """
    if map_file in _LAND_CACHE:
        return _LAND_CACHE[map_file]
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
    _LAND_CACHE[map_file] = (path, len(rings))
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
        self.labels            = []         # (TextItem, is_ocean) of the continent / ocean names
        # position of the shell (None = not set)
        self.lon               = None
        self.lat               = None
        # optional callback(lon, lat) called whenever the position changes
        self.position_changed  = None
        # zone selection: while zone_mode is on, a left drag draws a rectangle (instead of
        # zooming) and zone_selected((lon_min, lat_min, lon_max, lat_max)) is called
        self.zone_mode         = False
        self.zone_selected     = None
        self.zone_item         = None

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
        # generous limits (ocean around the world) so the fitted view is never clamped
        view.setLimits(xMin=-400, xMax=400, yMin=-220, yMax=220, minXRange=2, minYRange=1)
        # keep showing the whole world when the widget is resized, until the user zooms
        self.fit_on_resize = True
        view.sigRangeChangedManually.connect(self._user_zoomed)
        view.sigResized.connect(self._resized)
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
            label = pg.TextItem(tr(text), color=self.ocean_label_color if is_ocean else self.label_color, anchor=(0.5, 0.5))
            font = QFont()
            font.setPointSizeF(8.5)
            font.setItalic(is_ocean)
            label.setFont(font)
            label.setPos(*geo.project(lon, lat))
            label.setZValue(5)
            self.plot.addItem(label)
            self.labels.append((label, is_ocean))
        self.reset_view()

    def colors(self):
        """
        Current colours, as keyword arguments for set_colors
        """
        return dict(ocean=self.ocean, land=self.land, border=self.border, marker_color=self.marker_color,
                    label_color=self.label_color, ocean_label_color=self.ocean_label_color)

    def set_colors(self, ocean, land, border, marker_color, label_color, ocean_label_color):
        """
        Re-colour the map in place (e.g. light colours while it is captured for printing)
        """
        self.ocean, self.land, self.border = ocean, land, border
        self.marker_color, self.label_color, self.ocean_label_color = marker_color, label_color, ocean_label_color
        self.plot.setBackground(ocean)
        if self.land_item is not None:
            self.land_item.setBrush(QBrush(QColor(land)))
            pen = self.land_item.pen()
            pen.setColor(QColor(border))
            self.land_item.setPen(pen)
        for label, is_ocean in self.labels:
            label.setColor(ocean_label_color if is_ocean else label_color)
        self.position.setBrush(pg.mkBrush(marker_color))
        if hasattr(self, "points"):
            self.points.setBrush(pg.mkBrush(marker_color))

    def set_points(self, positions):
        """
        Show many positions at once as dots (statistics map); positions = [(lon, lat), ...]
        """
        if not hasattr(self, "points"):
            self.points = pg.ScatterPlotItem(symbol="o", size=9, pen=pg.mkPen("w", width=2),
                                             brush=pg.mkBrush(self.marker_color))
            self.points.setZValue(9)
            self.plot.addItem(self.points)
        xy = [geo.project(lon, lat) for lon, lat in positions]
        self.points.setData(x=[p[0] for p in xy], y=[p[1] for p in xy])

    #
    # zone selection
    #
    def enable_zone_selection(self, enabled):
        """
        Next left drag draws a zone instead of zooming (until a zone is drawn or disabled)
        """
        view = self.plot.getViewBox()
        if not hasattr(self, "_view_drag"):
            # pyqtgraph calls item.mouseDragEvent(ev): an instance attribute takes over
            self._view_drag = view.mouseDragEvent
            view.mouseDragEvent = self._drag
        self.zone_mode = enabled
        if enabled:
            self.plot.viewport().setCursor(Qt.CrossCursor)
        else:
            self.plot.viewport().unsetCursor()

    def _drag(self, ev, axis=None):
        if not self.zone_mode or ev.button() != Qt.LeftButton:
            return self._view_drag(ev, axis)
        ev.accept()
        view = self.plot.getViewBox()
        start = view.mapSceneToView(ev.buttonDownScenePos())
        end = view.mapSceneToView(ev.scenePos())
        rect = QRectF(start, end).normalized()
        self._draw_zone(rect)
        if ev.isFinish():
            bounds = self.rect_to_bounds(rect)
            if bounds is None:                  # too small or outside the world: try again
                self._draw_zone(None)
                return
            self.enable_zone_selection(False)
            if self.zone_selected is not None:
                self.zone_selected(bounds)

    @staticmethod
    def rect_to_bounds(rect):
        """
        Rectangle in map coordinates -> (lon_min, lat_min, lon_max, lat_max), clipped to the
        world; None if it is (nearly) empty
        """
        _, y_limit = geo.project(0, geo.LAT_LIMIT)
        x0, x1 = max(rect.left(), -180.0), min(rect.right(), 180.0)
        y0, y1 = max(rect.top(), -y_limit), min(rect.bottom(), y_limit)
        if x1 - x0 < 0.5 or y1 - y0 < 0.5:
            return None
        lon0, lat0 = geo.unproject(x0, y0)
        lon1, lat1 = geo.unproject(x1, y1)
        return (round(lon0, 2), round(min(lat0, lat1), 2), round(lon1, 2), round(max(lat0, lat1), 2))

    def show_zone(self, bounds):
        """
        Draw the zone (lon_min, lat_min, lon_max, lat_max) on the map; None removes it
        """
        if bounds is None:
            self._draw_zone(None)
            return
        lon0, lat0, lon1, lat1 = bounds
        x0, y0 = geo.project(lon0, lat0)
        x1, y1 = geo.project(lon1, lat1)
        self._draw_zone(QRectF(x0, y0, x1 - x0, y1 - y0).normalized())

    def _draw_zone(self, rect):
        if rect is None:
            if self.zone_item is not None:
                self.zone_item.hide()
            return
        if self.zone_item is None:
            self.zone_item = QGraphicsRectItem()
            pen = QPen(QColor(self.marker_color))
            pen.setCosmetic(True)
            pen.setWidthF(1.6)
            pen.setStyle(Qt.DashLine)
            self.zone_item.setPen(pen)
            fill = QColor(self.marker_color)
            fill.setAlpha(36)
            self.zone_item.setBrush(QBrush(fill))
            self.zone_item.setZValue(8)
            self.plot.addItem(self.zone_item)
        self.zone_item.setRect(rect)
        self.zone_item.show()

    def _user_zoomed(self, *args):
        self.fit_on_resize = False

    def _resized(self, *args):
        if self.fit_on_resize:
            self.reset_view()

    def reset_view(self):
        """
        Zoom out to show the whole world
        """
        self.fit_on_resize = True
        _, y0 = geo.project(0, DEFAULT_LAT_RANGE[0])
        _, y1 = geo.project(0, DEFAULT_LAT_RANGE[1])
        x0, x1 = -180.0, 180.0
        # pyqtgraph's aspect lock crops the axis that does not fit: widen the other axis
        # ourselves so the whole world stays visible whatever the widget proportions
        view = self.plot.getViewBox()
        width, height = view.width(), view.height()
        if width > 0 and height > 0:
            world_ratio = (x1 - x0) / (y1 - y0)
            ratio = width / height
            if ratio > world_ratio:             # wide widget: add ocean left and right
                extra = ((y1 - y0) * ratio - (x1 - x0)) / 2
                x0, x1 = x0 - extra, x1 + extra
            else:                               # tall widget: add ocean above and below
                extra = ((x1 - x0) / ratio - (y1 - y0)) / 2
                y0, y1 = y0 - extra, y1 + extra
        view.setRange(xRange=(x0, x1), yRange=(y0, y1), padding=0.01)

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
