---
name: euroscope-sector-builder
description: Use when creating, modifying, validating, or packaging EuroScope sector files (.sct2/.sct and .ese) for VATSIM/ATC simulation. Covers coordinates, navaids, airports/runways, GEO, ownership, sector boundaries, SID/STAR, COPX, and verification. Prefer the bundled JSON builder for deterministic, validated output; never invent AIP data.
---

# EuroScope Sector Builder

Build a loadable EuroScope sector package from a structured JSON spec. The bundled scripts handle DMS formatting, section field counts, ASCII encoding, ownership/border references, SID/STAR matching tables, and static validation. Use the builder instead of hand-writing hundreds of lines of SCT/ESE.

**Skill root**: the directory containing this `SKILL.md`. Run commands from this directory, or prefix paths with its absolute path. In the examples below, replace `$SKILL_DIR` with that path.

## Use when

- The user asks to create, edit, validate, debug, or package a EuroScope sector / `.sct` / `.sct2` / `.ese`.
- The user provides AIP/CSV/OSM/navdata and wants a sector, or asks for a minimal working example.
- The user reports "it loads but nothing shows", "SECTOR not active", "SID not matching", "frequency blank", "BORDER not closing", or "`.ese` ignored".

Do **not** use it for real-world dispatch/navigation, or to produce certified AIRAC data. This is for simulation.

## Quick start

```powershell
# from the skill root; create a new output directory (no overwrite)
python scripts/build_sector.py templates/KSFO_DEMO.json --out out/KSFO_DEMO

# strict static check (builder already runs the non-strict validator)
python scripts/validate_sector.py out/KSFO_DEMO/KSFO_DEMO.sct2 out/KSFO_DEMO/KSFO_DEMO.ese --strict
```

Expected:

```text
Wrote: .../KSFO_DEMO.sct2
Wrote: .../KSFO_DEMO.ese
OK: 0 errors, 0 warnings
```

Package smoke test (all templates + strict validation):

```powershell
python scripts/selftest.py
```

The builder refuses to overwrite existing output unless `--force` is passed. Do not use `--force` without the user's consent. To test the generated files, open the `.sct2` in EuroScope (the `.ese` auto-loads); see "Verification".

## Required inputs and missing-data policy

Before generating a real sector, establish:

1. Scope: airport/terminal/ACC, boundary and altitude limits.
2. At least one position: callsign, frequency, identifier, prefix, suffix.
3. At least one sector: lower/upper altitude, owner identifiers, border name.
4. Geometry: runways (both ends), airport, center, navaids/fixes actually used.
5. For procedures: SID/STAR names, runway, and route points; for COPX: FIX/airport, FROM/TO sector, climb/descend.
6. Source/licence: AIP or approved dataset, AIRAC/version, redistribution constraints.

If data is missing:

- **Do not guess** real coordinates, frequencies, runway designators, magnetic variation, or procedure routes.
- If the user only wants a format demo, use `templates/KSFO_DEMO.json` and label the result `DEMO`; it is not current AIP data.
- Ask a short, specific question (e.g. "请给 KSFO 的 TWR/APP 席位频率、扇区上下限和跑道号；或者确认可以使用教程里的演示数据").
- If network/tools are available and the user authorizes public data, use `references/data-pipeline.md`; record URLs, AIRAC, and licences in `README.md`/`DATA_SOURCES.md`.
- If the user supplies data, use it as authority. Never silently substitute tutorial/demo values.

## Non-negotiable rules

