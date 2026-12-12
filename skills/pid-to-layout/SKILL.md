---
name: pid-to-layout
description: "Make an equipment layout (plot plan) for a process unit from its P&ID, PFD or equipment and line list: places the equipment, optimises the weighted piping cost, checks spacing rules (GAP.2.5.2 / CCPS / handbook values), clashes, access zones and tube-bundle pull areas, and draws an A3 plot plan with elevation (SVG/PDF/PNG), a layered DXF and an interactive 3D equipment view. Works on a plot size, an irregular plot outline or a site drawing (DXF) with existing buildings and roads; says what the minimum plot is when the equipment does not fit, and chooses a plot itself when none is given. Use when the user asks for a plot plan, equipment layout, unit layout, equipment arrangement, plant layout or spacing check, or wants equipment placed on a site. Not for P&IDs or PFDs themselves (use the pid-generator / pfd-generator skills) and not for 3D pipe routing or isometrics. Preliminary design: it does not replace layout safety reviews, hazardous-area classification or a piping designer."
---

# P&ID to layout (plot plan)

The code is the `pid2layout` package in `scripts/`. Run it with the skill folder's `scripts`
on the Python path (`<skill>` = this skill's base directory):

```bash
PYTHONPATH=<skill>/scripts python3 -m pid2layout unit.yaml -o out --optimize \
    --plot 86x62 --color yes --lines yes
```

Needs Python 3.10+ and PyYAML; `rsvg-convert` (librsvg) for the PDF and PNG. Check with
`python3 -c "import yaml"` and `which rsvg-convert`; without librsvg say that only SVG, DXF and
the 3D page come out.

## Workflow

1. **Collect the input.** From the P&ID set (a `*_model.json` of the pid-generator skill, the
   P&ID PDF, or the user's equipment list and line list) take: every item of equipment with its
   type and size, the nozzles each line connects to, and the line tags
   (`size-commodity-seq-class-insul`, e.g. `10"-P-40302-C1-H`; size and class drive the piping cost).
   Ask for what is missing and matters (sizes of the large items, which items stand on a
   structure, which exchangers have a removable bundle); assume the rest and list the assumptions.
2. **Write the YAML** (`references/layout-yaml.md`; start from `examples/solvent_recovery_unit.yaml`, small,
   or `examples/methanol_unit_400.yaml`, a full unit with GAP spacing, rack, roads, structure).
   * Leave `pos` out to let the tool place an item; fix only what the user fixed (rack, heater, roads).
   * `spacing:` rules from the user's standard; if none is given, use the GAP.2.5.2 set of the methanol
     example and say so (`references/layout-rules-standards.md` lists the values and sources).
   * Spares `follow` their duty pump; a condenser over its drum is `on_structure`.
3. **Ask the three questions** the command line would ask in a terminal (it runs without a terminal
   here, so pass the answers as options). One question each, skip those already answered:
   * **Plot:** a size (`--plot 86x62`), corner points (`--plot "0,0 100,0 100,55 80,78 0,78"`),
     the site drawing (`--site site.dxf`, a DXF the user attaches), or **let the tool choose**
     (`--plot auto`: smallest plot that fits + 10 %). Without an answer: the plot in the YAML, else auto.
   * **Colour:** PFD colours or black-and-white (`--color yes|no`).
   * **Connection lines** on the drawings (`--lines yes|no`).
4. **Run** with `--optimize` (add `--iters 40000` for a final layout). Exit code: 0 clean,
   1 rule errors, 2 plot too small or bad input.
5. **Too small (exit 2):** read `out/<name>_check.md`: it gives the smallest plot in which everything
   fits with all rules met and why it does not fit now. Tell the user, and ask whether to use that
   plot or change the input (smaller items, other spacing, a bigger site). Do not loosen a spacing
   rule to make it fit without asking.
6. **Check:** read `<name>_check.md`. Fix every ERROR in the YAML (zones, fixed positions, `follow`
   offsets) and run again; explain each WARN that stays. Open `<name>_layout.png` and look at it:
   labels readable, pumps next to their vessels, nothing odd. Never hide an error by deleting the rule.
7. **Deliver** (send the files):
   * `<name>_layout.pdf` (and `.png`, `.svg`): A3 plot plan + elevation, equipment list, notes;
   * `<name>_layout.dxf` (mm, layered); with `--site` also `<name>_layout_on_site.dxf`, the plan in
     the site drawing's own coordinates, to insert at 0,0 on that drawing;
   * `<name>_3d.html`: interactive 3D equipment view; publish it as an artifact page if the session
     can (it loads three.js from cdn.jsdelivr.net);
   * `<name>_check.md` (rule check, line lengths), `<name>_placed.yaml` (input with the positions),
     `<name>_nozzles.csv`, `<name>_routing_input.json` (nozzle coordinates + line list for pipe routing).
   In the reply: plot used, piping-cost reduction by the optimiser, open warnings, assumptions, and
   that spacing values are preliminary and must be checked against the project's standards.

## Site drawing (DXF)

The site boundary is the closed outline on `--site-layer` if given, else on a layer named like
SITE, PLOT, BOUNDARY, PERCEEL, GRENS, KADAST, TERRAIN or PARCEL, else the largest closed outline.
Closed outlines inside it on layers named like EXIST, BUILD, KEEP, ROAD, WEG, GEBOUW or OBST are
keep-out areas. Units from the DXF header (`--site-units mm|m` if missing). Report which layer the
boundary came from (it is in the check report) so the user can confirm it. DWG must be saved as DXF
first; a PDF or image of a site has no reliable scale and is not read.

## Files

* `scripts/pid2layout/`: the code (`cli.py` command line, `layout/core.py` placement, rules,
  optimiser, minimum plot; `layout/render.py` drawings, DXF, 3D page; `layout/site.py` DXF reader)
* `references/layout-yaml.md`: input format, every key and check
* `references/layout-rules-standards.md`: spacing values and their sources (GAP.2.5.2, CCPS,
  Bausbacher & Hunt, Moran), exceptions used in the methanol example
* `references/data-contract.md`: `*_routing_input.json` for pipe-routing tools
* `examples/`: solvent recovery unit, methanol unit 400, a sample site DXF, and their outputs

## Limits

Placement is a heuristic (first fit + simulated annealing): a good layout, not a proven optimum.
The minimum plot is the smallest in which this tool can place everything (whole metres). Spacing
values are guideline values; hazardous-area zoning, fire-water coverage, escape routes, wind and
dispersion are not modelled. No pipe routing or isometrics. Nothing it makes is issued for construction.
