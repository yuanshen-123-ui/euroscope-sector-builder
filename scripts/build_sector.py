#!/usr/bin/env python3
"""Build EuroScope .sct2 + .ese from a JSON sector spec.

Usage:
    python build_sector.py SPEC.json --out OUTDIR [--force] [--no-validate]
                            [--report report.json]

The script is deliberately dependency-free (Python 3.10+ stdlib only). It
validates the spec before writing, writes ASCII-only files without BOM, then
runs validate_sector.py from this directory unless --no-validate is given.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
COLOR_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
RWY_RE = re.compile(r"^(0?[1-9]|[12][0-9]|3[0-6])[LRC]?$")


class BuildError(Exception):
    pass


# ---------------------------------------------------------------------------
# primitive formatting / validation
# ---------------------------------------------------------------------------
def fail(msg: str) -> None:
    raise BuildError(msg)


def as_text(value: Any, label: str, allow_empty: bool = False) -> str:
    text = str(value)
    if not allow_empty and not text.strip():
        fail(f"{label}: must not be empty")
    if any(ord(ch) > 127 for ch in text):
        fail(f"{label}: non-ASCII text is not allowed: {text!r}")
    if "\n" in text or "\r" in text:
        fail(f"{label}: newline is not allowed: {text!r}")
    return text


def as_token(value: Any, label: str) -> str:
    text = as_text(value, label)
    if not TOKEN_RE.match(text):
        fail(f"{label}: use letters, digits, underscore or hyphen only: {text!r}")
    return text


def as_unicode_text(value: Any, label: str) -> str:
    """Text for README (UTF-8), not for sector files."""
    text = str(value)
    if "\n" in text or "\r" in text:
        fail(f"{label}: newline is not allowed")
    return text


def as_colon_free(value: Any, label: str) -> str:
    text = as_text(value, label)
    if ":" in text:
        fail(f"{label}: colon is not allowed: {text!r}")
    return text


def as_color(value: Any, label: str) -> str:
    if isinstance(value, bool):
        fail(f"{label}: invalid color {value!r}")
    if isinstance(value, int):
        return str(value)
    text = as_text(value, label)
    if re.fullmatch(r"-?\d+", text):
        return text
    if COLOR_NAME_RE.match(text):
        return text
    fail(f"{label}: color must be an integer or a #define name: {text!r}")
    raise AssertionError


def as_freq(value: Any, label: str) -> str:
    if isinstance(value, bool):
        fail(f"{label}: invalid frequency {value!r}")
    try:
        number = float(value)
    except (TypeError, ValueError):
        fail(f"{label}: frequency is not numeric: {value!r}")
        raise AssertionError
    if not (0 < number < 2000):
        fail(f"{label}: frequency out of range: {value!r}")
    return f"{number:.3f}"


def as_number(value: Any, label: str) -> float:
    if isinstance(value, bool):
        fail(f"{label}: invalid number {value!r}")
    try:
        number = float(value)
    except (TypeError, ValueError):
        fail(f"{label}: not numeric: {value!r}")
        raise AssertionError
    if not math.isfinite(number):
        fail(f"{label}: not finite: {value!r}")
    return number


def fmt_dms(value: float, is_lat: bool = True) -> str:
    """Decimal degrees -> EuroScope 14-character DMS, with carry."""
    hemi = ("N" if value >= 0 else "S") if is_lat else ("E" if value >= 0 else "W")
    total_ms = int(abs(value) * 3600 * 1000 + 0.5)  # integer ms, half-up
    deg, rem = divmod(total_ms, 3600 * 1000)
    minute, rem = divmod(rem, 60 * 1000)
    sec, ms = divmod(rem, 1000)
    limit = 90 if is_lat else 180
    if deg > limit or (deg == limit and (minute or sec or ms)):
        fail(f"coordinate out of range: {value}")
    return f"{hemi}{deg:03d}.{minute:02d}.{sec:02d}.{ms:03d}"


def coord_pair(value: Any, label: str) -> tuple[float, float]:
    if isinstance(value, dict):
        if "lat" not in value or "lon" not in value:
            fail(f"{label}: object needs lat and lon")
        lat, lon = as_number(value["lat"], f"{label}.lat"), as_number(value["lon"], f"{label}.lon")
    elif isinstance(value, (list, tuple)) and len(value) == 2:
        lat, lon = as_number(value[0], f"{label}[0]"), as_number(value[1], f"{label}[1]")
    else:
        fail(f"{label}: expected [lat, lon] or {{lat, lon}}")
        raise AssertionError
    if not (-90 <= lat <= 90):
        fail(f"{label}: latitude out of range: {lat}")
    if not (-180 <= lon <= 180):
        fail(f"{label}: longitude out of range: {lon}")
    return lat, lon


def coord_text(value: Any, label: str) -> tuple[str, str]:
    lat, lon = coord_pair(value, label)
    return fmt_dms(lat, True), fmt_dms(lon, False)


def point_list(value: Any, label: str) -> list[tuple[str, str]]:
    if not isinstance(value, list) or len(value) < 2:
        fail(f"{label}: needs at least 2 points")
    return [coord_text(point, f"{label}[{i}]") for i, point in enumerate(value)]


def fmt_heading(value: Any, label: str) -> str:
    number = as_number(value, label)
    if not (0 <= number <= 360):
        fail(f"{label}: heading out of range: {value}")
    return f"{int(round(number)):03d}"


def fmt_radius(value: Any, label: str) -> str:
    number = as_number(value, label)
    if number <= 0:
        fail(f"{label}: radius must be > 0")
    return f"{number:g}"


def fmt_scale(value: Any, label: str) -> str:
    return f"{as_number(value, label):.3f}"


# ---------------------------------------------------------------------------
# section builders
# ---------------------------------------------------------------------------
def build_info(info: dict) -> list[str]:
    for key in ("name", "code", "airport", "center"):
        if key not in info:
            fail(f"info.{key} is required")
    name = as_text(info["name"], "info.name")
    code = as_token(info["code"], "info.code")
    airport = as_token(info["airport"], "info.airport")
    lat, lon = coord_pair(info["center"], "info.center")
    lat_scale = as_number(info.get("lat_scale", 60.0), "info.lat_scale")
    if lat_scale <= 0:
        fail("info.lat_scale: must be > 0")
    if "lon_scale" in info:
        lon_scale = as_number(info["lon_scale"], "info.lon_scale")
    else:
        lon_scale = 60.0 * math.cos(math.radians(lat))
    if lon_scale <= 0:
        fail("info.lon_scale: must be > 0")
    mag_var = as_number(info.get("mag_var", 0.0), "info.mag_var")
    if not (-180 <= mag_var <= 180):
        fail("info.mag_var: must be between -180 and 180")
    scale = as_number(info.get("scale", 1.0), "info.scale")
    if scale <= 0:
        fail("info.scale: must be > 0")
    return [
        "[INFO]",
        name,
        code,
        airport,
        fmt_dms(lat, True),
        fmt_dms(lon, False),
        fmt_scale(lat_scale, "info.lat_scale"),
        fmt_scale(lon_scale, "info.lon_scale"),
        fmt_scale(mag_var, "info.mag_var"),
        fmt_scale(scale, "info.scale"),
        "",
    ]


def build_navaids(spec: dict) -> list[str]:
    lines: list[str] = []
    vors = spec.get("vors", [])
    if vors:
        lines.append("[VOR]")
        for i, row in enumerate(vors):
            lat, lon = coord_text(row["point"], f"vors[{i}].point") if "point" in row else (
                fmt_dms(as_number(row["lat"], f"vors[{i}].lat"), True),
                fmt_dms(as_number(row["lon"], f"vors[{i}].lon"), False),
            )
            lines.append(f"{as_token(row['id'], f'vors[{i}].id')} {as_freq(row['freq'], f'vors[{i}].freq')} {lat} {lon}")
        lines.append("")
    ndbs = spec.get("ndbs", [])
    if ndbs:
        lines.append("[NDB]")
        for i, row in enumerate(ndbs):
            lat, lon = coord_text(row["point"], f"ndbs[{i}].point") if "point" in row else (
                fmt_dms(as_number(row["lat"], f"ndbs[{i}].lat"), True),
                fmt_dms(as_number(row["lon"], f"ndbs[{i}].lon"), False),
            )
            lines.append(f"{as_token(row['id'], f'ndbs[{i}].id')} {as_freq(row['freq'], f'ndbs[{i}].freq')} {lat} {lon}")
        lines.append("")
    fixes = spec.get("fixes", [])
    if fixes:
        lines.append("[FIXES]")
        for i, row in enumerate(fixes):
            lat, lon = coord_text(row["point"], f"fixes[{i}].point") if "point" in row else (
                fmt_dms(as_number(row["lat"], f"fixes[{i}].lat"), True),
                fmt_dms(as_number(row["lon"], f"fixes[{i}].lon"), False),
            )
            lines.append(f"{as_token(row['name'], f'fixes[{i}].name')} {lat} {lon}")
        lines.append("")
    return lines


def build_airports_and_runways(spec: dict) -> list[str]:
    lines: list[str] = []
    airports = spec.get("airports", [])
    if airports:
        lines.append("[AIRPORT]")
        for i, row in enumerate(airports):
            icao = as_token(row["icao"], f"airports[{i}].icao")
            lat, lon = coord_text(row["point"], f"airports[{i}].point") if "point" in row else (
                fmt_dms(as_number(row["lat"], f"airports[{i}].lat"), True),
                fmt_dms(as_number(row["lon"], f"airports[{i}].lon"), False),
            )
            klass = as_text(row.get("class", "D"), f"airports[{i}].class")
            if len(klass) != 1:
                fail(f"airports[{i}].class: expected one letter, got {klass!r}")
            lines.append(f"{icao} {as_freq(row.get('freq', 0), f'airports[{i}].freq')} {lat} {lon} {klass}")
        lines.append("")

    runways = spec.get("runways", [])
    if runways:
        lines.append("[RUNWAY]")
        for i, row in enumerate(runways):
            ends = row.get("ends")
            headings = row.get("headings")
            points = row.get("points")
            if not isinstance(ends, list) or len(ends) != 2:
                fail(f"runways[{i}].ends: must be [departure_end, opposite_end]")
            if not isinstance(headings, list) or len(headings) != 2:
                fail(f"runways[{i}].headings: must be [heading1, heading2]")
            if not isinstance(points, list) or len(points) != 2:
                fail(f"runways[{i}].points: must be [point1, point2]")
            e1 = as_text(ends[0], f"runways[{i}].ends[0]")
            e2 = as_text(ends[1], f"runways[{i}].ends[1]")
            if not RWY_RE.match(e1) or not RWY_RE.match(e2):
                fail(f"runways[{i}].ends: invalid runway designator(s): {e1!r}, {e2!r}")
            h1 = fmt_heading(headings[0], f"runways[{i}].headings[0]")
            h2 = fmt_heading(headings[1], f"runways[{i}].headings[1]")
            lat1, lon1 = coord_text(points[0], f"runways[{i}].points[0]")
            lat2, lon2 = coord_text(points[1], f"runways[{i}].points[1]")
            apt = as_token(row.get("airport", spec["info"]["airport"]), f"runways[{i}].airport")
            lines.append(f"{e1} {e2} {h1} {h2} {lat1} {lon1} {lat2} {lon2} {apt}")
        lines.append("")
    return lines


def build_geo(spec: dict) -> list[str]:
    geo = spec.get("geo", [])
    if not geo:
        return []
    lines = ["[GEO]"]
    for i, row in enumerate(geo):
        group = as_text(row["group"], f"geo[{i}].group")
        points = point_list(row["points"], f"geo[{i}].points")
        color = as_color(row["color"], f"geo[{i}].color") if "color" in row else None
        for j in range(len(points) - 1):
            (lat1, lon1), (lat2, lon2) = points[j], points[j + 1]
            coords = f"{lat1} {lon1} {lat2} {lon2}"
            if j == 0:
                line = f"{group} {coords}"
            else:
                line = f"    {coords}"
            if color is not None:
                line += f" {color}"
            lines.append(line)
    lines.append("")
    return lines


def build_regions(spec: dict) -> list[str]:
    regions = spec.get("regions", [])
    if not regions:
        return []
    lines = ["[REGIONS]"]
    for i, row in enumerate(regions):
        name = as_text(row["name"], f"regions[{i}].name")
        points = point_list(row["points"], f"regions[{i}].points")
        if len(points) < 3:
            fail(f"regions[{i}].points: a filled region needs at least 3 points")
        if points[0] == points[-1]:
            points = points[:-1]
        color = as_color(row["color"], f"regions[{i}].color")
        lines.append(f"REGIONNAME {name}")
        lines.append(f"{color} {points[0][0]} {points[0][1]}")
        for lat, lon in points[1:]:
            lines.append(f"       {lat} {lon}")
        lines.append("")
    return lines


def build_labels(spec: dict) -> list[str]:
    labels = spec.get("labels", [])
    if not labels:
        return []
    lines = ["[LABELS]"]
    for i, row in enumerate(labels):
        text = as_text(row["text"], f"labels[{i}].text")
        if '"' in text:
            fail(f"labels[{i}].text: double quotes are not supported")
        if ";" in text:
            fail(f"labels[{i}].text: semicolon is not supported")
        lat, lon = coord_text(row["point"], f"labels[{i}].point") if "point" in row else (
            fmt_dms(as_number(row["lat"], f"labels[{i}].lat"), True),
            fmt_dms(as_number(row["lon"], f"labels[{i}].lon"), False),
        )
        color = as_color(row["color"], f"labels[{i}].color")
        lines.append(f'"{text}" {lat} {lon} {color}')
    lines.append("")
    return lines


def build_positions(spec: dict) -> list[str]:
    positions = spec.get("positions", [])
    if not positions:
        fail("positions: at least one position is required")
    lines = ["[POSITIONS]"]
    for i, row in enumerate(positions):
        name = as_token(row["name"], f"positions[{i}].name")
        radio = as_colon_free(row["radio"], f"positions[{i}].radio")
        freq = as_freq(row["freq"], f"positions[{i}].freq")
        ident = as_token(row.get("id", name), f"positions[{i}].id")
        middle = as_colon_free(row.get("middle", "-"), f"positions[{i}].middle")
        prefix = as_token(row["prefix"], f"positions[{i}].prefix")
        suffix = as_token(row["suffix"], f"positions[{i}].suffix")
        acode_start = str(row.get("acode_start", "0000"))
        acode_end = str(row.get("acode_end", "0000"))
        for label, code in (("acode_start", acode_start), ("acode_end", acode_end)):
            if code and not re.fullmatch(r"\d{4}", code):
                fail(f"positions[{i}].{label}: expected 4 digits or empty, got {code!r}")
        fields = [name, radio, freq, ident, middle, prefix, suffix, "-", "-", acode_start, acode_end]
        centers = row.get("visibility_centers", [])
        if not isinstance(centers, list) or len(centers) > 4:
            fail(f"positions[{i}].visibility_centers: at most 4 pairs")
        for j, center in enumerate(centers):
            lat, lon = coord_text(center, f"positions[{i}].visibility_centers[{j}]")
            fields.extend([lat, lon])
        lines.append(":".join(fields))
    lines.append("")
    return lines


def build_sidsstars(spec: dict) -> list[str]:
    rows = spec.get("sidsstars", [])
    if not rows:
        return []
    lines = ["[SIDSSTARS]"]
    for i, row in enumerate(rows):
        typ = as_text(row["type"], f"sidsstars[{i}].type").upper()
        if typ not in ("SID", "STAR"):
            fail(f"sidsstars[{i}].type: expected SID or STAR")
        airport = as_token(row["airport"], f"sidsstars[{i}].airport")
        runway = as_text(row["runway"], f"sidsstars[{i}].runway")
        if not RWY_RE.match(runway):
            fail(f"sidsstars[{i}].runway: invalid designator {runway!r}")
        name = as_token(row["name"], f"sidsstars[{i}].name")
        route = row.get("route", [])
        if isinstance(route, str):
            route = route.split()
        if not isinstance(route, list) or not route:
            fail(f"sidsstars[{i}].route: needs at least one point")
        points = " ".join(as_token(p, f"sidsstars[{i}].route[{j}]") for j, p in enumerate(route))
        lines.append(f"{typ}:{airport}:{runway}:{name}:{points}")
    lines.append("")
    return lines


def build_airspace(spec: dict) -> tuple[list[str], list[str], list[str], list[str]]:
    """Return (airspace lines, radar lines, freetext lines, warnings)."""
    lines = ["[AIRSPACE]"]
    warnings: list[str] = []

    for i, row in enumerate(spec.get("circles", [])):
        name = as_token(row["name"], f"circles[{i}].name")
        radius = fmt_radius(row["radius"], f"circles[{i}].radius")
        if "center" in row:
            center = as_token(row["center"], f"circles[{i}].center")
            lines.append(f"CIRCLE_SECTORLINE:{name}:{center}:{radius}")
        elif "lat" in row and "lon" in row:
            lat, lon = coord_text([row["lat"], row["lon"]], f"circles[{i}]")
            lines.append(f"CIRCLE_SECTORLINE:{name}:{lat}:{lon}:{radius}")
        else:
            fail(f"circles[{i}]: needs center or lat/lon")
    if spec.get("circles"):
        lines.append("")

    for i, row in enumerate(spec.get("sectorlines", [])):
        name = as_token(row["name"], f"sectorlines[{i}].name")
        lines.append(f"SECTORLINE:{name}")
        for j, display in enumerate(row.get("display", [])):
            if not isinstance(display, list) or len(display) != 3:
                fail(f"sectorlines[{i}].display[{j}]: expected [current, a, b]")
            lines.append("DISPLAY:" + ":".join(as_token(x, f"sectorlines[{i}].display[{j}]") for x in display))
        points = point_list(row["points"], f"sectorlines[{i}].points")
        if row.get("closed", False) and points[0] != points[-1]:
            points.append(points[0])
        for lat, lon in points:
            lines.append(f"COORD:{lat}:{lon}")
        lines.append("")

    sectors = spec.get("sectors", [])
    if not sectors:
        fail("sectors: at least one sector is required")
    for i, row in enumerate(sectors):
        name = as_token(row["name"], f"sectors[{i}].name")
        lower = int(as_number(row["lower"], f"sectors[{i}].lower"))
        upper = int(as_number(row["upper"], f"sectors[{i}].upper"))
        if lower < 0:
            fail(f"sectors[{i}]: lower altitude must be >= 0")
        if lower >= upper:
            fail(f"sectors[{i}]: lower {lower} must be below upper {upper}")
        owners = row.get("owners")
        borders = row.get("borders")
        if not isinstance(owners, list) or not owners:
            fail(f"sectors[{i}].owners: needs at least one identifier")
        if not isinstance(borders, list) or not borders:
            fail(f"sectors[{i}].borders: needs at least one sectorline name")
        lines.append(f"SECTOR:{name}:{lower}:{upper}")
        lines.append("OWNER:" + ":".join(as_token(x, f"sectors[{i}].owners[{j}]") for j, x in enumerate(owners)))
        for j, rule in enumerate(row.get("altowner", [])):
            if not isinstance(rule, dict) or "label" not in rule or "owners" not in rule:
                fail(f"sectors[{i}].altowner[{j}]: expected {{label, owners}}")
            label = as_colon_free(rule["label"], f"sectors[{i}].altowner[{j}].label")
            ids = ":".join(as_token(x, f"sectors[{i}].altowner[{j}].owners") for x in rule["owners"])
            lines.append(f"ALTOWNER:{label}:{ids}")
        lines.append("BORDER:" + ":".join(as_token(x, f"sectors[{i}].borders[{j}]") for j, x in enumerate(borders)))
        for j, active in enumerate(row.get("active", [])):
            if not isinstance(active, dict) or "airport" not in active or "runway" not in active:
                fail(f"sectors[{i}].active[{j}]: expected {{airport, runway}}")
            lines.append(f"ACTIVE:{as_token(active['airport'], 'active.airport')}:{as_text(active['runway'], 'active.runway')}")
        for dep in row.get("depapt", []):
            lines.append(f"DEPAPT:{as_token(dep, f'sectors[{i}].depapt')}")
        for arr in row.get("arrapt", []):
            lines.append(f"ARRAPT:{as_token(arr, f'sectors[{i}].arrapt')}")
        lines.append("")

    for i, row in enumerate(spec.get("copx", [])):
        typ = as_text(row.get("type", "COPX"), f"copx[{i}].type").upper()
        if typ not in ("COPX", "FIR_COPX"):
            fail(f"copx[{i}].type: expected COPX or FIR_COPX")
        keys = ("dep", "dep_rwy", "fix", "arr", "arr_rwy", "from", "to", "climb", "descend", "name")
        fields = [typ]
        for key in keys:
            value = as_colon_free(row.get(key, "*"), f"copx[{i}].{key}")
            if not value:
                fail(f"copx[{i}].{key}: must not be empty")
            fields.append(value)
        if len(fields) != 11:
            fail(f"copx[{i}]: internal field count error")
        lines.append(":".join(fields))
        for key in ("from", "to"):
            sector = row.get(key, "*")
            if sector != "*" and sector not in {s.get("name") for s in sectors}:
                warnings.append(f"copx[{i}].{key}: sector {sector!r} is not defined in this file")
    if spec.get("copx"):
        lines.append("")

    for i, row in enumerate(spec.get("msaw", [])):
        name = as_token(row["name"], f"msaw[{i}].name")
        altitude = int(as_number(row["altitude"], f"msaw[{i}].altitude"))
        lines.append(f"MSAW:{name}:{altitude}")
        points = point_list(row["points"], f"msaw[{i}].points")
        if points[0] != points[-1]:
            points.append(points[0])
        for lat, lon in points:
            lines.append(f"COORD:{lat}:{lon}")
        lines.append("")

    radar_lines: list[str] = []
    radar2 = spec.get("radar2", [])
    if radar2:
        radar_lines.append("[RADAR]")
        for i, row in enumerate(radar2):
            name = as_text(row["name"], f"radar2[{i}].name")
            lat, lon = coord_text([row["lat"], row["lon"]], f"radar2[{i}]")
            nums = [
                fmt_radius(row["p_range"], f"radar2[{i}].p_range"),
                int(as_number(row["p_alt"], f"radar2[{i}].p_alt")),
                int(as_number(row["p_slope"], f"radar2[{i}].p_slope")),
                fmt_radius(row["s_range"], f"radar2[{i}].s_range"),
                int(as_number(row["s_alt"], f"radar2[{i}].s_alt")),
                int(as_number(row["s_slope"], f"radar2[{i}].s_slope")),
                fmt_radius(row["c_range"], f"radar2[{i}].c_range"),
                int(as_number(row["c_alt"], f"radar2[{i}].c_alt")),
                int(as_number(row["c_slope"], f"radar2[{i}].c_slope")),
            ]
            radar_lines.append("RADAR2:" + ":".join([name, lat, lon] + [str(x) for x in nums]))
        radar_lines.append("")

    freetext_lines: list[str] = []
    freetext = spec.get("freetext", [])
    if freetext:
        freetext_lines.append("[FREETEXT]")
        for i, row in enumerate(freetext):
            lat, lon = coord_text(row["point"], f"freetext[{i}].point") if "point" in row else (
                fmt_dms(as_number(row["lat"], f"freetext[{i}].lat"), True),
                fmt_dms(as_number(row["lon"], f"freetext[{i}].lon"), False),
            )
            text = as_text(row["text"], f"freetext[{i}].text")
            if ":" in text:
                fail(f"freetext[{i}].text: colon is not allowed: {text!r}")
            group = row.get("group")
            if group:
                freetext_lines.append(f"{lat}:{lon}:{as_colon_free(group, f'freetext[{i}].group')}:{text}")
            else:
                freetext_lines.append(f"{lat}:{lon}:{text}")
        freetext_lines.append("")

    return lines, radar_lines, freetext_lines, warnings


# ---------------------------------------------------------------------------
# cross-reference checks
# ---------------------------------------------------------------------------
def check_refs(spec: dict) -> list[str]:
    warnings: list[str] = []
    vors = {r["id"] for r in spec.get("vors", [])}
    ndbs = {r["id"] for r in spec.get("ndbs", [])}
    fixes = {r["name"] for r in spec.get("fixes", [])}
    airports = {r["icao"] for r in spec.get("airports", [])}
    runway_pairs = set()
    for r in spec.get("runways", []):
        for end in r.get("ends", []):
            runway_pairs.add((r.get("airport", spec["info"]["airport"]), end))
    positions = spec.get("positions", [])
    position_ids = {p.get("id", p["name"]) for p in positions}
    circles = {c["name"] for c in spec.get("circles", [])}
    lines = {l["name"] for l in spec.get("sectorlines", [])}
    line_names = circles | lines
    sector_names = {s["name"] for s in spec.get("sectors", [])}

    if spec["info"]["airport"] not in airports:
        warnings.append(f"info.airport {spec['info']['airport']!r} is not in airports")

    for label, rows, key in (
        ("vors", spec.get("vors", []), "id"),
        ("ndbs", spec.get("ndbs", []), "id"),
        ("fixes", spec.get("fixes", []), "name"),
        ("airports", spec.get("airports", []), "icao"),
        ("positions", positions, "name"),
        ("sectors", spec.get("sectors", []), "name"),
        ("circles", spec.get("circles", []), "name"),
        ("sectorlines", spec.get("sectorlines", []), "name"),
    ):
        seen = set()
        for row in rows:
            value = row.get(key)
            if value in seen:
                fail(f"{label}: duplicate {key} {value!r}")
            seen.add(value)
    seen_ids = set()
    for row in positions:
        value = row.get("id", row.get("name"))
        if value in seen_ids:
            fail(f"positions: duplicate identifier {value!r}")
        seen_ids.add(value)
    for i, r in enumerate(spec.get("circles", [])):
        center = r.get("center")
        if center and center not in (vors | ndbs | fixes | airports):
            warnings.append(f"circles[{i}].center {center!r} is not in VOR/NDB/FIX/AIRPORT")
    for i, s in enumerate(spec.get("sectors", [])):
        for owner in s.get("owners", []):
            if owner not in position_ids:
                warnings.append(f"sectors[{i}].owners: {owner!r} is not a position identifier")
        for border in s.get("borders", []):
            if border not in line_names:
                warnings.append(f"sectors[{i}].borders: {border!r} is not a defined sectorline/circle")
    for i, r in enumerate(spec.get("sidsstars", [])):
        if r.get("airport") not in airports:
            warnings.append(f"sidsstars[{i}].airport {r.get('airport')!r} is not in airports")
        if (r.get("airport"), r.get("runway")) not in runway_pairs:
            warnings.append(f"sidsstars[{i}]: runway {r.get('runway')!r} is not defined for airport {r.get('airport')!r}")
        route = r.get("route", [])
        if isinstance(route, str):
            route = route.split()
        for point in route:
            if point not in (vors | ndbs | fixes):
                warnings.append(f"sidsstars[{i}].route: point {point!r} is not in VOR/NDB/FIXES")
    for i, r in enumerate(spec.get("sectorlines", [])):
        if r.get("closed") and len(r.get("points", [])) >= 2:
            pass  # builder closes it
    for i, r in enumerate(spec.get("copx", [])):
        for key in ("from", "to"):
            sector = r.get(key, "*")
            if sector != "*" and sector not in sector_names:
                warnings.append(f"copx[{i}].{key}: sector {sector!r} is not defined")
    return warnings


# ---------------------------------------------------------------------------
# metadata / readme
# ---------------------------------------------------------------------------
def build_readme(spec: dict, filenames: list[str]) -> str | None:
    meta = spec.get("metadata")
    if not isinstance(meta, dict):
        return None
    lines = [f"# {as_unicode_text(meta.get('title', spec['info'].get('name', 'EuroScope Sector')), 'metadata.title')}", ""]
    lines.append("本扇区包由 `euroscope-sector-builder` 生成；交付前请按 `SKILL.md` 的验收流程复核。")
    lines.append("")
    lines.append("## 文件")
    for name in filenames:
        lines.append(f"- `{name}`")
    if "version" in meta:
        lines.append(f"- 版本：`{as_unicode_text(meta['version'], 'metadata.version')}`")
    if "airac" in meta:
        lines.append(f"- AIRAC：`{as_unicode_text(meta['airac'], 'metadata.airac')}`")
    if "license" in meta:
        lines.append(f"- 许可：{as_unicode_text(meta['license'], 'metadata.license')}")
    lines.append("")
    sources = meta.get("sources", [])
    if sources:
        lines.append("## 数据来源")
        for source in sources:
            if isinstance(source, dict):
                label = as_unicode_text(source.get("name", "source"), "metadata.sources.name")
                detail = "；".join(str(v) for v in source.values() if v is not None and v != source.get("name"))
                lines.append(f"- {label}" + (f"：{detail}" if detail else ""))
            else:
                lines.append(f"- {as_unicode_text(source, 'metadata.sources')}")
        lines.append("")
    notes = meta.get("notes", [])
    if notes:
        lines.append("## 说明")
        for note in notes:
            lines.append(f"- {as_unicode_text(note, 'metadata.notes')}")
        lines.append("")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def write_text(path: Path, text: str, force: bool, encoding: str = "ascii") -> None:
    if path.exists() and not force:
        fail(f"refusing to overwrite {path}; pass --force")
    path.write_text(text, encoding=encoding, newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build EuroScope .sct2 + .ese from JSON")
    parser.add_argument("spec", type=Path, help="JSON sector spec")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--force", action="store_true", help="overwrite existing output files")
    parser.add_argument("--no-validate", action="store_true", help="skip validate_sector.py")
    parser.add_argument("--report", type=Path, help="write build_report.json")
    args = parser.parse_args(argv)

    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        if not isinstance(spec, dict):
            fail("spec root must be a JSON object")
        if "info" not in spec:
            fail("spec.info is required")
        if "positions" not in spec or not spec["positions"]:
            fail("spec.positions is required")
        if "sectors" not in spec or not spec["sectors"]:
            fail("spec.sectors is required")
        info = spec["info"]
        base_name = as_token(spec.get("base_name", info.get("code", "")), "base_name")
        colors = spec.get("colors", {})
        if not isinstance(colors, dict):
            fail("colors must be an object of name -> integer")
        for name, value in colors.items():
            if not COLOR_NAME_RE.match(str(name)):
                fail(f"colors: invalid macro name {name!r}")
            if not isinstance(value, int) or isinstance(value, bool):
                fail(f"colors[{name!r}]: value must be an integer")
        warnings = check_refs(spec)

        sct_lines: list[str] = []
        sct_lines.append("; Generated by euroscope-sector-builder")
        sct_lines.append("; High-level geometry. ASCII/ANSI, no BOM.")
        sct_lines.append(f"; Base name: {base_name}")
        sct_lines.append("")
        sct_lines.extend(build_info(info))
        if colors:
            for name, value in colors.items():
                sct_lines.append(f"#define {name} {value}")
            sct_lines.append("")
        sct_lines.extend(build_navaids(spec))
        sct_lines.extend(build_airports_and_runways(spec))
        sct_lines.extend(build_geo(spec))
        sct_lines.extend(build_regions(spec))
        sct_lines.extend(build_labels(spec))

        ese_lines: list[str] = []
        ese_lines.append("; Generated by euroscope-sector-builder")
        ese_lines.append("; Operational logic. ASCII/ANSI, no BOM.")
        ese_lines.append(f"; Base name: {base_name}")
        ese_lines.append("")
        ese_lines.extend(build_positions(spec))
        ese_lines.extend(build_sidsstars(spec))
        air_lines, radar_lines, free_lines, air_warnings = build_airspace(spec)
        warnings.extend(air_warnings)
        ese_lines.extend(air_lines)
        ese_lines.extend(radar_lines)
        ese_lines.extend(free_lines)

        sct_text = "\n".join(sct_lines).rstrip() + "\n"
        ese_text = "\n".join(ese_lines).rstrip() + "\n"
        try:
            sct_text.encode("ascii")
            ese_text.encode("ascii")
        except UnicodeEncodeError:
            fail("generated output contains non-ASCII characters")

        if args.report and args.report.exists() and not args.force:
            fail(f"refusing to overwrite report {args.report}; pass --force")
        out = args.out
        out.mkdir(parents=True, exist_ok=True)
        sct_path = out / f"{base_name}.sct2"
        ese_path = out / f"{base_name}.ese"
        for path in (sct_path, ese_path):
            if path.exists() and not args.force:
                fail(f"refusing to overwrite {path}; pass --force")
        readme = build_readme(spec, [sct_path.name, ese_path.name])
        readme_path = out / "README.md"
        if readme is not None and readme_path.exists() and not args.force:
            fail(f"refusing to overwrite {readme_path}; pass --force")
        write_text(sct_path, sct_text, args.force)
        write_text(ese_path, ese_text, args.force)

        written = [sct_path.name, ese_path.name]
        if readme is not None:
            write_text(readme_path, readme, args.force, encoding="utf-8")
            written.append(readme_path.name)

        report = {
            "base_name": base_name,
            "files": written,
            "counts": {
                "vors": len(spec.get("vors", [])),
                "ndbs": len(spec.get("ndbs", [])),
                "fixes": len(spec.get("fixes", [])),
                "airports": len(spec.get("airports", [])),
                "runways": len(spec.get("runways", [])),
                "geo_polylines": len(spec.get("geo", [])),
                "positions": len(spec.get("positions", [])),
                "sectors": len(spec.get("sectors", [])),
                "sidsstars": len(spec.get("sidsstars", [])),
                "copx": len(spec.get("copx", [])),
            },
            "warnings": warnings,
            "validation": "skipped",
        }

        validation_output = ""
        validation_rc = 0
        if not args.no_validate:
            validator = Path(__file__).with_name("validate_sector.py")
            cmd = [sys.executable, str(validator), str(sct_path), str(ese_path)]
            proc = subprocess.run(cmd, text=True, capture_output=True)
            validation_output = (proc.stdout or "") + (proc.stderr or "")
            validation_rc = proc.returncode
            report["validation"] = "pass" if proc.returncode == 0 else "fail"
            report["validation_stdout"] = validation_output

        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"Wrote: {sct_path}")
        print(f"Wrote: {ese_path}")
        if readme is not None:
            print(f"Wrote: {out / 'README.md'}")
        for warning in warnings:
            print(f"WARN  {warning}")
        if validation_output:
            print(validation_output.rstrip())
        if validation_rc != 0:
            print("FAILED: generated files did not pass validate_sector.py", file=sys.stderr)
            return 1
        return 0
    except BuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"ERROR: invalid JSON: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
