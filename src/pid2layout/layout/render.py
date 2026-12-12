"""
pid2layout.layout.render - drawing outputs for pid2layout.layout.core.Layout:
  * A3 sheet SVG (plot plan + elevation looking North, grid, north arrow,
    scale bar, equipment list, legend, title block)
  * DXF (R12 ASCII, plan + elevation, layered)
  * 3D viewer (single HTML page, three.js)
"""
import datetime
import html
import json
import re
import math

from .core import CYL_TYPES, rot2

SCALES = [20, 25, 50, 75, 100, 125, 150, 200, 250, 300, 400, 500, 750, 1000]
FONT = "Arial, Helvetica, DejaVu Sans, sans-serif"


def esc(s):
    return html.escape(str(s), quote=True)


class Sheet:
    W, H = 420.0, 297.0          # A3 landscape, mm
    RIGHT = 325.0                # start of right information column

    # PFD colour families (same tints as the PFD / P&ID generator) and stream colours
    FAMILY_FILL = {"vessel": "#edf2fa", "column": "#ecf0fa", "hx": "#e6fcfe", "rot": "#f3f4ed",
                   "reactor": "#fff1e2", "tank": "#eef3f7", "fired": "#ffeae6", "solid": "#f0f4eb"}
    FAMILY_EDGE = {"vessel": "#5b7bb5", "column": "#5b6fb5", "hx": "#1e9fb0", "rot": "#6b705a",
                   "reactor": "#c07a2c", "tank": "#5f7d93", "fired": "#c0392b", "solid": "#6b8a4f"}
    SERVICE_COLOR = {"liquid": "#2349ac", "gas": "#2a8a3e", "steam": "#bf3c0e", "cw": "#0284c7",
                     "flare": "#2a8a3e", "utility": "#606e84"}
    COMMODITY = {"LPS": "steam", "MPS": "steam", "HPS": "steam", "LPC": "steam", "MPC": "steam",
                 "BFW": "steam", "CWS": "cw", "CWR": "cw", "FL": "flare", "PRV": "flare",
                 "FG": "gas", "NG": "gas", "N": "utility", "IA": "utility"}

    @staticmethod
    def fam(it):
        """PFD equipment family of an item (type first, then tag prefix)."""
        t, pre = it.type, it.tag.split("-")[0].upper()
        if t == "fired_heater" or pre == "H":
            return "fired"
        if t in ("pump", "fan", "compressor") or pre in ("P", "K", "C", "F", "B"):
            return "rot"
        if t == "column" or pre == "T":
            return "column"
        if pre == "R":
            return "reactor"
        if t == "heat_exchanger" or pre == "E":
            return "hx"
        if t in ("tank", "silo"):
            return "tank"
        if t in ("cyclone",):
            return "solid"
        return "vessel"

    def svc(self, c):
        """Stream service of a connection: 'service' key, else line-tag commodity, else liquid."""
        if c.get("service"):
            return c["service"]
        parts = c.get("line", "").split("-")
        return self.COMMODITY.get(parts[1], "liquid") if len(parts) > 1 else "liquid"

    def __init__(self, layout, color=False, lines=True):
        self.color = color
        self.lines = lines
        self.lay = layout
        self.out = []
        self.occupied, self.labels, self.elabels = [], [], []
        e0, n0 = layout.origin
        w, h = layout.size
        self.hz = max(i.top_el for i in layout.items) + 1.5
        avail_w = self.RIGHT - 8 - 40
        avail_h = 262 - 12 - 26 - 10
        for s in SCALES:
            k = 1000.0 / s
            if w * k <= avail_w and (h + self.hz) * k <= avail_h:
                break
        self.scale, self.k = s, 1000.0 / s
        used_w = w * self.k
        self.px0 = 30 + (avail_w - used_w) / 2
        self.py0 = 32.0
        self.ground_y = self.py0 + h * self.k + 26 + self.hz * self.k

    # coordinate transforms ---------------------------------------------------
    def X(self, e):
        return self.px0 + (e - self.lay.origin[0]) * self.k

    def Y(self, n):
        return self.py0 + (self.lay.origin[1] + self.lay.size[1] - n) * self.k

    def Z(self, z):
        return self.ground_y - z * self.k

    # primitives ---------------------------------------------------------------
    def add(self, s):
        self.out.append(s)

    def line(self, x1, y1, x2, y2, cls="thin"):
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" class="{cls}"/>')

    def rect(self, x, y, w, h, cls="eq"):
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" class="{cls}"/>')

    def poly(self, pts, cls="eq", close=True):
        tag = "polygon" if close else "polyline"
        p = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        self.add(f'<{tag} points="{p}" class="{cls}"/>')

    def circle(self, cx, cy, r, cls="eq"):
        self.add(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" class="{cls}"/>')

    def text(self, x, y, s, size=2.0, anchor="start", weight="normal", cls="", rot=None):
        tr = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot is not None else ""
        c = f' class="{cls}"' if cls else ""
        self.add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" '
                 f'font-weight="{weight}"{c}{tr}>{esc(s)}</text>')

    # sheet parts ---------------------------------------------------------------
    def frame(self):
        self.rect(10, 10, 400, 277, "frame")
        self.line(self.RIGHT, 10, self.RIGHT, 287, "frame")

    def grid(self):
        lay = self.lay
        e0, n0 = lay.origin
        w, h = lay.size
        top, bot = self.py0 - 8, self.Y(n0) + 4
        left, right = self.px0 - 8, self.X(e0 + w) + 4
        for i, gx in enumerate(lay.grid_x):
            x = self.X(gx)
            self.line(x, top + 3.5, x, bot, "grid")
            self.line(x, self.ground_y + 3, x, self.Z(self.hz - 0.3), "grid")
            self.circle(x, top, 3.5, "bubble")
            self.text(x, top + 1.1, str(i + 1), 3.0, "middle", "bold")
            self.circle(x, self.ground_y + 6.5, 3.5, "bubble")
            self.text(x, self.ground_y + 7.6, str(i + 1), 3.0, "middle", "bold")
        for a, b in zip(lay.grid_x, lay.grid_x[1:]):
            xm = (self.X(a) + self.X(b)) / 2
            self.line(self.X(a), top + 5, self.X(b), top + 5, "dim")
            self.text(xm, top + 4.3, f"{(b - a) * 1000:.0f}", 1.8, "middle")
        for j, gy in enumerate(lay.grid_y):
            y = self.Y(gy)
            self.line(left + 3.5, y, right, y, "grid")
            self.circle(left, y, 3.5, "bubble")
            self.text(left, y + 1.1, chr(ord("A") + j), 3.0, "middle", "bold")
        for a, b in zip(lay.grid_y, lay.grid_y[1:]):
            ym = (self.Y(a) + self.Y(b)) / 2
            self.line(left + 5, self.Y(a), left + 5, self.Y(b), "dim")
            self.text(left + 4.3, ym, f"{(b - a) * 1000:.0f}", 1.8, "middle", rot=-90)
        pp = [(self.X(x), self.Y(y)) for x, y in lay.plot_poly()]
        self.poly(pp, "plot")
        top_left = min(lay.plot_poly(), key=lambda q: (-q[1], q[0]))
        self.text(self.X(top_left[0]) + 1, self.Y(top_left[1]) - 1.2,
                  "SITE BOUNDARY" if lay.boundary else "PLOT LIMIT", 1.8, cls="note")

    # plan ------------------------------------------------------------------------
    def plan(self):
        lay = self.lay
        self.text(self.px0, 20, f"PLOT PLAN  (SCALE 1:{self.scale})", 3.2, weight="bold")
        # existing buildings / keep-out areas from the site drawing
        for k in lay.keep_out:
            self.poly([(self.X(x), self.Y(y)) for x, y in k["poly"]], "keepout")
            cx = sum(q[0] for q in k["poly"]) / len(k["poly"])
            cy = sum(q[1] for q in k["poly"]) / len(k["poly"])
            self.text(self.X(cx), self.Y(cy) + 0.6, k["name"], 1.6, "middle", cls="note")
        # access zones first
        for it in lay.items:
            if it.clearance > 0:
                self.poly([(self.X(x), self.Y(y)) for x, y in it.footprint(grow=it.clearance)], "access")
        # roads
        for it in [i for i in lay.items if i.type == "road"]:
            pts = [(self.X(x), self.Y(y)) for x, y in it.footprint()]
            self.poly(pts, "road")
            rx, ry = self.X(it.pos[0]), self.Y(it.pos[1])
            horiz = abs(math.cos(math.radians(it.rot))) > 0.7
            L = it.L * self.k
            if horiz:
                self.line(rx - L / 2, ry, rx + L / 2, ry, "roadcl")
            else:
                self.line(rx, ry - L / 2, rx, ry + L / 2, "roadcl")
            self.text(rx, ry - 0.8, f"{it.name.upper()} ({it.W:g} m)", 1.8, "middle", cls="note")
            self.labels.append((rx - 20, ry - 3, rx + 20, ry + 1))
        # tube-bundle pull areas
        for it in lay.items:
            for z in it.keep_clear():
                pts = [(self.X(x), self.Y(y)) for x, y in z]
                self.poly(pts, "pull")
                cxp = sum(p[0] for p in pts) / 4
                cyp = sum(p[1] for p in pts) / 4
                self.text(cxp, cyp + 0.6, "PULL", 1.4, "middle", cls="note")
        # racks
        for it in [i for i in lay.items if i.type == "rack"]:
            self.poly([(self.X(x), self.Y(y)) for x, y in it.footprint()], "rack")
            n_bays = max(1, round(it.L / it.bay))
            for b in range(n_bays + 1):
                u = -it.L / 2 + b * it.L / n_bays
                for v in (-it.W / 2, it.W / 2):
                    gu, gv = rot2(u, v, it.rot)
                    cx, cy = self.X(it.pos[0] + gu), self.Y(it.pos[1] + gv)
                    self.rect(cx - 0.9, cy - 0.9, 1.8, 1.8, "col")
            tos = " / ".join(f"+{t:.3f}" for t in it.tiers)
            self.text(self.X(it.pos[0]), self.Y(it.pos[1]) - 0.6, f"{it.tag}  {it.name}", 2.2, "middle", "bold")
            self.text(self.X(it.pos[0]), self.Y(it.pos[1]) + 2.4, f"TOS EL {tos}", 1.8, "middle")
            rx, ry = self.X(it.pos[0]), self.Y(it.pos[1])
            self.labels.append((rx - 22, ry - 3.5, rx + 22, ry + 3.5))
        # equipment
        for it in [i for i in lay.items if i.type not in ("rack", "road")]:
            self.plan_item(it)
        # connections
        nzmap = lay.nozzle_map()
        for c in (lay.connections if self.lines else []):
            a, b = nzmap.get(c["from"]), nzmap.get(c["to"])
            if not a or not b:
                continue
            x1, y1, x2, y2 = self.X(a["E"]), self.Y(a["N"]), self.X(b["E"]), self.Y(b["N"])
            self.line(x1, y1, x2, y2, f"conn svc-{self.svc(c)}")
        self.plan_labels()
        # nozzles
        show_id = self.k >= 3.5
        for it in lay.items:
            for nz in it.nozzle_list():
                x, y = self.X(nz["E"]), self.Y(nz["N"])
                self.circle(x, y, 0.7, "noz")
                dx, dy = nz["dir"][0], -nz["dir"][1]
                if abs(dx) + abs(dy) < 0.1:
                    if it.is_cyl:
                        continue  # top/bottom nozzle on vessel axis: shown in elevation only
                    dx, dy = (0.7, -0.7) if nz["dir"][2] > 0 else (0.7, 0.7)
                if show_id:
                    self.text(x + dx * 2.6, y + dy * 2.6 + 0.6, nz["id"], 1.6, "middle", cls="nozt")

    def plan_item(self, it):
        X, Y, k = self.X, self.Y, self.k
        e, n = it.pos
        cx, cy = X(e), Y(n)
        fp = [(X(x), Y(y)) for x, y in it.footprint()]
        if it.is_cyl:
            r = it.D / 2 * k
            self.circle(cx, cy, r, f"eq fam-{self.fam(it)}")
            if it.type == "stack":
                self.circle(cx, cy, max(r - 0.8, r * 0.75), "thin")
            if it.type == "cyclone":
                self.circle(cx, cy, it.d_out / 2 * k * 1.6, "hid")
            ext = r + 2.0
            self.line(cx - ext, cy, cx + ext, cy, "cl")
            self.line(cx, cy - ext, cx, cy + ext, "cl")
        else:
            self.poly(fp, ("eqs" if it.on_structure else "eq") + f" fam-{self.fam(it)}")
            if it.type == "pump":
                # motor / pump split line at 45 % of length
                a = rot2(-it.L / 2 + 0.45 * it.L, -it.W / 2, it.rot)
                b = rot2(-it.L / 2 + 0.45 * it.L, it.W / 2, it.rot)
                self.line(X(e + a[0]), Y(n + a[1]), X(e + b[0]), Y(n + b[1]), "thin")
                m = rot2(-it.L / 2 + 0.22 * it.L, 0, it.rot)
                self.text(X(e + m[0]), Y(n + m[1]) + 0.7, "M", 1.8, "middle")
            elif it.type == "fan":
                self.circle(cx, cy, min(it.L, it.W) / 2 * k * 0.8, "thin")
            elif it.type == "compressor":
                a, b = it.L / 2 * 0.7, it.W / 2 * 0.7
                pts = [rot2(-a, -b, it.rot), rot2(a, -b * 0.5, it.rot), rot2(a, b * 0.5, it.rot),
                       rot2(-a, b, it.rot)]
                self.poly([(X(e + u), Y(n + v)) for u, v in pts], "thin")
            elif it.type == "fired_heater":
                x0, y0 = min(p[0] for p in fp), min(p[1] for p in fp)
                x1, y1 = max(p[0] for p in fp), max(p[1] for p in fp)
                step = 3.0
                t = x0 + step
                while t < x1:
                    self.line(t, y0, t, y1, "hatch")
                    t += step
                self.text(cx, cy + min(it.bbox_size()) * k / 2 - 1.2, "FIRED", 1.6, "middle",
                          cls="note")
            elif it.type in ("horizontal_vessel", "heat_exchanger"):
                for s in (-1, 1):
                    a = rot2(s * (it.L / 2 - it.D * 0.25), -it.W / 2, it.rot)
                    b = rot2(s * (it.L / 2 - it.D * 0.25), it.W / 2, it.rot)
                    self.line(X(e + a[0]), Y(n + a[1]), X(e + b[0]), Y(n + b[1]), "thin")
        xs, ys = [p[0] for p in fp], [p[1] for p in fp]
        self.occupied.append((min(xs), min(ys), max(xs), max(ys)))

    @staticmethod
    def _hit(b, boxes):
        return any(b[0] < o[2] and b[2] > o[0] and b[1] < o[3] and b[3] > o[1] for o in boxes)

    def plan_labels(self):
        """Tag + coordinates for every item, placed where they hit nothing."""
        k = self.k
        items = sorted([i for i in self.lay.items if i.type not in ("rack", "road")],
                       key=lambda i: -i.bbox_size()[0] * i.bbox_size()[1])
        for it in items:
            e, n = it.pos
            cx, cy = self.X(e), self.Y(n)
            bw, bh = (v * k for v in it.bbox_size())
            coord = f"E {e:.2f}  N {n:.2f}"
            tw = max(len(it.tag) * 1.45, len(coord) * 0.78) + 1.0
            th = 4.6
            own = (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2)
            others = [o for o in self.occupied if o != own]
            cands = []
            if bw > tw + 1 and bh > th + 1:
                cands.append((cx, cy - th / 2 + 2.0, False))
            for dy in (0, 3, 6, 9):
                cands += [(cx, cy + bh / 2 + 3.0 + dy, False), (cx, cy - bh / 2 - th + 1.6 - dy, False)]
            for dx in (0, 4, 8):
                cands += [(cx + bw / 2 + tw / 2 + 1.5 + dx, cy, False),
                          (cx - bw / 2 - tw / 2 - 1.5 - dx, cy, False)]
            for r in (14, 20, 26):
                for ax, ay in ((1, 1), (-1, 1), (1, -1), (-1, -1), (0, 1), (0, -1)):
                    cands.append((cx + ax * r, cy + ay * r * 0.7, True))
            chosen = None
            for x, y, lead in cands:
                box = (x - tw / 2, y - 2.6, x + tw / 2, y + th - 2.6)
                inside_own = box[0] >= own[0] and box[2] <= own[2] and box[1] >= own[1] and box[3] <= own[3]
                blockers = others if inside_own else self.occupied
                if not self._hit(box, blockers + self.labels):
                    chosen = (x, y, lead, box)
                    break
            if chosen is None:
                x, y = cx, cy + bh / 2 + 3.0
                chosen = (x, y, False, (x - tw / 2, y - 2.6, x + tw / 2, y + th - 2.6))
            x, y, lead, box = chosen
            if lead:
                self.line(cx, cy, x, y - 2.8 if y > cy else y + th - 2.4, "lead")
            self.labels.append(box)
            self.text(x, y, it.tag, 2.3, "middle", "bold", cls="tag")
            self.text(x, y + 2.0, coord, 1.3, "middle", cls="coord")

    # elevation ----------------------------------------------------------------------
    def elevation(self):
        lay = self.lay
        e0 = lay.origin[0]
        w = lay.size[0]
        self.text(self.px0, self.Z(self.hz) - 4, f"ELEVATION LOOKING NORTH  (SCALE 1:{self.scale})", 3.2, weight="bold")
        # height axis
        xa = self.X(e0) - 6
        top = math.floor(self.hz)
        self.line(xa, self.Z(0), xa, self.Z(top), "thin")
        for z in range(0, top + 1):
            self.line(xa - (1.2 if z % 2 == 0 else 0.6), self.Z(z), xa, self.Z(z), "thin")
            if z % 2 == 0:
                self.text(xa - 1.8, self.Z(z) + 0.6, f"+{z}", 1.6, "end")
        items = sorted(lay.items, key=lambda i: -i.pos[1])
        for it in items:
            self.elev_item(it)
        self.line(self.X(e0) - 3, self.Z(0), self.X(e0 + w) + 3, self.Z(0), "ground")
        self.text(self.X(e0 + w) + 3, self.Z(0) - 1, "GRADE EL +0.000", 1.8, "end")
        for it in lay.items:
            for nz in it.nozzle_list():
                self.circle(self.X(nz["E"]), self.Z(nz["EL"]), 0.6, "noz")

    def elev_item(self, it):
        if it.type == "road":
            return
        X, Z, k = self.X, self.Z, self.k
        e = it.pos[0]
        if it.type == "rack":
            xs = sorted({round(x, 3) for x, _ in it.footprint()})
            n_bays = max(1, round(it.L / it.bay))
            cols = sorted({round(it.pos[0] + rot2(-it.L / 2 + b * it.L / n_bays, v, it.rot)[0], 3)
                           for b in range(n_bays + 1) for v in (-it.W / 2, it.W / 2)})
            for cx in cols:
                self.rect(X(cx) - 0.5, Z(max(it.tiers)), 1.0, (max(it.tiers) - it.base_el) * k, "colE")
            for t in it.tiers:
                self.line(X(xs[0]), Z(t), X(xs[-1]), Z(t), "beam")
                self.text(X(xs[-1]) + 1, Z(t) + 0.6, f"TOS +{t:.3f}", 1.6)
            return
        if it.is_cyl:
            r = it.D / 2
            z1 = it.base_el + it.cone
            if it.cone > 0:
                self.poly([(X(e - it.d_out / 2), Z(it.base_el)), (X(e + it.d_out / 2), Z(it.base_el)),
                           (X(e + r), Z(z1)), (X(e - r), Z(z1))], f"eqE fam-{self.fam(it)}")
            self.rect(X(e - r), Z(it.top_el), it.D * k, it.H * k, f"eqE fam-{self.fam(it)}")
            if it.base_el > 0.05:      # supports
                for s in (-1, 1):
                    self.line(X(e + s * r * 0.92), Z(z1 if it.cone else it.base_el), X(e + s * r * 0.92), Z(0), "leg")
            if it.type in ("scrubber", "column"):  # packing indication
                pb = it.raw.get("packing")
                if pb:
                    zb, zt = it.base_el + pb[0], it.base_el + pb[1]
                    self.rect(X(e - r), Z(zt), it.D * k, (zt - zb) * k, "pack")
                    self.line(X(e - r), Z(zt), X(e + r), Z(zb), "thin")
                    self.line(X(e - r), Z(zb), X(e + r), Z(zt), "thin")
            self.line(X(e), Z(it.top_el) - 1.5, X(e), Z(it.base_el) + 1.5, "cl")
        else:
            xs = [x for x, _ in it.footprint()]
            if it.type == "horizontal_vessel" and abs(math.sin(math.radians(it.rot))) > 0.7:
                self.circle(X(e), Z(it.base_el + it.D / 2), it.D / 2 * k, f"eqE fam-{self.fam(it)}")
            else:
                self.rect(X(min(xs)), Z(it.base_el + it.H), (max(xs) - min(xs)) * k, it.H * k, f"eqE fam-{self.fam(it)}")
        if it.top_el >= 4.5 or it.type in CYL_TYPES:
            s_ = f"{it.tag} TOP +{it.top_el:.1f}"
            w_ = len(s_) * 0.9
            y_ = Z(it.top_el) - 1.2
            for _ in range(8):
                b = (X(e) - w_ / 2, y_ - 1.8, X(e) + w_ / 2, y_ + 0.4)
                if not self._hit(b, self.elabels):
                    break
                y_ -= 2.4
            self.elabels.append(b)
            self.text(X(e), y_, s_, 1.6, "middle", cls="tag")

    # right column ------------------------------------------------------------------------
    def info_column(self, issues):
        x0, x1 = self.RIGHT + 3, 407
        lay = self.lay
        y = 19
        self.text(x0, y, "EQUIPMENT LIST", 2.6, weight="bold")
        y += 3
        cols = [(x0, "TAG"), (x0 + 15, "DESCRIPTION"), (x0 + 52, "E (m)"), (x0 + 64, "N (m)")]
        self.line(x0, y, x1, y, "thin")
        y += 3.2
        for cx, t in cols:
            self.text(cx, y, t, 1.7, weight="bold")
        y += 1.3
        self.line(x0, y, x1, y, "thin")
        for it in lay.items:
            y += 3.6
            self.text(x0, y, it.tag, 1.7, weight="bold")
            self.text(x0 + 15, y, it.name[:24], 1.7)
            self.text(x0 + 52, y, f"{it.pos[0]:.3f}", 1.7)
            self.text(x0 + 64, y, f"{it.pos[1]:.3f}", 1.7)
            if not it.fixed:
                self.text(x0 + 75, y, "A", 1.5, cls="note")
        y += 1.6
        self.line(x0, y, x1, y, "thin")
        y += 3
        self.text(x0, y, "A = auto-placed by layout tool", 1.5, cls="note")

        # legend
        y += 8
        self.text(x0, y, "LEGEND", 2.6, weight="bold")
        y += 4
        self.rect(x0, y - 2, 8, 4, "access")
        self.text(x0 + 11, y + 0.7, "Maintenance / access zone", 1.8)
        if self.lines:
            y += 6
            self.line(x0, y, x0 + 8, y, "conn")
            self.text(x0 + 11, y + 0.7, "Process connection (straight-line preview)", 1.8)
        if self.lines and self.color:
            for sv, lab in (("liquid", "Process liquid"), ("gas", "Process gas / vapour"),
                            ("steam", "Steam / BFW / condensate"), ("cw", "Cooling water")):
                y += 4
                self.line(x0, y, x0 + 8, y, f"conn svc-{sv}")
                self.text(x0 + 11, y + 0.7, lab, 1.8)
        y += 5
        self.circle(x0 + 4, y, 0.7, "noz")
        self.text(x0 + 11, y + 0.7, "Nozzle (ID per equipment)", 1.8)
        y += 5
        self.rect(x0, y - 2, 8, 4, "rack")
        self.text(x0 + 11, y + 0.7, "Pipe rack (above grade)", 1.8)
        y += 5
        self.rect(x0, y - 2, 8, 4, "pull")
        self.text(x0 + 11, y + 0.7, "Tube-bundle pull area (keep clear)", 1.8)
        y += 5
        self.rect(x0, y - 2, 8, 4, "eqs")
        self.text(x0 + 11, y + 0.7, "Equipment on structure (dashed)", 1.8)
        y += 5
        self.line(x0, y, x0 + 8, y, "grid")
        self.text(x0 + 11, y + 0.7, "Grid line", 1.8)
        if self.lay.keep_out:
            y += 5
            self.rect(x0, y - 2, 8, 4, "keepout")
            self.text(x0 + 11, y + 0.7, "Existing / keep-out area (site drawing)", 1.8)

        # notes
        y += 9
        self.text(x0, y, "NOTES", 2.6, weight="bold")
        notes = [
            "1. Coordinates in metres: E (x), N (y), EL (z).",
            "2. Coordinates are equipment centres.",
            "3. Vessel nozzle angles clockwise from Plant North.",
            ("4. Connection lines are straight previews, not routes." if self.lines
             else "4. Process connections not shown (see line list in report)."),
            "5. Preliminary layout - not for construction.",
        ]
        errs = sum(1 for i in issues if i[0] == "ERROR")
        warns = sum(1 for i in issues if i[0] == "WARN")
        notes.append(f"6. Layout check: {errs} error(s), {warns} warning(s).")
        if lay.spacing:
            notes.append("7. Spacing rules per project table (see report).")
        if lay.opt_result:
            r = lay.opt_result
            notes.append(f"8. Optimised: piping cost -{r['saving_pct']:.0f} %, "
                         f"{r['length_m']:.0f} m total.")
        if lay.site:
            num = lambda v: f"{v:.3f}".rstrip("0").rstrip(".")
            notes.append(f"Site from {lay.site['file']}; plant E 0 N 0 = drawing "
                         f"X {num(lay.site['offset'][0])} Y {num(lay.site['offset'][1])}.")
        for n, t in enumerate(notes, 1):
            y += 3.4
            self.text(x0, y, f"{n}. " + re.sub(r"^\d+\. ", "", t), 1.7)

        # north arrow + scale bar
        nx, ny = x0 + 12, 222
        self.circle(nx, ny, 7, "thin")
        self.poly([(nx, ny - 9), (nx - 2.6, ny + 3), (nx, ny + 1.2), (nx + 2.6, ny + 3)], "north")
        self.text(nx, ny - 10.5, "PN", 2.4, "middle", "bold")
        sx, sy = x0 + 30, 225
        seg = next(v for v in (20, 10, 5, 2, 1, 0.5) if 4 * v * self.k <= 62)  # metres per segment
        for i in range(4):
            self.rect(sx + i * seg * self.k, sy - 1.2, seg * self.k, 1.2, "sbar" if i % 2 == 0 else "sbar2")
        for i in range(5):
            self.text(sx + i * seg * self.k, sy + 2.6, f"{i * seg:g}", 1.5, "middle")
        self.text(sx, sy - 2.5, f"SCALE 1:{self.scale} (m) @ A3", 1.6)

        # title block
        p = lay.project
        ty = 237
        self.rect(self.RIGHT, ty, 410 - self.RIGHT, 287 - ty, "tb")
        self.text(x0, ty + 6, p.get("company", ""), 2.4, weight="bold")
        self.text(x0, ty + 12, p.get("title", "Equipment layout"), 3.0, weight="bold")
        self.text(x0, ty + 16.5, p.get("client", ""), 2.0)
        self.line(self.RIGHT, ty + 19, 410, ty + 19, "thin")
        rows = [("DRAWING NO.", p.get("drawing_no", "-")), ("REV", p.get("rev", "A")),
                ("SCALE", f"1:{self.scale} @ A3"), ("DATE", p.get("date", datetime.date.today().isoformat())),
                ("DRAWN", p.get("drawn", "")), ("STATUS", p.get("status", "PRELIMINARY"))]
        for i, (a, b) in enumerate(rows):
            cx = x0 + (i % 2) * 40
            cy = ty + 24 + (i // 2) * 7.5
            self.text(cx, cy, a, 1.5, cls="note")
            self.text(cx, cy + 3.2, b, 2.2, weight="bold")

    def render(self, issues):
        self.frame()
        self.grid()
        self.plan()
        self.elevation()
        self.info_column(issues)
        style = f"""
  text {{ font-family: {FONT}; fill: #111; }}
  .frame {{ fill: none; stroke: #000; stroke-width: 0.5; }}
  .tb {{ fill: none; stroke: #000; stroke-width: 0.5; }}
  .thin {{ fill: none; stroke: #000; stroke-width: 0.18; }}
  .dim {{ fill: none; stroke: #555; stroke-width: 0.15; }}
  .grid {{ fill: none; stroke: #777; stroke-width: 0.15; stroke-dasharray: 4 1 0.6 1; }}
  .bubble {{ fill: #fff; stroke: #000; stroke-width: 0.25; }}
  .plot {{ fill: none; stroke: #000; stroke-width: 0.5; stroke-dasharray: 6 1.2 1 1.2; }}
  .keepout {{ fill: #9a9a9a; fill-opacity: 0.28; stroke: #555; stroke-width: 0.3; stroke-dasharray: 2 0.8; }}
  .access {{ fill: #2a7ab0; fill-opacity: 0.07; stroke: #2a7ab0; stroke-width: 0.18; stroke-dasharray: 1.2 0.8; }}
  .rack {{ fill: #888; fill-opacity: 0.06; stroke: #444; stroke-width: 0.25; stroke-dasharray: 3 1; }}
  .col {{ fill: #444; stroke: none; }}
  .colE {{ fill: #fff; stroke: #333; stroke-width: 0.2; }}
  .beam {{ stroke: #333; stroke-width: 0.6; }}
  .eq {{ fill: #fff; stroke: #000; stroke-width: 0.45; }}
  .eqs {{ fill: #fff; fill-opacity: 0.6; stroke: #000; stroke-width: 0.4; stroke-dasharray: 2 0.8; }}
  .eqE {{ fill: #fff; stroke: #000; stroke-width: 0.4; }}
  .pack {{ fill: #e9e9e9; stroke: #000; stroke-width: 0.2; }}
  .leg {{ stroke: #000; stroke-width: 0.35; }}
  .pull {{ fill: #e67e22; fill-opacity: 0.06; stroke: #e67e22; stroke-width: 0.15; stroke-dasharray: 0.8 0.8; }}
  .road {{ fill: #d9d9d9; fill-opacity: 0.45; stroke: #888; stroke-width: 0.25; }}
  .roadcl {{ stroke: #fff; stroke-width: 0.3; stroke-dasharray: 3 2; }}
  .lead {{ stroke: #555; stroke-width: 0.12; }}
  .hatch {{ stroke: #c0392b; stroke-width: 0.12; stroke-opacity: 0.6; }}
  .hid {{ fill: none; stroke: #000; stroke-width: 0.15; stroke-dasharray: 0.8 0.6; }}
  .cl {{ stroke: #c0392b; stroke-width: 0.12; stroke-dasharray: 3 0.8 0.6 0.8; }}
  .conn {{ fill: none; stroke: #1f5fbf; stroke-width: 0.25; stroke-dasharray: 1.5 0.9; }}
  .connt {{ fill: #1f5fbf; }}
  .noz {{ fill: #d35400; stroke: #000; stroke-width: 0.1; }}
  .nozt {{ fill: #a04000; }}
  .ground {{ stroke: #000; stroke-width: 0.7; }}
  .north {{ fill: #000; }}
  .sbar {{ fill: #000; stroke: #000; stroke-width: 0.15; }}
  .sbar2 {{ fill: #fff; stroke: #000; stroke-width: 0.15; }}
  .note {{ fill: #555; }}
  .coord {{ fill: #444; stroke: #fff; stroke-width: 0.6; paint-order: stroke; }}
  .tag {{ stroke: #fff; stroke-width: 0.5; paint-order: stroke; }}
  .nozt {{ stroke: #fff; stroke-width: 0.4; paint-order: stroke; }}
"""
        if self.color:
            style += "".join(f"  .fam-{k} {{ fill: {v}; stroke: {self.FAMILY_EDGE[k]}; }}\n"
                             for k, v in self.FAMILY_FILL.items())
            style += "".join(f"  .svc-{k} {{ stroke: {v}; }}\n" for k, v in self.SERVICE_COLOR.items())
            style += "  .access { fill-opacity: 0.05; }\n"
        body = "\n".join(self.out)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}mm" height="{self.H}mm" '
                f'viewBox="0 0 {self.W} {self.H}">\n<style>{style}</style>\n'
                f'<rect x="0" y="0" width="{self.W}" height="{self.H}" fill="#fff"/>\n{body}\n</svg>\n')


