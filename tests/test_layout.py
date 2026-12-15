import math
import os

import pytest

from pid2layout.cli import run_layout
from pid2layout.layout.core import Layout, circle_poly, polys_overlap, rect_poly

HERE = os.path.dirname(__file__)
EXAMPLE = os.path.join(HERE, "..", "skills", "pid-to-layout", "examples", "solvent_recovery_unit.yaml")


def mini(equipment, connections=None, size=(20, 10)):
    return Layout({"plot": {"origin": [0, 0], "size": list(size)},
                   "equipment": equipment, "connections": connections or []})


def test_overlap_basic():
    a = rect_poly(0, 0, 2, 1, 0)
    assert polys_overlap(a, rect_poly(1.5, 0, 2, 1, 0))
    assert not polys_overlap(a, rect_poly(2.0, 0, 2, 1, 0))      # touching is not a clash
    assert polys_overlap(circle_poly(0, 0, 1), circle_poly(1.5, 0, 1))
    assert not polys_overlap(circle_poly(0, 0, 1), circle_poly(2.1, 0, 1))


def test_vessel_shell_nozzle_orientation():
    lay = mini([{"tag": "V-1", "type": "vertical_vessel", "pos": [5, 5], "D": 2.0, "H": 4,
                 "nozzles": [{"id": "N1", "face": "shell", "angle": 90, "elev": 1.0, "proj": 0.2},
                             {"id": "N2", "face": "top", "proj": 0.3}]}])
    n1, n2 = lay.items[0].nozzle_list()
    # 90 deg clockwise from North = East
    assert n1["E"] == pytest.approx(6.2) and n1["N"] == pytest.approx(5.0) and n1["EL"] == 1.0
    assert n1["dir"] == [1.0, 0.0, 0.0]
    assert n2["EL"] == pytest.approx(4.3) and n2["dir"] == [0.0, 0.0, 1.0]


def test_rotated_box_nozzle():
    lay = mini([{"tag": "P-1", "type": "pump", "pos": [5, 5], "rot": 90, "L": 2, "W": 1, "H": 1,
                 "nozzles": [{"id": "S", "face": "W", "elev": 0.3, "proj": 0.1}]}])
    s = lay.items[0].nozzle_list()[0]
    # local West face rotated 90 deg CCW points South
    assert s["E"] == pytest.approx(5.0) and s["N"] == pytest.approx(3.9)
    assert s["dir"][1] == pytest.approx(-1.0)


def test_check_finds_clash_and_access():
    lay = mini([
        {"tag": "A", "type": "box", "pos": [5, 5], "L": 2, "W": 2, "clearance": 1.0},
        {"tag": "B", "type": "box", "pos": [6, 5], "L": 2, "W": 2},           # clash
        {"tag": "C", "type": "box", "pos": [5, 7.5], "L": 2, "W": 2, "clearance": 0},  # in A's access zone
    ])
    msgs = [(lvl, who) for lvl, who, _ in lay.check()]
    assert ("ERROR", "A / B") in msgs
    assert any(lvl == "WARN" and "C" in who for lvl, who in msgs)


def test_auto_place_respects_zone_and_clearance():
    lay = mini([
        {"tag": "T-1", "type": "tank", "pos": [5, 5], "D": 2, "H": 3,
         "nozzles": [{"id": "N1", "face": "shell", "angle": 90, "elev": 0.3}]},
        {"tag": "P-1", "type": "pump", "L": 1.2, "W": 0.5, "H": 0.8, "zone": [8, 1, 19, 9],
         "nozzles": [{"id": "S", "face": "W", "elev": 0.3}]},
    ], connections=[{"from": "T-1.N1", "to": "P-1.S"}])
    lay.auto_place()
    p = lay.by_tag["P-1"].pos
    assert 8 <= p[0] <= 19 and 1 <= p[1] <= 9
    assert not [i for i in lay.check() if i[0] == "ERROR"]
    assert math.hypot(p[0] - 5, p[1] - 5) < 6      # placed close to its connected tank


