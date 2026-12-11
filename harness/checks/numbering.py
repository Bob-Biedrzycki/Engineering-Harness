"""Check published fabrication numbers against NUM-SEQ-001."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import model_read
import repo_paths as rp
import rule_scope

ITEM_FAMILIES = {
    "PS-": (3, "support"),
    "CG-": (3, "guide"),
    "PL-": (3, "plate"),
    "FM-": (3, "frame"),
    "LB-": (3, "leg-bolt"),
    "WC-": (3, None),
    "AT-": (3, None),
    "FT-": (2, "foot"),
    "BL-": (2, "tie-in"),
}
HANGER = re.compile(r"(PS-[0-9]{3,})B?-HGR")
SPOOL = re.compile(r"\S+-SP[0-9]{2,}")


def check_sequence(ids, prefix, width):
    """Report each malformed or repeated ID and every missing number through the highest valid ID."""
    findings = []
    numbers = set()
    for value, count in sorted(Counter(ids).items()):
        if count > 1:
            findings.append(f"{value!r}: duplicate ID ({count} occurrences)")
        match = re.fullmatch(re.escape(prefix) + r"([0-9]+)", value)
        number = int(match[1]) if match else 0
        if not number or value != f"{prefix}{number:0{width}d}":
            findings.append(f"{value!r}: expected {prefix}{1:0{width}d} and up")
        else:
            numbers.add(number)
    # Emit one finding per gap, compacting consecutive missing numbers.
    previous = 0
    for number in sorted(numbers):
        if number > previous + 1:
            first = f"{prefix}{previous + 1:0{width}d}"
            last = f"{prefix}{number - 1:0{width}d}"
            findings.append(f"missing {first}" if first == last else f"missing {first} through {last}")
        previous = number
    return findings


def check_records(spools, welds, clamps, items, frame_welds):
    """Audit (ID, owner) rows and (item key, kind) rows from either input source."""
    findings = []
    spool_groups = defaultdict(list)
    spool_ids = {sid for sid, _ in spools}
    for sid, line in spools:
        spool_groups[line].append(sid)
    for line, ids in sorted(spool_groups.items()):
        findings.extend(check_sequence(ids, f"{line}-SP", 2))

    for rows, suffix in ((welds, "W"), (clamps, "J")):
        groups = defaultdict(list)
        for value, owner in rows:
            groups[owner].append(value)
        for owner, ids in groups.items():
            if owner is None and suffix == "J":
                findings.extend(check_sequence(ids, "J", 3))
                continue
            if owner not in spool_ids:
                findings.extend(f"{value!r}: unknown parent spool {owner!r}" for value in ids)
            findings.extend(check_sequence(ids, f"{owner}-{suffix}", 2))

    # Count duplicates across owners as well as within each individual sequence.
    for rows in ([key for key, _ in items], [sid for sid, _ in spools],
                 [value for value, _ in welds], [value for value, _ in clamps], frame_welds):
        findings.extend(f"{value!r}: duplicate ID ({count} occurrences)"
                        for value, count in sorted(Counter(rows).items()) if count > 1)

    stems = set()
    hangers = []
    for prefix, (width, kind) in ITEM_FAMILIES.items():
        ids = []
        for key, actual_kind in items:
            belongs = actual_kind == kind if kind else False
            if prefix == "FT-" and actual_kind == "instrument":
                continue  # FT is also an ISA tag.
            if not belongs and not key.startswith(prefix):
                continue
            if prefix == "PS-" and key.endswith("-HGR"):
                hangers.append(key)
            else:
                ids.append(key)
        findings.extend(check_sequence(ids, prefix, width))
        if prefix == "PS-":
            stems.update(ids)
    for key in hangers:
        match = HANGER.fullmatch(key)
        number = int(match[1][3:]) if match else 0
        if not number or match[1] != f"PS-{number:03d}":
            findings.append(f"{key!r}: expected PS-nnn-HGR or PS-nnnB-HGR")
        elif match[1] not in stems:
            findings.append(f"{key!r}: missing support stem {match[1]}")

    for prefix in ("FW-", "SW-"):
        findings.extend(check_sequence([w for w in frame_welds if w.startswith(prefix)], prefix, 3))
    findings.extend(f"{w!r}: expected FW-nnn or SW-nnn" for w in frame_welds
                    if not w.startswith(("FW-", "SW-")))
    return list(dict.fromkeys(findings))


def check_model(m):
    """Check the published model records without rendering or writing files."""
    instruments = getattr(m, "inst_spools", ())
    spools = [*m.spools, *instruments]
    frame = getattr(m, "frame_welds", None)
    if frame is None:
        frame = getattr(m, "params", {}).get("frame_welds", ())
    findings = check_records(
        [(sp.sid, sp.line) for sp in spools],
        [(w.wid, sp.sid) for sp in spools for w in sp.welds],
        [(j.jid, None) for j in m.joints]
        + [(j["jid"], sp.sid) for sp in instruments for j in getattr(sp, "inst_joints", ())],
        [(it.key, it.kind) for it in m.items.values()],
        [w["id"] for w in frame],
    )
    findings.extend(f"{w.wid!r}: weld record names {w.spool!r}, expected {sp.sid!r}"
                    for sp in spools for w in sp.welds if w.spool != sp.sid)
    findings.extend(f"{key!r}: item record key is {it.key!r}" for key, it in m.items.items() if key != it.key)
    findings.extend(p for p in getattr(m, "problems", ()) if p.startswith("duplicate item key "))
    return findings


def _read_csv(path, *fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(fields).issubset(reader.fieldnames or ()):
            raise ValueError(f"{path.name} needs columns {', '.join(fields)}")
        rows = list(reader)
        if any(row[field] is None for row in rows for field in fields):
            raise ValueError(f"{path.name} has an incomplete row")
        return rows


def _clamp_owner(row):
    """Read the owning spool independently of the joint ID from its schedule description."""
    if match := re.search(r"(\S+) to inline ", row["clamp"]):
        return match[1]
    if "inside instrument spool" in row["clamp"]:
        for side in ("side_a", "side_b"):
            prefix, _, _ = row[side].partition(" ")
            if SPOOL.fullmatch(prefix):
                return prefix
        return ""
    return None


def check_build_files(build):
    """Check a saved build, using a build directory or repo_paths.Build."""
    manifest = json.loads((build / "manifest.json").read_text(encoding="utf-8"))
    weld_rows = _read_csv(build / "weld-map.csv", "weld_id", "spool_id")
    clamp_rows = _read_csv(build / "clamp-schedule.csv", "joint_id", "clamp", "side_a", "side_b")
    frame_rows = _read_csv(build / "frame-weld-map.csv", "weld_id")
    clamps = [(r["joint_id"], _clamp_owner(r)) for r in clamp_rows]
    findings = check_records(
        [(r["id"], r["line"]) for r in manifest["spools"]],
        [(r["weld_id"], r["spool_id"]) for r in weld_rows],
        clamps,
        [(r["key"], r["kind"]) for r in manifest["items"]],
        [r["weld_id"] for r in frame_rows],
    )
    counts = Counter(r["spool_id"] for r in weld_rows)
    for sp in manifest["spools"]:
        if counts[sp["id"]] != sp["welds"]:
            findings.append(f"{sp['id']!r}: {counts[sp['id']]} weld rows, manifest has {sp['welds']}")
    instruments = {r["id"] for r in manifest["spools"] if "instrument" in r}
    findings.extend(f"{jid!r}: {owner!r} is not an instrument spool" for jid, owner in clamps
                    if owner is not None and owner not in instruments)
    global_count = sum(owner is None for _, owner in clamps)
    if global_count != manifest["joints"]:
        findings.append(f"{global_count} global clamp rows, manifest has {manifest['joints']}")
    return findings


class CheckArguments(argparse.ArgumentParser):
    def error(self, message):
        self.exit(3, f"numbering: ERROR - {message}\n")


def main(argv=None):
    parser = CheckArguments(description=__doc__)
    parser.add_argument("--build", metavar="BUILD_ID", help="read the saved build's published reports")
    rp.add_model_args(parser)
    args = parser.parse_args(argv)

    try:
        if not rule_scope.harness_rule("tagging.yaml", "NUM-SEQ-001"):
            raise ValueError("NUM-SEQ-001 is missing from harness/design-rules/tagging.yaml")
        if rp.skip_no_model("numbering"):
            return 0
        if args.build:
            if rp.build_key(args.build) is None:
                raise ValueError(f"invalid build ID {args.build!r}")
            findings = check_build_files(rp.build(args.build))
            source = args.build
        else:
            if missing := rule_scope.model_missing():
                print(f"numbering: PASS - not checked: {missing}")
                return 0
            sys.path.insert(0, str(rp.SKID_MODEL))
            from skidlib import layout

            findings = check_model(model_read.build(layout, rp.MODEL_CONFIG))
            source = "live model"
    except Exception as error:
        print(f"numbering: ERROR - {type(error).__name__}: {error}")
        return 3

    if findings:
        print(f"numbering: FAIL - {len(findings)} NUM-SEQ-001 finding(s) in {source}")
        for finding in findings:
            print(f"  {finding}")
        return 1
    print(f"numbering: PASS - published sequences verified in {source} (NUM-SEQ-001)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
