"""pipe_supports - STR-PS-002 (the three tests) and the STR-PS-001 load per hanger, on the routed skidlib model.

Scope (PIPE-SVC-001; harness/lib/rule_scope.py): the lines whose service_class (line-list.csv) the project's
STR-PS-002 entry lists in applies_to (<project>/01_Design_Basis/05_Standards_Specifications/Design_Rules/structural.yaml,
`STR-PS-002: {applies_to: [...]}`): hygienic lines, and utility-water lines where the entry lists them (stainless tube).
applies_to `unknown`, no line in scope, or no model source yet: PASS - not checked, exit 0. (A project file in the
section layout, `pipe_supports: {applies_to_lines: [...]}`, is read too.)

Builds the centreline network of every in-scope line: tubes, elbows (arc length), tees (run and branch), ferrules,
and each in-line valve, instrument or strainer as one span between its faces. Supports are the STR-PS-001 hangers
(items PS-nnn-HGR) and the equipment nozzles and exchanger ports (HX-* faces) the pipe is made up to. An in-line
component never counts as a support; a hanger on a tube inside a placed instrument spool part does, and the part's
span is split there. Pump (P-*) faces are pump connections; tie-ins and capped branches are free ends. Where the
model's pieces do not meet end to end (a welded-in instrument's own stubs are not pieces), the gap is joined when it
is no longer than JOIN_MAX_IN, and every join is listed.

STR-PS-002 (harness/design-rules/structural.yaml): a support is placed only where one of three tests needs it.
  Test 1  span: no span between adjacent supports is longer than max_span_in (the tightest limit of the lines the
          span crosses).
  Test 2  held from one side: with any one clamped in-line component out, the pipe on each side of it has a support
          within max_held_one_side_in of the open face; a free end is within the same distance of a support. A
          component is clamped when both its faces are at a clamp joint of the model; one welded in on either side
          is not taken out and is listed. A side with no support on it at all that runs out to a tie-in or an
          open end comes off with the part, or is plant pipe's to carry: listed, not a finding (its length is the
          free end's distance above). Pump connections hold the pipe for this test.
  Test 3  pump and load: every pump connection has a support within max_from_pump_in; no hanger carries more than
          max_load_per_hanger_lb.
  Also    every hanger centre is at least min_clear_of_joint_in from its tube's ends.
Listed as notes, never as findings: each hanger no test needs (the findings are the same or fewer without it), and
what each support bar lands on (STR-PS-002 landing_order: tank side wall or top, a frame member that is there
anyway, a member added for the support).

Load calc (first pass, not a certification, Gate 3): weight of tube, fittings, clamps, water (SG 1.0) and
components, each element shared between its two nearest supports along the pipe by the lever rule (all of it to
the one support where the element overhangs past it). Per bar: axial stress, Euler load (fixed base, free top,
K = 2), bending + axial with 10 % of the load sideways at the hanger, sway at that load and at the STR-PS-001 sizing
side load. E is STR-PS-001 sizing_load_case E_psi and the side load its side_load_lb. The bar stress is compared
with an allowable only where the rules give one (STR-PS-001 sizing_load_case allowable_psi); until then the stress
is listed and the stress check is NOT CHECKED.

Component weights (STR-PS-002 `weights`): the project's record first: equipment-list.csv operating_weight_lb (else
empty_weight_lb), or weight_lb of the current component register row (job library, then project;
harness/lib/components.py) whose component_id (or pid_tag, where a register carries that column) is the key. Where
none is recorded, the approximate weight the rule gives (approximate_weight_lb: by_tag in the project's or job's
entry, then by_tag_prefix) is used and the component is listed as approximate. A component with neither is listed
"not checked (no weight)" and carries nothing, so the loads are then a lower bound and say so.

Findings accepted by decision: the project's accepted-findings.yaml, `pipe_supports: {accepted: {<finding id>:
record}}` (harness/lib/accepted_findings.py). The finding id is the text in square brackets at the start of each
finding line; it names pieces and tags, never a PS number, so it survives renumbering.

Exit-code contract (harness/checks/README.md): 0 = PASS, 1 = FAIL, 3 = ERROR (could not run). First line = summary.
  python harness/checks/pipe_supports.py [--report <dir>]   writes pipe-support-calc.csv / .md there
"""
from __future__ import annotations

import argparse
import csv
import heapq
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "CLAUDE.md").exists()) / "harness" / "lib"))
import repo_paths as rp  # noqa: E402
import rule_scope  # noqa: E402
import components  # noqa: E402
import accepted_findings  # noqa: E402

if rp.HAS_MODEL:
    sys.path.insert(0, str(rp.SKID_MODEL))

WATER = 0.036127            # lb/in^3, SG 1.0 (physics, not a rule value)
JOIN_MAX_IN = 1.0           # a break in the model's pieces no longer than this is joined (and listed); not a rule value
CLAMP_TOL_IN = 0.15         # a component face this close to a clamp joint's point is a clamped face
WORSE_IN = 0.5              # a finding counts as worse without a hanger when its value grows by more than this

# Findings accepted by decision on this project, with the record (as interference.py ACCEPTED). Printed, not failed.
# They are the project's records, read from its accepted-findings.yaml (harness/lib/accepted_findings.py; Bob, chat,
# 2026-11-10); empty when the project has accepted nothing.
ACCEPTED: dict[str, str] = accepted_findings.pipe_supports()