# ---------------------------------------------------------------- DXF (R12)
class Dxf:
    COLORS = {"EQUIPMENT": 7, "ACCESS": 5, "NOZZLE": 30, "CONNECTION": 4, "GRID": 8,
              "PLOT": 1, "RACK": 9, "TEXT": 7, "CENTERLINE": 1, "KEEPOUT": 8}

    def __init__(self, insunits=4):
        self.ents = []
        self.insunits = insunits

    def _c(self, layer):
        return self.COLORS.get(layer, 7)

    def line(self, p1, p2, layer):
        self.ents += ["0", "LINE", "8", layer, "62", str(self._c(layer)),
                      "10", f"{p1[0]:.3f}", "20", f"{p1[1]:.3f}", "30", "0.0",
                      "11", f"{p2[0]:.3f}", "21", f"{p2[1]:.3f}", "31", "0.0"]

    def pline(self, pts, layer, close=True):
        seq = pts + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a, b, layer)

    def circle(self, c, r, layer):
        self.ents += ["0", "CIRCLE", "8", layer, "62", str(self._c(layer)),
                      "10", f"{c[0]:.3f}", "20", f"{c[1]:.3f}", "30", "0.0", "40", f"{r:.3f}"]

    def text(self, p, s, h, layer="TEXT", center=True):
        self.ents += ["0", "TEXT", "8", layer, "62", str(self._c(layer)),
                      "10", f"{p[0]:.3f}", "20", f"{p[1]:.3f}", "30", "0.0", "40", f"{h:.3f}", "1", str(s)]
        if center:
            self.ents += ["72", "1", "11", f"{p[0]:.3f}", "21", f"{p[1]:.3f}", "31", "0.0"]

    def dumps(self):
        layers = []
        for name, col in self.COLORS.items():
            layers += ["0", "LAYER", "2", name, "70", "0", "62", str(col), "6", "CONTINUOUS"]
        head = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", str(self.insunits),
                "0", "ENDSEC",
                "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", str(len(self.COLORS))] + layers + \
               ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
        return "\n".join(head + self.ents + ["0", "ENDSEC", "0", "EOF"]) + "\n"


