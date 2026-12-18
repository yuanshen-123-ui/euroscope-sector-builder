# SCT2/ESE format cheat sheet

Use this for exact field semantics when reading or hand-checking generated files. The builder (`scripts/build_sector.py`) already emits these forms; prefer changing the spec and rebuilding.

## Files and encoding

| File | Role |
|---|---|
| `BASE.sct2` | Static geometry: `[INFO]`, navaids, fixes, airports, runways, `[GEO]`, optional `[REGIONS]`/`[LABELS]`/`[SID]`/`[STAR]` |
| `BASE.ese` | Operational logic: `[POSITIONS]`, `[SIDSSTARS]`, `[AIRSPACE]`, optional `[RADAR]`, `[FREETEXT]`, `[GROUND]` |
| `BASE.asr` | Saved radar display/layout |
| `BASE.rwy` | Last active airport/runway record |

- `.sct2` and `.ese` must share the base name and folder. Opening `.sct2` auto-loads the matching `.ese`; opening `.ese` alone is not the normal workflow.
- `.sct` is also accepted by EuroScope; this builder emits `.sct2`.
- Save sector files as **ANSI/ASCII, no UTF-8 BOM**. Chinese text goes in `README.md`.
- `;` starts a comment. Preserve comment lines; they are ignored by EuroScope.
- `#define NAME value` defines a color macro; put it after `[INFO]` and before data sections (or at the very top for strict VRC compatibility).

## Coordinates

```text
N037.37.11.302
W122.22.29.356
```

- 14 characters: hemisphere, 3-digit degrees, 2-digit minutes, 2-digit seconds, 3-digit milliseconds, separated by dots.
- Latitude `N`/`S`; longitude `E`/`W`; never a minus sign.
- `60.000` seconds is invalid; `59.9999` must carry into minutes/degrees.
- `N060.00.00.000` is a valid 60° result; its seconds are `00.000`.
- `[VOR]`, `[FIXES]`, `[RUNWAY]`, `[GEO]`: `latitude longitude` (space).
- `[AIRSPACE] COORD:`: `latitude:longitude` (colon).
- `[FREETEXT]`: `latitude:longitude[:group]:text`.
- The builder takes decimal degrees and formats DMS with millisecond carry.

## `[INFO]` — exactly 9 data lines

```text
[INFO]
SECTOR NAME
SECTOR_CODE
ICAO
N037.37.11.302
W122.22.29.356
60.000
47.525
0.000
1.000
```

| Line | Meaning | Notes |
|---:|---|---|
| 1 | Display name | May contain spaces |
| 2 | Code | Recommended same as file base |
| 3 | Main airport ICAO | Should exist in `[AIRPORT]` |
| 4–5 | Center latitude/longitude | Opening view center |
| 6 | NM per degree latitude | Usually 60 |
| 7 | NM per degree longitude | `60 × cos(center latitude)`; affects aspect |
| 8 | Magnetic variation (degrees) | Used for magnetic-north rotation; not a zoom setting |
| 9 | Scale/display value | Commonly `1.000`; does not move coordinates |

Magnetic variation sign conventions can differ between source datasets. `0.000` means true north; use the target AIP/version and visually verify rotation before delivery.

## `[VOR]`, `[NDB]`, `[FIXES]`

```text
[VOR]
SFO 115.800 N037.37.10.197 W122.22.26.402

[NDB]
CC 335.000 N038.02.47.033 W122.01.58.790

[FIXES]
SFO N037.37.11.302 W122.22.29.356
```

- VOR frequency in **MHz**; NDB in **kHz**. `0.335` for a 335 kHz NDB is wrong and may display as `0.33`.
- One object per line; fields separated by spaces.
- `[FIXES]` names are the route points used by `[SIDSSTARS]`.

## `[AIRPORT]`, `[RUNWAY]`

```text
[AIRPORT]
KSFO 120.500 N037.37.11.302 W122.22.29.356 D

[RUNWAY]
10L 28R 118 298 N037.37.43.471 W122.23.36.276 N037.36.48.737 W122.21.25.776 KSFO
```

`[AIRPORT]`: `ICAO tower_freq latitude longitude class` (5 fields). Second field is tower frequency; `000.000` is a valid placeholder.

`[RUNWAY]`: 9 fields:

1. end 1 designator (e.g. `10L`)
2. end 2 designator (e.g. `28R`)
3. end 1 heading (degrees, 3 digits)
4. end 2 heading
5. end 1 latitude
6. end 1 longitude
7. end 2 latitude
8. end 2 longitude
9. airport ICAO

The last ICAO must exist in `[AIRPORT]`. Keep leading zeros. `[RUNWAY]` and `[SIDSSTARS]` must use the same designator string; do not strip zeros in only one place.

## `[GEO]`

```text
[GEO]
KSFO DEMO RUNWAY N037.37.43.471 W122.23.36.276 N037.36.48.737 W122.21.25.776 16777215
```

- Each line is a **line segment**: group name (first line of group), 4 coordinate tokens (2 lat/lon pairs), optional color.
- Continuation lines may omit the group name; the builder writes 4 spaces then coordinates.
- To outline a closed shape, repeat the first point at the end of the polyline.
- `[GEO]` does **not** fill. Use `[REGIONS]`.
- Colors: `0x00BBGGRR` (Windows COLORREF), not `#RRGGBB`; decimal or `#define` macro. Common values: white `16777215`, red `255`, green `65280`, blue `16711680`, cyan `16776960`, yellow `65535`.
- Avoid custom macro names that collide with built-ins (e.g. `ILS`); prefix with `k`.

