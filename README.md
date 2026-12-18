# EuroScope Sector Builder

[![selftest](https://github.com/yuanshen-123-ui/euroscope-sector-builder/actions/workflows/selftest.yml/badge.svg)](https://github.com/yuanshen-123-ui/euroscope-sector-builder/actions/workflows/selftest.yml)

An AI-ready skill package for creating, validating, and packaging **EuroScope** sector files:
`.sct2` / `.sct` (static geometry) + `.ese` (positions, ownership, SID/STAR, COPX).

The package is built for handoff: give the repository (or its zip) to another AI, and tell it to start with [`SKILL.md`](SKILL.md). The agent writes a JSON spec, runs the deterministic builder, and passes the static validator.

> **Not for real-world navigation or dispatch.** Demo data is teaching data, not current AIP data.

## Quick start

Requirements:

- Python 3.10+ (standard library only; no `pip install` needed)
- Optional: Windows + EuroScope 3.2.x for GUI/runtime verification

```powershell
git clone https://github.com/yuanshen-123-ui/euroscope-sector-builder.git
cd euroscope-sector-builder

# 1) verify the package itself
python scripts/selftest.py

# 2) build the minimal demo
python scripts/build_sector.py templates/KSFO_DEMO.json --out out/KSFO_DEMO

# 3) strict static validation
python scripts/validate_sector.py out/KSFO_DEMO/KSFO_DEMO.sct2 out/KSFO_DEMO/KSFO_DEMO.ese --strict
```

Expected:

```text
PASS KSFO_DEMO.json
PASS KSFO_TWO_SECTOR.json
PASS KSFO_FEATURES.json
OK: all templates build and validate

Wrote: out\KSFO_DEMO\KSFO_DEMO.sct2
Wrote: out\KSFO_DEMO\KSFO_DEMO.ese
Wrote: out\KSFO_DEMO\README.md
OK: 0 errors, 0 warnings
```

For `.sct2`, open it in EuroScope; the matching `.ese` loads automatically. Use `OTHER SETTINGS → Display Settings…` to turn on runways, GEO groups, and sector lines. **F7 is not Display Settings**; it switches radar layouts.

## Repository layout

```text
.
├─ SKILL.md                     # agent entry: workflow, hard rules, commands, stop conditions
├─ README.md                    # this file
├─ manifest.json                # package metadata
├─ NOTICE.md                    # demo-data/licence notice
├─ LICENSE                      # MIT (code/docs)
├─ scripts/
│  ├─ build_sector.py           # JSON spec -> .sct2 + .ese
│  ├─ validate_sector.py        # critical-invariant static validator
│  └─ selftest.py               # builds + strict-validates every template
├─ templates/
│  ├─ KSFO_DEMO.json            # one airport + TWR circle
│  ├─ KSFO_TWO_SECTOR.json      # TWR + APP + ownership fallback
│  ├─ KSFO_FEATURES.json        # regions/labels/SID/STAR/COPX/MSAW/RADAR2/FREETEXT
│  └─ README_TEMPLATE.md        # README when spec has no metadata
├─ references/
│  ├─ spec-schema.md            # every JSON field/default
│  ├─ format-spec.md            # SCT2/ESE format cheat sheet
│  ├─ data-pipeline.md          # OSM / OurAirports / X-Plane / OpenAir -> spec
│  ├─ troubleshooting.md        # build/static/GUI/runtime failures
│  └─ full-guide.md             # long-form reference
├─ examples/
│  ├─ KSFO_DEMO/                # generated, validated demo
│  ├─ KSFO_TWO_SECTOR/
│  └─ KSFO_FEATURES/
└─ .github/workflows/selftest.yml
```

## Use it with another AI

Give the receiving agent the **whole repository** (or its zip), not just `SKILL.md`, because the scripts, templates, and references live beside it. Then use a handoff prompt like:

```text
Read euroscope-sector-builder/SKILL.md first.
Create a EuroScope sector package for <airport>.
Use templates/KSFO_DEMO.json as the spec shape, fill only data you can source or the user provides,
run scripts/build_sector.py, then scripts/validate_sector.py --strict.
Do not invent AIP coordinates/frequencies/procedures.
If EuroScope or a simulator is unavailable, stop at static validation and mark GUI/runtime checks as unverified.
```

The agent workflow in [`SKILL.md`](SKILL.md):

1. Confirm scope, positions, sectors, bounds, runway data, and data licence.
2. Copy a template to a working JSON spec; fill decimal coordinates and references.
3. Build with `scripts/build_sector.py`.
4. Validate with `scripts/validate_sector.py --strict`.
5. Open the `.sct2` in EuroScope; enable display layers; check geometry.
6. Connect to a simulator/FSD; check frequency, ownership, SID/STAR, COPX.
7. Package with README/DATA_SOURCES and report what was actually verified.

## JSON spec

Coordinates are **decimal degrees**; the builder converts them to 14-character EuroScope DMS. South/west are negative.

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

Built-in support: `[INFO]`, `[VOR]`, `[NDB]`, `[FIXES]`, `[AIRPORT]`, `[RUNWAY]`, `[GEO]`,
`[REGIONS]`, `[LABELS]`, `[POSITIONS]`, `CIRCLE_SECTORLINE`, `SECTORLINE`, `SECTOR`, `OWNER`,
`ALTOWNER`, `BORDER`, `ACTIVE`, `DEPAPT`, `ARRAPT`, `COPX`/`FIR_COPX`, `MSAW`, `[SIDSSTARS]`,
`[RADAR]` (`RADAR2`), `[FREETEXT]`.

Not generated: SCT `[SID]`/`[STAR]` map diagrams, `[ARTCC]`/airways, `[GROUND]` taxi networks,
and `.sct` conversion. See [`references/full-guide.md`](references/full-guide.md).

Full field reference: [`references/spec-schema.md`](references/spec-schema.md).

## CLI

```text
python scripts/build_sector.py SPEC.json --out DIR
    [--force] [--no-validate] [--report FILE]

python scripts/validate_sector.py SCT ESE [--strict]
```

- `--out` is required; sector files are written only under it.
- `--force` overwrites existing output. Do not use it without consent.
- `--no-validate` is only for intermediate builds; validate before delivery.
- `--report` writes counts, warnings, and validation output as JSON.
- Builder exit codes: `0` success, `1` generated files failed validation, `2` spec/error.
- `--strict` turns warnings into errors; use it for self-contained packages.
- For intentional cross-package references, run without `--strict`, read every warning, and document it.

## What the validator checks

`validate_sector.py` is a critical-invariant checker, not a full EuroScope parser:

- ASCII/no BOM, section names, `[INFO]` exactly 9 data lines;
- 14-character DMS coordinates, ranges, no `60.000` seconds;
- `[VOR]`/`[NDB]`/`[FIXES]`/`[AIRPORT]`/`[RUNWAY]` field counts and references;
- duplicate VOR/NDB/FIX/AIRPORT/position/sector/circle/sectorline names;
- `[GEO]` line geometry;
- `[POSITIONS]` field count and identifier uniqueness;
- `OWNER` identifiers, `BORDER` references, sector altitude ranges, ring closure;
- SID/STAR airport/runway/route-point references;
- COPX 11-field count;
- `[FREETEXT]` coordinates.

It cannot prove that EuroScope will load the files or that ownership/SID/COPX behavior is correct. Use the GUI/simulator steps in `SKILL.md` for that.

## Data and licensing

- `examples/` and `templates/` use **teaching/demo data**; do not use them operationally.
- The builder fetches no data. For real sectors, use AIP or an approved dataset; see [`references/data-pipeline.md`](references/data-pipeline.md).
- Do not redistribute Navigraph/Aerosoft data or AIP-derived files without permission. OSM requires ODbL attribution.
- `LICENSE` covers this repository's code/documentation; see [`NOTICE.md`](NOTICE.md) for demo-data and third-party caveats.

## Verification

- `python scripts/selftest.py` builds all three templates and strict-validates them.
- The minimal demo was opened in EuroScope 3.2.11.0 and showed the `SFO` label; runway/GEO/sector layers require display settings and, for ownership, a connection.
- The optional feature demo is static-validated; GUI/runtime checks must be done in the target environment.
- If EuroScope is unavailable, the agent must report `static validation passed; GUI/runtime unverified`.

## References

- EuroScope ESE Files Description: <https://www.euroscope.hu/wp/ese-files-description/>
- EuroScope User's Manual: <https://www.euroscope.hu/documents/EuroScopeUsersManual.3.2.14.0.pdf>
- EuroScope Quick Start: <https://www.euroscope.hu/wp/quick-start/>
- VRC Appendix F/G: <https://vrc.rosscarlson.dev/docs/appendix_f.shtml> / <https://vrc.rosscarlson.dev/docs/appendix_g.shtml>
- VATSIM-UK sector file wiki: <https://github.com/VATSIM-UK/UK-Sector-File/wiki>
- OurAirports data: <https://davidmegginson.github.io/ourairports-data/>
- X-Plane navdata: <https://developer.x-plane.com/article/navdata-in-x-plane-11/>

## License

MIT for the code and documentation in this repository, unless a file says otherwise. Demo data and third-party data remain subject to their own notices; see [`NOTICE.md`](NOTICE.md).
