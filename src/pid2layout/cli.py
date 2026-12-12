"""Command line: pid2layout <yaml> -o out/"""
import argparse
import copy
import csv
import json
import os
import shutil
import subprocess
import sys

import yaml

from .layout.core import Layout
from .layout.render import Sheet, write_dxf, write_viewer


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


def run_layout(path, out, name=None, optimize=False, iters=30000, seed=7, color="ask", lines="ask"):
    os.makedirs(out, exist_ok=True)
    name = name or os.path.splitext(os.path.basename(path))[0]
    base = os.path.join(out, name)

    lay = Layout.load(path)
    lay.auto_place()
    greedy_cost = lay.pipe_cost()
    if optimize:
        lay.optimize(iters=iters, seed=seed)
    issues = lay.check()
    use_color = ask_color(color, lay.data)
    use_lines = ask_lines(lines, lay.data)

    with open(base + "_layout.svg", "w", encoding="utf-8") as f:
        f.write(Sheet(lay, color=use_color, lines=use_lines).render(issues))
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", base + "_layout.pdf", base + "_layout.svg"], check=True)
        subprocess.run(["rsvg-convert", "-d", "200", "-p", "200", "-o", base + "_layout.png", base + "_layout.svg"],
                       check=True)
    write_dxf(lay, base + "_layout.dxf", lines=use_lines)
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
    for d, it in zip(placed["equipment"], lay.items):
        d["pos"] = it.pos
    for c in placed.get("connections", []):
        c.pop("_w", None)
    with open(base + "_placed.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(placed, f, sort_keys=False, allow_unicode=True)

    lines = [f"# Layout check - {lay.project.get('title', name)}", ""]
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
    ap.add_argument("yaml", help="layout input (equipment, nozzles, connections, rules)")
    ap.add_argument("-o", "--out", default="out")
    ap.add_argument("--name")
    ap.add_argument("--optimize", action="store_true",
                    help="minimise weighted piping cost by moving the non-fixed items")
    ap.add_argument("--iters", type=int, default=30000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--color", choices=("ask", "yes", "no"), default="ask",
                    help="colour drawing with PFD colours; 'ask' prompts when interactive")
    ap.add_argument("--lines", choices=("ask", "yes", "no"), default="ask",
                    help="show process connection lines (nozzle to nozzle); 'ask' prompts when interactive")
    a = ap.parse_args(argv)
    _, issues, report = run_layout(a.yaml, a.out, a.name, a.optimize, a.iters, a.seed, a.color, a.lines)
    print(report)
    print(f"\noutputs written to {a.out}/")
    return 1 if any(i[0] == "ERROR" for i in issues) else 0


if __name__ == "__main__":
    sys.exit(main())
