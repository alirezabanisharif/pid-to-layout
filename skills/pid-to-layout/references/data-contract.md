# Data contract: layout → pipe routing

`pid2layout` writes `<name>_routing_input.json`. A pipe-routing tool (the separate 3D routing
and isometrics project, or any other) reads it. Keeping this file stable is what lets the two
projects change independently; a breaking change bumps the major version.

## `<name>_routing_input.json`

```json
{
  "project": {...},
  "units": "m; E=x east, N=y north, EL=z up",
  "plot": {"origin": [0, 0], "size": [30, 20]},
  "equipment": [
    {"tag": "T-101", "name": "Solvent stripping column", "type": "column",
     "pos": [11.0, 15.5], "rot": 0, "base_el": 0.3, "top_el": 10.8,
     "footprint": [[E, N], ...],          // plan polygon = obstacle for routing
     "clearance": 1.0},
    {"tag": "PR-01", "type": "rack", "tiers": [4.5, 6.0], "L": 24.0, "W": 3.0, ...}
  ],
  "nozzles": [
    {"equipment": "T-101", "id": "N4", "size": "DN150", "service": "Sump outlet to pumps",
     "rating": "", "E": 11.0, "N": 14.25, "EL": 0.7, "dir": [0.0, -1.0, 0.0]}
  ],
  "connections": [
    {"line": "150-SC-101", "from": "T-101.N4", "to": "P-101A.S", "size": "DN150", "est_length_m": 8.0}
  ]
}
```

* Nozzle `E/N/EL` is the **face of the nozzle** (where the pipe starts); `dir` is the outward unit vector the first pipe segment must follow.
* Equipment footprints extruded from `base_el` to `top_el` are the obstacles; access zones should be kept free of pipe at grade.
* Racks give the preferred corridors (`tiers` = top of steel).
