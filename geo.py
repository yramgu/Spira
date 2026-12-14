"""
# Name:        geo
# Purpose:     map projection and coordinate helpers (no Qt, usable from the db layer)
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

Positions are stored as longitude / latitude in degrees (WGS84).
The map is drawn with the Miller cylindrical projection, expressed in "degrees"
so that x == longitude and y grows with latitude (y == latitude near the equator).
"""

#!usr/bin/env python

import math

import numpy as np

import i18n

#--------------------------------------------------------------------------------------------
#                                   Miller projection
#--------------------------------------------------------------------------------------------

LAT_LIMIT = 89.5


def project(lon, lat):
    """
    (lon, lat) degrees -> (x, y) map units
    """
    lat = max(-LAT_LIMIT, min(LAT_LIMIT, lat))
    y = 1.25 * math.log(math.tan(math.pi / 4 + 0.4 * math.radians(lat)))
    return lon, math.degrees(y)


def unproject(x, y):
    """
    (x, y) map units -> (lon, lat) degrees
    """
    lat = 2.5 * math.atan(math.exp(0.8 * math.radians(y))) - 0.625 * math.pi
    return x, math.degrees(lat)


def project_arrays(lon, lat):
    """
    numpy version of project()
    """
    lat = np.clip(lat, -LAT_LIMIT, LAT_LIMIT)
    y = 1.25 * np.log(np.tan(np.pi / 4 + 0.4 * np.radians(lat)))
    return lon, np.degrees(y)


def is_valid(lon, lat):
    """
    True if (lon, lat) is a usable position (both set, in range)
    """
    if lon is None or lat is None:
        return False
    try:
        lon, lat = float(lon), float(lat)
    except (TypeError, ValueError):
        return False
    if lon != lon or lat != lat:   # NaN
        return False
    return -180 <= lon <= 180 and -90 <= lat <= 90


def west_letter():
    """
    "W" (west) in English, "O" (ouest) in French
    """
    return "O" if i18n.language() == "fr" else "W"


def format_lonlat(lon, lat):
    """
    (57.52, -20.25) -> "20.3° S · 57.5° E" (English) / "20,3° S · 57,5° E" (French)
    """
    lat_txt = f"{abs(lat):.1f}° {'N' if lat >= 0 else 'S'}"
    lon_txt = f"{abs(lon):.1f}° {'E' if lon >= 0 else west_letter()}"
    if i18n.language() == "fr":
        lat_txt, lon_txt = lat_txt.replace(".", ","), lon_txt.replace(".", ",")
    return f"{lat_txt} · {lon_txt}"

#--------------------------------------------------------------------------------------------
#                       Conversion of positions placed on the old raster map
#--------------------------------------------------------------------------------------------

# The old map was a 1000 x 674 picture; positions were pixels (x from the left, y from the bottom).
# Calibrated by fitting the Natural Earth land shapes onto that picture (best overlap with the
# Miller projection, IoU 0.67 - the picture is stylised, expect 1-2 degrees of error).
LEGACY_X0, LEGACY_SX = 473.33, 2.695   # pixel x of longitude 0, pixels per degree
LEGACY_Y0, LEGACY_SY = 279.77, 2.936   # pixel y of the equator, pixels per Miller degree


def legacy_pixel_to_lonlat(px, py):
    """
    Old raster map pixel -> (lon, lat), or None for the "not set" value (0, 0)
    """
    if px is None or py is None or (px == 0 and py == 0):
        return None
    lon = (px - LEGACY_X0) / LEGACY_SX
    _, lat = unproject(0, (py - LEGACY_Y0) / LEGACY_SY)
    if not is_valid(lon, lat):
        return None
    return round(lon, 2), round(lat, 2)
