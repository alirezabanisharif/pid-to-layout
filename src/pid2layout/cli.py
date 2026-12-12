"""Command line: pid2layout <yaml> -o out/"""
import argparse
import copy
import csv
import json
import math
import os
import re
import shutil
import subprocess
import sys

import yaml

from .layout.core import (Layout, PlotTooSmall, estimate_plot, has_plot, minimum_plot, try_fit,
                          with_plot)
from .layout.site import SiteError, load_site, parse_corners
from .layout.render import Sheet, write_dxf, write_site_dxf, write_viewer


def ask(choice, data, key, question, default):
    """Yes/no drawing option. 'yes'/'no' decide; 'ask' prompts when run interactively,
    otherwise the YAML 'drawing: {<key>: true|false}' decides, else the default."""
    if choice in ("yes", "no"):
        return choice == "yes"
    default = bool(data.get("drawing", {}).get(key, default))
    if sys.stdin.isatty():
        ans = input(f"{question} [{'Y/n' if default else 'y/N'}] ").strip().lower()
        if ans:
            return ans.startswith("y")
    return default


def ask_color(choice, data):
    """Colour (PFD colours) or black-and-white drawing; default black-and-white."""
    return ask(choice, data, "color",
               "Draw in colour with the PFD colours (equipment fills, coloured lines)?", False)


def ask_lines(choice, data):
    """Draw the process connections (straight lines nozzle to nozzle)? Default yes."""
    return ask(choice, data, "lines",
               "Show the process connection lines (straight nozzle-to-nozzle lines) on the drawings?", True)


def _size_text(lay_or_size):
    w, h = lay_or_size
    return f"{w:g} x {h:g} m"


def apply_plot(data, plot=None, site=None, site_layer=None, site_units=None):
    """Put the plot the user chose into the layout input.
    plot: None/'ask' (prompt when interactive, else the YAML), 'auto' (smallest plot that fits),
    'WxH' in m, or corner points 'x,y x,y x,y ...' in m. site: path of a DXF with the site
    outline (and keep-out areas). Returns the input with the plot, or AUTO when the tool must
    choose the plot itself."""
    if site:
        b, ko, info = load_site(site, layer=site_layer, units=site_units)
        return with_plot(data, boundary=b, keep_out=ko, site=info)
    if plot == "auto":
        return AUTO
    if plot in (None, "", "ask"):
        default = data if has_plot(data) else AUTO
        if not sys.stdin.isatty():
            return default
        hint = (f"{_size_text(Layout(copy.deepcopy(data)).size)} from the input file" if has_plot(data)
                else "none given: the smallest plot that fits")
        while True:
            ans = input("Plot (site) size? Give E x N in metres (e.g. 86x62), corner points "
                        "(e.g. 0,0 80,0 80,50 0,50), a site drawing (.dxf) or 'auto' "
                        f"[{hint}]: ").strip().strip('"')
            if not ans:
                return default
            if ans.lower() == "auto":
                return AUTO
            try:
                if ans.lower().endswith(".dxf"):
                    lay_ = input("  Layer of the site boundary [auto]: ").strip() or None
                    return apply_plot(data, site=ans, site_layer=lay_, site_units=site_units)
                return apply_plot(data, plot=ans)
            except (SiteError, ValueError, OSError) as e:
                print(f"  {e}")
    m = re.fullmatch(r"\s*([\d.]+)\s*[xX*×]\s*([\d.]+)\s*m?\s*", plot)
    if m:
        w, h = float(m.group(1)), float(m.group(2))
        if w <= 0 or h <= 0:
            raise ValueError("plot size must be positive")
        return with_plot(data, size=(w, h))
    pts = parse_corners(plot)
    return with_plot(data, boundary=pts)


AUTO = "auto"
AUTO_ROOM = 0.10     # room added to the smallest plot when the tool chooses the plot itself