`[REGIONS]` (SCT2 extension) is for filled polygons:

```text
[REGIONS]
REGIONNAME KSFO DEMO WATER
kWater N037.60.00.000 W122.40.00.000
       N037.60.00.000 W122.30.00.000
       N037.50.00.000 W122.30.00.000
       N037.50.00.000 W122.40.00.000
```

First line of each region: optional `REGIONNAME`, then color + first point; continuation lines are indented points; polygons auto-close.

`[LABELS]` (SCT2 extension): `"TEXT" latitude longitude color`.

## `[POSITIONS]` — 11 base fields, colon separated

```text
KSFO_TWR:San Francisco Tower:120.500:KSFO_TWR:T:KSFO:TWR:-:-:7101:7177
```

| # | Field | Example |
|---:|---|---|
| 1 | Position name | `KSFO_TWR` |
| 2 | Radio callsign | `San Francisco Tower` |
| 3 | Frequency | `120.500` |
| 4 | Identifier | `KSFO_TWR` |
| 5 | Middle letter | `T` |
| 6 | Prefix | `KSFO` |
| 7 | Suffix | `TWR` |
| 8–9 | Unused | `-` / `-` |
| 10–11 | A-code start/end | `7101` / `7177` |

Optional visibility centers follow: up to 4 `latitude:longitude` pairs.

- Callsign matching uses prefix + suffix (`KSFO` + `TWR` → `KSFO_TWR`).
- `OWNER` uses the **identifier** (field 4), not the callsign or position name.
- If identifier is `TWR`, write `OWNER:TWR`. If identifier is `KSFO_TWR`, write `OWNER:KSFO_TWR`.

## `[AIRSPACE]`

### Sectorlines and circles

```text
CIRCLE_SECTORLINE:KSFO_TWR_B:SFO:5
```

- `CIRCLE_SECTORLINE:name:center_ident:radius_nm` or `CIRCLE_SECTORLINE:name:lat:lon:radius_nm`.
- Center must exist as FIX/VOR/NDB/AIRPORT when using the identifier form.

```text
SECTORLINE:KSFO_APP_B
COORD:N037.50.00.000:W122.30.00.000
COORD:N037.50.00.000:W122.10.00.000
...
```

- `COORD:` uses a colon between latitude and longitude.
- A single line used alone as a border must close (first point == last point).
- Multiple sectorlines in a `BORDER` must form one closed ring; shared endpoints should match exactly.
- `DISPLAY` / `DISPLAY_SECTORLINE` control border highlighting; optional.

### Sector, owner, border

```text
SECTOR:KSFO_TWR:0:3000
OWNER:KSFO_TWR:KSFO_APP
BORDER:KSFO_TWR_B
```

- `SECTOR:name:lower:upper` — feet; `lower < upper`.
- `OWNER:id1:id2` — priority list of position identifiers; first online wins.
- `BORDER:line1:line2` — sectorline/circle names; ring must close.
- `SECTOR` order is decision order: small/low first, large/high after.
- `ALTOWNER:label:ids` optional; `ACTIVE:airport:runway`; `DEPAPT:`/`ARRAPT:` optional.

### COPX / FIR_COPX

```text
FIR_COPX:*:*:SERFR:KSFO:*:ZOA_CTR:SFO_APP:*:10000:SERFR
COPX:*:*:*:*:*:SFO_APP:ZOA_CTR:10000:*:APP_CTR
```

11 fields in this order:

`type:dep_or_fixbefore:dep_rwy:fix:arr_or_fixafter:arr_rwy:from_sector:to_sector:climb:descend:name`

- `*` = wildcard; a wildcard FIX makes altitude display-only.
- `from`/`to` are sector names; if both are owned by the same controller, the line is bypassed.
- More specific rules should come first.

### MSAW

Inside `[AIRSPACE]` (no `[MSAW]` section):

```text
MSAW:KSFO_MSAW:3000
COORD:N037.50.00.000:W122.30.00.000
...
```

Altitude in feet; polygon closes by repeating first point.

## `[SIDSSTARS]`

```text
SID:KSFO:10L:CIITY3:ORYAN SAHEY CIITY BCEEE DEDHD
STAR:KSFO:28R:...
```

Fields: `type:airport:runway:procedure_name:route_points`.

- Type `SID` or `STAR`.
- Airport, runway, and route points must resolve for a self-contained package.
- Matching priority is top to bottom; longer/more specific routes should come first.
- Same procedure name can repeat for different runways; unique per airport+runway+type.
- SCT `[SID]`/`[STAR]` are map diagrams, not this table.

## Optional sections

- `[FREETEXT]`: `latitude:longitude[:group]:text`; ASCII; text must not contain `:`.
- `[RADAR]`: `RADAR2:name:lat:lon:P_range:P_alt:P_slope:S_range:S_alt:S_slope:C_range:C_alt:C_slope`.
- `[GROUND]`: `EXIT`/`TAXI` + `COORD`; for ground simulation only.

For full field tables, data sources, and troubleshooting, see `full-guide.md` and `troubleshooting.md`.
