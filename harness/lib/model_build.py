"""model_build - what a skid-model build is made of, shared by the three tiers (CPME practice).

    harness/scripts/model_iterate.py   tier 1, every build: a new numbered build
    harness/scripts/model_file.py      tier 2, when Bob looks at it: files a full build as the next revision
    harness/scripts/closeout.py        tier 3, once a day on Bob's word: Drive push, checks, portal, commit body

One place names the build's files, the filed name of each, and the source files a build is derived from,
so model_file can refuse a build that is older than its source (TR-03, TR-08).

One build series (Bob, chat, 2026-11-12): every build, fast or full, has a number that is never reused,
rev<X>-fast-<nnn> or rev<X>-full-<nnn>, <X> the last filed revision it starts from, one counter per letter shared by
both kinds, one row each in the model's build-log.md. A build is written in a staging folder (rp.BUILD_STAGE) and,
when it is finished, each file is kept in the template folder for its kind (land; rp.BUILD_LANDING; Bob, chat,
2026-12-08): the model with the model, the BOM in BOM/, the spool list in CAD/04_Piping, the frame cut list in
CAD/03_Fabricated_Parts/Frame, every name carrying <DOC-ID>-<build>. BUILD is the full build in hand (an rp.Build):
the latest one (repo_paths.current_build), or the one use_build names; BUILD / "<name>" is where its file is.

The model is the project's skid model unless a job-level model is chosen (--model-id / --config, harness/lib/
repo_paths.py). A job-level model files each configuration as its own document, DOC_ID = <MODEL-ID>-<CFG>, with its
own letters from Rev A: every filed name is <DOC_ID>-rev<X>..., and its revisions.csv rows are the rows whose
document_id is DOC_ID (B and X share the model's filed folder). A job-level model also files four review views
(VIEWS, harness/cad-lib/render_png.py from the build STEP).
"""
from __future__ import annotations

import csv
import datetime as dt
import os
import shutil
import stat
import sys
import zipfile
from pathlib import Path

import repo_paths as rp
import components

LOG_HEAD = "| Build | Time | Request | Result / note | Checks |\n|---|---|---|---|---|\n"

# Takeoffs and records the build writes, in the order revisions.csv lists them (as Rev A, 2026-10-02).
# The list delta is filed with each revision.
TAKEOFFS = ["bom-model.csv", "clamp-schedule.csv", "cut-list-frame.csv", "cut-list-piping.csv",
            "fittings-by-spool.csv", "piping-mass.csv", "routing-report.csv", "spool-list.csv", "weld-map.csv",
            "pipe-support-calc.csv", "pipe-support-calc.md", "layout-note.md", "manifest.json",
            "list-delta.csv", "list-delta.md"]
# Review views a job-level model files with each revision (view name for render_png.py --view, file name).
VIEWS = [("iso", "view-iso.png"), ("plan", "view-plan.png"), ("front", "view-front.png"), ("end", "view-side.png")]
JOB_LEVEL = rp.MODEL_LEVEL == "job"
if rp.HAS_MODEL:   # no model yet: the functions below that read a revisions.csv still work (last_revision)
    MODEL_ID = rp.SKID_MODEL_ID
    DOC_ID = rp.MODEL_DOC_ID     # the project's MODEL-ID, or <MODEL-ID>-<CFG> for a job-level model
    BUILD = rp.SKID_BUILD
    FILED = rp.SKID_FILED
    SUMMARY = BUILD / "iterate-summary.json"   # written by model_iterate.py, read by model_file.py
    STEP = BUILD / f"{DOC_ID}.step"
    GLB = BUILD / f"{DOC_ID}.glb"


def use_build(build=None) -> rp.Build:
    """Point BUILD, SUMMARY, STEP and GLB at `build` (a Build, a build name, or the staging folder of a build still
    being written), or at the latest full build when none is given (a script that has just run model_iterate.py
    calls this, because these names were set when it started)."""
    global BUILD, SUMMARY, STEP, GLB
    BUILD = rp.build_at(build) if build is not None else rp.current_build()
    SUMMARY = BUILD / "iterate-summary.json"
    STEP = BUILD / f"{DOC_ID}.step"
    GLB = BUILD / f"{DOC_ID}.glb"
    return BUILD


def series_stem(last: str | None) -> str:
    """The name prefix, and the rev<X> folder, of the builds that start from filed revision `last` (`first` before
    Rev A)."""
    return f"rev{last}" if last else "first"


def new_build(kind: str, last: str | None) -> rp.Build:
    """The next build, not yet made, with the staging folder it is written in: <stem>-<kind>-<nnn>, <nnn> one more
    than the highest number of either kind for that letter (001 again after each filing). kind is "fast" or "full"."""
    stem = series_stem(last)
    nums = [rp.build_key(n)[2] for n in rp.build_names(DOC_ID, rp.MODEL_HOME, rp.BUILD_STAGE)
            if n.startswith(stem + "-")]
    name = f"{stem}-{kind}-{max(nums, default=0) + 1:03d}"
    return rp.Build(name, DOC_ID, rp.BUILD_WORKING, rp.MODEL_HOME, rp.BUILD_STAGE / name)