1. `.sct2` and `.ese` **must share the same base name** and be in the same folder; the `.ese` auto-loads only with the matching main file. `.sct` also loads, but this builder emits `.sct2`.
2. Sector files are **ASCII/ANSI, no BOM**. Chinese text belongs in `README.md`, not in `.sct2`/`.ese`.
3. `[INFO]` has exactly **9 data lines**; coordinates are 14-character `Nddd.mm.ss.sss` / `Eddd.mm.ss.sss`; seconds must never render as `60.000`.
4. `OWNER` uses the **4th field identifier** of `[POSITIONS]`, not the callsign or position name. Callsign matching uses prefix+suffix.
5. `[RUNWAY]` has **9 fields**, with airport ICAO last. Keep leading zeros; `[RUNWAY]` and `[SIDSSTARS]` must use the exact same runway string.
6. `[AIRSPACE]` `SECTOR` order is ownership priority: **small/low sectors first**, large/high after. `BORDER` must form a closed ring from defined sectorlines/circles.
7. `[GEO]` lines are **segments** (2 lat/lon pairs). Closed outline = repeat first point. Filled polygons use `[REGIONS]`; labels use `[LABELS]`.
8. `MSAW:` entries live inside `[AIRSPACE]`; there is no standalone `[MSAW]` section.
9. `[SIDSSTARS]` belongs in `.ese`; SCT `[SID]`/`[STAR]` are map diagrams, not matching tables.
10. The builder only emits `.sct2`. If the user explicitly needs `.sct`, rename and verify that your target version accepts any `[REGIONS]`/`[LABELS]` you use; otherwise remove them.
11. **Validate before delivery.** If EuroScope GUI is unavailable, do not claim "tested in EuroScope"; say "static validation passed; GUI verification pending".
12. Do not overwrite user files. Use a new `--out` directory. Only use `--force` on explicit approval.
13. Do not redistribute Navigraph/Aerosoft or other licensed data unless the licence allows it.
14. Builder output is deterministic; prefer editing the **spec** and rebuilding over patching generated files. If you hand-edit, re-run the validator.

## Workflow

### Step 1 — Pick the smallest template that fits

| Template | Use |
|---|---|
| `templates/KSFO_DEMO.json` | One airport + one 5 NM TWR circle; format demo |
| `templates/KSFO_TWO_SECTOR.json` | TWR 0–3000/5 NM + APP 0–10000/30 NM; ownership fallback demo |
| `templates/KSFO_FEATURES.json` | Optional sections: regions, labels, SID/STAR, COPX, MSAW, RADAR2, FREETEXT; format demo |

Copy the template to a working file, change `base_name`, `info`, `positions`, `sectors`, and geometry. Keep demo data labeled as demo unless replaced with real data.

### Step 2 — Fill the JSON spec

- Coordinates are **decimal degrees** `[lat, lon]` (south/west negative); the builder converts to DMS. Do not pre-format DMS strings in the spec.
- Use `references/spec-schema.md` for every field and default. The templates are complete valid examples.
- Minimum shape:

```json
{
  "base_name": "MY_SECTOR",
  "info": {
    "name": "MY SECTOR",
    "code": "MY_SECTOR",
    "airport": "XXXX",
    "center": [37.6198, -122.3748]
  },
  "positions": [
    {
      "name": "XXXX_TWR",
      "radio": "XXXX Tower",
      "freq": 118.1,
      "id": "XXXX_TWR",
      "prefix": "XXXX",
      "suffix": "TWR",
      "acode_start": "7101",
      "acode_end": "7177"
    }
  ],
  "sectors": [
    {
      "name": "XXXX_TWR",
      "lower": 0,
      "upper": 3000,
      "owners": ["XXXX_TWR"],
      "borders": ["XXXX_TWR_B"]
    }
  ],
  "circles": [
    {"name": "XXXX_TWR_B", "center": "XXXX", "radius": 5}
  ]
}
```

- `circles[].center` must resolve to an existing VOR/NDB/FIX/AIRPORT; add that object to the spec too.
- For a polygon border, add a `sectorlines` entry with `points` and `closed: true`; keep shared edges identical between adjacent sectors.
- For SID/STAR, every route point should be in `fixes`/`vors`/`ndbs` for a self-contained package. Cross-package references are allowed but will produce warnings; document them.
- For frequencies, `freq` may be a number (`120.5`) or string (`"120.500"`); the builder writes three decimals.

### Step 3 — Build

```powershell
python scripts/build_sector.py work/MY_SECTOR.json --out out/MY_SECTOR
```

Outputs:

- `out/MY_SECTOR/MY_SECTOR.sct2`
- `out/MY_SECTOR/MY_SECTOR.ese`
- `out/MY_SECTOR/README.md` if `metadata` is present
- optional `build_report.json` via `--report out/MY_SECTOR/report.json`

