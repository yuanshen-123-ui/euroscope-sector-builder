#!/usr/bin/env python3
"""Tiny static validator for the EuroScope sector format used in this skill.

Usage:
    python validate_sector.py KSFO_DEMO.sct2 KSFO_DEMO.ese

It checks the critical invariants that cause most "it loads but nothing works"
problems: ASCII/ANSI encoding, the 9-line [INFO], coordinate syntax, section
field counts, OWNER identifiers, BORDER closure, SID/STAR runway and fix
references, and sector altitude ranges. It is not a replacement for loading
the files in EuroScope.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

COORD_RE = re.compile(r"^([NSEW])(\d{3})\.(\d{2})\.(\d{2})\.(\d{3})$")
SECTION_RE = re.compile(r"^\[([A-Z0-9_ ]+)\]$")
SECTOR_RE = re.compile(r"^SECTOR:([^:]+):(-?\d+):(-?\d+)$")

errors: list[str] = []
warnings: list[str] = []
current_file = ""


def err(no: int | None, msg: str) -> None:
    where = current_file + (f":{no}" if no else "")
    errors.append(f"{where}: {msg}")


def warn(no: int | None, msg: str) -> None:
    where = current_file + (f":{no}" if no else "")
    warnings.append(f"{where}: {msg}")


def once(seen: set[str], value: str, label: str, no: int) -> None:
    if value in seen:
        err(no, f"duplicate {label} '{value}'")
    seen.add(value)


def check_coord(token: str, no: int, label: str = "coordinate") -> bool:
    m = COORD_RE.match(token)
    if not m:
        err(no, f"bad {label} '{token}' (expected N037.37.11.302)")
        return False
    hemi, d, mi, s, ms = m.groups()
    d, mi, s, ms = int(d), int(mi), int(s), int(ms)
    limit = 90 if hemi in "NS" else 180
    if d > limit or mi > 59 or s > 59 or (d == limit and (mi or s or ms)):
        err(no, f"{label} out of range: {token}")
        return False
    return True


def load_sections(path: Path) -> list[dict]:
    global current_file
    current_file = path.name
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        err(None, "UTF-8 BOM found; save as ANSI/ASCII without BOM")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        warn(None, "non-ASCII bytes found; keep data ASCII and save comments as ANSI")
        text = raw.decode("latin-1")

    sections: list[dict] = []
    current: dict | None = None
    for no, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.split(";", 1)[0].rstrip()
        if not line.strip():
            continue
        if line.lstrip().startswith("#"):
            continue  # #define / #include
        sec = SECTION_RE.match(line.strip())
        if sec:
            current = {"name": sec.group(1), "file": path.name, "lines": []}
            sections.append(current)
        elif current is not None:
            current["lines"].append((no, line.strip()))
    return sections


def iter_sec(sections: list[dict], name: str):
    """Yield (line_no, text) for a section, keeping current_file accurate."""
    global current_file
    for sec in sections:
        if sec["name"] == name:
            current_file = sec["file"]
            for no, line in sec["lines"]:
                yield no, line


def main() -> int:
    strict = "--strict" in sys.argv
    args = [p for p in sys.argv[1:] if not p.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    files = [Path(p) for p in args]
    sections: list[dict] = []
    for path in files:
        if not path.exists():
            print(f"missing file: {path}")
            return 2
        sections.extend(load_sections(path))

    # ---- simple symbol tables -------------------------------------------------
    vor_names: set[str] = set()
    ndb_names: set[str] = set()
    fix_names: set[str] = set()
    airport_names: set[str] = set()
    runway_names: set[str] = set()
    position_ids: set[str] = set()
    position_names: set[str] = set()
    position_callsigns: set[str] = set()
    line_names: dict[str, list[tuple[str, str]]] = {}
    circles: set[str] = set()
    sector_names: set[str] = set()
    sector_ranges: dict[str, tuple[int, int]] = {}

    info = list(iter_sec(sections, "INFO"))
    if len(info) != 9:
        err(info[0][0] if info else None, f"[INFO] must have 9 data lines, found {len(info)}")
    else:
        check_coord(info[3][1], info[3][0], "INFO center latitude")
        check_coord(info[4][1], info[4][0], "INFO center longitude")

    for no, line in iter_sec(sections, "VOR"):
        parts = line.split()
        if len(parts) != 4:
            err(no, f"[VOR] needs 4 fields, got {len(parts)}: {line}")
        else:
            once(vor_names, parts[0], "VOR", no)
            try:
                float(parts[1])
            except ValueError:
                err(no, f"VOR frequency is not numeric: {parts[1]}")
            check_coord(parts[2], no, "VOR latitude")
            check_coord(parts[3], no, "VOR longitude")

    for no, line in iter_sec(sections, "NDB"):
        parts = line.split()
        if len(parts) != 4:
            err(no, f"[NDB] needs 4 fields, got {len(parts)}: {line}")
        else:
            once(ndb_names, parts[0], "NDB", no)
            try:
                float(parts[1])
            except ValueError:
                err(no, f"NDB frequency is not numeric: {parts[1]}")
            check_coord(parts[2], no, "NDB latitude")
            check_coord(parts[3], no, "NDB longitude")

    for no, line in iter_sec(sections, "FIXES"):
        parts = line.split()
        if len(parts) != 3:
            err(no, f"[FIXES] needs 3 fields, got {len(parts)}: {line}")
        else:
            once(fix_names, parts[0], "FIX", no)
            check_coord(parts[1], no, "FIX latitude")
            check_coord(parts[2], no, "FIX longitude")

    for no, line in iter_sec(sections, "AIRPORT"):
        parts = line.split()
        if len(parts) != 5:
            err(no, f"[AIRPORT] needs 5 fields, got {len(parts)}: {line}")
        else:
            once(airport_names, parts[0], "AIRPORT", no)
            try:
                float(parts[1])
            except ValueError:
                err(no, f"AIRPORT frequency is not numeric: {parts[1]}")
            check_coord(parts[2], no, "AIRPORT latitude")
            check_coord(parts[3], no, "AIRPORT longitude")
            if len(parts[4]) != 1:
                warn(no, f"AIRPORT class expected one letter, got '{parts[4]}'")

    runway_rows: list[tuple[int, list[str]]] = []
    for no, line in iter_sec(sections, "RUNWAY"):
        parts = line.split()
        if len(parts) != 9:
            err(no, f"[RUNWAY] needs 9 fields incl. airport, got {len(parts)}: {line}")
            continue
        runway_rows.append((no, parts))
        runway_names.update(parts[:2])
        for idx in (2, 3):
            if not parts[idx].isdigit():
                warn(no, f"runway heading expected 3 digits: {parts[idx]}")
        check_coord(parts[4], no, "RUNWAY end-1 latitude")
        check_coord(parts[5], no, "RUNWAY end-1 longitude")
        check_coord(parts[6], no, "RUNWAY end-2 latitude")
        check_coord(parts[7], no, "RUNWAY end-2 longitude")
        if parts[8] not in airport_names:
            err(no, f"RUNWAY airport '{parts[8]}' is not in [AIRPORT]")

    for no, parts in runway_rows:
        if parts[0] == parts[1]:
            warn(no, "runway designators are identical at both ends")

    # GEO: every data line carries exactly two coordinates; optional group and color.
    geo_current_group: str | None = None
    for no, line in iter_sec(sections, "GEO"):
        tokens = line.split()
        idx = [i for i, t in enumerate(tokens) if COORD_RE.match(t)]
        if len(idx) != 4:
            err(no, f"[GEO] line needs 2 lat/lon pairs (4 coordinate tokens): {line}")
            continue
        for i in idx:
            check_coord(tokens[i], no, "GEO coordinate")
        before = tokens[: idx[0]]
        after = tokens[idx[3] + 1 :]
        if before:
            geo_current_group = " ".join(before)
        elif not geo_current_group:
            warn(no, "GEO continuation line without a preceding group name")
        if len(after) > 1:
            warn(no, f"[GEO] ignored trailing fields: {' '.join(after)}")

    # POSITIONS
    for no, line in iter_sec(sections, "POSITIONS"):
        parts = line.split(":")
        if not (11 <= len(parts) <= 19 and (len(parts) - 11) % 2 == 0):
            err(no, f"[POSITIONS] needs 11 fields + optional pairs, got {len(parts)}: {line}")
            continue
        name, _, freq, ident, _, prefix, suffix = parts[:7]
        once(position_names, name, "POSITIONS name", no)
        try:
            float(freq)
        except ValueError:
            err(no, f"POSITIONS frequency is not numeric: {freq}")
        if not ident:
            err(no, "POSITIONS identifier (4th field) is empty")
        else:
            once(position_ids, ident, "POSITIONS identifier", no)
        if prefix and suffix:
            position_callsigns.add(prefix + "_" + suffix)
        for k in range(11, len(parts), 2):
            check_coord(parts[k], no, "POSITIONS visibility latitude")
            check_coord(parts[k + 1], no, "POSITIONS visibility longitude")

    # AIRSPACE: sector lines, circles, sectors, ownership, borders, COPX.
    air = list(iter_sec(sections, "AIRSPACE"))
    i = 0
    current_sector: dict | None = None
    sector_blocks: list[dict] = []
    while i < len(air):
        no, line = air[i]
        if line.startswith("SECTORLINE:"):
            name = line.split(":", 1)[1]
            points: list[tuple[str, str]] = []
            if name in line_names:
                err(no, f"duplicate SECTORLINE '{name}'")
            i += 1
            while i < len(air):
                n2, l2 = air[i]
                if l2.startswith("COORD:"):
                    p = l2.split(":")
                    if len(p) != 3:
                        err(n2, f"COORD needs lat:lon: {l2}")
                    else:
                        check_coord(p[1], n2, "SECTORLINE latitude")
                        check_coord(p[2], n2, "SECTORLINE longitude")
                        points.append((p[1], p[2]))
                    i += 1
                elif l2.startswith("DISPLAY:"):
                    i += 1
                else:
                    break
            line_names[name] = points
            continue
        if line.startswith("CIRCLE_SECTORLINE:"):
            parts = line.split(":")
            if len(parts) == 4:  # name:fix:radius
                name, center = parts[1], parts[2]
                if center not in (vor_names | ndb_names | fix_names | airport_names):
                    err(no, f"CIRCLE_SECTORLINE center '{center}' is not a known VOR/NDB/FIX/AIRPORT")
            elif len(parts) == 5:  # name:lat:lon:radius
                name = parts[1]
                check_coord(parts[2], no, "CIRCLE latitude")
                check_coord(parts[3], no, "CIRCLE longitude")
            else:
                err(no, f"bad CIRCLE_SECTORLINE: {line}")
                i += 1
                continue
            if name in circles or name in line_names:
                err(no, f"duplicate sector line '{name}'")
            circles.add(name)
            i += 1
            continue
        m = SECTOR_RE.match(line)
        if m:
            name, lo, hi = m.group(1), int(m.group(2)), int(m.group(3))
            if name in sector_names:
                err(no, f"duplicate SECTOR '{name}'")
            sector_names.add(name)
            sector_ranges[name] = (lo, hi)
            if lo >= hi:
                err(no, f"SECTOR {name}: lower {lo} must be below upper {hi}")
            current_sector = {"name": name, "line": no, "owner": None, "border": None}
            sector_blocks.append(current_sector)
            i += 1
            continue
        if line.startswith("OWNER:"):
            ids = line.split(":")[1:]
            if current_sector is not None:
                current_sector["owner"] = ids
            for ident in ids:
                if ident not in position_ids:
                    err(no, f"OWNER identifier '{ident}' is not in [POSITIONS]")
            i += 1
            continue
        if line.startswith("BORDER:"):
            names = line.split(":")[1:]
            if current_sector is not None:
                current_sector["border"] = names
            for name in names:
                if name not in line_names and name not in circles:
                    err(no, f"BORDER references undefined line '{name}'")
            i += 1
            continue
        if line.startswith("COPX:") or line.startswith("FIR_COPX:"):
            parts = line.split(":")
            if len(parts) != 11:
                err(no, f"COPX needs 11 fields, got {len(parts)}: {line}")
            elif parts[6] not in sector_names:
                warn(no, f"COPX FROM sector '{parts[6]}' is not defined in this file")
            i += 1
            continue
        if line.startswith("MSAW:"):
            # MSAW blocks use COORD lines; validate coordinates.
            i += 1
            while i < len(air) and air[i][1].startswith("COORD:"):
                p = air[i][1].split(":")
                if len(p) == 3:
                    check_coord(p[1], air[i][0], "MSAW latitude")
                    check_coord(p[2], air[i][0], "MSAW longitude")
                i += 1
            continue
        i += 1

    for block in sector_blocks:
        if not block["owner"]:
            err(block["line"], f"SECTOR {block['name']}: missing OWNER")
        if not block["border"]:
            err(block["line"], f"SECTOR {block['name']}: missing BORDER")

    # Closure: the lines in a BORDER should form one simple closed ring. Order
    # in the BORDER list is not assumed; build the endpoint graph.
    for sec in sections:
        if sec["name"] != "AIRSPACE":
            continue
        current_file = sec["file"]
        pairs: list[tuple[int, str, list[str]]] = []
        cs = None
        for no, line in sec["lines"]:
            m = SECTOR_RE.match(line)
            if m:
                cs = m.group(1)
            elif line.startswith("BORDER:") and cs:
                pairs.append((no, cs, line.split(":")[1:]))
        for no, name, names in pairs:
            if any(n in circles for n in names) and len(names) == 1:
                continue
            if not names:
                err(no, f"{name}: empty BORDER")
                continue
            if any(n not in line_names for n in names):
                continue
            edges: list[tuple[tuple[str, str], tuple[str, str]]] = []
            for n in names:
                pts = line_names[n]
                if not pts:
                    err(no, f"{name}: border line '{n}' has no COORD")
                    edges = []
                    break
                edges.append((pts[0], pts[-1]))
            if not edges:
                continue
            adj: dict[tuple[str, str], list[tuple[str, str]]] = {}
            for a, b in edges:
                adj.setdefault(a, []).append(b)
                adj.setdefault(b, []).append(a)
            if any(len(v) != 2 for v in adj.values()):
                if len(edges) == 1:
                    err(no, f"{name}: a single-line BORDER must close (first point == last point)")
                else:
                    warn(no, f"{name}: BORDER is not a simple closed ring (endpoint degree != 2)")
                continue
            seen = set()
            stack = [next(iter(adj))]
            while stack:
                p = stack.pop()
                if p in seen:
                    continue
                seen.add(p)
                stack.extend(adj[p])
            if len(seen) != len(adj):
                err(no, f"{name}: BORDER has disconnected pieces")

    # SIDSSTARS
    name_universe = vor_names | ndb_names | fix_names
    for no, line in iter_sec(sections, "SIDSSTARS"):
        parts = line.split(":")
        if len(parts) != 5 or parts[0] not in ("SID", "STAR"):
            err(no, f"bad SIDSSTARS line: {line}")
            continue
        typ, apt, rwy, proc, route = parts
        if apt not in airport_names:
            warn(no, f"{typ} airport '{apt}' is not in [AIRPORT]")
        if rwy not in runway_names:
            warn(no, f"{typ} runway '{rwy}' is not in [RUNWAY]")
        for point in route.split():
            if point not in name_universe:
                warn(no, f"{typ} {proc}: route point '{point}' is not in FIXES/VOR/NDB")

    # FREETEXT: lat:lon[:group]:text
    for no, line in iter_sec(sections, "FREETEXT"):
        parts = line.split(":")
        if len(parts) < 3:
            err(no, f"bad FREETEXT: {line}")
            continue
        check_coord(parts[0], no, "FREETEXT latitude")
        check_coord(parts[1], no, "FREETEXT longitude")

    if strict:
        errors.extend(warnings)
        warnings.clear()
    for msg in warnings:
        print("WARN  " + msg)
    for msg in errors:
        print("ERROR " + msg)
    if errors:
        print(f"\nFAILED: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    print(f"OK: {len(errors)} errors, {len(warnings)} warnings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
