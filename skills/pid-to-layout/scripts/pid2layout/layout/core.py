"""
pid2layout.layout.core - equipment layout model for process plants.

Coordinates: plant metres. E = x (east), N = y (north), EL = z (up).
Vertical cylinders: nozzle orientation angle measured clockwise from plant
North (vessel orientation-drawing convention). Rectangular items: `rot` in
degrees counter-clockwise, 0 = length along East-West.
"""
import copy
import math
import random
import re

import yaml

CYL_TYPES = {"vertical_vessel", "scrubber", "column", "tank", "cyclone", "stack", "silo"}
RECT_TYPES = {"pump", "fan", "box", "skid", "panel", "rack", "horizontal_vessel", "heat_exchanger",
              "building", "fired_heater", "compressor", "road"}

DEFAULT_CLEARANCE = {  # metres of free access around the footprint
    "pump": 1.0, "fan": 1.0, "scrubber": 1.0, "column": 1.0, "vertical_vessel": 1.0,
    "tank": 0.8, "cyclone": 0.8, "stack": 0.5, "silo": 1.0, "box": 0.8, "skid": 1.0,
    "panel": 1.0, "rack": 0.0, "horizontal_vessel": 1.0, "heat_exchanger": 1.0, "building": 0.0,
    "fired_heater": 3.0, "compressor": 2.0, "road": 0.0,
}
OPEN_TYPES = ("rack", "road")   # may only not be overlapped; no access-zone rules
# equipment that is lifted out for maintenance (motor, rotor, casing): nothing may stand above it
LIFT_TYPES = {"pump", "compressor"}
CRANE_REACH = 15.0              # m, mobile crane / bundle extractor reach from a road (default)
ROAD_NAME = re.compile(r"ROAD|WEG|STRAAT|ROUTE|STREET", re.I)

# pipe cost factor per piping class (multiplies size [in] x length [m]); override in YAML
DEFAULT_CLASS_FACTOR = {"A1": 1.0, "B1": 1.5, "C1": 2.5, "H1": 3.0, "R1": 4.0}


# ---------------------------------------------------------------- geometry
def rot2(u, v, deg):
    a = math.radians(deg)
    return (u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a))


def circle_poly(cx, cy, r, n=24):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def rect_poly(cx, cy, L, W, deg):
    pts = [(-L / 2, -W / 2), (L / 2, -W / 2), (L / 2, W / 2), (-L / 2, W / 2)]
    return [(cx + p[0], cy + p[1]) for p in (rot2(u, v, deg) for u, v in pts)]


def _axes(poly):
    out = []
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        nx, ny = -(y2 - y1), x2 - x1
        n = math.hypot(nx, ny) or 1.0
        out.append((nx / n, ny / n))
    return out


def polys_overlap(a, b, tol=1e-6):
    """Separating-axis test for convex polygons. Touching counts as no overlap."""
    for ax, ay in _axes(a) + _axes(b):
        pa = [x * ax + y * ay for x, y in a]
        pb = [x * ax + y * ay for x, y in b]
        if max(pa) <= min(pb) + tol or max(pb) <= min(pa) + tol:
            return False
    return True


def _inches(txt):
    """'10' -> 10.0, '1 1/2' -> 1.5, '3/4' -> 0.75"""
    tot = 0.0
    for part in str(txt).strip().split():
        if "/" in part:
            n, d = part.split("/")
            tot += float(n) / float(d)
        else:
            tot += float(part)
    return tot


def _dn_to_in(dn):
    v = float(str(dn).upper().replace("DN", ""))
    return v / 25.0


def _seg_dist(p, a, b):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def poly_distance(a, b):
    """Edge-to-edge distance between two convex polygons (0 if they overlap)."""
    if polys_overlap(a, b):
        return 0.0
    best = float("inf")
    for P, Q in ((a, b), (b, a)):
        for p in P:
            for i in range(len(Q)):
                best = min(best, _seg_dist(p, Q[i], Q[(i + 1) % len(Q)]))
    return best


def _bbox(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def bbox_gap(a, b):
    ax0, ay0, ax1, ay1 = _bbox(a)
    bx0, by0, bx1, by1 = _bbox(b)
    dx = max(0.0, max(ax0, bx0) - min(ax1, bx1))
    dy = max(0.0, max(ay0, by0) - min(ay1, by1))
    return math.hypot(dx, dy)


def point_in_poly(pt, poly):
    x, y = pt
    inside = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def poly_area(poly):
    a = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i - 1]
        x2, y2 = poly[i]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def seg_cross(p1, p2, q1, q2, eps=1e-9):
    """Proper crossing of two segments (touching at an end or along an edge is not a crossing)."""
    d1, d2 = _orient(q1, q2, p1), _orient(q1, q2, p2)
    d3, d4 = _orient(p1, p2, q1), _orient(p1, p2, q2)
    return ((d1 > eps and d2 < -eps) or (d1 < -eps and d2 > eps)) and \
           ((d3 > eps and d4 < -eps) or (d3 < -eps and d4 > eps))


def _on_edge(pt, poly, tol=1e-6):
    return any(_seg_dist(pt, poly[i - 1], poly[i]) <= tol for i in range(len(poly)))


def _edges_cross(a, b):
    for i in range(len(a)):
        for j in range(len(b)):
            if seg_cross(a[i - 1], a[i], b[j - 1], b[j]):
                return True
    return False


def poly_inside(inner, outer):
    """True if polygon `inner` lies inside polygon `outer`; `outer` may be concave (site boundary)."""
    if not all(point_in_poly(p, outer) or _on_edge(p, outer) for p in inner):
        return False
    return not _edges_cross(inner, outer)


