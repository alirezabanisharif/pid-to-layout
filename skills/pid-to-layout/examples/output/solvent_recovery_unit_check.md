# Layout check - Solvent recovery unit - equipment layout

## Plot

- 30 x 20 m

## Auto-placement

- auto-placed E-102 at E 14.500 N 15.500
- auto-placed P-103A at E 22.500 N 15.500
- auto-placed P-101A at E 3.500 N 5.500
- auto-placed E-101 at E 7.500 N 6.500
- auto-placed P-102A at E 11.500 N 5.500
- auto-placed TK-102 at E 22.500 N 7.000
- optimised 6 items: weighted piping cost 361 -> 354 (2.0 % lower), total length 177 m

## Issues

- **INFO** -: no roads in the layout: crane access to E-102, P-103A, P-103B, P-101A, P-101B, E-101, P-102A, P-102B (lifting / bundle pulling) not checked - add a road or a site DXF road layer

## Piping cost (Manhattan estimate)

- after auto-placement: weighted cost 361, length 181 m
- final layout: weighted cost 354, length 177 m
- weight per metre = size [in] x class factor (x 1.15 if insulated); class factors: A1 1, B1 1.5, C1 2.5, H1 3, R1 4

## Connections

| Line | From | To | Size | Weight/m | Est. length (m) |
|---|---|---|---|---|---|
| 80-SL-101-A1 | TK-101.N1 | P-101A.S | DN80 | 2.0 | 12.6 |
| 80-SL-102-A1 | TK-101.N1 | P-101B.S | DN80 | 2.0 | 11.1 |
| 50-SL-103-A1 | P-101A.D | E-101.N1 | DN50 | 2.0 | 4.6 |
| 50-SL-104-A1 | P-101B.D | E-101.N1 | DN50 | 2.0 | 3.0 |
| 50-SL-105-A1-H | E-101.N2 | T-101.N1 | DN50 | 2.0 | 18.1 |
| 250-SV-106-A1-H | T-101.N2 | E-103.N1 | DN250 | 2.0 | 15.9 |
| 100-SL-107-A1 | E-103.N2 | V-101.N1 | DN100 | 2.0 | 3.5 |
| 80-SL-108-A1 | V-101.N2 | P-103A.S | DN80 | 2.0 | 8.0 |
| 80-SL-109-A1 | V-101.N2 | P-103B.S | DN80 | 2.0 | 7.6 |
| 50-SL-110-A1 | P-103A.D | T-101.N3 | DN50 | 2.0 | 27.0 |
| 50-SL-111-A1 | P-103B.D | T-101.N3 | DN50 | 2.0 | 25.4 |
| 50-SL-112-A1 | P-103A.D | TK-102.N1 | DN50 | 2.0 | 10.6 |
| 150-SL-113-A1-H | T-101.N5 | E-102.N1 | DN150 | 2.0 | 1.4 |
| 200-SV-114-A1-H | E-102.N2 | T-101.N6 | DN200 | 2.0 | 3.1 |
| 80-SL-115-A1-H | T-101.N4 | P-102A.S | DN80 | 2.0 | 10.8 |
| 80-SL-116-A1-H | T-101.N4 | P-102B.S | DN80 | 2.0 | 9.2 |
| 50-SL-117-A1-H | P-102A.D | E-101.N3 | DN50 | 2.0 | 3.3 |
| 50-SL-118-A1-H | P-102B.D | E-101.N3 | DN50 | 2.0 | 1.9 |
