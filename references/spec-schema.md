# Sector spec schema

`scripts/build_sector.py` consumes one UTF-8 JSON file. Coordinates in the spec are **decimal degrees** `[lat, lon]`; south/west are negative. The builder converts them to EuroScope DMS; do not pre-format DMS strings.

## Minimal spec

```json
{
  "base_name": "MY_SECTOR",
  "info": {
    "name": "MY SECTOR",
    "code": "MY_SECTOR",
    "airport": "XXXX",
    "center": [37.6198, -122.3748]
  },
  "vors": [{"id": "XXXX", "freq": 115.8, "lat": 37.6195, "lon": -122.3740}],
  "fixes": [{"name": "XXXX", "lat": 37.6198, "lon": -122.3748}],
  "airports": [{"icao": "XXXX", "freq": 120.5, "lat": 37.6198, "lon": -122.3748, "class": "D"}],
  "runways": [
    {
      "ends": ["10L", "28R"],
      "headings": [118, 298],
      "points": [[37.6287, -122.3934], [37.6135, -122.3572]],
      "airport": "XXXX"
    }
  ],
  "positions": [
    {
      "name": "XXXX_TWR",
      "radio": "XXXX Tower",
      "freq": 120.5,
      "id": "XXXX_TWR",
      "prefix": "XXXX",
      "suffix": "TWR"
    }
  ],
  "circles": [{"name": "XXXX_TWR_B", "center": "XXXX", "radius": 5}],
  "sectors": [
    {
      "name": "XXXX_TWR",
      "lower": 0,
      "upper": 3000,
      "owners": ["XXXX_TWR"],
      "borders": ["XXXX_TWR_B"]
    }
  ]
}
```

This minimal spec produces a loadable `.sct2` + `.ese`. For a self-contained package add `[GEO]`/runway/AIRPORT/VOR/FIX data as needed.

## Top-level fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `base_name` | string | no | Output file base; defaults to `info.code`; `[A-Za-z0-9_-]+`; `.sct2`/`.ese` use it |
| `info` | object | yes | See below |
| `colors` | object | no | `name -> int`; emitted as `#define name value` after `[INFO]` |
| `vors` | array | no | `[VOR]` |
| `ndbs` | array | no | `[NDB]` |
| `fixes` | array | no | `[FIXES]` |
| `airports` | array | recommended | `[AIRPORT]`; required for `[RUNWAY]`/`[INFO]` validation |
| `runways` | array | recommended | `[RUNWAY]` |
| `geo` | array | no | `[GEO]` segments |
| `regions` | array | no | `[REGIONS]` filled polygons |
| `labels` | array | no | `[LABELS]` static text |
| `positions` | array | yes | `[POSITIONS]`; at least one |
| `circles` | array | no | `CIRCLE_SECTORLINE` |
| `sectorlines` | array | no | `SECTORLINE` + `COORD` |
| `sectors` | array | yes | `SECTOR` + `OWNER` + `BORDER`; at least one |
| `sidsstars` | array | no | `[SIDSSTARS]` |
| `copx` | array | no | `COPX`/`FIR_COPX` lines in `[AIRSPACE]` |
| `msaw` | array | no | `MSAW` blocks in `[AIRSPACE]` |
| `radar2` | array | no | `[RADAR]` section |
| `freetext` | array | no | `[FREETEXT]` section |
| `metadata` | object | no | Drives `README.md` |

## `info`

| Field | Required | Default | Notes |
|---|---|---|---|
| `name` | yes | — | Sector display name |
| `code` | yes | — | Sector code; should match file base |
| `airport` | yes | — | Main airport ICAO; should exist in `airports` |
| `center` | yes | — | `[lat, lon]` decimal degrees |
| `lat_scale` | no | `60.0` | NM per degree latitude |
| `lon_scale` | no | `60*cos(center_lat)` | NM per degree longitude |
| `mag_var` | no | `0.0` | Magnetic variation in degrees; `0` = true north |
| `scale` | no | `1.0` | `[INFO]` line 9 scale/display value |

`[INFO]` is always exactly 9 data lines. The builder computes `lon_scale` if omitted. See `format-spec.md` for the magnetic variation caveat.

## Navaids, fixes, airports, runways

### `vors[]` / `ndbs[]`

| Field | Required | Notes |
|---|---|---|
| `id` | yes | Identifier; token |
| `freq` | yes | MHz (VOR) / kHz (NDB); number or numeric string |
| `lat`, `lon` | one of | Decimal degrees, or use `point: [lat, lon]` |

Example: `{"id": "SFO", "freq": 115.8, "lat": 37.619499, "lon": -122.374001}`.

### `fixes[]`