The builder checks duplicate names and basic references, writes ASCII/no-BOM, then runs `validate_sector.py`. Exit codes: `0` success; `1` generated files failed validation; `2` spec/JSON/schema error. Fix errors at the spec level, not by hand-editing generated output.

### Step 4 — Validate statically

```powershell
python scripts/validate_sector.py out/MY_SECTOR/MY_SECTOR.sct2 out/MY_SECTOR/MY_SECTOR.ese --strict
```

- `--strict` promotes warnings to errors. Use it for a self-contained deliverable.
- If the package intentionally references external airports/points, run without `--strict`, read every warning, and record why it is acceptable. Do not silently ignore warnings.
- The validator checks: BOM/non-ASCII, `[INFO]` 9 lines, coordinates, field counts, duplicate names, OWNER/BORDER references, single-line closure, sector altitude order, SID/STAR runway/fix references, COPX field count, FREETEXT coordinates.
- Read the generated files back and inspect the actual output (not just the exit code). Confirm `[INFO]` 9 lines, section order, and that no placeholder data was accidentally used as real.

### Step 5 — EuroScope geometry check (if GUI available)

1. Start EuroScope 3.2.x.
2. `Open SCT → Load Sector File…` and select the `.sct2`; do not open `.ese` separately.
3. `OTHER SETTINGS → Display Settings…` (or the display-settings toolbar icon). **Do not use F7**: F7 switches radar layouts, not display settings.
4. Enable `Runways`, your `GEO` group(s), `VOR`/`Fixes`, and `Sector lines`/`Sectors` as needed. The default screen may show only a few labels; that is not a load failure.
5. Check `Message` for load errors; verify the runway, airport, VOR/FIX, and sectorlines are in the right place.
6. Save the radar layout as `BASE.asr` via the `Open SCT` menu; include it in the package if useful.

If EuroScope GUI is not available, state: "Static validation passed; EuroScope GUI/connection verification not performed." Do not fabricate screenshots or test results.

### Step 6 — EuroScope logic check (if simulator/FSD available)

1. `CONNECT` → callsign matching the position's prefix+suffix (e.g. `KSFO_TWR`) → `Start simulator session` or local FSD/private server.
2. Confirm the frequency bar shows the configured frequency.
3. Load a scenario; confirm:
   - targets inside 5 NM/3000 ft are owned by TWR;
   - targets inside 30 NM/10000 ft are owned by APP;
   - when only TWR is online, outer APP airspace falls back to TWR per `OWNER`;
   - SID/STAR matches when the flight plan contains the procedure/route;
   - COPX appears for the configured FIX/airport/FROM-TO.
4. Scenario smoke test (adapt callsign/altitude/procedure to the package):

```text
PSEUDOPILOT:ALL
@N:CCA1234:1154:1:N037.37.00.000:W122.22.00.000:2000:0:0:0:0
$FPCCA1234:*A:I:B738:280:KSFO:0000:0000:29000:KLAX:00:00:0:0::/v/:CIITY3
```

5. If no simulator/FSD is available, record "logic/ownership not runtime-verified"; do not claim ownership or SID matching works.

### Step 7 — Package

- Include: `BASE.sct2`, `BASE.ese`, optional `BASE.asr`, `README.md`, `DATA_SOURCES.md` (if external data), `LICENSE.txt`/licence note. If the spec has no `metadata`, start `README.md` from `templates/README_TEMPLATE.md`.
- Do not include `raw/`, `.venv/`, temporary caches, or downloaded licensed navdata unless the licence allows it.
- Test from a clean folder: open the `.sct2` and confirm the `.ese` loads with it.
- Zip as `BASE_vX.Y.Z.zip`; keep source spec alongside for reproducibility.

### Step 8 — Report

Report to the user:

- files written and absolute/relative paths;
- spec and template used;
- `build_sector.py` / `validate_sector.py` commands and results;
- warnings and how each was handled;
- EuroScope GUI/connection verification status (or why unavailable);
- data sources, AIRAC, licence, and any demo placeholders.

## Command contract