def _auto_plot(data, base, name, progress):
    """No plot given: the smallest rectangle in which everything fits with all rules met."""
    start = estimate_plot(data)
    progress(f"No plot size given: finding the smallest plot that fits (first guess "
             f"{_size_text(start)}) ...")
    mn = minimum_plot(data, start=start, progress=progress, scale=False)
    if not mn:
        msg = ("No plot size given, and no plot up to 4 times the first guess works: "
               "check the zones, spacing rules and fixed positions in the input.")
        with open(base + "_check.md", "w", encoding="utf-8") as f:
            f.write(f"# Layout check - {name}\n\n{msg}\n")
        raise PlotTooSmall(msg)
    W, H = math.ceil(mn[0] * (1 + AUTO_ROOM)), math.ceil(mn[1] * (1 + AUTO_ROOM))
    d = with_plot(data, size=(W, H), scale=False)
    ok, _, _ = try_fit(d)
    if not ok:                      # rare: the larger plot places differently; keep the minimum
        W, H = mn
        d = with_plot(data, size=(W, H), scale=False)
    progress(f"Plot chosen: {W} x {H} m (smallest that fits: {mn[0]} x {mn[1]} m, "
             f"+{AUTO_ROOM * 100:.0f} % room on each side)")
    d["plot"]["auto"] = True
    d["plot"]["auto_min"] = list(mn)
    return d


def _too_small(data, base, name, reasons, progress):
    lay = Layout(copy.deepcopy(data))
    start = lay.size
    progress("The equipment does not fit on this plot. Searching for the smallest plot that works ...")
    mn = minimum_plot(data, start=start, progress=progress)
    if lay.boundary:
        from .layout.core import poly_area
        what = (f"the site ({poly_area(lay.boundary):.0f} m2, {_size_text(lay.size)} overall"
                + (f", {len(lay.keep_out)} keep-out area(s)" if lay.keep_out else "") + ")")
    else:
        what = f"a {_size_text(lay.size)} plot"
    if mn:
        msg = (f"The equipment does not fit on {what}. The smallest plot in which everything fits "
               f"with all rules met is {mn[0]} x {mn[1]} m ({mn[0] * mn[1]} m2); the plot must be at least that.")
    else:
        msg = (f"The equipment does not fit on {what}, and not on a plot 4 times as large either: "
               "check the zones, spacing rules and fixed positions in the input.")
    rep = [f"# Layout check - {name}", "", "## Plot too small", "", msg, "",
           "Why it does not fit:", ""] + [f"- {r}" for r in reasons] + [
           "", "The minimum keeps the proportions of the plot asked for, then trims each side; it is the "
           "smallest plot in which this tool can place everything with all rules met (whole metres)."]
    with open(base + "_check.md", "w", encoding="utf-8") as f:
        f.write("\n".join(rep) + "\n")
    return PlotTooSmall(msg, mn, reasons)


