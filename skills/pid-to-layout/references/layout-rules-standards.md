# Layout rules and their sources

The methanol example (`examples/methanol_unit_400.yaml`) uses **GAP.2.5.2 Table 2** for the spacing
inside the process unit. The handbook values (Bausbacher & Hunt, Moran) are kept below for access,
roads and comparison. All are guideline values: GAP.2.5.2 itself says to use the greater of its tables
or a hazard assessment.

## 1. Intra-unit spacing used - GAP.2.5.2 (1 Sept 2007), Table 2

Clear horizontal distance between adjacent edges; feet x 0.305 = m.

| Between | And | ft | m |
|---|---|---|---|
| Fired heater | Compressors | 100* | 30.5 |
| Fired heater | Pumps, reactors, columns / drums, exchangers, pipe racks | 50 | 15.2 |
| Compressors | Compressors, intermediate-hazard pumps, exchangers, pipe racks | 30 | 9.2 |
| Compressors | Reactors (intermediate), columns / drums | 50 | 15.2 |
| Intermediate-hazard pumps | Pumps | 5 | 1.5 |
| Intermediate-hazard pumps | Reactors, columns / drums, exchangers, pipe racks | 10 | 3.0 |
| Intermediate-hazard reactor | Columns / drums | 25 | 7.6 |
| Intermediate-hazard reactor | Exchangers, pipe racks | 15 | 4.6 |
| Columns / drums | Columns / drums | 15 | 4.6 |
| Columns / drums | Exchangers, pipe racks | 10 | 3.0 |
| Exchangers | Exchangers | 5 | 1.5 |
| Exchangers | Pipe racks | 10 | 3.0 |

\* Table 2 gives 50 ft; the GAP text ("Intra-Unit Spacing") requires compressors at least 100 ft (30 m)
**downwind** of fired heaters, so 30.5 m is used.

**Classification (engineer to confirm):** pumps are *intermediate hazard* (methanol below 260 degC,
below 34.5 bar, below its autoignition temperature; GAP "High hazard pumps" definition). R-401 is taken
as an *intermediate hazard reactor*; GAP.2.5.2.A, which classifies reactors, was not available.

**Exceptions applied:**
- E-401 (WHB) at the reformer outlet: CCPS *Guidelines for Facility Siting and Layout* (1st ed., 2003) 6.8 allows a
  shorter distance when a heater feeds the next item directly, to keep the large transfer line short.
- E-404 stands on the reflux-drum structure above V-403 (overhead condenser).

**Other GAP / CCPS layout principles followed:** pumps and compressors not grouped in one area and
not under racks or vessels (GAP); compressors downwind of the fired heater - reformer at the west end,
prevailing wind in Belgium is south-west (GAP, CCPS 6.8.10); nothing above the compressors (CCPS 6.8.10);
heater at a corner of the unit (GAP); large equipment near roads for crane access (GAP).

Methanol has a flash point near 11 degC, so its pumps run *above* the flash point: CCPS Table 6.3 asks
3 m from fireproofed pipeways with water spray, 4.6 m otherwise. GAP's 3.0 m is used; this assumes
a fireproofed rack.

## 2. Effect of using GAP instead of the handbook matrix

| Pair | Bausbacher & Hunt Ex. 2-1 (m) | GAP.2.5.2 (m) |
|---|---|---|
| Fired heater - compressors | 15 | 30.5 |
| Fired heater - reactor | 7.5 | 15.2 |
| Fired heater - pipe rack | 7.5 | 15.2 |
| Compressor - compressor | M (access) | 9.2 |
| Compressor - reactor | 9 | 15.2 |
| Compressor - drums | M | 15.2 |
| Compressor - pipe rack | 4.5 | 9.2 |
| Reactor - drums | 4.5 | 7.6 |
| Drum - drum | 1.2 (Ex. 3-25) | 4.6 |

Methanol unit: the plot needed with the handbook rules (72 x 50 m) grew to 86 x 62 m with GAP,
48 % more area, with correspondingly longer piping.

## 3. Handbook values (access, roads, comparison)

### Sources

| Ref | Book |
|---|---|
| **BH** | E. Bausbacher, R. Hunt, *Process Plant Layout and Piping Design*, PTR Prentice Hall, 1993 |
| **SM** | S. Moran, *Process Plant Layout*, 2nd ed., Butterworth-Heinemann, 2016 |