def _dxf_plan(d, lay, lines, M=1000.0, ox=0.0, oy=0.0):
    """Plan entities; plant metres -> drawing units: X = ox + E * M, Y = oy + N * M."""
    P = lambda x, y: (ox + x * M, oy + y * M)
    e0, n0 = lay.origin
    w, h = lay.size
    d.pline([P(x, y) for x, y in lay.plot_poly()], "PLOT")
    for k in lay.keep_out:
        d.pline([P(x, y) for x, y in k["poly"]], "KEEPOUT")
        cx = sum(q[0] for q in k["poly"]) / len(k["poly"])
        cy = sum(q[1] for q in k["poly"]) / len(k["poly"])
        d.text(P(cx, cy), k["name"], 0.3 * M, "KEEPOUT")
    for gx in lay.grid_x:
        d.line(P(gx, n0 - 1), P(gx, n0 + h + 1), "GRID")
    for gy in lay.grid_y:
        d.line(P(e0 - 1, gy), P(e0 + w + 1, gy), "GRID")
    for it in lay.items:
        layer = "RACK" if it.type == "rack" else "EQUIPMENT"
        if it.is_cyl:
            d.circle(P(*it.pos), it.D / 2 * M, layer)
        else:
            d.pline([P(x, y) for x, y in it.footprint()], layer)
        if it.clearance > 0:
            d.pline([P(x, y) for x, y in it.footprint(grow=it.clearance)], "ACCESS")
        d.text(P(*it.pos), it.tag, 0.25 * M)
        for nz in it.nozzle_list():
            d.circle(P(nz["E"], nz["N"]), 0.06 * M, "NOZZLE")
            d.text(P(nz["E"] + 0.15, nz["N"] + 0.15), nz["id"], 0.12 * M, "NOZZLE", center=False)
    nzmap = lay.nozzle_map()
    for c in (lay.connections if lines else []):
        a, b = nzmap.get(c["from"]), nzmap.get(c["to"])
        if a and b:
            d.line(P(a["E"], a["N"]), P(b["E"], b["N"]), "CONNECTION")