def polys_intersect(a, b):
    """Overlap test that also works for concave polygons (site keep-out areas)."""
    ax0, ay0, ax1, ay1 = _bbox(a)
    bx0, by0, bx1, by1 = _bbox(b)
    if ax1 <= bx0 or bx1 <= ax0 or ay1 <= by0 or by1 <= ay0:
        return False
    if _edges_cross(a, b):
        return True
    ca = (sum(p[0] for p in a) / len(a), sum(p[1] for p in a) / len(a))
    cb = (sum(p[0] for p in b) / len(b), sum(p[1] for p in b) / len(b))
    return any(point_in_poly(p, b) and not _on_edge(p, b) for p in a + [ca]) or \
        any(point_in_poly(p, a) and not _on_edge(p, a) for p in b + [cb])


# ---------------------------------------------------------------- plot changes
def has_plot(data):
    """True if the input says how big the plot is (size or outline)."""
    p = data.get("plot") or {}
    return bool(p.get("size") or p.get("boundary"))


def estimate_plot(data):
    """First guess of a plot for equipment without a given plot: twice the area of all
    footprints with their access zones and pull areas, 1.4 : 1, and large enough for the
    items that have a fixed position. Used only as the start of the minimum-plot search."""
    defaults = data.get("defaults", {})
    items = [Equipment(d, defaults) for d in data["equipment"]]
    area, e_max, n_max, side = 0.0, 0.0, 0.0, 0.0
    for it in items:
        if it.type == "road":
            continue
        bw, bh = it.bbox_size()
        area += (bw + 2 * it.clearance) * (bh + 2 * it.clearance) + it.pull_len * it.W * bool(it.pull)
        side = max(side, bw + 2 * it.clearance, bh + 2 * it.clearance)
        if it.pos is not None and not it.raw.get("edge"):
            e_max = max(e_max, it.pos[0] + bw / 2)
            n_max = max(n_max, it.pos[1] + bh / 2)
    road = sum(float(it.raw.get("W", 0)) for it in items if it.type == "road" and it.raw.get("edge"))
    h = math.sqrt(2.0 * area / 1.4)
    w = 1.4 * h
    return [math.ceil(max(w, e_max, side) + road), math.ceil(max(h, n_max, side) + road)]


