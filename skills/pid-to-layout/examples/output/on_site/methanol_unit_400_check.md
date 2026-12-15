# Layout check - Methanol synthesis unit 400 - plot plan

## Site

- outline from methanol_site.dxf: layer 'PERCEEL' (its name marks a site boundary); units: $INSUNITS = 4
- site area 7570 m2, 100 x 78 m overall; 2 keep-out area(s)
- plant E 0 / N 0 = drawing point X 72500000.000, Y 168300000.000 (drawing units); `*_layout_on_site.dxf` is the plan in the drawing's own coordinates

## Auto-placement

- plot changed from 86 x 62 m to 100 x 78 m: fixed positions, zones, grid and rack length scaled (E x1.16, N x1.26)
- RD-01 (edge: S) left out: the site is an outline; draw roads on the site DXF (layer ROAD) to include them
- RD-02 (edge: N) left out: the site is an outline; draw roads on the site DXF (layer ROAD) to include them
- auto-placed E-401 at E 26.500 N 38.000
- auto-placed V-402 at E 37.500 N 42.000
- auto-placed V-401 at E 37.500 N 48.500
- auto-placed K-401 at E 54.500 N 15.500
- auto-placed E-403 at E 38.000 N 53.500
- auto-placed E-402 at E 46.000 N 50.500
- auto-placed K-402 at E 72.500 N 15.500
- auto-placed R-401 at E 46.000 N 60.000
- auto-placed T-401 at E 47.000 N 42.000
- auto-placed E-405 at E 47.000 N 47.000
- auto-placed P-402A at E 53.000 N 43.500
- auto-placed V-403 at E 61.000 N 42.000
- auto-placed P-403A at E 54.000 N 48.000
- optimised 13 items: weighted piping cost 10353 -> 9272 (10.4 % lower), total length 619 m

## Issues

- **WARN** E-402: tube-bundle pull area 40.2 m from the nearest road (ROAD-2): beyond 15 m - point the pull area towards a road
- **WARN** E-403: tube-bundle pull area 35.2 m from the nearest road (ROAD-2): beyond 15 m - point the pull area towards a road
- **WARN** E-405: tube-bundle pull area 35.4 m from the nearest road (ROAD-2): beyond 15 m - point the pull area towards a road
- **WARN** P-402A: 37.0 m from the nearest road (ROAD-2): beyond 15 m crane reach for lifting the pump out
- **WARN** P-402B: 34.4 m from the nearest road (ROAD-2): beyond 15 m crane reach for lifting the pump out
- **WARN** P-403A: 36.2 m from the nearest road (ROAD-2): beyond 15 m crane reach for lifting the pump out
- **WARN** P-403B: 34.0 m from the nearest road (ROAD-2): beyond 15 m crane reach for lifting the pump out

## Piping cost (Manhattan estimate)

- after auto-placement: weighted cost 10353, length 608 m
- final layout: weighted cost 9272, length 619 m
- weight per metre = size [in] x class factor (x 1.15 if insulated); class factors: A1 1, B1 1.5, C1 2.5, H1 3, R1 4

## Spacing rules (minimum edge-to-edge, m)

| Between | And | Min (m) | Except |
|---|---|---|---|
| fired_heater | compressor | 30.5 |  |
| fired_heater | pump | 15.2 |  |
| fired_heater | reactor | 15.2 |  |
| fired_heater | drum | 15.2 |  |
| fired_heater | hx | 15.2 | E-401 |
| fired_heater | rack | 15.2 |  |
| compressor | compressor | 9.2 |  |
| compressor | pump | 9.2 |  |
| compressor | reactor | 15.2 |  |
| compressor | drum | 15.2 |  |
| compressor | hx | 9.2 |  |
| compressor | rack | 9.2 |  |
| pump | pump | 1.5 |  |
| pump | reactor | 3.0 |  |
| pump | drum | 3.0 |  |
| pump | hx | 3.0 |  |
| pump | rack | 3.0 |  |
| reactor | drum | 7.6 |  |
| reactor | hx | 4.6 |  |
| reactor | rack | 4.6 |  |
| drum | drum | 4.6 |  |
| drum | hx | 3.0 | E-404 |
| drum | rack | 3.0 |  |
| hx | hx | 1.5 |  |
| hx | rack | 3.0 |  |

## Connections

| Line | From | To | Size | Weight/m | Est. length (m) |
|---|---|---|---|---|---|
| 12"-P-40104-R1 | H-401.N2 | E-401.N1 | DN300 | 48.0 | 10.8 |
| 12"-P-40105-B1-H | E-401.N2 | V-401.N1 | DN300 | 20.7 | 14.8 |
| 10"-P-40202-B1 | V-401.N2 | K-401.N1 | DN250 | 15.0 | 37.5 |
| 6"-P-40204-C1 | K-401.N2 | V-401.N5 | DN200 | 15.0 | 40.6 |
| 8"-P-40203-C1-H | K-401.N2 | E-402.N1 | DN200 | 23.0 | 46.0 |
| 10"-P-40302-C1-H | E-402.N2 | R-401.N1 | DN250 | 28.7 | 19.5 |
| 10"-P-40303-C1-H | R-401.N2 | E-402.N3 | DN250 | 28.7 | 10.7 |
| 10"-P-40304-C1-H | E-402.N4 | E-403.N1 | DN250 | 28.7 | 11.6 |
| 10"-P-40401-C1 | E-403.N2 | V-402.N1 | DN250 | 25.0 | 7.3 |
| 10"-P-40404-C1 | V-402.N2 | K-402.N1 | DN250 | 25.0 | 34.1 |
| 8"-P-40506-C1-H | K-402.N2 | E-402.N1 | DN200 | 23.0 | 53.2 |
| 3"-P-40502-C1 | V-402.N2 | H-401.FUEL | DN250 | 7.5 | 101.5 |
| 3"-P-40405-C1 | V-402.N4 | T-401.N5 | DN80 | 7.5 | 46.5 |
| 20"-P-40601-A1-H | T-401.N1 | E-404.N1 | DN500 | 23.0 | 30.8 |
| 8"-P-40702-A1-N | E-404.N2 | V-403.N1 | DN200 | 8.0 | 7.6 |
| 6"-P-40705-A1-N | V-403.N5 | P-402A.S | DN150 | 6.0 | 17.7 |
| 6"-P-40707-A1-N | V-403.N5 | P-402B.S | DN150 | 6.0 | 17.3 |
| 4"-P-40610-A1-N | P-402A.D | T-401.N4 | DN100 | 4.0 | 27.8 |
| 4"-P-40610-A1-N | P-402B.D | T-401.N4 | DN100 | 4.0 | 30.4 |
| 12"-P-40606-A1-H | T-401.N11 | E-405.N1 | DN300 | 13.8 | 12.6 |
| 16"-P-40607-A1-H | E-405.N2 | T-401.N7 | DN400 | 18.4 | 11.0 |
| 2"-P-40609-A1-N | T-401.N10 | P-403A.S | DN50 | 2.0 | 13.8 |
| 2"-P-40612-A1-N | T-401.N10 | P-403B.S | DN50 | 2.0 | 16.0 |