def write_site_dxf(lay, path, lines=True):
    """Plan only, in the coordinates and units of the site drawing it came from, so it can be
    inserted (or XREF-ed) at 0,0 on that drawing."""
    si = lay.site
    f = si["scale_to_m"]
    units = {0.001: 4, 0.01: 5, 1.0: 6, 0.0254: 1, 0.3048: 2}.get(f, 0)
    d = Dxf(insunits=units)
    _dxf_plan(d, lay, lines, M=1.0 / f, ox=si["offset"][0], oy=si["offset"][1])
    with open(path, "w", encoding="ascii", errors="replace") as fh:
        fh.write(d.dumps())


def write_dxf(lay, path, lines=True):
    """Plan in plant coordinates (mm). Elevation looking North drawn below the plot."""
    d = Dxf()
    M = 1000.0
    e0, n0 = lay.origin
    w, h = lay.size
    _dxf_plan(d, lay, lines, M)
    # elevation below the plot
    hz = max(i.top_el for i in lay.items) + 1.5
    oy = (n0 - 4 - hz) * M
    d.line(((e0 - 1) * M, oy), ((e0 + w + 1) * M, oy), "PLOT")
    d.text(((e0 + w / 2) * M, oy - 1200), "ELEVATION LOOKING NORTH", 400)
    for it in sorted(lay.items, key=lambda i: -i.pos[1]):
        e = it.pos[0]
        if it.type == "rack":
            xs = [x for x, _ in it.footprint()]
            for t in it.tiers:
                d.line((min(xs) * M, oy + t * M), (max(xs) * M, oy + t * M), "RACK")
            for x in (min(xs), max(xs)):
                d.line((x * M, oy), (x * M, oy + max(it.tiers) * M), "RACK")
            continue
        if it.is_cyl:
            r = it.D / 2
            z1 = it.base_el + it.cone
            d.pline([((e - r) * M, oy + z1 * M), ((e + r) * M, oy + z1 * M),
                     ((e + r) * M, oy + it.top_el * M), ((e - r) * M, oy + it.top_el * M)], "EQUIPMENT")
            if it.cone > 0:
                d.pline([((e - it.d_out / 2) * M, oy + it.base_el * M), ((e + it.d_out / 2) * M, oy + it.base_el * M),
                         ((e + r) * M, oy + z1 * M), ((e - r) * M, oy + z1 * M)], "EQUIPMENT")
        else:
            xs = [x for x, _ in it.footprint()]
            d.pline([(min(xs) * M, oy + it.base_el * M), (max(xs) * M, oy + it.base_el * M),
                     (max(xs) * M, oy + (it.base_el + it.H) * M), (min(xs) * M, oy + (it.base_el + it.H) * M)],
                    "EQUIPMENT")
        d.text((e * M, oy + (it.top_el + 0.4) * M), it.tag, 200)
    with open(path, "w", encoding="ascii", errors="replace") as f:
        f.write(d.dumps())


