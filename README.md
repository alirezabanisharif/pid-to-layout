# pid-to-layout

**Open-source equipment layout (plot plan) for process plants, driven by the P&ID:** equipment, nozzles and line list in, an optimised plot plan out, as plain Python with text inputs that an engineer (or an AI agent) can write and review.

* places equipment close to what it connects to, then **optimises the weighted piping cost**,
* checks spacing rules (GAP.2.5.2 / CCPS / handbook values), clashes, access zones and tube-bundle pull areas,
* draws an A3 plot plan + elevation (SVG / PDF / PNG), a layered DXF and an interactive **3D equipment view** at true size and elevation,
* writes nozzle coordinates in plant coordinates for the piping design that follows.

![Methanol unit 400: optimised plot plan and elevation](examples/output/methanol_unit_400_layout.png)

*Methanol synthesis unit (reformer, synthesis loop, refining): 16 items placed by the optimiser, 27 % lower weighted piping cost than the first-fit placement, spacing per GAP.2.5.2, zero rule violations. Input: [examples/methanol_unit_400.yaml](examples/methanol_unit_400.yaml).*

## Where it fits

```
P&ID ──► pid-to-layout ──► 3D pipe routing ──► isometrics (PCF)
         (this repo)       └──── separate project, in development ────┘
```

This repo covers the layout only. 3D pipe routing and isometrics are a separate project that reads this tool's `*_routing_input.json` ([docs/data-contract.md](docs/data-contract.md)), so each side can change without breaking the other.

## Quick start

```bash
git clone https://github.com/alirezabanisharif/pid-to-layout.git
cd pid-to-layout
pip install -e .
pid2layout examples/scrubber_unit.yaml -o out/
pid2layout examples/methanol_unit_400.yaml -o out/ --optimize      # optimised plot plan
```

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
   * tube-bundle pull areas kept clear (`pull: E|W`),
   * stacking only for equipment `on_structure` (condenser over reflux drum),
   * `follow:` keeps spares and stacked items together (P-402B beside P-402A).

Spacing in the methanol example follows GAP.2.5.2 Table 2 (intra-unit spacing), with CCPS and handbook rules for exceptions, access and roads; every value and its source is in [docs/layout-rules-standards.md](docs/layout-rules-standards.md). They are preliminary-layout values: use your company or project spacing standard for final layout.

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

**Too small?** If the equipment does not fit, the tool says so and searches for the smallest rectangle in which everything fits with all rules met (same proportions, then each side trimmed), for example *"The smallest plot in which everything fits with all rules met is 83 x 53 m; the plot must be at least that."* In a terminal it offers to make the layout on that plot; otherwise it writes the answer to `*_check.md` and draws nothing. `--min-plot` reports the smallest plot even when the layout fits.

On a different plot, the YAML layout is scaled to it: fixed positions, zones, grid and rack length follow the plot, roads with `edge:` run along the new edge, and an item whose fixed position then does not fit is placed automatically (all listed in the report).

```bash
pid2layout examples/methanol_unit_400.yaml -o out/ --site examples/site/methanol_site.dxf --optimize
```

![Methanol unit 400 on an irregular site with an existing building and a road](examples/output/on_site/methanol_unit_400_layout.png)

*The same unit on the sample site drawing [examples/site/methanol_site.dxf](examples/site/methanol_site.dxf): boundary from layer PERCEEL (Belgian Lambert coordinates, mm), existing building and road as keep-out areas.*

### Colour and connection lines: colour and connection lines

Then it asks two more questions:

1. **Colour?** Draw in the PFD colours (equipment fills by family, lines by service) or black-and-white. Default: black-and-white.
2. **Connection lines?** Show the straight nozzle-to-nozzle process connections on the plot plan, in the DXF and in the 3D view. Default: yes. Without them the plot plan shows equipment only; the line list stays in the report and in `*_routing_input.json`, and in the 3D view the lines can still be switched on.

To answer in advance (scripts, CI, AI agents): `--color yes|no`, `--lines yes|no`, or in the YAML:

```yaml
drawing: {color: true, lines: false}
```

PDF/PNG output uses `rsvg-convert` (librsvg) if it is installed; the SVG, DXF and everything else need only Python and PyYAML.

### 3D equipment view

`*_3d.html` opens in any browser (three.js from a CDN): vessels, columns, exchangers, pumps, compressors, fired heater and pipe rack drawn at their real size and elevation (at grade, on skirt, on structure), nozzles, access zones, straight connection previews, shadows, preset views (Iso, Plan, North, South, East, West), a two-click measuring tool (length and dE / dN / dEL), and click-for-data on equipment and nozzles.

### What it writes

| file | content |
|---|---|
| `*_layout.svg / .pdf / .png` | A3 sheet: plot plan, elevation looking North, grid, north arrow, scale bar, equipment list, legend, title block |
| `*_layout.dxf` | plan + elevation, layered (EQUIPMENT, ACCESS, NOZZLE, CONNECTION, GRID, RACK), mm |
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
  - {tag: T-101, type: scrubber, pos: [11, 15.5], D: 2.2, H: 10.5,
     nozzles: [{id: N4, size: DN150, face: shell, angle: 180, elev: 0.4}]}
  - {tag: P-101A, type: pump, L: 1.6, W: 0.6, H: 0.9,          # no pos -> auto-placed
     zone: [2, 2, 28, 7.5],
     nozzles: [{id: S, size: DN150, face: W, elev: 0.35}]}
connections:
  - {line: 150-SC-101, from: T-101.N4, to: P-101A.S}
```

Full reference: [docs/layout-yaml.md](docs/layout-yaml.md). Output for pipe routing: [docs/data-contract.md](docs/data-contract.md).

## Conventions

* Plant coordinates in metres: E (x), N (y), EL (z); equipment positions are centres.
* Vessel nozzle angles are measured **clockwise from Plant North**, as on vessel orientation drawings.
* Rectangular items rotate counter-clockwise; 0° = length along E-W.

## Scope and limits

This is a **preliminary design** tool. It does not replace a plant design system, a piping designer, pipe-stress analysis, or HAZOP and layout safety reviews (spacing standards, hazardous areas, fire-fighting access). Check outputs against your project standards. Nothing it produces is issued for construction.

## Contributing

Issues and pull requests are welcome, especially real-world layout examples (anonymised), new equipment types and spacing rule sets. Run `pytest` before opening a PR.

## Licence

MIT © 2026 Alireza Banisharif
