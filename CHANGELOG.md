# Changelog

## 1.2.0 - 2026-12-15

From review comments on the hot-oil example:

* New rule: nothing may stand above a pump or compressor, even `on_structure`, so it can be lifted out (ERROR in the check; the placement and the optimiser keep to it). Per item `lift: false` switches it off.
* New check: pumps, compressors and tube-bundle pull areas within crane reach of a road (WARN; default 15 m, `rules: {crane_reach: ...}`). Roads are `road` items and site keep-out areas from a road layer. Without roads the report says that crane access was not checked.
* References: CCPS cited as *Guidelines for Siting and Layout of Facilities*, 2nd ed. (2018).

## 1.1.1 - 2026-12-12

* New small example: solvent recovery unit (stripping column, reboiler, condenser over the reflux drum, feed/bottoms exchanger, pumps, tanks), replacing the earlier air-treatment example.
* Fix: a `heat_exchanger` given with a diameter `D` (as documented) no longer fails asking for `W`.

## 1.1.0 - 2026-12-12

* The repo is a Claude plugin: `.claude-plugin/plugin.json`, marketplace file, and the skill `skills/pid-to-layout/SKILL.md` (workflow for Claude: input from the P&ID, the three questions, run, check, deliver).
* Code, examples and reference docs moved into the skill folder (`skills/pid-to-layout/scripts`, `examples`, `references`); still a normal pip package (`pip install -e .`), and `python -m pid2layout` works.
* README: images of the 3D view; how to use it in Claude.

## 1.0.0 - 2026-12-12

First public release.

* Packaging, CI (Python 3.10 to 3.13), contributing guide, citation file, issue templates.
* README: install notes, known limits.

## 0.5.0

* No plot size given: the tool finds the smallest plot that fits and adds 10 % room on each side (`--plot auto`).
* Access / maintenance zones must lie on the plot; nothing, not even equipment on a structure, stands over a road.
* Automatic grid when none is given.

## 0.4.0

* Asks for the plot: E x N, corner points of an irregular plot, or a site drawing (`--plot`, `--site`).
* Site DXF: boundary and keep-out areas (existing buildings, roads) read from the drawing; the plan is also written in the drawing's own coordinates (`*_layout_on_site.dxf`).
* Plot too small: the tool searches the smallest plot in which everything fits with all rules met and offers to use it; `--min-plot` reports it anyway.
* Roads along a plot edge (`edge: S|N|E|W`); a YAML layout is scaled onto a different plot.

## 0.3.x

* Asks whether to show the process connection lines (`--lines`).
* Layout only: pipe routing and isometrics moved to a separate project; the two share `*_routing_input.json`.
* 3D equipment view at true size and elevation, shadows, preset views, measuring tool.
* Optimiser for weighted piping cost, GAP.2.5.2 spacing in the methanol example, colour option, A3 drawings, DXF.