# ---------------------------------------------------------------- 3D viewer
VIEWER = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  html,body{margin:0;height:100%;background:#f3f4f6;font-family:Arial,Helvetica,sans-serif;overflow:hidden}
  #hud{position:absolute;top:12px;left:12px;background:rgba(255,255,255,.94);border:1px solid #d0d4da;
       border-radius:8px;padding:10px 12px;font-size:12px;max-width:300px;box-shadow:0 2px 8px rgba(0,0,0,.08)}
  #hud h1{font-size:14px;margin:0 0 4px} #hud .sub{color:#555;margin-bottom:8px}
  #hud label{display:block;margin:3px 0;cursor:pointer}
  #info{position:absolute;bottom:12px;left:12px;background:rgba(255,255,255,.94);border:1px solid #d0d4da;
       border-radius:8px;padding:8px 10px;font-size:12px;min-width:220px;display:none}
  .views{margin:8px 0 4px} .views button{font-size:11px;margin:2px 2px 0 0;padding:3px 7px;border:1px solid #c5cbd3;
       background:#fff;border-radius:5px;cursor:pointer} .views button:hover{background:#eef2f6}
  .meas{margin-top:6px}
  #mlabel{position:absolute;pointer-events:none;background:#111;color:#fff;font-size:12px;padding:3px 7px;
       border-radius:4px;transform:translate(-50%,-140%);display:none;white-space:nowrap}
  #help{position:absolute;bottom:12px;right:12px;font-size:11px;color:#555;background:rgba(255,255,255,.85);
       padding:5px 8px;border-radius:6px}
  .lbl{font-size:11px;font-weight:bold;color:#111;background:rgba(255,255,255,.8);padding:1px 4px;border-radius:3px;
       white-space:nowrap;pointer-events:none;position:absolute;transform:translate(-50%,-100%)}