```text
python scripts/build_sector.py SPEC.json --out DIR
    [--force] [--no-validate] [--report FILE]

python scripts/validate_sector.py SCT ESE [--strict]
```

- `--out` is required; the builder never writes sector files outside it.
- `--force`: overwrite `BASE.sct2`, `BASE.ese`, `README.md` in `--out`. Requires user consent.
- `--no-validate`: only for intermediate builds; run `validate_sector.py` before delivery.
- `--report`: write JSON counts/warnings/validation result. Useful for an agent handoff.
- Exit `1` from validation means files were written but are not acceptable; fix the spec or report the failure honestly.

## Builder support matrix

Generated by `build_sector.py`:

| Area | Supported |
|---|---|
| Static | `[INFO]`, `[VOR]`, `[NDB]`, `[FIXES]`, `[AIRPORT]`, `[RUNWAY]`, `[GEO]`, `[REGIONS]`, `[LABELS]` |
| Positions | all 11 fields + optional visibility centers |
| Airspace | `CIRCLE_SECTORLINE`, `SECTORLINE` (with `DISPLAY`), `SECTOR`, `OWNER`, `ALTOWNER`, `BORDER`, `ACTIVE`, `DEPAPT`, `ARRAPT`, `COPX`/`FIR_COPX`, `MSAW` |
| Procedures | `[SIDSSTARS]` SID/STAR with route points |
| Optional | `[RADAR]` (`RADAR2`), `[FREETEXT]`, `README.md` from `metadata` |

Not generated; hand-author or use the full guide:

- SCT `[SID]`/`[STAR]` map diagrams, `[ARTCC]`/`[ARTCC HIGH]`/`[ARTCC LOW]`, `[LOW AIRWAY]`/`[HIGH AIRWAY]`;
- `[GROUND]` taxi network (`EXIT`/`TAXI`);
- complex dynamic ownership rules beyond `ALTOWNER`/`ACTIVE`/`DEPAPT`/`ARRAPT`;
- `.sct` conversion (builder emits `.sct2`).

If a required feature is not in the builder, decide: (a) hand-edit generated output and re-run validator, or (b) extend the builder. Do not fake support silently.

## Reference map

| Read this | When |
|---|---|
| `references/spec-schema.md` | You need exact JSON fields/defaults, or are adapting a new airport |
| `references/format-spec.md` | You need raw SCT/ESE field semantics, coordinate rules, section delimiters |
| `references/data-pipeline.md` | You must fetch/normalize OSM, OurAirports, X-Plane navdata, or OpenAir |
| `references/troubleshooting.md` | Builder/validator failed, or EuroScope shows nothing / wrong ownership / SID mismatch |
| `references/full-guide.md` | You need the long-form rationale, design tradeoffs, or advanced/complete reference |
| `templates/*.json` | Starting point for a spec |
| `templates/README_TEMPLATE.md` | README when `metadata` is absent |
| `examples/*` | Generated, validated outputs to compare against |

## Verification limits

- Static validation is not a full EuroScope parser. It cannot prove a sector loads or owns traffic.
- GUI/connection checks require a Windows desktop with EuroScope (and, for logic, a simulator/FSD). If unavailable, deliver only what you actually verified.
- `[INFO]` magnetic variation/scale behavior and some optional sections can vary by EuroScope version; test on the target version.
- Demo data in `templates/` is not current AIRAC data. Never present it as real.

## Definition of Done

- [ ] Spec is reusable and stored outside generated output.
- [ ] `BASE.sct2` + `BASE.ese` share the base name; both are ASCII, no BOM.
- [ ] `validate_sector.py --strict` returns 0 errors for a self-contained package (or documented external-reference warnings).
- [ ] `[INFO]` 9 lines; `[RUNWAY]` 9 fields; `OWNER` uses identifier; `BORDER` closed; small sectors first.
- [ ] `README.md`/`DATA_SOURCES.md` records version, AIRAC, sources, licence, known limits.
- [ ] EuroScope geometry check done, or explicitly marked unverified.
- [ ] Ownership/SID/COPX runtime checks done where possible, or explicitly marked unverified.
- [ ] No fabricated AIP values or unlicensed data in the deliverable.
