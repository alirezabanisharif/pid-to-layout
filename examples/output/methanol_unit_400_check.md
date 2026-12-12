# Layout check - Methanol synthesis unit 400 - plot plan

## Plot

- 86 x 62 m

## Auto-placement

- auto-placed E-401 at E 24.000 N 30.000
- auto-placed V-402 at E 34.500 N 34.500
- auto-placed V-401 at E 32.500 N 41.000
- auto-placed K-401 at E 51.000 N 12.500
- auto-placed E-403 at E 35.500 N 46.000
- auto-placed E-402 at E 41.000 N 43.000
- auto-placed K-402 at E 69.000 N 12.500
- auto-placed R-401 at E 41.000 N 53.500
- auto-placed T-401 at E 44.000 N 34.500
- auto-placed E-405 at E 44.000 N 39.500
- auto-placed P-402A at E 50.500 N 36.500
- auto-placed V-403 at E 53.500 N 41.000
- auto-placed P-403A at E 54.000 N 35.500
- optimised 13 items: weighted piping cost 9974 -> 7808 (21.7 % lower), total length 497 m

## Issues

- none

## Piping cost (Manhattan estimate)

- after auto-placement: weighted cost 9974, length 590 m
- final layout: weighted cost 7808, length 497 m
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
| 12"-P-40104-R1 | H-401.N2 | E-401.N1 | DN300 | 48.0 | 10.3 |
| 12"-P-40105-B1-H | E-401.N2 | V-401.N1 | DN300 | 20.7 | 22.8 |
| 10"-P-40202-B1 | V-401.N2 | K-401.N1 | DN250 | 15.0 | 23.6 |
| 6"-P-40204-C1 | K-401.N2 | V-401.N5 | DN200 | 15.0 | 26.6 |
| 8"-P-40203-C1-H | K-401.N2 | E-402.N1 | DN200 | 23.0 | 33.0 |
| 10"-P-40302-C1-H | E-402.N2 | R-401.N1 | DN250 | 28.7 | 18.0 |
| 10"-P-40303-C1-H | R-401.N2 | E-402.N3 | DN250 | 28.7 | 9.3 |
| 10"-P-40304-C1-H | E-402.N4 | E-403.N1 | DN250 | 28.7 | 9.0 |
| 10"-P-40401-C1 | E-403.N2 | V-402.N1 | DN250 | 25.0 | 11.8 |
| 10"-P-40404-C1 | V-402.N2 | K-402.N1 | DN250 | 25.0 | 32.5 |
| 8"-P-40506-C1-H | K-402.N2 | E-402.N1 | DN200 | 23.0 | 50.8 |
| 3"-P-40502-C1 | V-402.N2 | H-401.FUEL | DN250 | 7.5 | 72.0 |
| 3"-P-40405-C1 | V-402.N4 | T-401.N5 | DN80 | 7.5 | 24.9 |
| 20"-P-40601-A1-H | T-401.N1 | E-404.N1 | DN500 | 23.0 | 22.8 |
| 8"-P-40702-A1-N | E-404.N2 | V-403.N1 | DN200 | 8.0 | 7.6 |
| 6"-P-40705-A1-N | V-403.N5 | P-402A.S | DN150 | 6.0 | 9.7 |
| 6"-P-40707-A1-N | V-403.N5 | P-402B.S | DN150 | 6.0 | 12.3 |
| 4"-P-40610-A1-N | P-402A.D | T-401.N4 | DN100 | 4.0 | 30.6 |
| 4"-P-40610-A1-N | P-402B.D | T-401.N4 | DN100 | 4.0 | 27.9 |
| 12"-P-40606-A1-H | T-401.N11 | E-405.N1 | DN300 | 13.8 | 8.6 |
| 16"-P-40607-A1-H | E-405.N2 | T-401.N7 | DN400 | 18.4 | 9.3 |
| 2"-P-40609-A1-N | T-401.N10 | P-403A.S | DN50 | 2.0 | 11.8 |
| 2"-P-40612-A1-N | T-401.N10 | P-403B.S | DN50 | 2.0 | 12.0 |