| Field | Required | Notes |
|---|---|---|
| `name` | yes | Fix name; token |
| `lat`, `lon` | one of | Or `point: [lat, lon]` |

### `airports[]`

| Field | Required | Default | Notes |
|---|---|---|---|
| `icao` | yes | — | Airport ICAO |
| `freq` | no | `0` | Tower frequency; `0` writes `000.000` |
| `lat`, `lon` | one of | — | Or `point: [lat, lon]` |
| `class` | no | `"D"` | One airspace class letter |

### `runways[]`

| Field | Required | Notes |
|---|---|---|
| `ends` | yes | `[end1, end2]`, e.g. `["10L", "28R"]`; keep leading zeros |
| `headings` | yes | `[heading1, heading2]` degrees; builder writes 3 digits |
| `points` | yes | `[point1, point2]`, each `[lat, lon]`; threshold coordinates |
| `airport` | no | Defaults to `info.airport` |

Runway designator regex: `^(0?[1-9]|[12][0-9]|3[0-6])[LRC]?$`. Do not strip leading zeros unless you do it consistently in `[RUNWAY]`, `[SIDSSTARS]`, and any simulation scenario.

## Geometry

### `geo[]`

| Field | Required | Notes |
|---|---|---|
| `group` | yes | Layer/group name; by convention first line carries it, continuation reused |
| `points` | yes | Polyline `[[lat, lon], ...]`; 2 points = one segment; n points = n−1 segments |
| `color` | no | Integer or color macro name; recommended to always specify |

The builder emits one `[GEO]` line per segment. A closed outline must repeat the first point at the end of `points`. `[GEO]` never fills; use `regions`.

### `regions[]`

| Field | Required | Notes |
|---|---|---|
| `name` | yes | `REGIONNAME` label |
| `color` | yes | Integer or `#define` name |
| `points` | yes | Polygon vertices, at least 3; builder strips a duplicate closing point and writes the rest |

### `labels[]`

| Field | Required | Notes |
|---|---|---|
| `text` | yes | ASCII; no `"` or `;`; newline not allowed |
| `lat`, `lon` | one of | Or `point: [lat, lon]` |
| `color` | yes | Integer or `#define` name |

## `positions[]`

| Field | Required | Default | Notes |
|---|---|---|---|
| `name` | yes | — | Position name |
| `radio` | yes | — | Radio callsign (human-readable) |
| `freq` | yes | — | Frequency as number/string; output 3 decimals |
| `id` | no | `name` | Identifier used by `OWNER`; unique |
| `middle` | no | `"-"` | Middle letter |
| `prefix` | yes | — | Callsign prefix |
| `suffix` | yes | — | Callsign suffix, e.g. `TWR`, `APP`, `CTR` |
| `acode_start`, `acode_end` | no | `"0000"` | 4 digits or empty |
| `visibility_centers` | no | `[]` | Up to 4 `[lat, lon]` pairs |

Callsign matching uses prefix + suffix. `OWNER` must use `id`; if you set `id` to the full callsign, `OWNER` uses that full callsign.

## Airspace

### `circles[]`

```json
{"name": "KSFO_TWR_B", "center": "SFO", "radius": 5}
```

| Field | Required | Notes |
|---|---|---|
| `name` | yes | Sectorline name; unique across lines/circles |
| `center` | one of | VOR/NDB/FIX/AIRPORT identifier; must exist |
| `lat`, `lon` | one of | Alternative to `center` |
| `radius` | yes | NM, > 0 |

### `sectorlines[]`

```json
{
  "name": "KSFO_APP_B",
  "closed": true,
  "display": [["KSFO_APP", "KSFO_TWR", "KSFO_APP"]],
  "points": [[37.5, -122.3], [37.5, -122.1], [37.3, -122.1], [37.3, -122.3]]
}
```

| Field | Required | Default | Notes |
|---|---|---|---|
| `name` | yes | — | Unique |
| `points` | yes | — | `[lat, lon]` list; at least 2 |
| `closed` | no | `false` | If true, builder appends the first point when missing |
| `display` | no | `[]` | Each entry `[current_sector, sector_a, sector_b]`; writes `DISPLAY:` |

A single-line border referenced by `BORDER` must be closed; a ring made of several lines must form one closed topology. The validator checks this.

### `sectors[]`

```json
{
  "name": "KSFO_TWR",
  "lower": 0,
  "upper": 3000,
  "owners": ["KSFO_TWR", "KSFO_APP"],
  "altowner": [{"label": "Mentoring", "owners": ["KSFO_TWR"]}],
  "borders": ["KSFO_TWR_B"],
  "active": [],
  "depapt": ["KSFO"],
  "arrapt": ["KSFO"]
}
```