def find_build(name: str) -> rp.Build | None:
    """The build called `name` (rev<X>-full-<nnn>), or None when nothing of it is kept."""
    b = rp.build(name) if rp.build_key(name) else None
    return b if b is not None and b.exists() else None


def log_row(build: str, request: str, change: str, checks: str, log: Path | None = None) -> None:
    """One row in the model's build-log.md (rp.BUILD_LOG) under today's heading (Bob, 2026-10-10: "start to keep a
    running list in the fast folder for each revision."; every build since 2026-11-12)."""
    log = log or rp.BUILD_LOG
    cell = lambda s: (s or "").replace("|", "/").replace("\r", " ").replace("\n", " ").strip()  # noqa: E731
    text = log.read_text(encoding="utf-8") if log.exists() else "# Builds: running list\n"
    day = dt.date.today().isoformat()
    add = "" if f"## {day}" in text else f"\n## {day}\n\n{LOG_HEAD}"
    add += f"| {build} | {dt.datetime.now():%H:%M} | {cell(request)} | {cell(change)} | {cell(checks)} |\n"
    log.parent.mkdir(parents=True, exist_ok=True)
    if not log.exists():
        log.write_text(text, encoding="utf-8", newline="\n")
    with open(log, "a", encoding="utf-8", newline="\n") as f:
        f.write(add if text.endswith("\n") else "\n" + add)


def _read_only(p: Path) -> None:
    for f in ([p] if p.is_file() else [q for q in p.rglob("*") if q.is_file()]):
        os.chmod(f, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)


def land(build: rp.Build) -> rp.Build:
    """File a finished build's working files where they belong (rp.BUILD_LANDING): every file in the staging folder
    is moved to the template folder for its kind, into the build's own folder rev<X>/<DOC-ID>-<build>/, named
    <DOC-ID>-<build>-<name> (the step logs as that folder's logs/), and made read-only, so nothing run later can
    change a build that is kept. Nothing is overwritten: a name already there stops the run before anything moves.
    The staging folder is removed. Returns the build as kept."""
    if build.stage is None:
        return build
    kept = rp.Build(build.name, build.doc_id, build.working, build.home)
    moves = [(p, kept.landed(p.name)) for p in sorted(build.stage.iterdir())]
    taken = [d for _, d in moves if d.exists()]
    if taken:
        raise RuntimeError(f"build {build.name}: already kept, never overwritten: " + ", ".join(map(str, taken)))
    for src, dst in moves:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        _read_only(dst)
    build.stage.rmdir()
    return kept


def keep_build(build: rp.Build) -> rp.Build:
    """land, for the tools: when the build's number was taken while it was being written (two sessions started a
    build in the same moment), the staged build takes the next free number first, so it is kept and nothing is
    overwritten. Files that carry the build's name (the fast GLB), the summary's `build` and log paths, and the
    heading of the notes carried to acceptance are renamed with it."""
    if build.stage is None:
        return build
    kept = rp.Build(build.name, build.doc_id, build.working, build.home)
    if any(d.exists() for d in kept.folders()) or any(kept.landed(p.name).exists() for p in build.stage.iterdir()):
        kind = "fast" if "-fast-" in build.name else "full"
        stem = rp.build_series(build.name)
        new = new_build(kind, None if stem == "first" else stem[3:])
        for p in list(build.stage.iterdir()):
            if build.name in p.name:
                p.rename(p.with_name(p.name.replace(build.name, new.name)))
        for named in ("iterate-summary.json", "carried-to-acceptance.md"):
            # the build's name wherever these hold it: the summary's `build` and each step's kept log path, and the
            # heading of the notes carried to acceptance
            f = build.stage / named
            if f.is_file():
                f.write_text(f.read_text(encoding="utf-8").replace(build.name, new.name),
                             encoding="utf-8", newline="\n")
        build.stage.rename(new.stage)
        print(f"model_build: build number {build.name} was taken while this build ran; it is kept as {new.name}",
              flush=True)
        build = rp.build_at(new.stage)
    return land(build)


def zip_earlier_steps(keep: rp.Build) -> list[str]:
    """Zip the STEP of every kept full build except `keep` (<name>.step becomes <name>.step.zip beside it), so only
    the build in hand holds an unzipped STEP (about a tenth of the size). Returns the builds zipped."""
    done = []
    for b in rp.builds("full"):
        step = b / f"{DOC_ID}.step"
        if b.name == keep.name or b.stage is not None or not step.is_file():
            continue
        dst = step.with_name(step.name + ".zip")
        part = dst.with_name(dst.name + ".partial")
        zi = zipfile.ZipInfo(step.name, date_time=dt.datetime.fromtimestamp(step.stat().st_mtime).timetuple()[:6])
        zi.compress_type = zipfile.ZIP_DEFLATED
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as z, open(step, "rb") as fin, \
                z.open(zi, "w", force_zip64=True) as fout:
            shutil.copyfileobj(fin, fout, 1 << 22)
        part.replace(dst)
        os.chmod(dst, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)
        os.chmod(step, stat.S_IWRITE | stat.S_IREAD)   # a kept build's files are read-only (land)
        step.unlink()
        done.append(b.name)
    return done


