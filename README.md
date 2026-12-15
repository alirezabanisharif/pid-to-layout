# pid-to-layout

[![tests](https://github.com/alirezabanisharif/pid-to-layout/actions/workflows/tests.yml/badge.svg)](https://github.com/alirezabanisharif/pid-to-layout/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

**Open-source equipment layout (plot plan) for process plants, driven by the P&ID:** equipment, nozzles and line list in, an optimised plot plan out, as plain Python with text inputs that an engineer (or an AI agent) can write and review.

* places equipment close to what it connects to, then **optimises the weighted piping cost**,
* checks spacing rules (GAP.2.5.2 / CCPS / handbook values), clashes, access zones and tube-bundle pull areas,
* works on a plot size you give, an irregular outline, or the **site drawing (DXF)** with its existing buildings and roads, and tells you the **minimum plot** when the equipment does not fit,
* draws an A3 plot plan + elevation (SVG / PDF / PNG), a layered DXF and an interactive **3D equipment view** at true size and elevation,
* writes nozzle coordinates in plant coordinates for the piping design that follows.

![Methanol unit 400: optimised plot plan and elevation](skills/pid-to-layout/examples/output/methanol_unit_400_layout.png)

*Methanol synthesis unit (reformer, synthesis loop, refining): 16 items placed by the optimiser, 27 % lower weighted piping cost than the first-fit placement, spacing per GAP.2.5.2, zero rule violations. Input: [skills/pid-to-layout/examples/methanol_unit_400.yaml](skills/pid-to-layout/examples/methanol_unit_400.yaml).*

![Methanol unit 400 in the interactive 3D equipment view](docs/images/3d_view.png)

*The same layout in the 3D equipment view (`*_3d.html`, opens in any browser): reformer with stack, waste-heat boiler, pipe rack, column with the overhead condenser and reflux drum on a structure, converter, compressors on their skids, roads. Equipment at true size and elevation, with access zones, nozzles and connections.*

## Use it in Claude

The repo is also a **Claude plugin** with the skill `pid-to-layout`: describe the unit or attach the P&ID, and Claude writes the input, asks for the plot, colour and connection lines, runs the tool and hands over the drawings.

* **Claude (claude.ai / desktop):** download `pid-to-layout-plugin-<version>.zip` from the [latest release](https://github.com/alirezabanisharif/pid-to-layout/releases/latest) and upload it on the Plugins page with *Upload a plugin*. (Use that file, not GitHub's "Download ZIP" of the repo: GitHub puts everything in an extra folder, so the plugin manifest is not at the top of the archive.)
* **Claude Code:** `/plugin marketplace add alirezabanisharif/pid-to-layout`, then `/plugin install pid-to-layout@pid-to-layout`.

It works well together with the [P&ID generator](https://github.com/alirezabanisharif/claude-pid-generator) plugin: the P&ID's line list and nozzles become the layout input.

## Where it fits

```
P&ID ──► pid-to-layout ──► 3D pipe routing ──► isometrics (PCF)
         (this repo)       └──── separate project, in development ────┘
```

This repo covers the layout only. 3D pipe routing and isometrics are a separate project that reads this tool's `*_routing_input.json` ([docs/data-contract.md](skills/pid-to-layout/references/data-contract.md)), so each side can change without breaking the other.

## Quick start

Or install only the tool: `pip install pid2layout-<version>-py3-none-any.whl` from the [latest release](https://github.com/alirezabanisharif/pid-to-layout/releases/latest), or from source:

```bash
git clone https://github.com/alirezabanisharif/pid-to-layout.git
cd pid-to-layout
pip install -e .
pid2layout skills/pid-to-layout/examples/solvent_recovery_unit.yaml -o out/
pid2layout skills/pid-to-layout/examples/methanol_unit_400.yaml -o out/ --optimize      # optimised plot plan
```

Python 3.10 or newer; the only required package is PyYAML. For PDF and PNG output install `rsvg-convert` (librsvg: `apt install librsvg2-bin`, `brew install librsvg`, or the Windows build); without it you get SVG, DXF and everything else.

Run in a terminal, the tool asks three questions (plot, colour, connection lines); every answer can also be given on the command line or in the YAML, so scripts and AI agents run it without prompts.

### How the layout is optimised

1. **Fixed items** (pipe rack, fired heater, anything with `pos`) stay where you put them.
2. **First fit:** every other item is placed close to what it connects to, inside its `zone`.
3. **Optimisation** (`--optimize`): simulated annealing moves and swaps the free items to minimise
   **weighted piping cost = Σ length × size [in] × piping-class factor** (× 1.15 insulated),
   with the line size and class read from the line tag (`10"-P-40302-C1-H`).
4. **Hard rules** checked on every move:
   * plot limits and zones,
   * clashes and access / maintenance zones,
   * minimum spacing between groups (`spacing:`), e.g. 15 m from fired heaters, compressors 9 m from process equipment,
   * tube-bundle pull areas kept clear (`pull: E|W`) and within crane reach of a road,
   * nothing above a pump or compressor, so it can be lifted out; pumps and compressors within crane reach of a road (default 15 m, `rules: {crane_reach: ...}`),
   * stacking only for equipment `on_structure` (condenser over reflux drum),
   * `follow:` keeps spares and stacked items together (P-402B beside P-402A).

Spacing in the methanol example follows GAP.2.5.2 Table 2 (intra-unit spacing), with CCPS and handbook rules for exceptions, access and roads; every value and its source is in [docs/layout-rules-standards.md](skills/pid-to-layout/references/layout-rules-standards.md). They are preliminary-layout values: use your company or project spacing standard for final layout.

### The plot: a size, an outline or the site drawing

The tool first asks for the plot (when run in a terminal; otherwise it uses the plot in the YAML):

| answer | meaning |
|---|---|
| *(Enter)* | the plot in the input file; if it has none, the tool chooses one (see below) |
| `auto` | let the tool choose the plot |
| `86x62` | a rectangle, E x N in metres |
| `0,0 100,0 100,55 80,78 0,78` | an irregular plot: corner points in metres |
| `site.dxf` | the **site drawing**: the plot outline and what is already there are read from the DXF |

The same from the command line: `--plot 86x62`, `--plot auto`, `--plot "0,0 100,0 ..."` or `--site site.dxf [--site-layer PERCEEL] [--site-units mm]`.

**Site drawing (DXF).** Draw the site boundary as a closed polyline (or lines that close). The boundary is the closed outline on `--site-layer`, else on a layer named like SITE, PLOT, BOUNDARY, PERCEEL, GRENS or KADAST, else the largest closed outline. Closed outlines inside it on layers named like EXIST, BUILD, KEEP, ROAD, WEG, GEBOUW or OBST are **keep-out areas**: no equipment, access zone or tube-bundle pull area goes on them. Units come from the DXF header. Besides the usual outputs you get `*_layout_on_site.dxf`: the plan in the site drawing's own coordinates and units, ready to insert at 0,0 on that drawing.

**No plot size?** If the input has no plot and none is given, the tool finds the smallest rectangle in which everything fits with all rules met and adds 10 % room on each side (for example *"Plot chosen: 95 x 52 m (smallest that fits: 86 x 47 m, +10 % room on each side)"*). Add more for roads, laydown and future equipment if needed.

**Too small?** If the equipment does not fit, the tool says so and searches for the smallest rectangle in which everything fits with all rules met (same proportions, then each side trimmed), for example, for the methanol unit on 60 x 40 m: *"The smallest plot in which everything fits with all rules met is 83 x 53 m (4399 m2); the plot must be at least that."* In a terminal it offers to make the layout on that plot; otherwise it writes the answer to `*_check.md` and draws nothing. `--min-plot` reports the smallest plot even when the layout fits.

On a different plot, the YAML layout is scaled to it: fixed positions, zones, grid and rack length follow the plot, roads with `edge:` run along the new edge, and an item whose fixed position then does not fit is placed automatically (all listed in the report).

```bash
pid2layout skills/pid-to-layout/examples/methanol_unit_400.yaml -o out/ --site skills/pid-to-layout/examples/site/methanol_site.dxf --optimize
```

![Methanol unit 400 on an irregular site with an existing building and a road](skills/pid-to-layout/examples/output/on_site/methanol_unit_400_layout.png)

*The same unit on the sample site drawing [skills/pid-to-layout/examples/site/methanol_site.dxf](skills/pid-to-layout/examples/site/methanol_site.dxf): boundary from layer PERCEEL (Belgian Lambert coordinates, mm), existing building and road as keep-out areas.*

### Colour and connection lines

After the plot, two more questions:

1. **Colour?** Draw in the PFD colours (equipment fills by family, lines by service) or black-and-white. Default: black-and-white.
2. **Connection lines?** Show the straight nozzle-to-nozzle process connections on the plot plan, in the DXF and in the 3D view. Default: yes. Without them the plot plan shows equipment only; the line list stays in the report and in `*_routing_input.json`, and in the 3D view the lines can still be switched on.

To answer in advance (scripts, CI, AI agents): `--color yes|no`, `--lines yes|no`, or in the YAML:

```yaml
drawing: {color: true, lines: false}
```

### 3D equipment view

![Methanol unit 400 on the sample site in 3D, with the existing building and road as keep-out areas](docs/images/3d_view_site.png)

`*_3d.html` opens in any browser (three.js from a CDN): vessels, columns, exchangers, pumps, compressors, fired heater and pipe rack drawn at their real size and elevation (at grade, on skirt, on structure), nozzles, access zones, straight connection previews, keep-out areas from the site drawing, shadows, preset views (Iso, Plan, North, South, East, West), a two-click measuring tool (length and dE / dN / dEL), and click-for-data on equipment and nozzles.

### What it writes

| file | content |
|---|---|
| `*_layout.svg / .pdf / .png` | A3 sheet: plot plan, elevation looking North, grid, north arrow, scale bar, equipment list, legend, title block |
| `*_layout.dxf` | plan + elevation, layered (PLOT, EQUIPMENT, ACCESS, NOZZLE, CONNECTION, GRID, RACK, KEEPOUT), mm |
| `*_3d.html` | interactive 3D equipment view |
| `*_routing_input.json` | equipment footprints, nozzle coordinates + directions, rack tiers, line list → **input for pipe routing** |
| `*_nozzles.csv` | nozzle schedule in plant coordinates |
| `*_placed.yaml` | your input with auto-placed positions filled in |
| `*_check.md` | plot or site used, rule check (spacing, clashes, access zones, keep-out areas), estimated line lengths; or why the plot is too small and the minimum |
| `*_layout_on_site.dxf` | (with `--site`) the plan in the site drawing's own coordinates |

### Minimal input

```yaml
plot: {origin: [0, 0], size: [30, 20]}
equipment:
  - {tag: T-101, type: column, pos: [11, 15.5], D: 1.2, H: 15, base_el: 1.5,
     nozzles: [{id: N4, size: DN80, face: shell, angle: 180, elev: 0.2}]}
  - {tag: P-102A, type: pump, L: 1.4, W: 0.6, H: 0.8,          # no pos -> auto-placed
     zone: [2, 2, 28, 7.5],
     nozzles: [{id: S, size: DN80, face: W, elev: 0.3}]}
connections:
  - {line: 80-SL-115-A1, from: T-101.N4, to: P-102A.S}
```

Full reference: [layout-yaml.md](skills/pid-to-layout/references/layout-yaml.md). Output for pipe routing: [data-contract.md](skills/pid-to-layout/references/data-contract.md).

## Conventions

* Plant coordinates in metres: E (x), N (y), EL (z); equipment positions are centres.
* Vessel nozzle angles are measured **clockwise from Plant North**, as on vessel orientation drawings.
* Rectangular items rotate counter-clockwise; 0° = length along E-W.

## Scope and limits

This is a **preliminary design** tool. It does not replace a plant design system, a piping designer, pipe-stress analysis, or HAZOP and layout safety reviews (spacing standards, hazardous areas, fire-fighting access). Check outputs against your project standards. Nothing it produces is issued for construction.

Known limits:

* placement is a heuristic (first fit + simulated annealing): a good layout, not a proven optimum; the "minimum plot" is the smallest plot in which this tool can place everything, in whole metres;
* site drawings: DXF only (save DWG as DXF); arcs in the outline are taken as straight lines; a PDF or image of a site has no reliable scale and is not read;
* spacing values in the examples are guideline values; hazardous-area zoning, fire-water coverage, escape routes and wind studies are not modelled;
* the 3D view loads three.js from a CDN, so it needs an internet connection the first time.

## Contributing

Issues and pull requests are welcome, especially real-world layout examples (anonymised), new equipment types and spacing rule sets. See [CONTRIBUTING.md](CONTRIBUTING.md); changes per version are in [CHANGELOG.md](CHANGELOG.md).

## Citing

If you use pid-to-layout in a report or paper, please cite it (GitHub shows the citation from [CITATION.cff](CITATION.cff)).

## Licence

MIT © 2026 Alireza Banisharif