def auto_grid(a, length):
    """Grid lines from a, every 3..20 m, at most 8 bays, last line on the plot edge."""
    step = next((v for v in (3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50) if length / v <= 8), length)
    xs = [a + i * step for i in range(int(length // step) + 1)]
    if a + length - xs[-1] < 0.4 * step and len(xs) > 1:
        xs[-1] = a + length
    else:
        xs.append(a + length)
    return [round(x, 3) for x in xs]


def with_plot(data, size=None, boundary=None, keep_out=None, site=None, origin=None, scale=True):
    """Copy of the layout input with another plot: a rectangle (`size` E x N, m) or a site
    outline (`boundary`, list of [E, N]) with optional keep-out areas. The YAML layout's
    intent is mapped onto the new plot: fixed positions, zones, grid and rack length scale
    with the plot; anything that then does not fit is placed automatically (see the log)."""
    d = copy.deepcopy(data)
    p = dict(d.get("plot") or {})
    if not scale or not has_plot(data):
        p["from"] = None              # nothing to scale from: positions stay as written
    else:
        p.setdefault("from", [list(p.get("origin", [0, 0])), list(p.get("size"))])
    if size is not None:
        p["size"] = [float(size[0]), float(size[1])]
        p["origin"] = list(origin or (p["from"][0] if p.get("from") else p.get("origin", [0, 0])))
        p.pop("boundary", None)
    if boundary is not None:
        p["boundary"] = [[float(x), float(y)] for x, y in boundary]
    if keep_out is not None:
        p["keep_out"] = keep_out
    if site is not None:
        p["site"] = site
    p["override"] = True
    d["plot"] = p
    return d


class PlotTooSmall(Exception):
    """The equipment does not fit on the plot; `minimum` is a rectangle (E, N) in m that works."""

    def __init__(self, message, minimum=None, details=None):
        super().__init__(message)
        self.minimum = minimum
        self.details = details or []


# ---------------------------------------------------------------- model
class Equipment:
    def __init__(self, d, defaults):
        self.raw = d
        self.tag = d["tag"]
        self.name = d.get("name", "")
        self.type = d.get("type", "box")
        if self.type not in CYL_TYPES | RECT_TYPES:
            raise ValueError(f"{self.tag}: unknown type '{self.type}'")
        self.pos = d.get("pos")            # [E, N] or None -> auto-placed
        # fixed: kept where it is by auto_place() and optimize(); 'movable: true' lets the
        # optimizer move an item that has a starting position
        self.fixed = self.pos is not None and not d.get("movable", False)
        # follow: {tag: P-402A, offset: [0, 2.5]} - moves with its leader (spares,
        # items on the same structure); placed by the leader, never on its own
        self.follow = d.get("follow")
        if self.follow:
            self.fixed = False
        self.rot = float(d.get("rot", 0))
        self.clearance = float(d.get("clearance", DEFAULT_CLEARANCE.get(self.type, defaults.get("clearance", 1.0))))
        self.base_el = float(d.get("base_el", 0.0))
        self.cone = 0.0
        if self.is_cyl:
            self.D = float(d["D"])
            self.H = float(d.get("H", 3.0))      # cylindrical shell height
            self.cone = float(d.get("cone", 0.0))  # cyclone / hopper cone height (below shell)
            self.d_out = float(d.get("d_out", 0.25 * self.D))
            self.L, self.W = self.D, self.D
        elif self.type == "horizontal_vessel" or (self.type == "heat_exchanger" and "D" in d and "W" not in d):
            self.D = float(d["D"])
            self.L, self.W, self.H = float(d["L"]), self.D, self.D
            if "cl_el" in d:
                self.base_el = float(d["cl_el"]) - self.D / 2
        else:
            self.L = float(d.get("L", 0.0)) if self.type == "road" else float(d["L"])
            self.W = float(d["W"])
            self.H = float(d.get("H", 1.0))
        self.tiers = [float(t) for t in d.get("tiers", [])]   # rack levels (TOS)
        self.on_structure = bool(d.get("on_structure", False))
        # lifted out for maintenance: keep the space above it free ('lift: false' to switch off)
        self.lift = bool(d.get("lift", self.type in LIFT_TYPES))
        # tube-bundle pull area: 'pull: W' (or E) = local end of the channel; length = L
        self.pull = d.get("pull")
        self.pull_len = float(d.get("pull_length", self.L if not self.is_cyl else 0))
        self.bay = float(d.get("bay", 6.0))
        self.nozzles = d.get("nozzles", [])

    @property
    def is_cyl(self):
        return self.type in CYL_TYPES

    @property
    def top_el(self):
        if self.type == "rack":
            return max(self.tiers) if self.tiers else self.base_el + self.H
        return self.base_el + self.cone + self.H

    def footprint(self, pos=None, grow=0.0):
        e, n = pos or self.pos
        if self.is_cyl:
            return circle_poly(e, n, self.D / 2 + grow)
        return rect_poly(e, n, self.L + 2 * grow, self.W + 2 * grow, self.rot)

    def keep_clear(self, pos=None):
        """Areas that must stay free at grade (tube-bundle pull area)."""
        if not self.pull or self.is_cyl:
            return []
        e, n = pos or self.pos
        s = -1 if self.pull.upper() == "W" else 1
        u = s * (self.L / 2 + self.pull_len / 2)
        gu, gv = rot2(u, 0, self.rot)
        return [rect_poly(e + gu, n + gv, self.pull_len, self.W, self.rot)]

    def bbox_size(self):
        p = self.footprint((0, 0))
        xs, ys = [q[0] for q in p], [q[1] for q in p]
        return max(xs) - min(xs), max(ys) - min(ys)

    # ------------------------------------------------------------ nozzles
    def nozzle_list(self):
        """Global nozzle coordinates and outward direction vectors."""
        e0, n0 = self.pos
        out = []
        for nz in self.nozzles:
            proj = float(nz.get("proj", 0.15 if self.is_cyl else 0.10))
            face = nz.get("face", "shell" if self.is_cyl else "E")
            if "xyz" in nz:  # explicit override (local, relative to item origin)
                u, v, z = nz["xyz"]
                du, dv, dz = nz.get("dir", [0, 0, 1])
                gu, gv = rot2(u, v, 0 if self.is_cyl else self.rot)
                gd = rot2(du, dv, 0 if self.is_cyl else self.rot)
                x, y, zz, d = e0 + gu, n0 + gv, self.base_el + z, (gd[0], gd[1], dz)
            elif self.is_cyl:
                r = self.D / 2
                if face == "shell":
                    a = math.radians(float(nz.get("angle", 0)))
                    dx, dy = math.sin(a), math.cos(a)
                    z = self.base_el + float(nz.get("elev", self.cone + self.H / 2))
                    x, y, zz, d = e0 + (r + proj) * dx, n0 + (r + proj) * dy, z, (dx, dy, 0.0)
                elif face == "top":
                    off = float(nz.get("offset", 0))
                    a = math.radians(float(nz.get("angle", 0)))
                    x, y = e0 + off * math.sin(a), n0 + off * math.cos(a)
                    zz, d = self.top_el + proj, (0.0, 0.0, 1.0)
                elif face == "bottom":
                    x, y, zz, d = e0, n0, self.base_el - proj, (0.0, 0.0, -1.0)
                else:
                    raise ValueError(f"{self.tag}.{nz['id']}: face '{face}' not valid for cylinder")
            else:
                L, W = self.L, self.W
                off = float(nz.get("offset", 0))
                elev = float(nz.get("elev", self.H / 2))
                local = {
                    "E": ((L / 2 + proj, off), (1, 0)), "W": ((-L / 2 - proj, off), (-1, 0)),
                    "N": ((off, W / 2 + proj), (0, 1)), "S": ((off, -W / 2 - proj), (0, -1)),
                }
                if face in local:
                    (u, v), (du, dv) = local[face]
                    gu, gv = rot2(u, v, self.rot)
                    gd = rot2(du, dv, self.rot)
                    x, y, zz, d = e0 + gu, n0 + gv, self.base_el + elev, (gd[0], gd[1], 0.0)
                elif face in ("top", "bottom"):
                    u, v = nz.get("at", [off, 0])
                    gu, gv = rot2(u, v, self.rot)
                    zz = self.base_el + self.H + proj if face == "top" else self.base_el - proj
                    x, y, d = e0 + gu, n0 + gv, (0.0, 0.0, 1.0 if face == "top" else -1.0)
                else:
                    raise ValueError(f"{self.tag}.{nz['id']}: face '{face}' not valid")
            out.append({
                "equipment": self.tag, "id": nz["id"], "size": nz.get("size", ""),
                "service": nz.get("service", ""), "rating": nz.get("rating", ""),
                "E": round(x, 3), "N": round(y, 3), "EL": round(zz, 3),
                "dir": [round(c, 3) for c in d],
            })
        return out


class Layout:
    def __init__(self, data):
        self.data = data
        self.project = data.get("project", {})
        plot = data.get("plot", {})
        self.log = []
        # site outline (irregular plot) or rectangle
        self.boundary = [tuple(map(float, q)) for q in plot["boundary"]] if plot.get("boundary") else None
        if self.boundary:
            x0, y0, x1, y1 = _bbox(self.boundary)
            self.origin, self.size = [x0, y0], [round(x1 - x0, 3), round(y1 - y0, 3)]
        else:
            self.origin = [float(v) for v in plot.get("origin", [0, 0])]
            self.size = [float(v) for v in (plot.get("size") or estimate_plot(data))]
            if not plot.get("size"):
                self.log.append(f"no plot size given: first guess {self.size[0]:g} x {self.size[1]:g} m")
        self.keep_out = [{"name": k.get("name", f"KO-{n + 1}"),
                          "poly": [tuple(map(float, q)) for q in k["poly"]]}
                         for n, k in enumerate(plot.get("keep_out", []))]
        self.site = plot.get("site")
        self.override = bool(plot.get("override"))
        g = plot.get("grid") or {}
        self.grid_x = g.get("x") or auto_grid(self.origin[0], self.size[0])
        self.grid_y = g.get("y") or auto_grid(self.origin[1], self.size[1])
        self.step = float(plot.get("placement_step", 0.5))
        defaults = data.get("defaults", {})
        eq = data["equipment"]
        if self.override:
            eq = self._map_intent(plot, eq)
        self.items = [Equipment(d, defaults) for d in eq]
        self._place_edge_items()
        if self.override:
            self._release_misfits()
        self.by_tag = {i.tag: i for i in self.items}
        self.connections = data.get("connections", [])
        self.spacing = data.get("spacing", [])
        self.class_factor = {**DEFAULT_CLASS_FACTOR, **data.get("class_factor", {})}
        for c in self.connections:
            c["_w"] = self.line_weight(c)
        self._nzc = {}
        self._roads_cache = []
        self.opt_result = None

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls(yaml.safe_load(f))

    def plot_poly(self):
        if self.boundary:
            return list(self.boundary)
        e0, n0 = self.origin
        w, h = self.size
        return [(e0, n0), (e0 + w, n0), (e0 + w, n0 + h), (e0, n0 + h)]

    # ------------------------------------------------------------ another plot
    def _map_intent(self, plot, eq):
        """Scale the YAML layout (drawn for plot['from']) onto the new plot."""
        if not plot.get("from"):
            return eq
        (fe, fn), (fw, fh) = plot["from"]
        e0, n0 = self.origin
        sx, sy = self.size[0] / fw, self.size[1] / fh
        if abs(sx - 1) < 1e-9 and abs(sy - 1) < 1e-9 and [fe, fn] == list(self.origin):
            return eq
        M = lambda x, y: [e0 + (x - fe) * sx, n0 + (y - fn) * sy]
        out = []
        for d in eq:
            d = dict(d)
            if d.get("pos") is not None and not d.get("edge"):
                d["pos"] = [round(v * 2) / 2 for v in M(*d["pos"])]     # 0.5 m
            if d.get("zone"):
                a, b = M(*d["zone"][:2]), M(*d["zone"][2:])
                d["zone"] = a + b
            if d.get("type") in ("rack", "road") and "L" in d and not d.get("edge"):
                horiz = abs(math.cos(math.radians(float(d.get("rot", 0))))) > 0.5
                # whole 0.5 m, short enough that the rounded centre keeps it inside
                d["L"] = math.floor(float(d["L"]) * (sx if horiz else sy) * 2) / 2 - 0.5
            out.append(d)
        g = plot.get("grid") or {}
        if g.get("x"):
            self.grid_x = sorted({round(M(x, fn)[0] * 2) / 2 for x in g["x"]})
        if g.get("y"):
            self.grid_y = sorted({round(M(fe, y)[1] * 2) / 2 for y in g["y"]})
        if abs(sx - 1) > 1e-6 or abs(sy - 1) > 1e-6:
            self.log.append(f"plot changed from {fw:g} x {fh:g} m to {self.size[0]:g} x {self.size[1]:g} m: "
                            f"fixed positions, zones, grid and rack length scaled (E x{sx:.2f}, N x{sy:.2f})")
        return out

    def _place_edge_items(self):
        """Roads (or any rectangle) with 'edge: S|N|E|W' run along that plot edge;
        'L' (default: the full edge) and 'align: W|E|S|N|center' set their extent."""
        e0, n0 = self.origin
        w, h = self.size
        keep = []
        for it in self.items:
            edge = str(it.raw.get("edge", "")).upper()
            if not edge:
                keep.append(it)
                continue
            if self.boundary:
                self.log.append(f"{it.tag} (edge: {edge}) left out: the site is an outline; "
                                "draw roads on the site DXF (layer ROAD) to include them")
                continue
            al = str(it.raw.get("align", "center")).upper()
            if edge in ("S", "N"):
                L = min(float(it.raw.get("L") or w), w)
                x = e0 + L / 2 if al == "W" else e0 + w - L / 2 if al == "E" else e0 + w / 2
                y = n0 + it.W / 2 if edge == "S" else n0 + h - it.W / 2
                it.rot = 0.0
            else:
                L = min(float(it.raw.get("L") or h), h)
                y = n0 + L / 2 if al == "S" else n0 + h - L / 2 if al == "N" else n0 + h / 2
                x = e0 + it.W / 2 if edge == "W" else e0 + w - it.W / 2
                it.rot = 90.0
            it.L, it.pos, it.fixed = L, [round(x, 3), round(y, 3)], True
            keep.append(it)
        self.items = keep

    def _release_misfits(self):
        keep = []
        for it in self.items:
            if it.pos is None or it.follow or it.raw.get("edge"):
                keep.append(it)
                continue
            fp = it.footprint()
            if self._in_plot(fp) and self._access_in_plot(it) and not self._hits_keep_out(it):
                keep.append(it)
                continue
            if it.type == "road":
                self.log.append(f"{it.tag} left out: it does not fit on the new plot")
                continue
            self.log.append(f"{it.tag}: its fixed position does not fit on the new plot, placed automatically")
            it.pos, it.fixed = None, False
            keep.append(it)
        self.items = keep

    def _access_in_plot(self, item):
        """The maintenance / access zone around an item must be on the plot too."""
        if item.type in OPEN_TYPES or not item.clearance or item.pos is None:
            return True
        return self._in_plot(item.footprint(grow=item.clearance))

    def _hits_keep_out(self, item, pos=None):
        if not self.keep_out or item.type == "road":
            return None
        zones = [item.footprint(pos, grow=item.clearance if item.type not in OPEN_TYPES else 0.0)]
        zones += item.keep_clear(pos)
        for k in self.keep_out:
            if any(polys_intersect(z, k["poly"]) for z in zones):
                return k["name"]
        return None

    # ------------------------------------------------------------ rules
    @staticmethod
    def z_separated(a, b):
        """True if one item stands on a structure ('on_structure: true') entirely
        above the other, so their footprints may overlap in plan. A skirt or
        legs (base_el > 0 without on_structure) still occupy the ground."""
        if a.type == "road" or b.type == "road":      # nothing stands over a road
            return False
        # an item that is lifted out (pump, compressor) may not have anything above it
        return (a.on_structure and a.base_el >= b.top_el - 1e-6 and not b.lift) or \
               (b.on_structure and b.base_el >= a.top_el - 1e-6 and not a.lift)

    @staticmethod
    def above(a, b):
        """a stands on a structure above b."""
        return a.on_structure and a.base_el >= b.top_el - 1e-6

    @staticmethod
    def _sel(item, sel):
        return sel == "*" or sel == item.type or sel == item.tag or sel in item.raw.get("groups", [])

    def spacing_required(self, a, b):
        """Largest minimum edge-to-edge distance any spacing rule asks between a and b."""
        need = 0.0
        for r in self.spacing:
            ex = set(r.get("except", []))
            if a.tag in ex or b.tag in ex:
                continue
            if (self._sel(a, r["a"]) and self._sel(b, r["b"])) or \
                    (self._sel(b, r["a"]) and self._sel(a, r["b"])):
                need = max(need, float(r["min"]))
        return need

    def _pair_ok(self, a, fa, b, fb):
        """Clash, access-zone and spacing test between item a (footprint fa) and b."""
        need = self.spacing_required(a, b)
        if need > 0 and bbox_gap(fa, fb) < need and poly_distance(fa, fb) < need - 1e-6:
            return False
        if self.z_separated(a, b):
            return True
        if a.type in OPEN_TYPES or b.type in OPEN_TYPES:
            return not polys_overlap(fa, fb)
        ga = a.footprint(a.pos, a.clearance) if a.clearance else fa
        gb = b.footprint(b.pos, b.clearance) if b.clearance else fb
        if polys_overlap(fa, gb) or polys_overlap(ga, fb):
            return False
        return not (any(polys_overlap(z, fb) for z in a.keep_clear()) or
                    any(polys_overlap(z, fa) for z in b.keep_clear()))

    def _in_plot(self, fp):
        if self.boundary:
            return poly_inside(fp, self.boundary)
        e0, n0 = self.origin
        w, h = self.size
        return all(e0 - 1e-6 <= x <= e0 + w + 1e-6 and n0 - 1e-6 <= y <= n0 + h + 1e-6 for x, y in fp)

    def followers(self, item):
        return [i for i in self.items if i.follow and i.follow["tag"] == item.tag]

    def _sync(self, leader):
        for f in self.followers(leader):
            off = f.follow.get("offset", [0, 0])
            f.pos = [round(leader.pos[0] + off[0], 3), round(leader.pos[1] + off[1], 3)]

    def _placement_ok(self, item, pos, placed):
        fol = self.followers(item)
        if fol:
            keep = [(f, f.pos) for f in fol]
            old = item.pos
            item.pos = list(pos)
            self._sync(item)
            try:
                group = set([item] + fol)
                for f in fol:
                    if not self._single_ok(f, f.pos, [o for o in placed if o not in group]):
                        return False
                return self._single_ok(item, pos, [o for o in placed if o not in fol])
            finally:
                item.pos = old
                for f, fp_ in keep:
                    f.pos = fp_
        return self._single_ok(item, pos, placed)

    def _single_ok(self, item, pos, placed):
        zone = item.raw.get("zone")
        if zone and not (zone[0] <= pos[0] <= zone[2] and zone[1] <= pos[1] <= zone[3]):
            return False
        keep = item.pos
        item.pos = list(pos)
        try:
            fp = item.footprint()
            if not self._in_plot(fp) or not all(self._in_plot(z) for z in item.keep_clear()):
                return False
            if not self._access_in_plot(item):
                return False
            if self._hits_keep_out(item):
                return False
            for o in placed:
                if o is item or o.pos is None:
                    continue
                if not self._pair_ok(item, fp, o, o.footprint()):
                    return False
            return True
        finally:
            item.pos = keep

    def check(self):
        issues = []
        for it in self.items:
            if it.pos is None:
                continue
            if not self._in_plot(it.footprint()):
                issues.append(("ERROR", it.tag, "footprint outside plot limits"))
            if it.type not in OPEN_TYPES and not self._access_in_plot(it):
                issues.append(("WARN", it.tag, "access zone extends beyond plot limits"))
            ko = self._hits_keep_out(it)
            if ko:
                issues.append(("ERROR", it.tag, f"footprint or access zone on keep-out area {ko}"))
        for i, a in enumerate(self.items):
            for b in self.items[i + 1:]:
                fa, fb = a.footprint(), b.footprint()
                need = self.spacing_required(a, b)
                if need > 0:
                    dist = poly_distance(fa, fb)
                    if dist < need - 1e-6:
                        issues.append(("ERROR", f"{a.tag} / {b.tag}",
                                       f"spacing {dist:.1f} m < required {need:.1f} m"))
                lifted = [(x, y_) for x, y_ in ((a, b), (b, a)) if self.above(x, y_) and y_.lift]
                if lifted and polys_overlap(lifted[0][0].footprint(grow=0.3), lifted[0][1].footprint()):
                    x, y_ = lifted[0]
                    issues.append(("ERROR", f"{x.tag} / {y_.tag}",
                                   f"{x.tag} stands above {y_.tag}: it blocks lifting the "
                                   f"{y_.type} out for maintenance (keep the space above it free)"))
                    continue
                if self.z_separated(a, b):
                    continue
                if polys_overlap(fa, fb):
                    issues.append(("ERROR", f"{a.tag} / {b.tag}", "footprints overlap (clash)"))
                    continue
                if a.type in OPEN_TYPES or b.type in OPEN_TYPES:
                    continue
                for x, y_, fy in ((a, b, fb), (b, a, fa)):
                    if any(polys_overlap(z, fy) for z in x.keep_clear()):
                        issues.append(("ERROR", f"{x.tag} / {y_.tag}",
                                       f"{y_.tag} inside the tube-bundle pull area of {x.tag}"))
                if polys_overlap(a.footprint(grow=a.clearance), fb):
                    issues.append(("WARN", f"{a.tag} / {b.tag}",
                                   f"{b.tag} inside {a.tag} access zone ({a.clearance:.1f} m)"))
                elif polys_overlap(b.footprint(grow=b.clearance), fa):
                    issues.append(("WARN", f"{b.tag} / {a.tag}",
                                   f"{a.tag} inside {b.tag} access zone ({b.clearance:.1f} m)"))
        issues += self.check_access_from_roads()
        # nozzle end inside another item's footprint -> nozzle blocked
        for it in self.items:
            for nz in it.nozzle_list():
                for o in self.items:
                    if o is it or o.type in OPEN_TYPES:
                        continue
                    if point_in_poly((nz["E"], nz["N"]), o.footprint()) and o.base_el <= nz["EL"] <= o.top_el:
                        issues.append(("ERROR", f"{it.tag}.{nz['id']}", f"nozzle blocked by {o.tag}"))
        # connections refer to existing nozzles
        nzmap = self.nozzle_map()
        for c in self.connections:
            for end in (c["from"], c["to"]):
                if end not in nzmap:
                    issues.append(("ERROR", end, "connection end not found (TAG.NOZZLE)"))
        return issues

    def roads(self):
        """Road outlines: road items and site keep-out areas from a road layer."""
        out = [(it.tag, it.footprint()) for it in self.items if it.type == "road" and it.pos is not None]
        out += [(k["name"], k["poly"]) for k in self.keep_out if ROAD_NAME.search(k["name"])]
        return out

    def check_access_from_roads(self):
        """Mobile crane access for items that are lifted out, and bundle pull areas that a
        crane or bundle extractor can reach from a road (Bausbacher & Hunt; GAP 2.5.2)."""
        reach = float(self.data.get("rules", {}).get("crane_reach", CRANE_REACH))
        need = [it for it in self.items if it.pos is not None and (it.lift or it.keep_clear())]
        if not need:
            return []
        roads = self.roads()
        if not roads:
            return [("INFO", "-", "no roads in the layout: crane access to "
                     + ", ".join(it.tag for it in need)
                     + " (lifting / bundle pulling) not checked - add a road or a site DXF road layer")]
        out = []
        for it in need:
            if it.lift:
                d, rd = min((poly_distance(it.footprint(), p), n) for n, p in roads)
                if d > reach + 1e-6:
                    out.append(("WARN", it.tag, f"{d:.1f} m from the nearest road ({rd}): beyond "
                                f"{reach:.0f} m crane reach for lifting the {it.type} out"))
            for z in it.keep_clear():
                d, rd = min((poly_distance(z, p), n) for n, p in roads)
                if d > reach + 1e-6:
                    out.append(("WARN", it.tag, f"tube-bundle pull area {d:.1f} m from the nearest "
                                f"road ({rd}): beyond {reach:.0f} m - point the pull area towards a road"))
        return out

    # ------------------------------------------------------------ piping cost
    def line_weight(self, c):
        """Cost weight per metre of a connection: size [in] x class factor
        (x 1.15 if insulated). Size and class come from the line tag
        (6"-P-00101-B1-H) or from 'size' / 'class' keys."""
        size, cls, ins = None, c.get("class"), c.get("insulation")
        m = re.match(r'^(\d+(?:\s\d/\d)?|\d/\d)"-[A-Z]+-\d+-([A-Z0-9]+)(?:-([A-Z]+))?$', c.get("line", ""))
        if m:
            size = _inches(m.group(1))
            cls = cls or m.group(2)
            ins = ins or m.group(3)
        if c.get("size"):
            size = _inches(str(c["size"]).replace("DN", "").rstrip('"')) if '"' in str(c["size"]) \
                else _dn_to_in(c["size"])
        size = size or 2.0
        f = self.class_factor.get(cls, 1.0)
        return size * f * (1.15 if ins and ins not in ("N",) else 1.0)

    def _nz_xyz(self, key):
        tag, nid = key.split(".", 1)
        it = self.by_tag[tag]
        cache = self._nzc.get(tag)
        if cache is None or cache[0] != tuple(it.pos):
            cache = (tuple(it.pos), {n["id"]: (n["E"], n["N"], n["EL"]) for n in it.nozzle_list()})
            self._nzc[tag] = cache
        return cache[1][nid]

    def pipe_cost(self):
        """(weighted cost, total length m) of all connections, Manhattan estimate."""
        cost = length = 0.0
        for c in self.connections:
            a, b = self._nz_xyz(c["from"]), self._nz_xyz(c["to"])
            L = abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
            length += L
            cost += L * c["_w"]
        return cost, length

    def reach_excess(self):
        """Sum of metres by which pumps, compressors and bundle pull areas lie beyond the
        crane reach from the nearest road (0 when there are no roads)."""
        roads = self._roads_cache
        if not roads:
            return 0.0
        reach = self._reach
        ex = 0.0
        for it in self._reach_items:
            areas = ([it.footprint()] if it.lift else []) + it.keep_clear()
            for z in areas:
                d = min(poly_distance(z, p) for p in roads)
                if d > reach:
                    ex += d - reach
        return ex

    def objective(self):
        """Optimiser objective: weighted piping cost + a penalty for crane reach."""
        cost, _ = self.pipe_cost()
        return cost + self._reach_w * self.reach_excess() if self._roads_cache else cost

    def optimize(self, iters=30000, seed=7, step=None):
        """Simulated annealing on the positions of the movable items: minimise the
        weighted piping cost while keeping every placement rule (plot, zones,
        clashes, access zones, spacing). Items with a fixed position stay put."""
        mov = [i for i in self.items if not i.fixed and not i.follow]
        if not mov:
            return None
        st = step or self.step
        rng = random.Random(seed)
        self._roads_cache = [p for _, p in self.roads()]
        self._reach = float(self.data.get("rules", {}).get("crane_reach", CRANE_REACH))
        self._reach_items = [i for i in self.items if i.lift or i.pull]
        # one metre beyond crane reach costs as much as a metre of the costliest line x 2
        self._reach_w = 2.0 * max([c["_w"] for c in self.connections] or [1.0])
        start, _ = self.pipe_cost()
        cur = self.objective()
        best, best_pos = cur, {i.tag: list(i.pos) for i in mov}
        T0 = max(cur * 0.01, 1.0)
        snap = lambda v: round(round(v / st) * st, 3)
        for k in range(iters):
            frac = k / iters
            T = T0 * (1 - frac) ** 2 + 1e-6
            it = rng.choice(mov)
            old = list(it.pos)
            if rng.random() < 0.12:            # swap with a movable item of the same type
                mates = [m for m in mov if m is not it and m.type == it.type]
                if not mates:
                    continue
                o = rng.choice(mates)
                o_old = list(o.pos)
                it.pos, o.pos = o_old, old
                self._sync(it)
                self._sync(o)
                ok = self._placement_ok(it, it.pos, self.items) and \
                    self._placement_ok(o, o.pos, self.items)
                if ok:
                    new = self.objective()
                if not ok or not (new <= cur or rng.random() < math.exp(-(new - cur) / T)):
                    it.pos, o.pos = old, o_old
                    self._sync(it)
                    self._sync(o)
                    continue
                cur = new
            else:
                r = max(st, 8.0 * (1 - frac))
                cand = [snap(old[0] + rng.uniform(-r, r)), snap(old[1] + rng.uniform(-r, r))]
                if not self._placement_ok(it, cand, self.items):
                    continue
                it.pos = cand
                self._sync(it)
                new = self.objective()
                if new <= cur or rng.random() < math.exp(-(new - cur) / T):
                    cur = new
                else:
                    it.pos = old
                    self._sync(it)
                    continue
            if cur < best - 1e-9:
                best, best_pos = cur, {i.tag: list(i.pos) for i in mov}
        for i in mov:
            i.pos = best_pos[i.tag]
            self._sync(i)
        best, length = self.pipe_cost()
        self.opt_result = {"start_cost": round(start, 1), "best_cost": round(best, 1),
                           "saving_pct": round(100 * (start - best) / start, 1) if start else 0.0,
                           "length_m": round(length, 1), "iterations": iters, "seed": seed}
        self.log.append(f"optimised {len(mov)} items: weighted piping cost {start:.0f} -> "
                        f"{best:.0f} ({self.opt_result['saving_pct']:.1f} % lower), "
                        f"total length {length:.0f} m")
        return self.opt_result

    # ------------------------------------------------------------ auto placement
    def _anchor_points(self, item):
        """Positions of already-placed items connected to `item` (for scoring)."""
        pts = []
        for c in self.connections:
            ends = [c["from"].split(".")[0], c["to"].split(".")[0]]
            if item.tag in ends:
                other = ends[1] if ends[0] == item.tag else ends[0]
                o = self.by_tag.get(other)
                if o is not None and o.pos is not None:
                    pts.append(o.pos)
        if item.raw.get("near"):
            o = self.by_tag[item.raw["near"]]
            if o.pos is not None:
                pts.append(o.pos)
                pts.append(o.pos)  # double weight
        return pts

    def auto_place(self):
        for i in self.items:                      # leaders that already have a position
            if i.pos is not None and not i.follow:
                self._sync(i)
        placed = [i for i in self.items if i.pos is not None]
        todo = [i for i in self.items if i.pos is None and not i.follow]
        e0, n0 = self.origin
        w, h = self.size
        while todo:
            # place first the item with the strongest ties to what is already placed
            todo.sort(key=lambda i: -len(self._anchor_points(i)))
            it = todo.pop(0)
            bw, bh = it.bbox_size()
            anchors = self._anchor_points(it)
            if not anchors:  # 2-hop: go near whatever its (unplaced) neighbours connect to
                for c in self.connections:
                    ends = [c["from"].split(".")[0], c["to"].split(".")[0]]
                    if it.tag in ends:
                        nb = self.by_tag.get(ends[1] if ends[0] == it.tag else ends[0])
                        if nb is not None:
                            anchors += self._anchor_points(nb)
            zone = it.raw.get("zone")  # [Emin, Nmin, Emax, Nmax] allowed area for the centre
            best, best_s = None, None
            st = self.step
            ne, nn = int(w / st) + 1, int(h / st) + 1
            for i in range(ne):
                for j in range(nn):
                    p = (e0 + i * st, n0 + j * st)
                    if p[0] - bw / 2 < e0 or p[0] + bw / 2 > e0 + w or p[1] - bh / 2 < n0 or p[1] + bh / 2 > n0 + h:
                        continue
                    if zone and not (zone[0] <= p[0] <= zone[2] and zone[1] <= p[1] <= zone[3]):
                        continue
                    if anchors:
                        s = sum(abs(p[0] - a[0]) + abs(p[1] - a[1]) for a in anchors)
                    else:
                        s = (p[0] - e0) + 0.5 * (p[1] - n0)
                    if best_s is not None and s >= best_s:
                        continue
                    if self._placement_ok(it, p, placed):
                        best, best_s = p, s
            if best is None:
                raise RuntimeError(f"auto_place: no free position for {it.tag}")
            it.pos = [round(best[0], 3), round(best[1], 3)]
            placed.append(it)
            self._sync(it)
            placed += self.followers(it)
            self.log.append(f"auto-placed {it.tag} at E {it.pos[0]:.3f} N {it.pos[1]:.3f}")

    # ------------------------------------------------------------ outputs
    def nozzle_map(self):
        m = {}
        for it in self.items:
            for nz in it.nozzle_list():
                m[f"{it.tag}.{nz['id']}"] = nz
        return m

    def connection_table(self):
        nzmap = self.nozzle_map()
        rows = []
        for c in self.connections:
            a, b = nzmap.get(c["from"]), nzmap.get(c["to"])
            if not a or not b:
                continue
            manh = abs(a["E"] - b["E"]) + abs(a["N"] - b["N"]) + abs(a["EL"] - b["EL"])
            rows.append({"line": c.get("line", ""), "from": c["from"], "to": c["to"],
                         "size": c.get("size", a["size"]), "service": c.get("service", ""),
                         "est_length_m": round(manh, 1)})
        return rows

    def routing_input(self):
        """Everything the next step (pipe routing) needs."""
        return {
            "project": self.project,
            "units": "m; E=x east, N=y north, EL=z up",
            "plot": {"origin": self.origin, "size": self.size,
                     **({"boundary": [list(q) for q in self.boundary]} if self.boundary else {}),
                     **({"keep_out": [{"name": k["name"], "poly": [list(q) for q in k["poly"]]}
                                      for k in self.keep_out]} if self.keep_out else {}),
                     **({"site": self.site} if self.site else {})},
            "equipment": [{
                "tag": i.tag, "name": i.name, "type": i.type, "pos": i.pos, "rot": i.rot,
                "base_el": i.base_el, "top_el": round(i.top_el, 3),
                "footprint": [[round(x, 3), round(y, 3)] for x, y in i.footprint()],
                "clearance": i.clearance,
                "access": [[round(x, 3), round(y, 3)] for x, y in i.footprint(grow=i.clearance)],
                "keep_clear": [[[round(x, 3), round(y, 3)] for x, y in z] for z in i.keep_clear()],
                "on_structure": i.on_structure,
                **({"tiers": i.tiers, "L": i.L, "W": i.W, "bay": i.bay} if i.type == "rack" else {}),
            } for i in self.items],
            "nozzles": [nz for i in self.items for nz in i.nozzle_list()],
            "connections": self.connection_table(),
        }


# ---------------------------------------------------------------- does it fit?
FIT_WORDS = ("plot limits", "keep-out")


def try_fit(data, strict=None):
    """Auto-place on the plot in `data`. Returns (ok, layout, reasons).
    strict: every rule error means 'does not fit' (default when the plot was changed from the
    YAML, because then the scaled fixed positions are this tool's doing); otherwise only
    errors about the plot limits and keep-out areas count."""
    lay = Layout(copy.deepcopy(data))
    if strict is None:
        strict = lay.override
    try:
        lay.auto_place()
    except RuntimeError as e:
        return False, lay, [str(e).replace("auto_place: ", "")]
    bad = [f"{t}: {m}" for s, t, m in lay.check()
           if (s == "ERROR" and (strict or any(w in m for w in FIT_WORDS))) or
           (strict and "beyond plot limits" in m)]
    return not bad, lay, bad


def minimum_plot(data, start=None, progress=None, scale=True):
    """Smallest rectangle in which the tool can place every item with all rules met.

    Searches plots with the proportions of `start` (default: the plot in the YAML), then trims
    each side. The answer is for this tool's placement (whole metres), not a proof that nothing
    smaller exists. Returns (E, N) or None when even 4 x the start size does not work."""
    base = copy.deepcopy(data)
    p = base.setdefault("plot", {})
    p.pop("boundary", None)
    p.pop("keep_out", None)
    w0, h0 = start or Layout(base).size
    cache = {}

    def ok(W, H):
        W, H = math.ceil(W), math.ceil(H)
        if (W, H) not in cache:
            res = try_fit(with_plot(base, size=(W, H), scale=scale))[0]
            cache[(W, H)] = res
            if progress:
                progress(f"  trying {W} x {H} m ... {'fits' if res else 'does not fit'}")
        return cache[(W, H)]

    lo, hi = None, 1.0
    if ok(w0, h0):
        lo = 0.35
    else:
        lo = 1.0
        while not ok(w0 * hi * 1.3, h0 * hi * 1.3):
            hi *= 1.3
            if hi > 4:
                return None
        lo, hi = hi, hi * 1.3
    for _ in range(5):
        mid = (lo + hi) / 2
        if ok(w0 * mid, h0 * mid):
            hi = mid
        else:
            lo = mid
    W, H = math.ceil(w0 * hi), math.ceil(h0 * hi)
    for axis in (0, 1):
        a, b = 0.7 * (W, H)[axis], float((W, H)[axis])
        for _ in range(4):
            m = (a + b) / 2
            if ok(m, H) if axis == 0 else ok(W, m):
                b = m
            else:
                a = m
        if axis == 0:
            W = math.ceil(b)
        else:
            H = math.ceil(b)
    return W, H