</style>
<script type="importmap">
{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
 "three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"}}
</script></head>
<body>
<div id="hud"><h1>__TITLE__</h1><div class="sub">__SUB__</div>
 <label><input type="checkbox" id="cAccess" checked> Access zones</label>
 <label><input type="checkbox" id="cConn" checked> Connections (straight preview)</label>
 <label><input type="checkbox" id="cNoz" checked> Nozzles</label>
 <label><input type="checkbox" id="cLbl" checked> Labels</label>
 <div class="views"><b>View</b>
  <button data-v="iso">Iso</button><button data-v="plan">Plan</button><button data-v="N">North</button>
  <button data-v="S">South</button><button data-v="E">East</button><button data-v="W">West</button></div>
 <label class="meas"><input type="checkbox" id="cMeas"> Measure (click two points)</label>
</div>
<div id="info"></div><div id="mlabel"></div>
<div id="help">Drag: rotate · Right-drag: pan · Wheel: zoom · Click equipment or nozzle for data</div>
<script type="module">
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const DATA = __DATA__;
const CYL = new Set(__CYL__);
const COLORS = {scrubber:0x8fb3d9, column:0x8fb3d9, vertical_vessel:0x9ec5e8, tank:0xb7d7a8, cyclone:0xc9b38f,
  stack:0xa6a6a6, silo:0xd9d2a6, pump:0x5b8def, fan:0xe39b4a, box:0xcfcfcf, skid:0xc0c0c0, panel:0x9aa0a6,
  horizontal_vessel:0x9ec5e8, heat_exchanger:0xe0a3a3, building:0xe5e5e5, rack:0x7a7f87,
  fired_heater:0xd9786a, compressor:0x8c9a6e, road:0x9e9e9e};
const scene = new THREE.Scene(); scene.background = new THREE.Color(0xf3f4f6);
const renderer = new THREE.WebGLRenderer({antialias:true}); renderer.setPixelRatio(window.devicePixelRatio);
renderer.setSize(innerWidth, innerHeight); document.body.appendChild(renderer.domElement);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const camera = new THREE.PerspectiveCamera(45, innerWidth/innerHeight, 0.1, 2000);
const P = DATA.plot; const cx = P.origin[0]+P.size[0]/2, cz = -(P.origin[1]+P.size[1]/2);
const span = Math.max(P.size[0], P.size[1]);
camera.position.set(cx - span*0.6, span*0.75, cz + span*1.0);
const controls = new OrbitControls(camera, renderer.domElement); controls.target.set(cx, 3, cz); controls.update();
scene.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 1.0));
const sun = new THREE.DirectionalLight(0xffffff, 1.1); sun.position.set(cx-40, 70, cz+50);
sun.target.position.set(cx, 0, cz); scene.add(sun.target);
sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, {left:-span*0.9, right:span*0.9, top:span*0.9, bottom:-span*0.9, near:1, far:300});
sun.shadow.bias = -0.0005; scene.add(sun);
// ground + grid + plot limit
const g = new THREE.Mesh(new THREE.PlaneGeometry(P.size[0]+10, P.size[1]+10),
  new THREE.MeshLambertMaterial({color:0xdfe3e8}));
g.rotation.x = -Math.PI/2; g.position.set(cx, -0.01, cz); g.receiveShadow = true; scene.add(g);
const grid = new THREE.GridHelper(Math.ceil(span+10), Math.ceil(span+10), 0xb9c0c8, 0xcfd5db);
grid.position.set(cx, 0, cz); scene.add(grid);
const outline = P.boundary || [[0,0],[P.size[0],0],[P.size[0],P.size[1]],[0,P.size[1]]]
  .map(p=>[P.origin[0]+p[0], P.origin[1]+p[1]]);
const plotPts = outline.concat([outline[0]]).map(p=>new THREE.Vector3(p[0], 0.02, -p[1]));
scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(plotPts), new THREE.LineBasicMaterial({color:0xaa2222})));
const V = (e,n,z)=>new THREE.Vector3(e, z, -n);
const groups = {access:new THREE.Group(), conn:new THREE.Group(), noz:new THREE.Group()};
groups.conn.visible = document.getElementById('cConn').checked;
Object.values(groups).forEach(x=>scene.add(x));
const pickables = []; const labels = [];
function mat(c, o=1){ return new THREE.MeshStandardMaterial({color:c, metalness:0.25, roughness:0.6, transparent:o<1, opacity:o}); }
function addLabel(text, pos){ const el=document.createElement('div'); el.className='lbl'; el.textContent=text;
  document.body.appendChild(el); labels.push({el,pos}); }
