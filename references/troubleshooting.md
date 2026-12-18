# Troubleshooting

First classify: **spec/build error**, **static validation error**, **EuroScope geometry**, or **EuroScope runtime logic**. Fix at the lowest layer that fails.

## Build errors (exit 2)

The builder prints `ERROR: ...`; it has not written (or has not completed) output.

| Error | Fix |
|---|---|
| `spec.info is required` / `spec.positions is required` / `spec.sectors is required` | Add the missing top-level object/array; see `spec-schema.md` |
| `duplicate ...` | Make names/identifiers unique; check all sectors/circles/sectorlines, positions, VOR/NDB/FIX/AIRPORT |
| `bad coordinate` / `coordinate out of range` | Use decimal degrees `[lat, lon]`, lat −90..90, lon −180..180 |
| `runway ... invalid designator` | Use `01`–`36` plus optional `L/R/C`; keep leading zeros consistent |
| `frequency is not numeric` / out of range | Use a positive number below 2000; VOR in MHz, NDB in kHz |
| `CENT... must be ...` / `center ...` | A circle center must exist in `vors`/`ndbs`/`fixes`/`airports`; or use `lat`/`lon` |
| `position ... prefix/suffix` missing | Add prefix and suffix; callsign is prefix+suffix |
| `route ... needs at least one point` | Add route points for every SID/STAR |
| `non-ASCII` | Remove Chinese/special characters from sector data; put them in README |
| `refusing to overwrite ...` | Use a new `--out` directory, or get user approval and pass `--force` |

## Static validation errors (exit 1)

The files exist but are not acceptable. Run:

```powershell
python scripts/validate_sector.py out/BASE/BASE.sct2 out/BASE/BASE.ese --strict
```

| Validator message | Meaning / fix |
|---|---|
| `[INFO] must have 9 data lines` | Missing/extra `[INFO]` line. Comments and `#define` are ignored; count only 9 data lines. Do not leave a blank line among them if you expect strict parsing. |
| `bad coordinate` | Wrong number of digits/separators, missing hemisphere, negative sign, or swap of lat/lon. Use the builder. |
| `... out of range` | Lat > 90, lon > 180, minutes/seconds > 59, or 90/180 with nonzero minutes/seconds |
| `[RUNWAY] needs 9 fields` | Missing airport ICAO or extra field; runway line is `end1 end2 hdg1 hdg2 lat1 lon1 lat2 lon2 airport` |
| `RUNWAY airport ... not in [AIRPORT]` | Add `[AIRPORT]` or fix ICAO typo |
| `[GEO] line needs 2 lat/lon pairs` | A GEO line is one segment (4 coordinate tokens); group name is extra text before the first coordinate |
| `OWNER identifier ... not in [POSITIONS]` | `OWNER` must use the 4th field identifier, not callsign/name |
| `BORDER references undefined line` | Add the sectorline/circle or fix the name |
| `a single-line BORDER must close` | Repeat the first `COORD` at the end, or use `closed: true` in the spec |
| `BORDER is not a simple closed ring` (warning) | Multi-line ring has endpoints that do not pair to degree 2, or pieces are disconnected. Fix shared vertices/order; `--strict` makes it fail. |
| `SECTOR ... lower ... must be below upper` | Swap/repair altitude limits; both in feet |
| `SID/STAR runway ... not in [RUNWAY]` (warning) | Runway designator mismatch; keep exact spelling including leading zeros |
| `SID/STAR route point ...` (warning) | Add the point to `[FIXES]`/`[VOR]`/`[NDB]`, or document it as external |
| `COPX needs 11 fields` | Field count/order is wrong; see `format-spec.md` |
| `non-ASCII bytes` | Save sector files as ASCII/ANSI; do not use Chinese in them |
| `UTF-8 BOM` | Re-save without BOM; the builder always writes ASCII/no BOM |

> The validator is a critical-invariant checker, not the EuroScope parser. A clean static check does not prove runtime behavior.

## EuroScope opens but nothing is visible