### Safety spacing - BH Exhibit 2-1 b (metric), superseded by section 1 in the example

| Between | And | Min (m) | Note |
|---|---|---|---|
| Fired heater | Hydrocarbon compressors | 15 | |
| Fired heater | Reactors | 7.5 | BH p. 49: reactors may be closer to furnaces than other hydrocarbon equipment |
| Fired heater | Heat exchangers | 15 | WHB E-401 excepted: "related equipment, as required" (BH Exhibit 3-28) |
| Fired heater | Process pumps | 15 | |
| Fired heater | Towers, drums | 15 | |
| Fired heater | Unit pipe racks | 7.5 | |
| Fired heater | Process unit control house | 15 | no control house in this unit |
| Compressors | Reactors | 9 | |
| Compressors | Unit pipe racks | 4.5 | BH Exhibit 3-26 shows 2.4 m to rack columns; the matrix value is used |
| Reactors | Pumps, towers, drums, pipe racks | 4.5 | |
| Towers, drums | Unit pipe racks | 3 | |
| Compressors, exchangers, pumps, drums | each other | M | "minimum to suit operator or maintenance access" - see below |

SM 21.6 gives 30 m from furnaces to other equipment as a *general rule* to be checked by hazard
assessment; BH's matrix gives 15 m. The example uses 15 m; a project standard decides.

### Access ("M") - BH Exhibits 3-25 and 3-26, SM Table C.4

| Item | Value | Source |
|---|---|---|
| Drum to drum, edge to edge | 1.2 m (E = 1/2 D + 1.2 m centre to centre) | BH 3-25 |
| Drum to exchanger | 1.83 m (0.915 operator access + 0.915 piping) | BH 3-25 (F) |
| Operator access way | 0.915 m clear | BH 3-25, 3-26 |
| Around compressors | 1.8 m minimum | BH 3-26 (D) |
| In front of exchanger channel | 1.2 m | SM Table C.4 item 20 |
| Tube-bundle removal area | bundle length, kept clear, towards a road | BH 3-25, 3-28 |
| Pumps | beneath or beside the rack, serviced from an access way | BH p. 47 |

### Roads and site

| Item | Value | Source |
|---|---|---|
| Secondary plant road | 4.8 m wide, 4.3 m headroom | BH Exhibit 2-3 |
| Minor access road | 3.0 m wide | BH Exhibit 2-3 |
| Primary access road | 6 m wide | SM Table C.1 |
| Paving beyond equipment | 1.2 m | BH Exhibit 2-3 |
| Unit battery limit to main road centreline | 15 m | BH p. 44 |
| Control house / substation | unit edge next to a road, 15 m from operating equipment | BH p. 44 |
| Furnace | upwind of hydrocarbon equipment, at the unit edge, next to a road | BH p. 49, Exhibit 3-28 |
| Compressors | grouped, next to the rack and the road, crane access | BH p. 47-48 |

## 4. Standards and guidelines consulted

The tables above summarise only the values used, with their source; they do not replace the
documents. Use the current edition of each, and your company or project standards, for real work.

| Document | Used for |
|---|---|
| GAP.2.5.2 (2007) | intra-unit spacing, Table 2 (this example); inter-unit Table 1 and tanks Table 3 for site work |
| Equipment spacing chart (metric) | identical to Bausbacher & Hunt Exhibit 2-1: comparison |
| CCPS, *Guidelines for Siting and Layout of Facilities*, 2nd ed. (2018) | exceptions and principles, pump spacing; the section and table numbers in this file (6.8, Table 6.3) are those of the 1st edition, *Guidelines for Facility Siting and Layout* (2003) |
| Bausbacher & Hunt, Process Plant Layout and Piping Design | lifting and crane access: nothing above pumps, bundle pull areas and lifted equipment reachable from a road (checked by the tool, crane reach default 15 m) |
| API RP 752 / API RP 753 | control room and occupied / portable buildings: next step when a control house is added |
| API Std 560 / ISO 13705 | fired-heater design; layout spacing comes from GAP / CCPS |
| IEC 60079-10-1 (2020), BS EN 60079-10-1 | hazardous-area zoning: next step (zones round leak sources) |
| NFPA 30 (2024) | flammable-liquid storage: if a methanol tank farm is added |
