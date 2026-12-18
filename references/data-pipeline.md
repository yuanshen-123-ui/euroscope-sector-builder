# Data pipeline: from sources to sector spec

The builder does **not** download data. This reference describes how an agent can obtain and normalize source data, then fill `templates/*.json`. Record every source, AIRAC/version, date, URL, and licence in `DATA_SOURCES.md` and `metadata.sources`.

## Source map

| Need | Source | Use / caveat |
|---|---|---|
| Taxiways, aprons, buildings | OpenStreetMap / Overpass API | `aeroway`/`building` tags; large; clip and simplify |
| Runway endpoints, airport coordinates, frequencies | OurAirports CSV | `runways.csv`, `airports.csv`, `airport-frequencies.csv`; ATIS/frequencies may be wrong; verify with AIP |
| FIX/VOR/NDB/ILS | X-Plane `earth_fix.dat`, `earth_nav.dat` | Current AIRAC; type codes: 3=VOR, 2=NDB, 4=ILS |
| SID/STAR | X-Plane `CIFP/Kxxx.dat` | ARINC 424-derived text; **sample the actual file** before choosing fixed-width vs comma parsing |
| Class B/C/D airspace | X-Plane `airspaces/airspace.txt` (OpenAir-style) | `AC/AN/AL/AH/DP` blocks; convert DMS/altitudes |
| Procedures, restrictions, magnetic variation | Official AIP / FAA / AirNav | Final authority; do not treat CSVs as truth |
| Sector design, LOAs, COPX | Local ATC/LOA documents | Ownership and coordination are operational decisions, not data-file facts |

## OpenStreetMap / Overpass

Example query for the KSFO area:

```overpass
[out:json][timeout:180];
(
  way["aeroway"](37.595,-122.415,37.655,-122.335);
  way["building"](37.595,-122.415,37.655,-122.335);
);
out geom;
```

- Endpoint: `https://overpass-api.de/api/interpreter` or a public mirror.
- Set a `User-Agent`; use 2–3 mirrors; if `elements` is empty, try another mirror.
- Cache the raw JSON in `build/raw/`; do not repeatedly query.
- Clip buildings to an airport boundary/radius; keep the raw file for traceability.
- Simplify dense point lists. Starting tolerances (degrees): runway/taxiway `2e-5`, apron `8e-5`, building `1.2e-4`. Tune per airport.
- OSM data is ODbL; include attribution and respect the licence.

## OurAirports CSV

```text
https://davidmegginson.github.io/ourairports-data/airports.csv
https://davidmegginson.github.io/ourairports-data/runways.csv
https://davidmegginson.github.io/ourairports-data/navaids.csv
https://davidmegginson.github.io/ourairports-data/airport-frequencies.csv
```

- `airports.csv`: ICAO, coordinates, elevation, type.
- `runways.csv`: both thresholds, headings, dimensions; verify designator/heading.
- `navaids.csv`: VOR/NDB/ILS; type, frequency, coordinates.
- `airport-frequencies.csv`: use as a lead, not final; verify with AIP. ATIS entries are often stale.
- Check the data's licence/attribution before redistribution.

## X-Plane / Navigraph / Aerosoft navdata

Typical files under a navdata root:

| File | Content | Maps to |
|---|---|---|
| `earth_fix.dat` | latitude, longitude, ident, region … | `fixes[].lat/lon` |
| `earth_nav.dat` | type, latitude, longitude, elevation, frequency … | `vors[]`/`ndbs[]` (3=VOR, 2=NDB, 4=ILS) |
| `CIFP/Kxxx.dat` | SID/STAR records | `sidsstars[]` |
| `airspaces/airspace.txt` | `AC/AN/AL/AH/DP` blocks | `circles`/`sectorlines`/`sectors` |

**CIFP caveat**: tutorial code may parse comma-separated fields, but X-Plane CIFP files vary by provider/version and can be fixed-width ARINC 424. Inspect the first records of the target file before writing a parser. Do not silently assume one layout.

**OpenAir airspace** conversion:

```text
AC B
AN SAN FRANCISCO
AL GND
AH 10000 MSL
DP 37:44:10 N 122:23:03 W
```

- `DP` is `deg:min:sec N/S deg:min:sec E/W`; convert to decimal.
- `AL`/`AH`: `GND`/`SFC` → 0; `FL180` → 18000; `10000 MSL` → 10000; `UNL` → choose a documented upper limit.
- Do not silently treat `AGL` as `MSL`; convert or flag it.
- Each `AC` block should become a closed `sectorline` (or a circle when the source provides one), then a `sector`.

**Licensing**: Navigraph/Aerosoft and many AIP-derived files are not freely redistributable. Generated sectors may be personal-use only. Do not publish raw data or derived files without permission.

## Normalization rules

1. Store source coordinates as decimal degrees; format with the builder.
2. Keep NDB in kHz, VOR in MHz, frequencies with three decimals.
3. Choose one runway designator style (leading zero or not) and use it in `[RUNWAY]`, `[SIDSSTARS]`, and scenarios.
4. Keep airport ICAO consistent across `[INFO]`, `[AIRPORT]`, `[RUNWAY]`, and procedures.
5. De-duplicate VOR/NDB/FIX/AIRPORT/position/sector names.
6. For route points that are not local, keep the external reference and document it; a self-contained package should define all points.
7. For magnetic variation/headings, use AIP values; `0` is acceptable only for a true-north demo. Verify the sign convention on the target version.

## Suggested pipeline

```text
fetch raw data
  → cache JSON/CSV + DATA_SOURCES.md
  → normalize to decimal degrees / units / runway strings
  → write spec JSON (templates/KSFO_DEMO.json as base)
  → run build_sector.py
  → run validate_sector.py --strict
  → inspect preview / EuroScope
  → package
```

The agent should not attempt to auto-generate an entire country's sector in one pass. Deliver one airport/terminal area, validate it, then extend. For a large sector, write a script that emits the spec or merges specs, but keep the final JSON/spec and generated files under version control.