1. **Is the file loaded?** Check the `Message` tab for errors; confirm you loaded the correct `.sct2` with `Open SCT → Load Sector File…`.
2. **Is it just display settings?** Open `OTHER SETTINGS → Display Settings…` (or toolbar icon). **F7 is not display settings**; it switches radar layouts. Enable `Runways`, `GEO` group(s), `VOR`/`Fixes`, `Sectors`.
3. **Is the view centered?** Check `[INFO]` center/scale. A wrong center can make a valid sector look empty.
4. **Is it a sector-only display?** Sector circles/ownership need a connection and a matching `SECTOR`; offline they may not light up.
5. **Only labels show?** Default display may hide GEO/runways; this is normal.

## Frequency blank / position not recognized

- Login callsign must match `[POSITIONS]` prefix+suffix (e.g. `KSFO_TWR`).
- `OWNER` must use the identifier (4th field), not the callsign.
- `.ese` must share the base name and directory with `.sct2`.
- Check `Message` for `.ese` syntax errors.
- Confirm the position is actually in `[POSITIONS]` and the frequency is numeric.

## Sector boundary / ownership wrong

- `SECTOR` order: smaller/lower sectors must come before larger/higher. A large sector first will swallow the smaller one.
- `BORDER` ring must be closed; shared edges must use the same coordinates or line name.
- `OWNER` ids must exist in `[POSITIONS]`; fallback positions are listed after the primary.
- Altitude limits are feet, `lower < upper`; do not use `FL` strings.
- Online status matters: if only TWR is connected, an APP sector can still be owned by TWR only if TWR is in that sector's `OWNER` list.
- `[ARTCC]`/`[ARTCC HIGH]`/`[ARTCC LOW]` only draw lines; they do not own traffic.

## SID/STAR not matching

- Matching table is in **ESE** `[SIDSSTARS]`, not SCT `[SID]`/`[STAR]` diagrams.
- Runway designator exact; `01L` vs `1L` is a mismatch. Pick one and use it everywhere.
- All route points must exist in `[FIXES]`/`[VOR]`/`[NDB]`; route order should match the procedure.
- The flight plan route (`$FP`) must contain the procedure name or route points.
- Put longer/more specific routes before shorter ones; topmost matching line wins.
- Airport ICAO and runway must match the active airport/runway configuration.

## COPX not showing

- It is an `[AIRSPACE]` line, not a separate section.
- 11 fields: `type:dep:dep_rwy:fix:arr:arr_rwy:from:to:climb:descend:name`.
- `FROM`/`TO` are sector names; both sectors owned by the same controller bypasses the line.
- FIX/airport/runway must match the flight plan/route; `FIX=*` makes altitude display-only.
- More specific rules should be above wildcard rules.
- Verify the sector actually owns the traffic at the boundary.

## NDB shows 0.33

Frequency is in kHz; use `335.000`, not `0.335`. VOR uses MHz.

## Coordinates / shape distortion

- 14-character DMS; no negative sign; seconds < 60.
- Latitude/longitude order is consistent; `[AIRSPACE] COORD` uses a colon.
- `[INFO]` line 7 (NM per degree longitude) must be `60*cos(center latitude)`; wrong value squashes/stretches the map.
- If a polygon looks rotated or closed incorrectly, check first/last point and ring order.

## GEO / REGIONS / LABELS

- `[GEO]`: one segment per line; a multi-point polyline needs one line per segment. Color should be present for predictability; `[GEO]` does not fill.
- `[REGIONS]`: SCT2-style filled polygon; color first, first point, indented continuation; auto-closes. Some EuroScope versions accept it in `.sct`; this builder uses `.sct2`.
- `[LABELS]`: quoted ASCII text, coordinates, color; no quotes/semicolon inside text.
- Display settings group toggles may hide them.

## MSAW / RADAR2 / FREETEXT

- MSAW entries live inside `[AIRSPACE]`; `MSAW:name:altitude` + `COORD` ring.
- `[RADAR]` uses `RADAR2:name:lat:lon:...`; values are illustrative in templates, not real radar parameters.
- `[FREETEXT]` text must not contain `:`; use ASCII.

## Packaging / handoff

- Include `.sct2`, `.ese`, optional `.asr`, README, data-source/licence notes.
- Do not include raw licensed navdata or local absolute paths.
- Test in a clean folder; confirm `.ese` auto-loads.
- If EuroScope is unavailable, report `static validation passed; GUI/runtime unverified`—do not claim more.
