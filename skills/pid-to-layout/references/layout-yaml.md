# Layout input (YAML) reference

All lengths are in metres. Plant coordinates: **E** = x (east), **N** = y (north), **EL** = z (up).

```yaml
project:            # title block text (all optional)
  company: ACME Process Engineering
  title: Solvent recovery unit - equipment layout
  client: Example client
  drawing_no: LAY-0001
  rev: A
  drawn: A. Banisharif
  status: PRELIMINARY
  date: 2026-12-04  # default: today

plot:
  origin: [0, 0]          # SW corner of the plot
  size: [30, 20]          # E x N extent
  grid: {x: [0, 6, 12], y: [0, 10, 20]}   # grid lines 1,2,3... and A,B,C...
  placement_step: 0.5     # search step for auto-placement

defaults:
  clearance: 1.0          # fallback access zone

equipment: [...]
connections: [...]
```

## Equipment

| key | meaning |
|---|---|
| `tag`, `name` | equipment tag and description |
| `type` | see the table below |
| `pos` | `[E, N]` of the centre. **Leave out to auto-place.** |
| `rot` | rectangular items only: degrees counter-clockwise, 0 = length along E-W |
| `base_el` | elevation of the underside (for a cyclone: the dust outlet / cone tip) |
| `clearance` | maintenance / access zone around the footprint (default per type) |
| `zone` | auto-placement only: `[Emin, Nmin, Emax, Nmax]` allowed area for the centre |
| `near` | auto-placement only: tag to stay close to |
| `movable` | `true`: the optimiser may move an item that has a starting `pos` |
| `follow` | `{tag: P-402A, offset: [0, -2.6]}`: moves with its leader (spares, items on one structure) |
| `on_structure` | `true`: stands on a structure; items entirely below it may share its plan area |
| `pull` | `E` or `W`: end of a horizontal exchanger whose tube bundle is pulled; area `pull_length` (default L) is kept clear |
| `lift` | `true` (default for `pump` and `compressor`): lifted out for maintenance, so nothing may stand above it, not even `on_structure`; `false` to switch off |
| `groups` | list of group names used by `spacing` rules, e.g. `[process, reactor]` |
| `nozzles` | list, see below |

### Types

| type | geometry keys | notes |
|---|---|---|
| `vertical_vessel`, `scrubber`, `column`, `tank`, `silo` | `D`, `H` | `packing: [bottom, top]` (relative to base) draws a packed bed on scrubbers/columns |
| `cyclone` | `D`, `H` (cylinder), `cone`, `d_out` | legs drawn when `base_el > 0` |
| `stack` | `D`, `H` | |
| `pump`, `fan`, `box`, `skid`, `panel`, `building` | `L`, `W`, `H` | pump: motor side is local West |
| `horizontal_vessel`, `heat_exchanger` | `L`, `D` (`cl_el` = centreline EL) | |
| `fired_heater`, `compressor` | `L`, `W`, `H` | heater: box with stack; compressor: skid with driver; larger default access zones (3 m, 2 m) |
| `rack` | `L`, `W`, `bay`, `tiers: [TOS1, TOS2]` | no access zone; other items may stand beside it |
| `road` | `L`, `W` or `edge` | nothing may stand on or over it |

## Nozzles

Vertical cylinders (vessel orientation-drawing convention):

```yaml
- {id: N1, size: DN600, service: Gas inlet, face: shell, angle: 270, elev: 1.6, proj: 0.15}
- {id: N2, size: DN600, service: Gas outlet, face: top}
- {id: N7, size: DN50,  service: Drain, face: bottom}
```

* `angle`: degrees **clockwise from Plant North** (0 = N, 90 = E, 180 = S, 270 = W)
* `elev`: height above `base_el`
* `proj`: nozzle projection beyond the shell (default 0.15 m)

Rectangular items (local faces, before rotation):