def rules(harness_dir: Path | None = None, project_dir: Path | None = None, classes_by_line: dict | None = None,
          job_dir: Path | None = None):
    """(STR-PS-002 values with by_od and approx, lines in scope or None, notes, STR-PS-001 sizing load case).

    Three levels (harness/lib/rule_scope.py). Harness file: section layout (pipe_supports: [{id: STR-PS-002, ...}]).
    Job file (job/design-rules/structural.yaml) and project file: the rule id at the top level (STR-PS-002:
    {applies_to, values_by_od_in?, approximate_weight_lb?}); a project file in the section layout (pipe_supports:
    {applies_to_lines, values_by_od_in, approximate_weight_lb}) is read too. Values by tube OD: harness
    values_by_od_in ("3.0"), then the job's, then the project's; the top-level keys are the 2.0 in values.
    Approximate weights (r["approx"]: {"tag": {...}, "prefix": {...}}): the same order, the lower level winning.
    Scope: the job's applies_to narrowed by the project's."""
    h = rule_scope.read_yaml((harness_dir or rp.HARNESS_DESIGN_RULES) / "structural.yaml")
    jd = rule_scope.read_yaml((job_dir or rp.JOB_DESIGN_RULES) / "structural.yaml") or {}
    pdir = project_dir or rule_scope.project_rules_dir()
    j = (rule_scope.read_yaml(pdir / "structural.yaml") if pdir is not None else None) or {}
    r = rule_scope.find_rule(h, "STR-PS-002")
    if r is None:
        raise KeyError("STR-PS-002 not found in harness structural.yaml")
    sizing = dict((rule_scope.find_rule(h, "STR-PS-001") or {}).get("sizing_load_case") or {})
    old = j.get("pipe_supports") if isinstance(j.get("pipe_supports"), dict) else None
    entry = j.get("STR-PS-002") if isinstance(j.get("STR-PS-002"), dict) else None
    job_entry = rule_scope.find_rule(jd, "STR-PS-002")
    proj_by_od = ((entry or {}).get("values_by_od_in") or (old or {}).get("values_by_od_in") or {})
    r = dict(r)
    r["by_od"] = {**{float(k): v for k, v in (r.get("values_by_od_in") or {}).items()},
                  **{float(k): v for k, v in ((job_entry or {}).get("values_by_od_in") or {}).items()},
                  **{float(k): v for k, v in proj_by_od.items()}}
    approx = {"tag": {}, "prefix": {}}
    for src in (r, job_entry or {}, old or {}, entry or {}):
        aw = src.get("approximate_weight_lb") or {}
        approx["tag"].update({str(k): float(v) for k, v in (aw.get("by_tag") or {}).items()})
        approx["prefix"].update({str(k): float(v) for k, v in (aw.get("by_tag_prefix") or {}).items()})
    r["approx"] = approx
    if old is not None and entry is None and old.get("applies_to_lines"):
        return r, set(old["applies_to_lines"]), [], sizing
    scope_entry = rule_scope.merge_entries(None, job_entry, entry)
    lines, notes = rule_scope.lines_in_scope("STR-PS-002", scope_entry, classes_by_line)
    return r, lines, notes, sizing


def limits_for(r, od):
    """The STR-PS-002 values for a tube OD: the values_by_od_in entry when there is one, else the 2.0 in top level."""
    return {**r, **r["by_od"].get(round(float(od), 3), {})} if od is not None else r


def _num(v) -> float | None:
    try:
        return None if rule_scope.is_unknown(v) else float(str(v).strip())
    except ValueError:
        return None