def filed_name(build_name: str, rev: str) -> str:
    """Filed path of a build file, relative to the document folder, as revisions.csv `file` holds it: inside the
    revision's own folder (rp.rev_folder) and its subfolder (rp.model_subfolder: Takeoffs, Reports, Views), the STEP
    in a zip, every name carrying the revision."""
    stem = rp.rev_folder(DOC_ID, rev)
    if build_name == f"{DOC_ID}.step":
        name = f"{stem}.step.zip"
    elif build_name == f"{DOC_ID}.glb":
        name = f"{stem}.glb"
    else:
        name = f"{stem}-{build_name}"
    sub = rp.model_subfolder(name)
    return f"{stem}/{sub}/{name}" if sub else f"{stem}/{name}"


def filed_file(rev: str, suffix: str, root: Path | None = None) -> Path:
    """A filed file of revision `rev`: suffix ".glb", ".step.zip" or "-<takeoff>" (default root: FILED)."""
    stem = rp.rev_folder(DOC_ID, rev)
    return rp.model_rev_file((root if root is not None else FILED) / stem, f"{stem}{suffix}")


def view_files() -> list[Path]:
    """The review views a job-level model files ([] for the project's model)."""
    return [BUILD / n for _, n in VIEWS] if JOB_LEVEL else []


def build_file_names() -> list[str]:
    """The plain name (as the model writes it) of every build file a revision files, STEP and GLB first."""
    return [f"{DOC_ID}.step", f"{DOC_ID}.glb"] + TAKEOFFS + ([n for _, n in VIEWS] if JOB_LEVEL else [])


def build_files() -> list[Path]:
    """Every build file a revision files, where the build in hand keeps it, STEP and GLB first."""
    return [BUILD / n for n in build_file_names()]


def canonical_config() -> tuple[str | None, str]:
    """(canonical name, message) of the chosen configuration of a job-level model, from the model's own skidlib
    (skidlib.canonical_config); (None, why) when the model refuses it. A project model: (None, '')."""
    if not JOB_LEVEL:
        return None, ""
    if str(rp.SKID_MODEL) not in sys.path:
        sys.path.insert(0, str(rp.SKID_MODEL))
    import skidlib
    fn = getattr(skidlib, "canonical_config", None)
    if fn is None:
        return rp.MODEL_CONFIG, ""
    try:
        return fn(rp.MODEL_CONFIG), ""
    except ValueError as e:
        return None, str(e)


def source_files() -> list[Path]:
    """Everything the build is derived from: model source, the named inputs, component models, rules."""
    if str(rp.SKID_MODEL) not in sys.path:
        sys.path.insert(0, str(rp.SKID_MODEL))
    from skidlib import inputs
    files = set(inputs.input_files())
    files |= {p for p in rp.SKID_MODEL.rglob("*.py") if "__pycache__" not in p.parts}
    files |= set(rp.SKID_MODEL.glob("*.json"))
    files |= set(components.step_files())   # job library, then project (harness/lib/components.py)
    files |= {rp.HARNESS_DESIGN_RULES / "structural.yaml", rp.JOB_DESIGN_RULES / "structural.yaml",
              rp.DESIGN_RULES / "structural.yaml",
              rp.CHECKS / "pipe_supports.py", rp.LIB / "list_delta.py"}
    return sorted(p for p in files if p.is_file())


def newest_source() -> tuple[float, Path]:
    """(mtime, path) of the most recently changed source file."""
    return max((p.stat().st_mtime, p) for p in source_files())


def next_letter(last: str | None) -> str:
    """A..Z, then AA, AB ... (CLAUDE.md ASSUMPTION: after Z the sequence continues AA, AB)."""
    if not last:
        return "A"
    s = list(last)
    i = len(s) - 1
    while i >= 0 and s[i] == "Z":
        s[i] = "A"
        i -= 1
    if i < 0:
        return "A" + "".join(s)
    s[i] = chr(ord(s[i]) + 1)
    return "".join(s)


def filed_rows(root: Path | None = None) -> list[dict]:
    """The rows of a filed document's revisions.csv (default: the skid model's filed folder); [] when none. For a
    job-level model only the rows of its configuration's document (document_id DOC_ID)."""
    if root is None and not rp.HAS_MODEL:
        return []
    p = (root if root is not None else FILED) / "revisions.csv"
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if r.get("document_id") == DOC_ID] if JOB_LEVEL else rows


def last_revision(root: Path | None = None) -> str | None:
    rows = filed_rows(root)
    # the highest letter, not the last row: a presentation locked later into an older revision appends rows too
    return max((r["revision"] for r in rows), key=lambda s: (len(s), s)) if rows else None