for (const k of (P.keep_out||[])){
  const sh = new THREE.Shape(k.poly.map(p=>new THREE.Vector2(p[0], p[1])));
  const m = new THREE.Mesh(new THREE.ExtrudeGeometry(sh, {depth:0.3, bevelEnabled:false}),
    new THREE.MeshStandardMaterial({color:0x8a8a8a, transparent:true, opacity:0.55, roughness:0.9}));
  m.rotation.x = -Math.PI/2; m.receiveShadow = true; scene.add(m);
  const kc = k.poly.reduce((a,p)=>[a[0]+p[0]/k.poly.length, a[1]+p[1]/k.poly.length],[0,0]);
  addLabel(k.name, new THREE.Vector3(kc[0], 0.8, -kc[1]));
}
// ---------- realistic equipment, true size and elevation (E=x, EL=y, N=-z)
const STEEL = 0x8a8f98, CONC = 0xbfbfbf;
const M = (c,o=1)=>mat(c,o);
function dn(size){ const m = /DN\s*(\d+)/i.exec(size||''); if(m) return +m[1]/1000;
  const i = /([\d.]+)\s*"/.exec(size||''); return i ? (+i[1])*0.0254 : 0.1; }
function box(w,h,d,c){ return new THREE.Mesh(new THREE.BoxGeometry(w,h,d), M(c)); }
function cyl(r1,r2,h,c,seg=32){ return new THREE.Mesh(new THREE.CylinderGeometry(r1,r2,h,seg), M(c)); }
function headUp(r,c){ const g=new THREE.SphereGeometry(r,32,12,0,Math.PI*2,0,Math.PI/2); g.scale(1,0.5,1); return new THREE.Mesh(g,M(c)); }
function headDown(r,c){ const m=headUp(r,c); m.rotation.x=Math.PI; return m; }
function headX(r,c,sign){ const m=headUp(r,c); m.rotation.z=-sign*Math.PI/2; return m; }
function steelFrame(grp, x0,x1,z0,z1, top){            // 4 columns + bracing + deck
  for (const [x,z] of [[x0,z0],[x1,z0],[x0,z1],[x1,z1]]){
    const c=box(0.25,top,0.25,STEEL); c.position.set(x,top/2,z); grp.add(c); }
  for (const lvl of [top/2, top]){
    for (const [xa,za,xb,zb] of [[x0,z0,x1,z0],[x0,z1,x1,z1],[x0,z0,x0,z1],[x1,z0,x1,z1]]){
      const L=Math.hypot(xb-xa,zb-za); const bm=box(L,0.22,0.18,STEEL);
      bm.position.set((xa+xb)/2,lvl,(za+zb)/2); bm.rotation.y=-Math.atan2(zb-za,xb-xa); grp.add(bm); } }
  const deck=box(x1-x0,0.08,z1-z0,0x9aa3ad); deck.position.set((x0+x1)/2,top+0.04,(z0+z1)/2); grp.add(deck);
}
function plinth(grp,w,d,h=0.15){ const p=box(w,h,d,CONC); p.position.y=h/2; grp.add(p); return h; }

function buildItem(it){
  const c = COLORS[it.type] ?? 0xcccccc;
  const g = new THREE.Group(); const [e,n]=it.pos;
  g.position.copy(V(e,n,0)); g.rotation.y = (it.rot||0)*Math.PI/180;
  const t = it.type;
  if (CYL.has(t)){
    const r = it.D/2, base = it.base_el, cone = it.cone||0;
    if (t==='stack'){ const s=cyl(r,r*1.05,it.H,c); s.position.y=base+it.H/2; g.add(s); return g; }
    if (t==='cyclone'){
      const z1=base+cone, sh=cyl(r,r,it.H,c); sh.position.y=z1+it.H/2; g.add(sh);
      const cn=cyl(r,(it.d_out||r/2)/2,cone,c); cn.position.y=base+cone/2; g.add(cn);
      for (const a of [45,135,225,315]){ const q=a*Math.PI/180, l=box(0.15,z1,0.15,STEEL);
        l.position.set(0.95*r*Math.sin(q), z1/2, -0.95*r*Math.cos(q)); g.add(l); }
      return g; }
    if (t==='tank' || t==='silo'){
      const sh=cyl(r,r,it.H,c); sh.position.y=base+it.H/2; g.add(sh);
      const roof=cyl(0.05,r,r*0.25,c); roof.position.y=base+it.H+r*0.125; g.add(roof);
      if (base>0.05){ const pad=cyl(r*1.1,r*1.1,base,CONC); pad.position.y=base/2; g.add(pad); }
      return g; }
    // vertical vessel / column / scrubber / reactor: 2:1 heads inside total height
    const top = base + it.H, hh = r/2;
    const sh=cyl(r,r,it.H-2*hh,c); sh.position.y=base+hh+(it.H-2*hh)/2; g.add(sh);
    const ht=headUp(r,c); ht.position.y=top-hh; g.add(ht);
    const hb=headDown(r,c); hb.position.y=base+hh; g.add(hb);
    if (base>0.05){                                    // skirt from grade
      const sk=cyl(r*0.98,r*0.98,base+hh,0x9c8f7a); sk.position.y=(base+hh)/2; g.add(sk); }
    if (t==='column' && it.H>12){                      // platforms + ladder
      for (let y=base+6; y<top-1; y+=6){
        const pf=new THREE.Mesh(new THREE.CylinderGeometry(r+1.0,r+1.0,0.08,32,1,false,-0.4,Math.PI*1.2), M(0x9aa3ad));
        pf.position.y=y; g.add(pf); }
      const ld=box(0.5,top-0.5,0.08,STEEL); ld.position.set(0,(top-0.5)/2,r+0.6); g.add(ld); }
    return g;
  }
  if (t==='rack'){
    const top=Math.max(...it.tiers), nb=Math.max(1,Math.round(it.L/(it.bay||6))), m=M(c);
    for (let b=0;b<=nb;b++){ const u=-it.L/2+b*it.L/nb;
      for (const v of [-it.W/2,it.W/2]){ const col=new THREE.Mesh(new THREE.BoxGeometry(0.35,top,0.35),m); col.position.set(u,top/2,-v); g.add(col); }
      for (const tt of it.tiers){ const cb=new THREE.Mesh(new THREE.BoxGeometry(0.25,0.3,it.W),m); cb.position.set(u,tt,0); g.add(cb); } }
    for (const tt of it.tiers) for (const v of [-it.W/2,it.W/2]){ const lb=new THREE.Mesh(new THREE.BoxGeometry(it.L,0.3,0.2),m); lb.position.set(0,tt,-v); g.add(lb); }
    return g; }
  if (t==='road'){ const rd=box(it.L,0.04,it.W,0x9e9e9e); rd.position.y=0.02; g.add(rd);
    const cl=box(it.L,0.05,0.12,0xffffff); cl.position.y=0.03; g.add(cl); return g; }
  if (t==='horizontal_vessel' || t==='heat_exchanger'){
    const r=it.D/2, cl=it.base_el+r, hh=r/2, isHX=/^E-/i.test(it.tag)||t==='heat_exchanger';
    const sh=cyl(r,r,it.L-2*hh,c); sh.rotation.z=Math.PI/2; sh.position.y=cl; g.add(sh);
    const h1=headX(r,c,1); h1.position.set(it.L/2-hh,cl,0); g.add(h1);
    const h2=headX(r,c,-1); h2.position.set(-(it.L/2-hh),cl,0); g.add(h2);
    if (isHX){                                         // channel flanges at the channel end
      const ch=it.pull==='W'?-1:1;
      for (const k of [0.0,0.35]){ const f=cyl(r*1.12,r*1.12,0.08,0x2f7f8a); f.rotation.z=Math.PI/2;
        f.position.set(ch*(it.L/2-hh-0.3-k),cl,0); g.add(f); } }
    let sup=0;
    if (it.on_structure){ const x0=-it.L/2-0.6,x1=it.L/2+0.6,z0=-r-0.8,z1=r+0.8;
      sup=it.base_el-0.25; steelFrame(g,x0,x1,z0,z1,sup); }
    for (const u of [-0.3*it.L,0.3*it.L]){             // saddles
      const hgt=Math.max(0.2,cl-sup-r*0.6); const sd=box(0.3,hgt,it.D*0.8,0x6d6d6d);
      sd.position.set(u,sup+hgt/2,0); g.add(sd);
      if (!it.on_structure){ const pier=box(0.6,0.3,it.D,CONC); pier.position.set(u,0.15,0); g.add(pier); } }
    return g; }
  if (t==='pump'){
    const h0=plinth(g,it.L+0.3,it.W+0.3), bp=box(it.L,0.12,it.W,0x55606e); bp.position.y=h0+0.06; g.add(bp);
    const y=h0+0.12, rm=Math.min(it.W*0.45,it.H*0.35);
    const mot=cyl(rm,rm,it.L*0.45,0x4f6fb0); mot.rotation.z=Math.PI/2; mot.position.set(-it.L*0.25,y+rm+0.05,0); g.add(mot);
    const cp=cyl(rm*0.4,rm*0.4,it.L*0.1,0xd4a017); cp.rotation.z=Math.PI/2; cp.position.set(it.L*0.02,y+rm+0.05,0); g.add(cp);
    const vol=cyl(rm*1.25,rm*1.25,it.W*0.55,c); vol.rotation.x=Math.PI/2; vol.position.set(it.L*0.3,y+rm*1.25,0); g.add(vol);
    return g; }
  if (t==='compressor'){
    const h0=plinth(g,it.L+0.6,it.W+0.6,0.3), sk=box(it.L,0.3,it.W,0x55606e); sk.position.y=h0+0.15; g.add(sk);
    const y=h0+0.3, rc=Math.min(it.W*0.35,(it.H-0.6)*0.45);
    const casing=cyl(rc,rc,it.L*0.45,c); casing.rotation.z=Math.PI/2; casing.position.set(it.L*0.22,y+rc+0.2,0); g.add(casing);
    const mot=box(it.L*0.32,rc*1.8,it.W*0.55,0x4f6fb0); mot.position.set(-it.L*0.28,y+rc*0.9+0.1,0); g.add(mot);
    const cg=box(it.L*0.12,rc*0.8,rc*0.8,0xd4a017); cg.position.set(-it.L*0.05,y+rc+0.2,0); g.add(cg);
    return g; }
  if (t==='fired_heater'){
    const hr=it.H*0.6, hc=it.H*0.18, hs=it.H-hr-hc;
    const rad=box(it.L,hr,it.W,c); rad.position.y=hr/2; g.add(rad);
    const cv=box(it.L*0.55,hc,it.W*0.45,0xb5574a); cv.position.y=hr+hc/2; g.add(cv);
    const st=cyl(Math.min(it.L,it.W)*0.09,Math.min(it.L,it.W)*0.11,hs,0x777777); st.position.y=hr+hc+hs/2; g.add(st);
    for (let k=-2;k<=2;k++){ const b=box(it.L*0.9,0.06,0.06,0x8b3a30); b.position.set(0,0.8,-k*it.W*0.18); g.add(b); }
    return g; }
  const bx=box(it.L,it.H,it.W,c); bx.position.y=it.base_el+it.H/2; g.add(bx);   // fan, box, panel, skid
  return g;
}

for (const it of DATA.equipment){
  const grp = buildItem(it); grp.userData = it;
  grp.traverse(o=>{ if(o.isMesh){ o.userData = it; pickables.push(o);} });
  scene.add(grp);
  if (it.clearance>0 && !['rack','road'].includes(it.type)){
    const pts = it.access.map(p=>new THREE.Vector2(p[0], -p[1]));
    const geo = new THREE.ShapeGeometry(new THREE.Shape(pts)); geo.rotateX(Math.PI/2);
    const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({color:0x2a7ab0, transparent:true, opacity:0.15, side:THREE.DoubleSide}));
    m.position.y = 0.03; groups.access.add(m);
  }
  if (!['road'].includes(it.type)) addLabel(it.tag, V(it.pos[0], it.pos[1], it.top_el+0.8));
}
const nzByKey = {};
for (const nz of DATA.nozzles){
  nzByKey[nz.equipment+'.'+nz.id] = nz;
  const d = new THREE.Vector3(nz.dir[0], nz.dir[2], -nz.dir[1]).normalize();
  const end = V(nz.E,nz.N,nz.EL), L = 0.3, r = Math.max(0.03, dn(nz.size)/2);
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,1,0), d);
  const stub = cyl(r,r,L,0x7a7a7a,16); stub.quaternion.copy(q);
  stub.position.copy(end.clone().sub(d.clone().multiplyScalar(L/2)));
  const fl = cyl(r*1.8,r*1.8,0.05,0xd35400,20); fl.quaternion.copy(q); fl.position.copy(end);
  for (const o of [stub, fl]){ o.userData = {nozzle:nz}; pickables.push(o); groups.noz.add(o); }
}
for (const c of DATA.connections){
  const a = nzByKey[c.from], b = nzByKey[c.to]; if(!a||!b) continue;
  const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints([V(a.E,a.N,a.EL), V(b.E,b.N,b.EL)]),
    new THREE.LineDashedMaterial({color:0x1f5fbf, dashSize:0.4, gapSize:0.25}));
  l.computeLineDistances(); groups.conn.add(l);
}
scene.traverse(o=>{ if(o.isMesh && o !== g){ o.castShadow = true; o.receiveShadow = true; } });
groups.access.traverse(o=>{ if(o.isMesh){ o.castShadow = false; } });