def test_example_runs_clean(tmp_path):
    lay, issues, _ = run_layout(EXAMPLE, str(tmp_path))
    assert not [i for i in issues if i[0] == "ERROR"]
    for suffix in ("_layout.svg", "_layout.dxf", "_3d.html", "_routing_input.json", "_nozzles.csv", "_check.md"):
        assert (tmp_path / f"solvent_recovery_unit{suffix}").exists()
    dxf = (tmp_path / "solvent_recovery_unit_layout.dxf").read_text()
    assert dxf.rstrip().endswith("EOF")


# ---------------------------------------------------------------- rules and optimiser
def test_spacing_rule_and_exception():
    lay = mini([
        {"tag": "H-1", "type": "fired_heater", "pos": [5, 5], "L": 4, "W": 4, "H": 10},
        {"tag": "V-1", "type": "vertical_vessel", "pos": [14, 5], "D": 2, "H": 4},
        {"tag": "E-1", "type": "horizontal_vessel", "pos": [5, 9], "L": 4, "D": 1},
    ], size=(40, 20))
    lay.spacing = [{"a": "fired_heater", "b": "*", "min": 15, "except": ["E-1"]}]
    msgs = [(lvl, who, m) for lvl, who, m in lay.check()]
    assert any(lvl == "ERROR" and who == "H-1 / V-1" and "spacing" in m for lvl, who, m in msgs)
    assert not any("E-1" in who and "spacing" in m for _, who, m in msgs)


def test_stacking_only_on_structure():
    base = {"type": "horizontal_vessel", "L": 4, "D": 1.5}
    lay = mini([{"tag": "V-1", "pos": [5, 5], "cl_el": 1.0, **base},
                {"tag": "E-1", "pos": [5, 5], "cl_el": 6.0, "on_structure": True, **base}])
    assert not [i for i in lay.check() if "clash" in i[2]]
    lay2 = mini([{"tag": "V-1", "pos": [5, 5], "cl_el": 1.0, **base},
                 {"tag": "E-1", "pos": [5, 5], "cl_el": 6.0, **base}])
    assert [i for i in lay2.check() if "clash" in i[2]]


def test_bundle_pull_area_blocks():
    lay = mini([
        {"tag": "E-1", "type": "horizontal_vessel", "pos": [6, 5], "L": 4, "D": 1, "pull": "E",
         "clearance": 0},
        {"tag": "P-1", "type": "pump", "pos": [10, 5], "L": 1, "W": 0.5, "clearance": 0},
    ])
    assert any("pull area" in m for _, _, m in lay.check())


def test_optimise_lowers_cost_and_keeps_followers():
    eq = [
        {"tag": "T-1", "type": "tank", "pos": [3, 5], "D": 2, "H": 3,
         "nozzles": [{"id": "N1", "face": "shell", "angle": 90, "elev": 0.3}]},
        {"tag": "P-1A", "type": "pump", "pos": [17, 2], "movable": True, "L": 1.2, "W": 0.5,
         "nozzles": [{"id": "S", "face": "W", "elev": 0.3}]},
        {"tag": "P-1B", "type": "pump", "L": 1.2, "W": 0.5, "follow": {"tag": "P-1A", "offset": [0, 1.5]},
         "nozzles": [{"id": "S", "face": "W", "elev": 0.3}]},
    ]
    lay = mini(eq, connections=[{"line": '4"-P-00001-A1', "from": "T-1.N1", "to": "P-1A.S"},
                                {"line": '4"-P-00002-A1', "from": "T-1.N1", "to": "P-1B.S"}])
    lay.auto_place()
    before = lay.pipe_cost()[0]
    res = lay.optimize(iters=3000, seed=1)
    assert res["best_cost"] < before
    a, b = lay.by_tag["P-1A"].pos, lay.by_tag["P-1B"].pos
    assert (round(b[0] - a[0], 3), round(b[1] - a[1], 3)) == (0, 1.5)
    assert not [i for i in lay.check() if i[0] == "ERROR"]



