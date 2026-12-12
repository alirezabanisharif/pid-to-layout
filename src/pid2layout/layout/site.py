"""
pid2layout.layout.site - read a site (plot) outline from a 2D drawing.

Supported: DXF (ASCII, R12 to current AutoCAD versions) with the outline drawn as a
closed LWPOLYLINE / POLYLINE, or as LINEs that join up into a closed loop.

* The site boundary is the closed outline on the layer given with `layer=`; without it, the
  outline on a layer whose name suggests a site boundary (SITE, PLOT, BOUNDARY, LIMIT,
  PERCEEL, GRENS, KADAST, TERRAIN, PARCEL), else the largest closed outline in the drawing.
* Closed outlines inside the boundary on layers whose name suggests something already there
  (EXIST, BUILD, KEEP, OBST, ROAD, WEG, GEBOUW, BATIMENT, NOGO, NO-GO, NO_GO) become keep-out areas:
  no equipment, access zone or tube-bundle pull area may be placed on them.
* Units come from $INSUNITS (mm, cm, m, inch, ft); if it is missing, a drawing larger
  than 2000 units is taken as mm. `units=` overrides.
* Coordinates are moved so that the south-west corner of the boundary is plant E 0, N 0;
  the offset is kept so results can be put back on the original drawing.
Arcs (polyline bulges, ARC entities) are taken as straight lines between their end points.
"""
import math
import re

UNIT_FACTOR = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0}
UNIT_NAMES = {"mm": 0.001, "cm": 0.01, "m": 1.0, "in": 0.0254, "inch": 0.0254, "ft": 0.3048}
BOUNDARY_LAYERS = re.compile(r"SITE|PLOT|BOUNDAR|LIMIT|PERCEEL|GRENS|KADAST|TERRAIN|PARCEL", re.I)
KEEPOUT_LAYERS = re.compile(r"EXIST|BUILD|KEEP|OBST|ROAD|WEG|GEBOUW|BATIMENT|NO.?GO", re.I)


class SiteError(ValueError):
    pass


def _pairs(text):
    lines = text.splitlines()
    for i in range(0, len(lines) - 1, 2):
        yield lines[i].strip(), lines[i + 1].strip()


def _area(p):
    a = 0.0
    for i in range(len(p)):
        a += p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1]
    return abs(a) / 2


def _inside(pt, poly):
    x, y = pt
    c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def read_dxf_outlines(path):
    """All closed outlines in a DXF: list of {"layer", "pts"} in drawing units, plus $INSUNITS."""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    if "SECTION" not in text or "ENTITIES" not in text:
        raise SiteError(f"{path}: not an ASCII DXF file (save it as DXF from your CAD program)")
    pairs = list(_pairs(text))
    insunits = None
    for i, (c, v) in enumerate(pairs):
        if c == "9" and v == "$INSUNITS" and i + 1 < len(pairs):
            try:
                insunits = int(pairs[i + 1][1])
            except ValueError:
                pass
            break
    # entities section only (skip blocks: title-block symbols etc.)
    start = next((i for i, (c, v) in enumerate(pairs)
                  if c == "2" and v == "ENTITIES" and i and pairs[i - 1] == ("0", "SECTION")), None)
    if start is None:
        raise SiteError(f"{path}: no ENTITIES section")
    ents, cur = [], None
    for c, v in pairs[start + 1:]:
        if c == "0":
            if cur:
                ents.append(cur)
            if v == "ENDSEC":
                cur = None
                break
            cur = {"type": v, "codes": []}
        elif cur is not None:
            cur["codes"].append((c, v))
    if cur:
        ents.append(cur)

    outlines, lines = [], []
    i = 0
    while i < len(ents):
        e = ents[i]
        layer = next((v for c, v in e["codes"] if c == "8"), "0")
        if e["type"] == "LWPOLYLINE":
            flag = int(next((v for c, v in e["codes"] if c == "70"), "0"))
            xs = [float(v) for c, v in e["codes"] if c == "10"]
            ys = [float(v) for c, v in e["codes"] if c == "20"]
            pts = list(zip(xs, ys))
            _add(outlines, lines, layer, pts, bool(flag & 1))
        elif e["type"] == "POLYLINE":
            flag = int(next((v for c, v in e["codes"] if c == "70"), "0"))
            pts = []
            i += 1
            while i < len(ents) and ents[i]["type"] == "VERTEX":
                cd = dict(ents[i]["codes"])
                pts.append((float(cd.get("10", 0)), float(cd.get("20", 0))))
                i += 1
            _add(outlines, lines, layer, pts, bool(flag & 1))
            continue  # ents[i] is SEQEND (or the next entity): handled by the loop
        elif e["type"] == "LINE":
            cd = dict(e["codes"])
            lines.append((layer, (float(cd["10"]), float(cd["20"])), (float(cd["11"]), float(cd["21"]))))
        i += 1
    outlines += _join_lines(lines)
    return outlines, insunits