```yaml
- {id: S, size: DN150, face: W, elev: 0.35, offset: 0.0}
- {id: D, size: DN100, face: top, at: [-0.45, 0]}
```

* `face`: `N`, `E`, `S`, `W`, `top`, `bottom`; `offset` moves along the face, `at: [u, v]` places top/bottom nozzles in local coordinates.

Escape hatch for anything special: `xyz: [u, v, z]` (local, z above base) and `dir: [du, dv, dz]`.

## Connections

```yaml
connections:
  - {line: 600-PG-101, from: C-101.N2, to: T-101.N1, size: DN600}
```

`from` / `to` are `TAG.NOZZLE`. Connections drive auto-placement (connected items are pulled together) and become the line list for pipe routing (`*_routing_input.json`).

## Spacing rules and piping cost

```yaml
spacing:                       # minimum edge-to-edge distance, m
  - {a: fired_heater, b: "*", min: 15, except: [E-401, PR-01]}
  - {a: compressor, b: process, min: 9}
class_factor: {A1: 1.0, B1: 1.5, C1: 2.5, R1: 4.0}
```

`a` / `b` select by type, tag, group or `*`. Piping cost per metre = size [in] x class factor
(x 1.15 if the tag has an insulation code), with size and class read from the line tag.
`pid2layout ... --optimize [--iters 40000 --seed 7]` minimises the total.

## Checks

| level | check |
|---|---|
| ERROR | footprint outside plot |
| ERROR | two footprints overlap |
| ERROR | nozzle end inside another item (blocked) |
| ERROR | connection refers to an unknown nozzle |
| ERROR | spacing rule not met |
| ERROR | an item stands in a tube-bundle pull area |
| ERROR | an item stands on a structure above a pump or compressor (`lift`): it blocks lifting it out |
| WARN  | an item stands inside another item's access zone |
| WARN  | a pump or compressor is further than the crane reach from a road |
| WARN  | a tube-bundle pull area is further than the crane reach from a road |
| INFO  | no roads in the layout: crane access not checked |

Roads are `road` items and site keep-out areas whose name or layer contains ROAD, WEG, STRAAT,
ROUTE or STREET. The crane reach is 15 m unless set:

```yaml
rules:
  crane_reach: 15   # m, from the road edge to the pump / compressor / pull area
```

## `drawing` (optional)

```yaml
drawing:
  color: true    # PFD colours; default false (black-and-white)
  lines: false   # show nozzle-to-nozzle connection lines; default true
```

Used when the command line says `ask` (the default) and nobody is at a terminal to answer; `--color yes|no` and `--lines yes|no` override it.

## Plot outline and keep-out areas (optional)

Instead of `size`, give the corner points of an irregular plot; areas where nothing may be
placed (existing buildings, roads, no-go zones) go in `keep_out`. Both are filled in for you
when the site comes from a DXF (`--site`).

```yaml
plot:
  boundary: [[0, 0], [100, 0], [100, 55], [80, 78], [0, 78]]
  keep_out:
    - {name: Existing warehouse, poly: [[2, 62], [22, 62], [22, 76], [2, 76]]}
```

## Roads along a plot edge

```yaml
  - {tag: RD-01, type: road, edge: S, W: 6}                     # full south edge
  - {tag: RD-02, type: road, edge: N, L: 54, align: E, W: 4.8}  # 54 m, at the east end
```

`edge: S|N|E|W` keeps the road on that edge when the plot size changes. On a site outline
(`boundary` or `--site`) such roads are left out: draw the roads on the site DXF instead
(layer ROAD), where they become keep-out areas.

## No plot given

`plot:` may be left out (or have no `size`). The tool then chooses the plot: the smallest
rectangle in which everything fits with all rules met, plus 10 % on each side. Grid lines are
drawn automatically (3 to 50 m apart, at most 8 bays) when `grid` is not given. Access /
maintenance zones must lie on the plot, and nothing (not even equipment on a structure) may
stand over a road.