| Field | Required | Notes |
|---|---|---|
| `name` | yes | Sector name; unique; referenced by `COPX` FROM/TO |
| `lower`, `upper` | yes | Feet; `lower < upper`; `0` = surface |
| `owners` | yes | Position **identifier** list, highest priority first |
| `borders` | yes | Sectorline/circle names; ring must close |
| `altowner` | no | `[{"label": "...", "owners": ["..."]}]` |
| `active` | no | `[{"airport": "KSFO", "runway": "10L"}]` |
| `depapt` / `arrapt` | no | Airport ICAO lists |

Order of `sectors` is ownership priority. Put smaller/lower sectors first. Shared borders should reference the same line name or identical vertices.

## Procedures and coordination

### `sidsstars[]`

```json
{"type": "SID", "airport": "KSFO", "runway": "10L", "name": "CIITY3", "route": ["CIITY", "SAHEY", "SFO"]}
```

| Field | Required | Notes |
|---|---|---|
| `type` | yes | `SID` or `STAR` |
| `airport` | yes | Airport ICAO |
| `runway` | yes | Exact `[RUNWAY]` designator |
| `name` | yes | Procedure name; unique per airport+runway+type |
| `route` | yes | List of point names, or a space-separated string |

More specific/longer routes should precede shorter ones. Every route point should exist in `fixes`/`vors`/`ndbs` for a self-contained package.

### `copx[]`

```json
{
  "type": "COPX",
  "dep": "*", "dep_rwy": "*",
  "fix": "CIITY",
  "arr": "*", "arr_rwy": "*",
  "from": "KSFO_TWR", "to": "KSFO_APP",
  "climb": "*", "descend": "3000",
  "name": "CIITY"
}
```

Field order in the file is fixed:
`type:dep:dep_rwy:fix:arr:arr_rwy:from:to:climb:descend:name`.
Defaults are `"*"` for all fields except `type`. `from`/`to` are sector names. `climb`/`descend` are altitudes in feet or `*`.

### `msaw[]`

```json
{"name": "KSFO_MSAW", "altitude": 3000, "points": [[37.55, -122.4], [37.55, -122.35], [37.5, -122.35], [37.5, -122.4]]}
```

`MSAW:<name>:<altitude>` followed by `COORD` lines inside `[AIRSPACE]`; builder closes the polygon if needed.

### `radar2[]`

```json
{
  "name": "KSFO ASR",
  "lat": 37.6198, "lon": -122.3748,
  "p_range": 60, "p_alt": 100, "p_slope": 3100,
  "s_range": 80, "s_alt": 100, "s_slope": 3100,
  "c_range": 100, "c_alt": 100, "c_slope": 3100
}
```

All fields are required for each entry. Values are illustrative; use real radar parameters.

### `freetext[]`

```json
{"point": [37.6198, -122.3748], "group": "KSFO", "text": "KSFO TOWER 120.500"}
```

| Field | Required | Notes |
|---|---|---|
| `point` or `lat`/`lon` | yes | Decimal degrees |
| `group` | no | Display group; omit for default group |
| `text` | yes | ASCII; **no `:`**; no newline |

## `metadata`

```json
{
  "title": "KSFO Demo Sector",
  "version": "1.0.0",
  "airac": "DEMO",
  "license": "Demo data only; not for operational use.",
  "sources": [{"name": "AIP", "note": "AIRAC 2601"}],
  "notes": ["Only for simulation."]
}
```

If present, builder writes `README.md` (UTF-8). `sources` may be strings or objects. Keep `version`, `airac`, and licence current.

## Validation rules enforced by the builder

- ASCII-only sector output; no BOM; no newline in values.
- Identifiers use `[A-Za-z0-9_-]+`; color macros use `[A-Za-z_][A-Za-z0-9_]*`.
- No duplicate VOR/NDB/FIX/AIRPORT/position/sector/circle/sectorline names.
- Duplicate position identifiers are rejected.
- `info.airport` should exist in `airports`; `CIRCLE` centers should resolve; `OWNER` identifiers should exist; `BORDER` names should exist. These are warnings at build time; `validate_sector.py --strict` turns them into failures.
- All coordinates are range-checked; DMS conversion uses millisecond carry.
- Frequencies must be positive and below 2000.
- Runway designators follow the runway regex; headings 0–360.

## Builder limitations

The builder does not fetch remote data and does not emit:

- SCT `[SID]`/`[STAR]` map diagrams;
- `[ARTCC]`/`[ARTCC HIGH]`/`[ARTCC LOW]` and airway display sections;
- `[GROUND]` taxi networks;
- complex dynamic ownership beyond the listed fields.

For those, use `references/full-guide.md` and hand-edit a copy, then run `validate_sector.py`.