const bind=(id,grp)=>document.getElementById(id).addEventListener('change',e=>grp.visible=e.target.checked);
bind('cAccess',groups.access); bind('cConn',groups.conn); bind('cNoz',groups.noz);

// ---------- preset views
function view(v){
  const d = span*1.15, t = new THREE.Vector3(cx, 4, cz);
  const pos = {iso:[cx-span*0.6, span*0.75, cz+span*1.0], plan:[cx, span*1.6, cz+0.01],
               S:[cx, 8, cz+d], N:[cx, 8, cz-d], E:[cx+d, 8, cz], W:[cx-d, 8, cz]}[v];
  camera.position.set(...pos); controls.target.copy(t); controls.update();
}
document.querySelectorAll('.views button').forEach(b=>b.addEventListener('click', ()=>view(b.dataset.v)));

// ---------- measuring tool
let measuring = false, mpts = [], mobjs = [];
const mlabel = document.getElementById('mlabel');
document.getElementById('cMeas').addEventListener('change', e=>{ measuring = e.target.checked; clearMeas(); });
function clearMeas(){ for (const o of mobjs) scene.remove(o); mobjs = []; mpts = []; mlabel.style.display='none'; }
function measClick(p){
  if (mpts.length === 2) clearMeas();
  mpts.push(p.clone());
  const dot = new THREE.Mesh(new THREE.SphereGeometry(0.18,12,10), new THREE.MeshBasicMaterial({color:0xe11d48}));
  dot.position.copy(p); scene.add(dot); mobjs.push(dot);
  if (mpts.length === 2){
    const [a,b] = mpts;
    const ln = new THREE.Line(new THREE.BufferGeometry().setFromPoints([a,b]), new THREE.LineBasicMaterial({color:0xe11d48}));
    scene.add(ln); mobjs.push(ln);
    const dE = b.x-a.x, dN = -(b.z-a.z), dZ = b.y-a.y;
    mlabel.textContent = `${a.distanceTo(b).toFixed(2)} m   (dE ${dE.toFixed(2)}, dN ${dN.toFixed(2)}, dEL ${dZ.toFixed(2)})`;
    mlabel.style.display='block'; mlabel.dataset.mid = JSON.stringify([(a.x+b.x)/2,(a.y+b.y)/2,(a.z+b.z)/2]);
  }
}
let showLbl = true; document.getElementById('cLbl').addEventListener('change',e=>showLbl=e.target.checked);
const ray = new THREE.Raycaster(), mouse = new THREE.Vector2(), info = document.getElementById('info');
renderer.domElement.addEventListener('click', ev=>{
  mouse.set(ev.clientX/innerWidth*2-1, -(ev.clientY/innerHeight)*2+1); ray.setFromCamera(mouse, camera);
  const vis = pickables.filter(o=>o.visible && (o.parent?.visible ?? true));
  if (measuring){ const h2 = ray.intersectObjects([...vis, g], false)[0]; if (h2) measClick(h2.point); return; }
  const hit = ray.intersectObjects(vis, false)[0];
  if(!hit){ info.style.display='none'; return; }
  const u = hit.object.userData;
  if (u.nozzle){ const z=u.nozzle; info.innerHTML = `<b>${z.equipment}.${z.id}</b> ${z.size} ${z.service}<br>E ${z.E.toFixed(3)} · N ${z.N.toFixed(3)} · EL ${z.EL.toFixed(3)}`; }
  else { const sz = u.D ? `D ${u.D} m` + (u.type.includes('horizontal')||u.type==='heat_exchanger' ? ` x L ${u.L} m` : ` x H ${u.H} m`) : `${u.L} x ${u.W} x ${u.H} m`;
    const sup = u.on_structure ? `on structure, support EL +${(u.base_el).toFixed(1)}` : (u.base_el>0.05 ? `elevated, base EL +${u.base_el.toFixed(1)}` : 'at grade');
    info.innerHTML = `<b>${u.tag}</b> ${u.name}<br>${sz} · ${sup}<br>E ${u.pos[0].toFixed(2)} · N ${u.pos[1].toFixed(2)} · top EL +${u.top_el.toFixed(1)}`; }
  info.style.display='block';
});
addEventListener('resize', ()=>{ camera.aspect=innerWidth/innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth,innerHeight); });
const tmp = new THREE.Vector3();
(function loop(){ requestAnimationFrame(loop); controls.update(); renderer.render(scene,camera);
  if (mlabel.style.display==='block'){ const m=JSON.parse(mlabel.dataset.mid); tmp.set(m[0],m[1],m[2]).project(camera);
    mlabel.style.left=((tmp.x+1)/2*innerWidth)+'px'; mlabel.style.top=((1-tmp.y)/2*innerHeight)+'px'; }
  for (const L of labels){ tmp.copy(L.pos).project(camera);
    const vis = showLbl && tmp.z<1; L.el.style.display = vis?'block':'none';
    if(vis){ L.el.style.left=((tmp.x+1)/2*innerWidth)+'px'; L.el.style.top=((1-tmp.y)/2*innerHeight)+'px'; } } })();
</script></body></html>
"""


def write_viewer(lay, path, lines=True):
    data = lay.routing_input()
    for eq, it in zip(data["equipment"], lay.items):
        eq.update({"D": getattr(it, "D", None), "H": it.H, "L": it.L, "W": it.W,
                   "cone": getattr(it, "cone", 0), "d_out": getattr(it, "d_out", None),
                   "bay": it.bay, "tiers": it.tiers, "on_structure": it.on_structure,
                   "pull": (it.pull or "").upper(),
                   "access": [[round(x, 3), round(y, 3)] for x, y in it.footprint(grow=it.clearance)]})
    p = lay.project
    page = (VIEWER.replace("__TITLE__", esc(p.get("title", "Equipment layout")))
            .replace("__SUB__", esc(f"{p.get('drawing_no', '')} rev {p.get('rev', '')} · 3D layout review"))
            .replace("__DATA__", json.dumps(data))
            .replace("__CYL__", json.dumps(sorted(CYL_TYPES)))
            .replace('id="cConn" checked', 'id="cConn"' + (" checked" if lines else "")))
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