def run_layout(path, out, name=None, optimize=False, iters=30000, seed=7, color="ask", lines="ask",
               plot=None, site=None, site_layer=None, site_units=None, min_plot=False, progress=print):
    os.makedirs(out, exist_ok=True)
    name = name or os.path.splitext(os.path.basename(path))[0]
    base = os.path.join(out, name)

    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    data = apply_plot(data, plot, site, site_layer, site_units)
    use_color = ask_color(color, data if data is not AUTO else {})
    use_lines = ask_lines(lines, data if data is not AUTO else {})
    if data is AUTO:
        with open(path, encoding="utf-8") as f:
            data = _auto_plot(yaml.safe_load(f), base, name, progress)

    ok, lay, reasons = try_fit(data)
    if not ok:
        err = _too_small(data, base, name, reasons, progress)
        err.answers = ("yes" if use_color else "no", "yes" if use_lines else "no")
        raise err
    greedy_cost = lay.pipe_cost()
    if optimize:
        lay.optimize(iters=iters, seed=seed)
    issues = lay.check()
    smallest = minimum_plot(data, start=lay.size, progress=progress) if min_plot else None

    with open(base + "_layout.svg", "w", encoding="utf-8") as f:
        f.write(Sheet(lay, color=use_color, lines=use_lines).render(issues))
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", base + "_layout.pdf", base + "_layout.svg"], check=True)
        subprocess.run(["rsvg-convert", "-d", "200", "-p", "200", "-o", base + "_layout.png", base + "_layout.svg"],
                       check=True)
    write_dxf(lay, base + "_layout.dxf", lines=use_lines)
    if lay.site:
        write_site_dxf(lay, base + "_layout_on_site.dxf", lines=use_lines)
    ri = lay.routing_input()
    write_viewer(lay, base + "_3d.html", lines=use_lines)

    with open(base + "_routing_input.json", "w", encoding="utf-8") as f:
        json.dump(ri, f, indent=2)
    with open(base + "_nozzles.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["equipment", "nozzle", "size", "rating", "service", "E", "N", "EL", "dir_E", "dir_N", "dir_EL"])
        for nz in ri["nozzles"]:
            w.writerow([nz["equipment"], nz["id"], nz["size"], nz["rating"], nz["service"],
                        nz["E"], nz["N"], nz["EL"], *nz["dir"]])

    placed = copy.deepcopy(lay.data)
    by_tag = {it.tag: it for it in lay.items}
    placed["equipment"] = [d for d in placed["equipment"] if d["tag"] in by_tag]
    for d in placed["equipment"]:
        it = by_tag[d["tag"]]
        if not d.get("edge"):
            d["pos"] = it.pos
        d.pop("zone", None)              # placed already; zones no longer needed
        if it.type in ("rack", "road") and not d.get("edge"):
            d["L"] = it.L
    pl = placed.setdefault("plot", {})
    for k in ("override", "from", "auto", "auto_min"):
        pl.pop(k, None)
    if not lay.boundary:
        pl["origin"], pl["size"] = lay.origin, lay.size
    pl["grid"] = {"x": lay.grid_x, "y": lay.grid_y}
    for c in placed.get("connections", []):
        c.pop("_w", None)
    with open(base + "_placed.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(placed, f, sort_keys=False, allow_unicode=True)

    lines = [f"# Layout check - {lay.project.get('title', name)}", ""]
    if lay.site:
        si = lay.site
        lines += ["## Site", "",
                  f"- outline from {si['file']}: {si['boundary_from']}; units: {si['units']}",
                  f"- site area {si['area_m2']:g} m2, {_size_text(lay.size)} overall; "
                  f"{si['keep_out']} keep-out area(s)",
                  f"- plant E 0 / N 0 = drawing point X {si['offset'][0]:.3f}, Y {si['offset'][1]:.3f} "
                  "(drawing units); `*_layout_on_site.dxf` is the plan in the drawing's own coordinates",
                  ""]
    elif lay.boundary:
        lines += ["## Site", "", f"- outline from corner points, {_size_text(lay.size)} overall", ""]
    elif lay.data.get("plot", {}).get("auto"):
        mn = lay.data["plot"].get("auto_min", lay.size)
        lines += ["## Plot", "", f"- {_size_text(lay.size)}: chosen by the tool because no plot size was given: "
                  f"the smallest plot in which everything fits with all rules met is {_size_text(mn)}, "
                  f"plus {AUTO_ROOM * 100:.0f} % room on each side. Add more for roads, laydown and future "
                  "equipment if needed.", ""]
    else:
        lines += ["## Plot", "", f"- {_size_text(lay.size)}", ""]
    if smallest:
        lines[-1:-1] = [f"- smallest plot in which everything fits with all rules met: "
                        f"{smallest[0]} x {smallest[1]} m"]
    if lay.log:
        lines += ["## Auto-placement", ""] + [f"- {m}" for m in lay.log] + [""]
    lines += ["## Issues", ""]
    lines += [f"- **{lvl}** {who}: {msg}" for lvl, who, msg in issues] or ["- none"]
    cost, length = lay.pipe_cost()
    lines += ["", "## Piping cost (Manhattan estimate)", "",
              f"- after auto-placement: weighted cost {greedy_cost[0]:.0f}, length {greedy_cost[1]:.0f} m",
              f"- final layout: weighted cost {cost:.0f}, length {length:.0f} m",
              "- weight per metre = size [in] x class factor (x 1.15 if insulated); class factors: "
              + ", ".join(f"{k} {v:g}" for k, v in lay.class_factor.items())]
    if lay.spacing:
        lines += ["", "## Spacing rules (minimum edge-to-edge, m)", "",
                  "| Between | And | Min (m) | Except |", "|---|---|---|---|"]
        lines += [f"| {r['a']} | {r['b']} | {r['min']} | {', '.join(r.get('except', []))} |"
                  for r in lay.spacing]
    lines += ["", "## Connections", "",
              "| Line | From | To | Size | Weight/m | Est. length (m) |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['line']} | {r['from']} | {r['to']} | {r['size']} | {c['_w']:.1f} | "
              f"{r['est_length_m']} |" for r, c in zip(lay.connection_table(), lay.connections)]
    with open(base + "_check.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return lay, issues, "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pid2layout",
                                 description="P&ID line list -> optimised plot plan, elevation, DXF and 3D equipment view")
    from . import __version__
    ap.add_argument("--version", action="version", version=f"pid2layout {__version__}")
    ap.add_argument("yaml", help="layout input (equipment, nozzles, connections, rules)")
    ap.add_argument("-o", "--out", default="out")
    ap.add_argument("--name")
    ap.add_argument("--plot", default="ask",
                    help="plot: 'ask' (default, prompts when interactive), 'auto' (smallest plot that "
                         "fits), E x N in m ('86x62') or corner points in m ('0,0 80,0 80,50 0,50')")
    ap.add_argument("--site", help="site drawing (DXF) with the plot outline and keep-out areas")
    ap.add_argument("--site-layer", help="layer of the site boundary in the DXF (default: found automatically)")
    ap.add_argument("--site-units", choices=("mm", "cm", "m", "in", "ft"),
                    help="units of the DXF if its header does not say")
    ap.add_argument("--min-plot", action="store_true",
                    help="also report the smallest plot in which everything fits")
    ap.add_argument("--optimize", action="store_true",
                    help="minimise weighted piping cost by moving the non-fixed items")
    ap.add_argument("--iters", type=int, default=30000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--color", choices=("ask", "yes", "no"), default="ask",
                    help="colour drawing with PFD colours; 'ask' prompts when interactive")
    ap.add_argument("--lines", choices=("ask", "yes", "no"), default="ask",
                    help="show process connection lines (nozzle to nozzle); 'ask' prompts when interactive")
    a = ap.parse_args(argv)
    plot, site = a.plot, a.site
    while True:
        try:
            _, issues, report = run_layout(a.yaml, a.out, a.name, a.optimize, a.iters, a.seed, a.color,
                                           a.lines, plot, site, a.site_layer, a.site_units, a.min_plot)
            break
        except PlotTooSmall as e:
            print("\n" + str(e))
            if e.minimum and sys.stdin.isatty():
                ans = input(f"Make the layout on a {e.minimum[0]} x {e.minimum[1]} m plot instead? [Y/n] ")
                if not ans.strip() or ans.strip().lower().startswith("y"):
                    plot, site = f"{e.minimum[0]}x{e.minimum[1]}", None
                    a.color, a.lines = getattr(e, "answers", (a.color, a.lines))
                    continue
            print(f"Nothing drawn; see {a.out}/ for the check report.")
            return 2
        except (SiteError, ValueError) as e:
            print(f"error: {e}")
            return 2
    print(report)
    print(f"\noutputs written to {a.out}/")
    return 1 if any(i[0] == "ERROR" for i in issues) else 0


if __name__ == "__main__":
    sys.exit(main())
