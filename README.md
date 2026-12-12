# pid-to-layout

**Open-source equipment layout (plot plan) for process plants, driven by the P&ID:** equipment, nozzles and line list in, an optimised plot plan out, as plain Python with text inputs that an engineer (or an AI agent) can write and review.

* places equipment close to what it connects to, then **optimises the weighted piping cost**,
* checks spacing rules (GAP.2.5.2 / CCPS / handbook values), clashes, access zones and tube-bundle pull areas,
* draws an A3 plot plan + elevation (SVG / PDF / PNG), a layered DXF and an interactive **3D equipment view** at true size and elevation,
* writes nozzle coordinates in plant coordinates for the piping design that follows.

![Methanol unit 400: optimised plot plan and elevation](examples/output/methanol_unit_400_layout.png)

*Methanol synthesis unit (reformer, synthesis loop, refining): 16 items placed by the optimiser, 22 % lower weighted piping cost than the first-fit placement, spacing per GAP.2.5.2, zero rule violations. Input: [examples/methanol_unit_400.yaml](examples/methanol_unit_400.yaml).*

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

### Two questions before drawing: colour and connection lines

When run in a terminal, the tool asks two questions:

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
| `*_check.md` | rule check: spacing, clashes, access-zone violations, blocked nozzles, estimated line lengths |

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