def test_lines_option(tmp_path):
    run_layout(EXAMPLE, str(tmp_path / "on"), color="no", lines="yes")
    run_layout(EXAMPLE, str(tmp_path / "off"), color="no", lines="no")
    on = (tmp_path / "on" / "solvent_recovery_unit_layout.svg").read_text()
    off = (tmp_path / "off" / "solvent_recovery_unit_layout.svg").read_text()
    assert 'class="conn' in on and 'class="conn' not in off
    assert "CONNECTION" not in (tmp_path / "off" / "solvent_recovery_unit_layout.dxf").read_text().split("ENTITIES")[1]
    assert 'id="cConn" checked' in (tmp_path / "on" / "solvent_recovery_unit_3d.html").read_text()
    assert 'id="cConn" checked' not in (tmp_path / "off" / "solvent_recovery_unit_3d.html").read_text()


# ---------------------------------------------------------------- plot size and site drawing
from pid2layout.layout.core import PlotTooSmall, try_fit, with_plot  # noqa: E402
from pid2layout.layout.site import load_site  # noqa: E402


def _yaml():
    import yaml
    with open(EXAMPLE, encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_plot_too_small_reports_a_minimum_that_fits(tmp_path):
    with pytest.raises(PlotTooSmall) as e:
        run_layout(EXAMPLE, str(tmp_path), color="no", lines="no", plot="14x9", progress=lambda m: None)
    W, H = e.value.minimum
    assert W > 14 or H > 9
    assert "smallest plot" in (tmp_path / "solvent_recovery_unit_check.md").read_text()
    ok, lay, why = try_fit(with_plot(_yaml(), size=(W, H)))
    assert ok, why
    lay, issues, _ = run_layout(EXAMPLE, str(tmp_path), color="no", lines="no", plot=f"{W}x{H}")
    assert not [i for i in issues if i[0] == "ERROR"] and lay.size == [W, H]


def test_corner_points_site(tmp_path):
    lay, issues, _ = run_layout(EXAMPLE, str(tmp_path), color="no", lines="no",
                                plot="0,0 34,0 34,18 26,24 0,24")
    assert lay.boundary and not [i for i in issues if i[0] == "ERROR"]
    from pid2layout.layout.core import poly_inside
    assert all(poly_inside(it.footprint(), lay.boundary) for it in lay.items)


def _write_site_dxf(path):
    X0, Y0 = 72500000.0, 168300000.0
    def lw(layer, pts):
        out = ["0", "LWPOLYLINE", "8", layer, "90", str(len(pts)), "70", "1"]
        for x, y in pts:
            out += ["10", f"{X0 + x * 1000:.1f}", "20", f"{Y0 + y * 1000:.1f}"]
        return out
    ents = lw("FRAME", [(-20, -20), (80, -20), (80, 60), (-20, 60)])
    ents += lw("PERCEEL", [(0, 0), (36, 0), (36, 20), (28, 26), (0, 26)])
    ents += lw("EXIST-BUILDING", [(1, 20), (7, 20), (7, 25), (1, 25)])
    for a, b in [((30, 2), (35, 2)), ((35, 2), (35, 8)), ((35, 8), (30, 8)), ((30, 8), (30, 2))]:
        ents += ["0", "LINE", "8", "KEEP-OUT", "10", str(X0 + a[0] * 1000), "20", str(Y0 + a[1] * 1000),
                 "11", str(X0 + b[0] * 1000), "21", str(Y0 + b[1] * 1000)]
    hdr = ["0", "SECTION", "2", "HEADER", "9", "$INSUNITS", "70", "4", "0", "ENDSEC",
           "0", "SECTION", "2", "ENTITIES"]
    path.write_text("\n".join(hdr + ents + ["0", "ENDSEC", "0", "EOF"]) + "\n")


def test_site_dxf_boundary_and_keep_out(tmp_path):
    dxf = tmp_path / "site.dxf"
    _write_site_dxf(dxf)
    b, ko, info = load_site(str(dxf))
    assert b[0] == [0.0, 0.0] and max(p[0] for p in b) == 36.0     # PERCEEL, not the frame, in m
    assert len(ko) == 2 and info["offset"] == [72500000.0, 168300000.0]
    lay, issues, _ = run_layout(EXAMPLE, str(tmp_path / "out"), color="no", lines="no", site=str(dxf))
    assert not [i for i in issues if i[0] == "ERROR"]
    from pid2layout.layout.core import polys_intersect
    for it in lay.items:
        for k in lay.keep_out:
            assert not polys_intersect(it.footprint(grow=it.clearance), k["poly"]), (it.tag, k["name"])
    assert (tmp_path / "out" / "solvent_recovery_unit_layout_on_site.dxf").exists()


def test_edge_road_follows_the_plot():
    d = _yaml()
    d["equipment"].append({"tag": "RD-9", "type": "road", "edge": "S", "W": 4})
    from pid2layout.layout.core import Layout
    lay = Layout(with_plot(d, size=(40, 30)))
    rd = lay.by_tag["RD-9"]
    assert rd.L == 40 and rd.pos == [20.0, 2.0]


def test_no_plot_size_tool_chooses_smallest_plus_room(tmp_path):
    import yaml
    d = _yaml()
    d.pop("plot")
    src = tmp_path / "noplot.yaml"
    src.write_text(yaml.safe_dump(d, sort_keys=False))
    lay, issues, _ = run_layout(str(src), str(tmp_path / "out"), color="no", lines="no", progress=lambda m: None)
    assert not [i for i in issues if i[0] in ("ERROR", "WARN")]
    mn = lay.data["plot"]["auto_min"]
    assert lay.size[0] >= mn[0] and lay.size[1] >= mn[1]
    assert "chosen by the tool" in (tmp_path / "out" / "noplot_check.md").read_text()
    for it in lay.items:            # access zones on the plot, nothing over a road
        assert lay._access_in_plot(it), it.tag


def test_nothing_above_a_pump():
    pump = {"tag": "P-1", "type": "pump", "pos": [5, 5], "L": 1.5, "W": 0.8, "H": 1.0, "clearance": 0}
    ves = {"tag": "V-1", "type": "horizontal_vessel", "pos": [5, 5], "L": 3, "D": 1.2,
           "cl_el": 6.0, "on_structure": True, "clearance": 0}
    lay = mini([pump, ves])
    assert any(lvl == "ERROR" and "lifting" in m for lvl, _, m in lay.check())
    # 'lift: false' lifts the rule; an ordinary vessel below a structure is still fine
    lay2 = mini([{**pump, "lift": False}, ves])
    assert not [i for i in lay2.check() if i[0] == "ERROR"]
    # auto-placement does not put the vessel above the pump
    lay3 = mini([pump, {k: v for k, v in ves.items() if k != "pos"}])
    lay3.auto_place()
    assert not [i for i in lay3.check() if i[0] == "ERROR"]


def test_crane_reach_from_road():
    road = {"tag": "RD-1", "type": "road", "pos": [20, 1], "L": 40, "W": 2}
    near = {"tag": "P-1", "type": "pump", "pos": [5, 5], "L": 1.5, "W": 0.8, "clearance": 0}
    far = {**near, "tag": "P-2", "pos": [5, 28]}
    ex = {"tag": "E-1", "type": "horizontal_vessel", "pos": [30, 28], "L": 4, "D": 1, "pull": "W",
          "clearance": 0}
    lay = mini([road, near, far, ex], size=(40, 32))
    warns = [(w, m) for lvl, w, m in lay.check() if lvl == "WARN"]
    assert any(w == "P-2" and "crane reach" in m for w, m in warns)
    assert not any(w == "P-1" for w, _ in warns)
    assert any(w == "E-1" and "pull area" in m for w, m in warns)
    lay2 = Layout({"plot": {"origin": [0, 0], "size": [40, 32]}, "rules": {"crane_reach": 30},
                   "equipment": [road, near, far, ex], "connections": []})
    assert not [i for i in lay2.check() if i[0] == "WARN" and "crane reach" in i[2]]
    # no roads: an INFO, no warning
    assert any(lvl == "INFO" for lvl, _, _ in mini([near]).check())