def _add(outlines, lines, layer, pts, closed):
    if len(pts) < 2:
        return
    if not closed and math.dist(pts[0], pts[-1]) < 1e-6 * max(1.0, _span(pts)):
        closed = True
        pts = pts[:-1]
    if closed and len(pts) >= 3:
        outlines.append({"layer": layer, "pts": pts})
    else:  # open polyline: its segments may close a loop together with LINEs
        for a, b in zip(pts, pts[1:]):
            lines.append((layer, a, b))


def _span(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return max(max(xs) - min(xs), max(ys) - min(ys))


def _join_lines(lines):
    """Join LINE segments (per layer) into closed loops."""
    out = []
    by_layer = {}
    for layer, a, b in lines:
        by_layer.setdefault(layer, []).append([a, b])
    for layer, segs in by_layer.items():
        span = _span([p for s in segs for p in s]) or 1.0
        tol = 1e-4 * span
        segs = segs[:]
        while segs:
            chain = segs.pop(0)
            grown = True
            while grown and math.dist(chain[0], chain[-1]) > tol:
                grown = False
                for k, (a, b) in enumerate(segs):
                    if math.dist(chain[-1], a) <= tol:
                        chain.append(b)
                    elif math.dist(chain[-1], b) <= tol:
                        chain.append(a)
                    elif math.dist(chain[0], b) <= tol:
                        chain.insert(0, a)
                    elif math.dist(chain[0], a) <= tol:
                        chain.insert(0, b)
                    else:
                        continue
                    segs.pop(k)
                    grown = True
                    break
            if len(chain) >= 4 and math.dist(chain[0], chain[-1]) <= tol:
                out.append({"layer": layer, "pts": chain[:-1]})
    return out


def load_site(path, layer=None, units=None, keepout_layers=None):
    """Read the site from a DXF. Returns (boundary, keep_out, info): boundary and keep-out
    polygons in plant metres (south-west corner of the site = E 0, N 0)."""
    outlines, insunits = read_dxf_outlines(path)
    if not outlines:
        raise SiteError(f"{path}: no closed outline found; draw the site boundary as a closed polyline")
    if layer:
        cand = [o for o in outlines if o["layer"].upper() == layer.upper()]
        if not cand:
            names = sorted({o["layer"] for o in outlines})
            raise SiteError(f"{path}: no closed outline on layer '{layer}' (closed outlines are on: "
                            f"{', '.join(names)})")
        how = f"layer '{layer}' (as given)"
    else:
        cand = [o for o in outlines if BOUNDARY_LAYERS.search(o["layer"])]
        how = "its name marks a site boundary"
        if not cand:
            cand, how = outlines, "largest closed outline"
    site = max(cand, key=lambda o: _area(o["pts"]))
    if not layer:
        how = f"layer '{site['layer']}' ({how})"

    # units
    if units:
        f = UNIT_NAMES[units.lower()]
        unit_src = f"given ({units})"
    elif insunits in UNIT_FACTOR:
        f = UNIT_FACTOR[insunits]
        unit_src = f"$INSUNITS = {insunits}"
    else:
        f = 0.001 if _span(site["pts"]) > 2000 else 1.0
        unit_src = "guessed from the size (" + ("mm" if f == 0.001 else "m") + ")"

    x0 = min(p[0] for p in site["pts"])
    y0 = min(p[1] for p in site["pts"])
    to_m = lambda p: [round((p[0] - x0) * f, 3), round((p[1] - y0) * f, 3)]
    boundary = [to_m(p) for p in site["pts"]]

    pat = re.compile("|".join(re.escape(k) for k in keepout_layers), re.I) if keepout_layers else KEEPOUT_LAYERS
    keep_out, n = [], 0
    for o in outlines:
        if o is site or not pat.search(o["layer"]):
            continue
        cx = sum(p[0] for p in o["pts"]) / len(o["pts"])
        cy = sum(p[1] for p in o["pts"]) / len(o["pts"])
        if not _inside((cx, cy), site["pts"]):
            continue
        n += 1
        keep_out.append({"name": f"{o['layer']}-{n}", "poly": [to_m(p) for p in o["pts"]]})

    info = {"file": path.replace("\\", "/").split("/")[-1], "boundary_from": how,
            "units": unit_src, "scale_to_m": f,
            "offset": [x0, y0],  # drawing coordinates of plant E 0, N 0 (drawing units)
            "area_m2": round(_area(boundary), 1), "keep_out": len(keep_out)}
    return boundary, keep_out, info


def parse_corners(text):
    """'0,0 80,0 80,50 0,50' -> [[0,0],[80,0],[80,50],[0,50]] (m)."""
    pts = []
    for tok in re.split(r"[\s;]+", text.strip()):
        if tok:
            x, y = tok.split(",")
            pts.append([float(x), float(y)])
    if len(pts) < 3:
        raise SiteError("give at least three corner points, e.g. 0,0 80,0 80,50 0,50")
    return pts