def recorded_weights(data_dir: Path | None = None, libs: list | None = None) -> dict[str, tuple[float, str]]:
    """{tag: (lb, source)} from the records only: equipment-list.csv operating_weight_lb (water full), else
    empty_weight_lb; then weight_lb of the current component register rows (job library first, then project;
    harness/lib/components.py), keyed by component_id and by pid_tag where a register carries one. Nothing is assumed.
    libs: components.Library list (a test's scratch registers); default both libraries."""
    out: dict[str, tuple[float, str]] = {}
    eq = (data_dir or rp.DATA) / "equipment-list.csv"
    if eq.is_file():
        with open(eq, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                t = (row.get("tag") or "").strip()
                for col in ("operating_weight_lb", "empty_weight_lb"):
                    w = _num(row.get(col))
                    if t and w is not None:
                        out[t] = (w, f"equipment-list.csv {col} {w:g} lb")
                        break
    by_comp = components.weights(libs)
    for key, rec in by_comp.items():
        if key not in out:
            out[key] = rec
    # a P&ID tag names its part through the component_id column of the project's tag lists (Bob, chat, 2026-10-26)
    for name in ("equipment-list.csv", "valve-list.csv", "instrument-list.csv"):
        p = (data_dir or rp.DATA) / name
        if not p.is_file():
            continue
        with open(p, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                t, cid = (row.get("tag") or "").strip(), (row.get("component_id") or "").strip()
                if t and cid in by_comp and t not in out:
                    w, src = by_comp[cid]
                    out[t] = (w, f"{src} (via {name} component_id)")
    return out


WEIGHTS: dict[str, tuple[float, str]] | None = None   # recorded weights, read once per run (main), or set by a test
APPROX: dict | None = None                            # STR-PS-002 approximate_weight_lb ({"tag": {}, "prefix": {}})
APPROX_NOTE = "approximate"


def comp_weight(key) -> tuple[float | None, str]:
    """(lb, source) for a component tag: its recorded weight, else the STR-PS-002 approximate weight for its tag or
    tag prefix (source starts "approximate"), else (None, 'not checked (no weight)')."""
    global WEIGHTS
    if WEIGHTS is None:
        WEIGHTS = recorded_weights()
    if key in WEIGHTS:
        return WEIGHTS[key]
    a = APPROX or {}
    if key in (a.get("tag") or {}):
        return a["tag"][key], f"{APPROX_NOTE} {a['tag'][key]:g} lb (STR-PS-002 approximate_weight_lb by_tag)"
    pre = str(key).split("-")[0]
    if pre in (a.get("prefix") or {}):
        return a["prefix"][pre], f"{APPROX_NOTE} {a['prefix'][pre]:g} lb (STR-PS-002 approximate_weight_lb, {pre})"
    return None, "not checked (no weight)"


class Net:
    def __init__(self):
        self.adj = defaultdict(list)        # node -> [(node, length, edge id)]
        self.edges = {}                     # id -> dict
        self.kind = {}                      # node -> support | pump | free | None
        self.label = {}

    @staticmethod
    def key(p):
        return tuple(round(c, 2) for c in p)

    def add(self, a, b, length, **info):
        ka, kb = self.snap(a) or self.key(a), self.snap(b) or self.key(b)
        eid = len(self.edges)
        self.edges[eid] = {"a": ka, "b": kb, "pa": tuple(a), "pb": tuple(b), "len": max(length, 1e-6), **info}
        self.adj[ka].append((kb, self.edges[eid]["len"], eid))
        self.adj[kb].append((ka, self.edges[eid]["len"], eid))
        return eid

    def snap(self, p, tol=0.06):
        """The network node at p, or the nearest within tol (faces and piece ends differ by rounding)."""
        k = self.key(p)
        if k in self.adj:
            return k
        best = min(self.adj, key=lambda n: sum((a - b) ** 2 for a, b in zip(n, p)), default=None)
        if best is not None and math.dist(best, p) <= tol:
            return best
        return None

    def mark(self, p, kind, label):
        k = self.snap(p)
        if k is None:
            return None
        if self.kind.get(k) != "support":
            self.kind[k] = kind
            self.label[k] = label
        return k

    def nearest_supports(self, start, skip_edge=None, n=2, start_dist=None, comps=False):
        """Up to n supports by path distance from start (a node, or {node: dist}), not passing a support.
        skip_edge: an edge id, or a set of them, the walk never takes. comps=True: each result also carries the
        in-line components on its path, and self.path_lines[support] the lines its path crosses (line numbers break
        at reducers, LINE-NUM-001, so a span can cross several)."""
        skip = skip_edge if isinstance(skip_edge, (set, frozenset)) else ({skip_edge} if skip_edge is not None else ())
        dist = dict(start_dist) if start_dist else {start: 0.0}
        prev = {}
        self.path_lines = {}
        pq = [(d, k) for k, d in dist.items()]
        heapq.heapify(pq)
        found, seen = [], set()
        while pq and len(found) < n:
            d, u = heapq.heappop(pq)
            if u in seen:
                continue
            seen.add(u)
            if self.kind.get(u) == "support":
                if comps:
                    on, lns, x = set(), set(), u
                    while x in prev:
                        x, eid = prev[x]
                        if self.edges[eid].get("comp"):
                            on.add(self.edges[eid]["comp"])
                        if self.edges[eid].get("line"):
                            lns.add(self.edges[eid]["line"])
                    self.path_lines[u] = lns
                    found.append((u, d, on))
                else:
                    found.append((u, d))
                continue                    # never pass through a support
            for v, L, eid in self.adj[u]:
                if eid in skip:
                    continue
                nd = d + L
                if nd < dist.get(v, 1e18):
                    dist[v] = nd
                    prev[v] = (u, eid)
                    heapq.heappush(pq, (nd, v))
        return found

    def is_end(self, k):
        """A free end: a tie-in or capped branch, or a node only one edge reaches that nothing else marks."""
        return self.kind.get(k) == "free" or (len(self.adj[k]) == 1 and k not in self.kind)

    def reaches_free_end(self, start, skip_edges):
        """True when, leaving start without taking skip_edges, the pipe ends at a free end before any support or
        in-line component: that side looks onto the plant pipe."""
        skip = skip_edges if isinstance(skip_edges, (set, frozenset)) else {skip_edges}
        stack, seen = [start], {start}
        while stack:
            u = stack.pop()
            if self.is_end(u) and u != start:
                return True
            if self.kind.get(u) == "free":
                return True
            if self.kind.get(u) == "support":
                continue
            for v, _, eid in self.adj[u]:
                if eid in skip or v in seen or self.edges[eid].get("comp"):
                    continue
                seen.add(v)
                stack.append(v)
        return False


def build_net(m, lines):
    from skidlib.reports import piping_mass_rows
    from skidlib import vec as V
    from skidlib.model import elbow_chords
    net = Net()
    mass = {r["object"]: float(r["mass_lb"]) + float(r["liquid_in3"]) * WATER for r in piping_mass_rows(m)}
    point_loads = []                                   # (node, lb, what)
    hangers = [it for it in m.items.values() if it.key.endswith("-HGR")]
    hang_pts = [(it.key, it.step["plane_origin"]) for it in hangers]
    tube_hangers = defaultdict(list)                  # pid -> [(distance from the tube's start, tube length, hanger key)]
    # clamp joints carry the gasket gap, so the two faces sit half of it either side of the joint point; seeding a
    # node there makes both faces snap to it and the joint stays one connection
    for j in m.joints:
        if j.line in lines:
            net.adj.setdefault(net.key(j.point), [])
    for sp in m.spools:
        if sp.line not in lines:
            continue
        for pc in sp.pieces:
            g, w = pc.geom, mass.get(pc.pid, 0.0)
            info = {"line": sp.line, "pid": pc.pid, "spool": sp.sid}
            if pc.kind == "tube":
                a, b = g["p0"], g["p1"]
                L = V.dist(a, b)
                cuts = []
                for hk, hp in hang_pts:
                    if V.point_seg_dist(hp, a, b) < 0.02:
                        t = V.dot(V.sub(hp, a), V.sub(b, a)) / (L * L)
                        cuts.append((t, hk, hp))
                        tube_hangers[pc.pid].append((t * L, L, hk))
                pts = [(0.0, a)] + [(t, hp) for t, _, hp in sorted(cuts)] + [(1.0, b)]
                for (t0, p0), (t1, p1) in zip(pts, pts[1:]):
                    net.add(p0, p1, (t1 - t0) * L, kind="tube", w=w * (t1 - t0), **info)
                for _, hk, hp in cuts:
                    net.mark(hp, "support", hk)
            elif pc.kind == "elbow":
                ch = elbow_chords(g, 8)
                for p0, p1 in zip(ch, ch[1:]):
                    net.add(p0, p1, pc.length / 8, kind="elbow", w=w / 8, elbow=pc.pid, **info)
            elif pc.kind == "tee":
                c = g["center"]
                for p in (g["run_p0"], g["run_p1"], g["branch_end"]):
                    net.add(c, p, V.dist(c, p), kind="tee", w=w / 3, **info)
            else:
                net.add(g["weld_end"], g["face"], V.dist(g["weld_end"], g["face"]), kind=pc.kind, w=w, **info)
    for j in m.joints:
        if j.line in lines and net.snap(j.point):
            point_loads.append((net.snap(j.point), mass.get(j.jid, 0.0), j.jid))
    comps, unplaced, no_weight, approx = [], [], [], {}
    # A hanger may clamp a tube inside a placed instrument spool part. Such a hanger is a support like any other: the
    # component's span is split at it and its distance from the tube's ends is checked against that tube.
    inst_hangers = defaultdict(list)                  # instrument tag -> [(hanger key, point)]
    for sp in getattr(m, "inst_spools", []):
        for pc in sp.pieces:
            if pc.kind != "tube":
                continue
            a, b = pc.geom["p0"], pc.geom["p1"]
            L = V.dist(a, b)
            for hk, hp in hang_pts:
                if L > 0 and V.point_seg_dist(hp, a, b) < 0.02:
                    t = V.dot(V.sub(hp, a), V.sub(b, a)) / (L * L)
                    tube_hangers[pc.pid].append((t * L, L, hk))
                    inst_hangers[sp.inst_tag].append((hk, hp))

    def weight_of(key):
        wt, why = comp_weight(key)
        if wt is None:
            no_weight.append(key)
        elif why.startswith(APPROX_NOTE):
            approx[key] = wt
        return wt, why

    def add_comp(it, f0, f1):
        """The component as one span between its faces, split at any hanger on its own tube; returns the edge ids in
        face order (in face first)."""
        wt, why = weight_of(it.key)
        wt = wt or 0.0
        L = math.dist(f0, f1)
        cuts = []
        for hk, hp in inst_hangers.get(it.tag, ()):
            if L > 0 and V.point_seg_dist(hp, f0, f1) < 0.25:
                cuts.append((V.dot(V.sub(hp, f0), V.sub(f1, f0)) / (L * L), hk, hp))
            else:
                unplaced.append(f"{hk} (on {it.key}'s tube, off its face-to-face line)")
        pts = [(0.0, f0)] + [(t, hp) for t, _, hp in sorted(cuts)] + [(1.0, f1)]
        eids = [net.add(p0, p1, (t1 - t0) * L, kind="component", w=wt * (t1 - t0), comp=it.key, why=why, line=it.line)
                for (t0, p0), (t1, p1) in zip(pts, pts[1:])]
        for _, hk, hp in cuts:
            net.mark(hp, "support", hk)
        return tuple(eids)

    # in-line components first: a valve clamped straight onto a nozzle has a face no pipe piece ends at, and
    # its span makes that node, so the nozzle can then mark it as a support
    for it in m.items.values():
        if it.kind in ("valve", "instrument", "equipment") and it.line in lines and "in" in it.faces \
                and "out" in it.faces and not it.key.startswith(("P-", "HX-")):
            f = [it.faces["in"][0], it.faces["out"][0]]
            if any(net.snap(p) for p in f):
                comps.append((it.key, add_comp(it, f[0], f[1])))
    done = {k for k, _ in comps}
    for it in m.items.values():
        if it.key in done:
            continue
        if it.kind == "nozzle":
            for pt, _ in it.faces.values():
                net.mark(pt, "support", it.key)
        elif it.key.startswith("HX-") and it.kind == "equipment":
            # an exchanger's ports carry the tube that lands on them; only the faces the model gives, and only
            # those on the network (an in-scope line), are marked
            for name, (pt, _) in (it.faces or {}).items():
                if net.snap(pt):
                    net.mark(pt, "support", f"{it.key} {name}")
        elif it.key.startswith("P-") and it.kind == "equipment":
            for name, (pt, _) in it.faces.items():
                net.mark(pt, "pump", f"{it.key} {name}")
        elif it.kind == "tie-in":
            net.mark(it.faces["face"][0], "free", it.key)
        elif it.kind == "fitting" and it.line in lines and "out" in it.faces and net.snap(it.faces["out"][0]):
            # a clamp x clamp reducer on an equipment port (a relief valve port, say): the line must carry no
            # load on the port, so its end there is a free end, not a support
            net.mark(it.faces["out"][0], "free", it.key)
        elif it.kind in ("valve", "instrument", "equipment") and it.line in lines:
            if "in" in it.faces and "out" in it.faces:
                # neither face is at a piece end (a welded-in part whose own stubs are not pieces): placed between
                # its faces, and the breaks at its ends are joined below
                comps.append((it.key, add_comp(it, it.faces["in"][0], it.faces["out"][0])))
            elif "process" in it.faces and net.snap(it.faces["process"][0]):
                wt, why = weight_of(it.key)
                net.label.setdefault(net.snap(it.faces["process"][0]), it.key)     # named where it ends a branch
                if wt is not None:
                    point_loads.append((net.snap(it.faces["process"][0]), wt, f"{it.key} ({why})"))
            elif it.faces and not it.key.startswith("IP-"):
                unplaced.append(it.key)
    # breaks in the model's pieces: an end only one edge reaches, with another node within JOIN_MAX_IN, is joined to
    # it by a weightless edge of that length. Every join is listed, so a wrong one is seen.
    joins = []
    for k in [k for k in list(net.adj) if len(net.adj[k]) == 1 and not net.kind.get(k)]:
        if len(net.adj[k]) != 1:
            continue                                   # an earlier join reached this end
        own, _, eid0 = net.adj[k][0]
        e0 = net.edges[eid0]
        # never to another point of the same piece (a tee's branch end is an end, not a break)
        others = [n for n in net.adj if n != k and n != own
                  and not (e0.get("pid") and any(net.edges[e].get("pid") == e0["pid"] for _, _, e in net.adj[n]))]
        if not others:
            continue
        oth = min(others, key=lambda n: math.dist(n, k))
        dd = math.dist(oth, k)
        if dd <= JOIN_MAX_IN:
            e1 = net.edges[net.adj[oth][0][2]] if net.adj[oth] else {}
            net.add(k, oth, dd, kind="join", w=0.0, line=e0.get("line"))
            joins.append((e0.get("pid") or e0.get("comp") or "?", e1.get("pid") or e1.get("comp") or net.label.get(oth, "?"), dd))
    net.unplaced = unplaced
    net.no_weight = sorted(set(no_weight))
    net.approx = dict(sorted(approx.items()))
    net.joins = joins
    return net, comps, point_loads, tube_hangers


def write_not_checked(report: Path | None, line: str) -> None:
    """--report when nothing is measured: the calc files say so (a build is complete, and fileable, either way)."""
    if not report:
        return
    report.mkdir(parents=True, exist_ok=True)
    (report / "pipe-support-calc.csv").write_text("support,load_lb,result\n", encoding="utf-8", newline="\n")
    (report / "pipe-support-calc.md").write_text(
        "# Pipe support calc (STR-PS-001 load, STR-PS-002 placement)\n\nGenerated by harness/checks/pipe_supports.py."
        f"\n\n**Result: not checked.** {line}\n", encoding="utf-8", newline="\n")


def clamped_faces(m, net, comps, lines):
    """{component key: (in clamped, out clamped)}: a face is clamped when a clamp joint of the model is at it."""
    pts = [j.point for j in m.joints if j.line in lines]
    out = {}
    for key, eids in comps:
        ends = (net.edges[eids[0]]["pa"], net.edges[eids[-1]]["pb"])
        out[key] = tuple(any(math.dist(p, q) <= CLAMP_TOL_IN for q in pts) for p in ends)
    return out


class Evaluation:
    """The three tests on a network, for the supports marked on it now."""

    def __init__(self, net, comps, point_loads, tube_hangers, r, od_of, clamped):
        self.net, self.comps, self.point_loads, self.tube_hangers = net, comps, point_loads, tube_hangers
        self.r, self.od_of, self.clamped = r, od_of, clamped
        self.hanger_pid = {hk: pid for pid, hs in tube_hangers.items() for _, _, hk in hs}
        self.pump_nodes = [k for k, v in net.kind.items() if v == "pump"]
        self.free_nodes = [k for k in net.adj if net.is_end(k)]

    def lim(self, line):
        return limits_for(self.r, self.od_of.get(line))

    def name(self, node):
        """A support's name that does not change when PS numbers do: the piece its hanger is on."""
        lab = self.net.label.get(node, str(node))
        return f"hanger on {self.hanger_pid[lab]}" if lab in self.hanger_pid else lab

    def end_name(self, node):
        if node in self.net.label:
            return self.net.label[node]
        e = self.net.edges[self.net.adj[node][0][2]]
        return f"open end of {e.get('pid') or e.get('comp') or '?'}"

    def loads(self, step=2.0):
        """({support node: lb}, {support node: [(what, lb)]}, lb on no support) by the lever rule."""
        net = self.net
        reaction, contrib, un = defaultdict(float), defaultdict(list), 0.0

        def share(nd, lb, what):
            nonlocal un
            ns = net.nearest_supports(None, start_dist=nd, n=2)
            if not ns:
                un += lb
            elif len(ns) == 1:
                reaction[ns[0][0]] += lb
                contrib[ns[0][0]].append((what, lb))
            else:
                (s1, d1), (s2, d2) = ns
                f1 = d2 / (d1 + d2) if d1 + d2 > 0 else 1.0
                reaction[s1] += lb * f1
                reaction[s2] += lb * (1 - f1)
                contrib[s1].append((what, lb * f1))
                contrib[s2].append((what, lb * (1 - f1)))
        for e in net.edges.values():
            if not e["w"]:
                continue
            n = max(1, int(math.ceil(e["len"] / step)))
            for i in range(n):
                t = (i + 0.5) / n
                share({e["a"]: t * e["len"], e["b"]: (1 - t) * e["len"]}, e["w"] / n,
                      e.get("comp") or e.get("elbow") or e["kind"])
        for k, lb, what in self.point_loads:
            share({k: 0.0}, lb, what)
        return reaction, contrib, un

    def spans(self):
        """{(support a, support b): (distance along the pipe, lines the span crosses)} between adjacent supports."""
        net, out = self.net, {}
        for s in [k for k, v in net.kind.items() if v == "support"]:
            for v, L, eid in net.adj[s]:
                for t, d, _ in net.nearest_supports(None, start_dist={v: L}, n=8, comps=True):
                    if t != s:
                        key = tuple(sorted((s, t)))
                        if d < out.get(key, (1e18, None))[0]:
                            lns = set(net.path_lines.get(t, ())) | {net.edges[eid].get("line")}
                            out[key] = (d, sorted(x for x in lns if x))
        return out

    def run(self, load_step=2.0, detail=False):
        """{finding id: (value, text)}; with detail=True also the rows the report prints (self.rows)."""
        net, f, rows = self.net, {}, defaultdict(list)
        # Test 1, span
        sp = self.spans()
        for (a, b), (d, lns) in sp.items():
            mx = min((self.lim(x)["max_span_in"] for x in lns), default=self.r["max_span_in"])
            rows["span"].append((net.label[a], net.label[b], d, mx, "+".join(lns)))
            if d > mx + 1e-6:
                na, nb = sorted((self.name(a), self.name(b)))
                f[f"span {na} | {nb}"] = (d, f"span {d:.1f} in between {net.label[a]} and {net.label[b]} "
                                             f"({'+'.join(lns)}), over {mx:g} in")
        # Test 2, held from one side: free ends
        for k in self.free_nodes:
            ln = next((net.edges[e].get("line") for _, _, e in net.adj[k]), None)
            mh = self.lim(ln)["max_held_one_side_in"]
            ns = net.nearest_supports(k, n=1)
            d = ns[0][1] if ns else None
            rows["end"].append((self.end_name(k), d, net.label.get(ns[0][0]) if ns else "none", mh))
            if d is None or d > mh + 1e-6:
                f[f"end {self.end_name(k)}"] = (1e9 if d is None else d,
                                                f"free end {self.end_name(k)}: "
                                                + ("no support on it" if d is None else f"{d:.1f} in from a support")
                                                + f", over {mh:g} in")
        # Test 2: a clamped component out. Pump connections hold the pipe for this test.
        for k in self.pump_nodes:
            net.kind[k] = "support"
        try:
            for key, eids in self.comps:
                ln = net.edges[eids[0]].get("line")
                mh = self.lim(ln)["max_held_one_side_in"]
                cl = self.clamped.get(key, (True, True))
                faces = (("in", net.edges[eids[0]]["a"]), ("out", net.edges[eids[-1]]["b"]))
                for (end, node), is_cl in zip(faces, cl):
                    ns = net.nearest_supports(node, skip_edge=set(eids), n=1)
                    d = ns[0][1] if ns else None
                    how = "clamped" if all(cl) else "welded in, not taken out"
                    res = ""
                    if all(cl) and (d is None or d > mh + 1e-6):
                        if d is None and net.reaches_free_end(node, set(eids)):
                            res = "no support on this side; it runs out to a tie-in or open end"
                        else:
                            res = "FINDING"
                            f[f"held {key} {end}"] = (1e9 if d is None else d,
                                                      f"{key} out: the pipe on its {end} side is "
                                                      + ("held by nothing" if d is None else f"{d:.1f} in from a support")
                                                      + f", over {mh:g} in")
                    rows["held"].append((key, end, how, d, net.label.get(ns[0][0]) if ns else "none", mh, res))
        finally:
            for k in self.pump_nodes:
                net.kind[k] = "pump"
        # Test 3, pump connections
        for k in self.pump_nodes:
            ns = net.nearest_supports(k, n=1)
            d = ns[0][1] if ns else None
            mp = self.r["max_from_pump_in"]
            rows["pump"].append((net.label[k], d, net.label.get(ns[0][0]) if ns else "none", mp))
            if d is None or d > mp + 1e-6:
                f[f"pump {net.label[k]}"] = (1e9 if d is None else d,
                                             f"{net.label[k]}: nearest support "
                                             + ("none" if d is None else f"{d:.1f} in") + f", over {mp:g} in")
        # Test 3, load per hanger
        reaction, contrib, un = self.loads(load_step)
        cap = float(self.r["max_load_per_hanger_lb"])
        for node, F in reaction.items():
            lab = net.label[node]
            if lab.endswith("-HGR") and F > cap + 1e-6:
                f[f"load {self.name(node)}"] = (F, f"{lab} carries {F:.1f} lb, over {cap:g} lb")
        # the hanger on straight tube, clear of the tube's ends
        for pid, hs in self.tube_hangers.items():
            mj = self.lim(pid.split("-SP")[0])["min_clear_of_joint_in"]
            for s_, L, hk in hs:
                c = min(s_, L - s_)
                rows["clear"].append((hk, pid, c, mj))
                if c < mj - 1e-6:
                    f[f"clear hanger on {pid}"] = (mj - c, f"{hk} on {pid}: {c:.2f} in from the tube end, under {mj:g} in")
        if detail:
            self.rows, self.reaction, self.contrib, self.unsupported, self.span_map = rows, reaction, contrib, un, sp
        return f

    def needed_for(self, base):
        """{hanger label: [what gets worse without it]} ([] = no test needs it). Each hanger is taken out in turn."""
        net, out = self.net, {}
        for node in [k for k, v in net.kind.items() if v == "support" and net.label[k].endswith("-HGR")]:
            net.kind[node] = None
            try:
                without = self.run(load_step=4.0)
            finally:
                net.kind[node] = "support"
            out[net.label[node]] = [t for k, (val, t) in sorted(without.items())
                                    if k not in base or val > base[k][0] + WORSE_IN]
        return out


def landing(m, hk):
    """(what the hanger's bar lands on, landing kind) from the model's records of the bar (member, connects)."""
    it = m.items.get(hk)
    rod = m.items.get(it.tag) if it is not None else None
    if rod is None or not getattr(rod, "member", None):
        return "not stated", "not stated"
    mb = rod.member
    if mb.get("tank_side"):
        return f"{mb['tank_side']} side wall", "tank side wall or top"
    for what in (mb.get("on"), mb.get("hung_from"), *sorted(getattr(rod, "connects", ()) or ())):
        base = m.items.get(what) if what else None
        if base is None:
            continue
        if base.kind == "frame":
            added = str((base.member or {}).get("role", "")).startswith("pipe support member")
            return what, "member added for the support" if added else "frame member that is there anyway"
        if base.kind in ("equipment", "nozzle"):
            return f"{what} top", "tank side wall or top"
    return "not stated", "not stated"


def main() -> int:
    global APPROX
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", type=Path)
    a = ap.parse_args()
    if rp.skip_no_model("pipe_supports"):
        return 0
    if accepted_findings.FAULT:
        print(f"pipe_supports: ERROR - {accepted_findings.FAULT}")
        return 3
    try:
        r, lines, notes, sizing = rules()
    except Exception as e:  # noqa: BLE001
        print(f"pipe_supports: ERROR - design rules unreadable: {type(e).__name__}: {e}")
        return 3
    if not lines:
        why = "; ".join(notes) or "STR-PS-002: no line on line-list.csv has a service class in its applies_to"
        print(f"pipe_supports: PASS - not checked: no line in scope ({why}); nothing measured")
        write_not_checked(a.report, f"No line in scope ({why}).")
        return 0
    missing = rule_scope.model_missing()
    if missing:
        print(f"pipe_supports: PASS - not checked: {missing}; {len(lines)} line(s) in scope, nothing measured")
        write_not_checked(a.report, f"{missing}.")
        return 0
    try:
        from skidlib import layout
        m = layout.build()
    except Exception as e:  # noqa: BLE001
        print(f"pipe_supports: ERROR - model did not load: {type(e).__name__}: {e}")
        return 3
    APPROX = r["approx"]
    e_psi = float(sizing["E_psi"]) if not rule_scope.is_unknown(sizing.get("E_psi")) else None
    allow_psi = float(sizing["allowable_psi"]) if not rule_scope.is_unknown(sizing.get("allowable_psi")) else None
    side_lb = float(sizing["side_load_lb"]) if not rule_scope.is_unknown(sizing.get("side_load_lb")) else None
    net, comps, point_loads, tube_hangers = build_net(m, lines)
    od_of = {}
    for sp_ in m.spools:
        od_of.setdefault(sp_.line, getattr(sp_, "od", None))
    ev = Evaluation(net, comps, point_loads, tube_hangers, r, od_of, clamped_faces(m, net, comps, lines))
    found = ev.run(detail=True)
    rows_d, reaction, contrib = ev.rows, ev.reaction, ev.contrib
    needed = ev.needed_for(found)
    fails = [(k, t) for k, (_, t) in sorted(found.items()) if k not in ACCEPTED]
    accepted = [(k, t, ACCEPTED[k]) for k, (_, t) in sorted(found.items()) if k in ACCEPTED]
    stale = sorted(k for k in ACCEPTED if k not in found)

    sup = [k for k, v in net.kind.items() if v == "support"]
    cap = float(r["max_load_per_hanger_lb"])
    rows, lands = [], defaultdict(list)
    for s in sorted(sup, key=lambda k: net.label[k]):
        lab, F = net.label[s], reaction[s]
        top = sorted(((sum(v for w_, v in contrib[s] if w_ == w0), w0) for w0 in {w for w, _ in contrib[s]}), reverse=True)[:3]
        row = {"support": lab, "load_lb": round(F, 2), "largest": "; ".join(f"{w} {v:.1f}" for v, w in top)}
        it = m.items.get(lab)
        if it is not None and lab.endswith("-HGR"):
            ps = m.items[it.tag]
            L = ps.member["length"]
            d_ = float(ps.member.get("od") or 0.75)
            A, I_ = math.pi * d_ ** 2 / 4, math.pi * d_ ** 4 / 64
            S_ = I_ / (d_ / 2)
            sig = F / A + 0.1 * F * L / S_
            on, kind = landing(m, lab)
            lands[kind].append(f"{ps.key} ({on})")
            why = needed.get(lab)
            row.update({"on_piece": ev.hanger_pid.get(lab, ""), "lands_on": on, "landing": kind,
                        "rod": ps.key, "rod_d_in": d_, "section": ps.member.get("section", ""), "rod_len_in": round(L, 2),
                        "axial_bend_psi": round(sig),
                        "stress_ratio": round(sig / allow_psi, 3) if allow_psi else "not checked",
                        "over_load_limit": "YES" if F > cap else "",
                        "needed_for": "no test needs it" if why == [] else "; ".join((why or [])[:3])})
            if e_psi:
                pcr = math.pi ** 2 * e_psi * I_ / (2 * L) ** 2
                row.update({"euler_lb": round(pcr), "euler_margin": round(pcr / F, 1) if F > 0 else "",
                            "sway_at_10pct_in": round(0.1 * F * L ** 3 / (3 * e_psi * I_), 4),
                            "sway_at_side_load_in": round(side_lb * L ** 3 / (3 * e_psi * I_), 4) if side_lb else ""})
            if allow_psi and sig > allow_psi:
                fails.append((f"stress {ev.name(s)}", f"bar {ps.key}: {sig:.0f} psi, over {allow_psi:.0f} psi"))
        else:
            row.update({"rod": "equipment nozzle / port (reaction only)"})
        rows.append(row)

    n_h = sum(1 for x in rows if str(x["support"]).endswith("-HGR"))
    surplus = sorted(h for h, why in needed.items() if not why)
    max_span = max((d for d, _ in ev.span_map.values()), default=0.0)
    status = "FAIL" if fails else "PASS"
    print(f"pipe_supports: {status} - {len(fails)} STR-PS-002 finding(s), {len(accepted)} accepted by decision; "
          f"{n_h} hangers, {len(sup) - n_h} equipment supports, longest span {max_span:.1f} in, "
          f"{len(comps)} in-line components, {sum(reaction.values()):.0f} lb carried"
          + (f", {ev.unsupported:.0f} lb on no support" if ev.unsupported else ""))
    for k, t in fails:
        print(f"  [{k}] {t}")
    for k, t, why in accepted:
        print(f"  ACCEPTED [{k}] {t}: {why}")
    for k in stale:
        print(f"  NOTE accepted finding no longer found (remove its record): [{k}]")
    if surplus:
        print(f"  NOTE no test needs {len(surplus)} hanger(s) (the findings are the same or fewer without each): "
              + ", ".join(f"{h} on {ev.hanger_pid.get(h, '?')}" for h in surplus))
    for kind in ("tank side wall or top", "frame member that is there anyway", "member added for the support", "not stated"):
        if lands.get(kind):
            print(f"  NOTE landing, {kind}: {len(lands[kind])}: " + ", ".join(lands[kind]))
    if net.approx:
        print("  NOTE approximate weights used (STR-PS-002 approximate_weight_lb; no weight recorded): "
              + ", ".join(f"{k} {v:g} lb" for k, v in net.approx.items()))
    if net.joins:
        print(f"  NOTE {len(net.joins)} break(s) in the model's pieces joined: "
              + ", ".join(f"{x} to {y} ({d:.2f} in)" for x, y, d in net.joins))
    if net.unplaced:
        print("  not on the network (not checked): " + ", ".join(net.unplaced))
    if net.no_weight:
        print("  not checked (no weight): " + ", ".join(net.no_weight) + " - no weight recorded and no approximate "
              "weight in STR-PS-002; they carry nothing above, so every support load is a lower bound")
    if not allow_psi:
        print("  bar stress NOT CHECKED: no allowable stress value in STR-PS-001 sizing_load_case (allowable_psi); "
              "stresses are listed in the report only")
    if not e_psi:
        print("  Euler load and sway NOT CHECKED: no E_psi in STR-PS-001 sizing_load_case")
    for n_ in notes:
        print(f"  NOTE {n_}")
    if a.report:
        a.report.mkdir(parents=True, exist_ok=True)
        keys = ["support", "on_piece", "lands_on", "landing", "load_lb", "rod", "rod_d_in", "section", "rod_len_in",
                "axial_bend_psi", "stress_ratio", "euler_lb", "euler_margin", "sway_at_10pct_in", "sway_at_side_load_in",
                "over_load_limit", "needed_for", "largest"]
        with open(a.report / "pipe-support-calc.csv", "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

        def num(d):
            return "none" if d is None else f"{d:.1f}"
        md = ["# Pipe support calc (STR-PS-001 load, STR-PS-002 placement)", "",
              "Generated by harness/checks/pipe_supports.py from the routed model. First pass, not a certification "
              "(Gate 3). Method and weights: the script docstring. STR-PS-002: a support is placed only where one of "
              "three tests needs it (span; held from one side with a clamped part out or at a free end; the pump "
              "connections and the load per hanger).", "",
              f"**Result: {status}**, {len(fails)} finding(s).", ""]
        md += [f"- [{k}] {t}" for k, t in fails] or ["- none"]
        md += ["", f"Accepted by decision ({len(accepted)}):", ""] + ([f"- [{k}] {t}: {why}" for k, t, why in accepted] or ["- none"])
        md += ["", "Approximate weights used (no weight recorded; STR-PS-002 approximate_weight_lb): "
               + (", ".join(f"{k} {v:g} lb" for k, v in net.approx.items()) or "none")]
        md += ["", f"Not checked (no weight; loads are then a lower bound): {', '.join(net.no_weight) or 'none'}"]
        md += ["", "Breaks in the model's pieces joined: "
               + (", ".join(f"{x} to {y} ({d:.2f} in)" for x, y, d in net.joins) or "none")]
        md += ["", "## Supports and loads", "",
               "| Support | On piece | Lands on | Load lb | Bar | Bar in | Stress ratio | Euler margin | Sway 10 % in | "
               + (f"Sway at {side_lb:g} lb in" if side_lb else "Sway at side load in")
               + " | Needed for | Largest contributors |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for x in rows:
            md.append(f"| {x['support']} | {x.get('on_piece', '')} | {x.get('lands_on', '')} | {x['load_lb']} | "
                      f"{x.get('rod', '')} | {x.get('rod_len_in', '')} | {x.get('stress_ratio', '')} | "
                      f"{x.get('euler_margin', '')} | {x.get('sway_at_10pct_in', '')} | "
                      f"{x.get('sway_at_side_load_in', '')} | {x.get('needed_for', '')} | {x['largest']} |")
        md += ["", "## Where the bars land (STR-PS-002 landing order)", ""]
        md += [f"- {kind}: {len(v)}: {', '.join(v)}" for kind, v in lands.items()] or ["- no hangers"]
        md += ["", "## Test 1: spans between adjacent supports", "", "| From | To | Lines | Span in | Limit in |",
               "|---|---|---|---|---|"]
        md += [f"| {x} | {y} | {ln} | {d:.1f} | {mx:g} |" for x, y, d, mx, ln in sorted(rows_d["span"], key=lambda z: -z[2])]
        md += ["", "## Test 2: held from one side, a clamped component out", "",
               "| Component | Side | Joint | Nearest support in | Support | Limit in | Result |", "|---|---|---|---|---|---|---|"]
        md += [f"| {k} | {e} | {how} | {num(d)} | {s_} | {mh:g} | {res} |" for k, e, how, d, s_, mh, res in rows_d["held"]]
        md += ["", "## Test 2: free ends", "", "| End | Nearest support in | Support | Limit in |", "|---|---|---|---|"]
        md += [f"| {x} | {num(d)} | {s_} | {mh:g} |" for x, d, s_, mh in rows_d["end"]]
        md += ["", "## Test 3: pump connections", "", "| Connection | Nearest support in | Support | Limit in |", "|---|---|---|---|"]
        md += [f"| {x} | {num(d)} | {s_} | {mp:g} |" for x, d, s_, mp in rows_d["pump"]]
        md += ["", "## Hanger position on its tube", "", "| Hanger | Tube | From the tube end in | Least in |", "|---|---|---|---|"]
        md += [f"| {h} | {p} | {c:.2f} | {mj:g} |" for h, p, c, mj in sorted(rows_d["clear"])]
        (a.report / "pipe-support-calc.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
