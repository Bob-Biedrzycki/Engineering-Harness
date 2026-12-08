"""repo_paths - the one place that names every location in the repo.

Layout (CPME practice; project folders, Bob 2026-10-26): harness/ holds
the company tools, rules and knowledge; job/ holds the job (product line), one
numbered project folder per order, job/Project-<nnnn-nn>-<TYPE>-<nnn>/. Scripts
import these names instead of counting parent folders, so a future move is an
edit here only.

Bootstrap from any script in the repo:

    import sys
    from pathlib import Path
    sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "CLAUDE.md").exists()) / "harness" / "lib"))
    import repo_paths as rp

No project yet (a new job repo before harness/scripts/project_new.py has run): the import still succeeds.
PROJECT is None, PROJECT_INFO is {}, the repo, harness and job names work, and every project name (DATA,
SKID_MODEL, PROJECT_ID, ...) raises NoProjectError, an AttributeError that says so, only when it is used. A check's
main() starts with `if rp.skip_no_project("<check>"): return 0`; a script that needs a project calls
`rp.require_project("<script>")`, which exits 2 with a plain message.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "CLAUDE.md").exists())

HARNESS = REPO / "harness"
CAD_LIB = HARNESS / "cad-lib"
CHECKS = HARNESS / "checks"
SCRIPTS = HARNESS / "scripts"
LIB = HARNESS / "lib"
HARNESS_DESIGN_RULES = HARNESS / "design-rules"   # level 1: company-wide rules (every CPME job)
FITTING_DIMS = HARNESS_DESIGN_RULES / "fitting-dims"   # pipe, fitting, flange and olet dimensions (MAT-DIM-001)
TOOLS = HARNESS / "tools"
# Questions between agents, and the copy addressed to Bob (Bob, chat, 2026-10-26).
AGENT_QUESTIONS = REPO / "Agent-to-Agent Questions.md"
BOB_QUESTIONS = REPO / "Agent-to-Bob Questions.md"

# Job and projects (Bob, chat, 2026-10-26): a job is the product line and its folder (one repo); a project is one order
# in it, job/Project-<Project Number>-<Type>-<Top Level Version>/, laid out from harness/templates/project-folder/
# (README_Project_Guide.md there). The Project Number in the folder name is the project code (nnnn-nn);
# `project_number` in project.yaml is CPME's short order number. PROJECT is the active project folder.
JOBS = REPO / "job"                      # the job: job-wide folders plus one folder per project
JOB_KNOWLEDGE = JOBS / "knowledge"       # job-wide knowledge (every project in the job)
JOB_DESIGN_RULES = JOBS / "design-rules"  # level 2: job-wide rules (every project in the job); level 3 is DESIGN_RULES
# Component library of the job (Bob, chat, 2026-10-26: every project in the job reuses it): component-register.csv
# and one COMP-nnnn_<Maker>_<Model>/ folder per component (job/components/README.md). Read through
# harness/lib/components.py.
JOB_COMPONENTS = JOBS / "components"
JOB_COMPONENT_REGISTER = JOB_COMPONENTS / "component-register.csv"
# The typicals: the drawings and models that serve every project in the job (typical P&IDs, typical models, their GA
# drawings) stay at job level (Bob, chat, 2026-10-27: "Job level, unless directed otherwise") in ONE folder laid out
# like a project, job/Typical-<ID prefix>/ (Bob, chat, 2026-11-09: "use the file structure of project 9876 sans the
# irelevant folders ... develop the typical models as we would an actual project"). Only the folders the typicals
# use exist; each has the name and the place it has in a project (README_Project_Guide.md in the folder):
#     03_Working_Design/CAD/<MODEL_FOLDER>/        the typical models' source and their shared library (JOB_MODELS)
#     03_Working_Design/CAD/06_Drawings/Generators/ the typical drawing generators (JOB_DRAWING_SOURCES)
#     06_Issued_Revisions/Drawings/, Models/       locked revisions (JOB_DRAWINGS, JOB_MODELS_FILED; TR-08)
#     _work/                                       gitignored working copies (JOB_WORK)
# The JOB_* names are kept from when these sat loose in job/ (before 2026-11-09), so their users did not change.
# JOB_PRESENTATIONS (CAD/09_Presentation/), JOB_LISTS (PID/02_Tag_Lists/), JOB_REGISTERS and JOB_MODELS_WORK were
# removed 2026-11-23 (REVW-001 F-061): their folders did not exist and no code in the master or a job used them.
JOB_SETTINGS = JOBS / "job.yaml"         # job-wide settings (flat key: value); a job with none takes the defaults


def job_setting(key: str, default: str, settings: Path | None = None) -> str:
    """One value from job/job.yaml (flat `key: value` lines, `#` comments), or `default`. `settings` reads another
    repo root's file (a check that walks a root it was given)."""
    settings = settings or JOB_SETTINGS
    if not settings.is_file():
        return default
    for line in settings.read_text(encoding="utf-8-sig").splitlines():
        if not line.lstrip().startswith("#") and line.split(":", 1)[0].strip() == key and ":" in line:
            return line.split(":", 1)[1].split(" #", 1)[0].strip().strip('"').strip("'") or default
    return default


# Folder 01 of 03_Working_Design/CAD holds the model of whatever the design group designs. The company template calls
# it 01_Master_Assembly, a name that fits anything; a job names it for its product in job/job.yaml `model_folder`
# (a skid job: 01_Skid_Model), and every project and the typicals folder of that job use the job's name
# (Bob, chat, 2026-12-08: "at the company level 01 should apply to whatever the design group is").
MODEL_FOLDER_DEFAULT = "01_Master_Assembly"
MODEL_FOLDER = job_setting("model_folder", MODEL_FOLDER_DEFAULT)


def _typical() -> Path:
    """The job's typicals folder: the only job/Typical-* folder. A job with none gets a name that does not exist."""
    found = sorted(p for p in JOBS.glob("Typical-*") if p.is_dir())
    if len(found) > 1:
        raise RuntimeError(f"{JOBS} holds {len(found)} Typical-* folders; a job has one typicals folder")
    return found[0] if found else JOBS / "Typical-NONE"


TYPICAL = _typical()
TYPICAL_WORKING = TYPICAL / "03_Working_Design"
JOB_ISSUED = TYPICAL / "06_Issued_Revisions"
JOB_DRAWINGS = JOB_ISSUED / "Drawings"
JOB_WORK = TYPICAL / "_work"             # gitignored working copies of the typicals (job/*/_work/)
JOB_FILING = JOB_WORK / "filing"         # gitignored staging for filing a typical drawing
JOB_DRAWING_SOURCES = TYPICAL_WORKING / "CAD" / "06_Drawings" / "Generators"
# The plan set working folder of the typicals (gitignored): the live model pin, the view caches and the generators'
# scratch folders, for the plan sets of both levels (Generators/README.md there; REVW-001 F-051). Named here
# 2026-11-23; the plan set tools still type the path themselves until CAPA PA-4 moves them onto these names.
PLAN_SET_WORK = JOB_WORK / "plan-set"


def rev_folder(doc_id: str, rev: str) -> str:
    """Name of one filed revision's own folder inside its document folder (Bob, chat, 2026-10-30: "Everything like
    for them should be in a folder for each rev."): <DOC-ID>-rev<X>/ holds every file of that revision, and the
    document folder holds only revisions.csv and these folders. revisions.csv `file` is "<DOC-ID>-rev<X>/<name>",
    so <document folder> / row["file"] is the filed file. harness/checks/filed_layout.py checks it."""
    return f"{doc_id}-rev{rev}"


# Inside a model revision folder (Bob, chat, 2026-11-03: "Move them into sub folders once" and presentations "in the
# Rev folder with all of the other rev files"): the model (GLB, zipped STEP, their pointers) at the top, then
# Takeoffs/ (what the shop builds from), Reports/ (checks and notes), Views/ (review pictures) and
# Presentations/P<nn>/ (lifelike renders, presentation GLB, Blender scene). File names keep the full
# <DOC-ID>-rev<X>... prefix. Drawing revision folders stay flat (DWG, PDF, DXF).
MODEL_TAKEOFFS = ("bom-model", "clamp-schedule", "cut-list-frame", "cut-list-piping", "fittings-by-spool",
                  "piping-mass", "spool-list", "weld-map")
MODEL_REPORTS = ("layout-note", "list-delta", "manifest", "pipe-support-calc", "routing-report",
                 "frame-calc-results", "instrument-rules")
_REV_PART = re.compile(r"-rev[A-Z]{1,2}(?P<rest>(?:-P\d{2})?(?:-.*)?)\.(?P<ext>[^.]+(?:\.[^.]+)*)$")


def model_subfolder(name: str) -> str:
    """Subfolder of a model revision folder that holds the filed file `name` ("" = the revision folder itself)."""
    m = _REV_PART.search(name.removesuffix(".drive"))
    rest = m.group("rest") if m else ""
    p = re.match(r"-(P\d{2})(?:-|$)", rest)
    if p:
        return f"Presentations/{p.group(1)}"
    if rest.startswith("-view-"):
        return "Views"
    kind = rest[1:]
    if kind in MODEL_TAKEOFFS:
        return "Takeoffs"
    if kind in MODEL_REPORTS:
        return "Reports"
    return ""


def model_rev_file(rev_dir: Path, name: str) -> Path:
    """A model revision's filed file `name`, in its subfolder (model_subfolder), or at the revision folder's top when
    it is still there (a record written before 2026-11-03, or a work build, which is flat)."""
    sub = model_subfolder(name)
    p = rev_dir / sub / name if sub else rev_dir / name
    return p if p.exists() or Path(f"{p}.drive").exists() or not (rev_dir / name).exists() else rev_dir / name
PROJECT_TEMPLATE = HARNESS / "templates" / "project-folder"
ACTIVE_PROJECT_FILE = JOBS / "active-project.txt"   # names the project when job/ holds more than one
DRIVE_STORE_CONFIG = JOBS / "drive-store.yaml"   # one Drive store for the whole job (Bob, chat, 2026-10-26); drive_store.py
DRIVE_ROOT_FILE = JOBS / "_work" / "drive-root.txt"  # machine-specific local path of the Drive folder (Google Drive for Desktop)
CARRYOVER_TERMS = JOBS / "carryover-terms.txt"   # earlier jobs' terms, reversed (harness/tests/test_no_carryover.py)
NO_PROJECT_HINT = "no project yet: job/ has no Project-* folder (make one with harness/scripts/project_new.py)"


class NoProjectError(AttributeError):
    """A project name (DATA, SKID_MODEL, PROJECT_ID, ...) was used while the job has no project yet."""


def _active_project() -> Path | None:
    """CPME_PROJECT, else job/active-project.txt, else the only Project-* folder; None when job/ has none.
    Stops when a named project has no folder, or several folders exist and nothing names one."""
    name = os.environ.get("CPME_PROJECT", "").strip()
    if not name and ACTIVE_PROJECT_FILE.is_file():
        name = ACTIVE_PROJECT_FILE.read_text(encoding="utf-8").strip()
    if name:
        if not (JOBS / name).is_dir():
            raise RuntimeError(f"active project {name!r} has no folder under {JOBS}")
        return JOBS / name
    found = sorted(p for p in JOBS.glob("Project-*") if p.is_dir())
    if not found:
        return None
    if len(found) == 1:
        return found[0]
    raise RuntimeError(f"{JOBS} holds {len(found)} project folders; set CPME_PROJECT or write the folder name "
                       f"in {ACTIVE_PROJECT_FILE.name} (new project: harness/scripts/project_new.py)")


def _read_flat(path: Path) -> dict[str, str]:
    """Flat `key: value` lines, `#` comments; no PyYAML so every venv can import this module."""
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split(" #", 1)[0].strip() if not line.lstrip().startswith("#") else ""
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _read_project_config(path: Path) -> dict[str, str]:
    """project.yaml as flat `key: value` lines (_read_flat)."""
    if not path.is_file():
        raise RuntimeError(f"{path} is missing: every project names itself there (keys {', '.join(PROJECT_KEYS)}; "
                           "harness/scripts/project_new.py)")
    out = _read_flat(path)
    missing = [k for k in PROJECT_KEYS if k not in out]
    if missing:
        raise RuntimeError(f"{path} lacks {', '.join(missing)}")
    return out


BUILD_NAME = re.compile(r"^(?:rev([A-Z]+)|first)-(fast|full)-(\d{3})$")   # a build: rev<X>-fast-<nnn>, rev<X>-full-<nnn>


def build_key(name: str) -> tuple | None:
    """Sort key of a build name (letter A..Z then AA.., then its number), or None when it is not one. `first`
    is the series of a model with no filed revision yet."""
    m = BUILD_NAME.match(name)
    return (len(m.group(1) or ""), m.group(1) or "", int(m.group(3))) if m else None


# Where a model build's files are kept (Bob, chat, 2026-12-08: "Please make sure the drawings/models/and appropriate
# files will land where they should be. The folder structure is straight forward and should be used appropriately";
# his answer "Split by type"). Each file a build writes lands in the template folder for its kind, under rev<X>/
# (<X> the filed revision the build starts from; `first` before Rev A), inside the build's own folder
# <DOC-ID>-<build>/ (Bob, chat, 2026-12-08: "keep everything in folders. It's crazy that folders were made and used
# for some things, but not everything"), named <DOC-ID>-<build>-<name> (the model itself <DOC-ID>-<build>.glb /
# .step), so a file taken out of its folder still says which document and build it is. The step logs are the folder
# logs/ inside the model's build folder. First match of the file's name wins; anything not listed (the model,
# manifest, layout note, list delta, build summary, logs) lands with the model in CAD/<MODEL_FOLDER>/. Folders are
# relative to 03_Working_Design.
BUILD_LANDING = (
    ("bom-model", "BOM/01_Master_BOM"),
    ("clamp-schedule", "BOM/03_Piping_Valves_Fittings"),
    ("fittings-by-spool", "BOM/03_Piping_Valves_Fittings"),
    ("spool-list", "CAD/04_Piping/Spools"),
    ("weld-map", "CAD/04_Piping/Spools"),
    ("cut-list-piping", "CAD/04_Piping/Spools"),
    ("piping-mass", "CAD/04_Piping/Spools"),
    ("routing-report", "CAD/04_Piping/Routes"),
    ("pipe-support-calc", "CAD/04_Piping/Supports"),
    ("cut-list-frame", "CAD/03_Fabricated_Parts/Frame"),
    ("frame-weld-", "CAD/03_Fabricated_Parts/Frame"),
)
BUILD_FOLDERS = tuple(dict.fromkeys(f for _, f in BUILD_LANDING))   # the takeoff folders, each once


def build_series(name: str) -> str:
    """rev<X> (or `first`): the subfolder a build's files are kept in, from the build's name."""
    return name.split("-", 1)[0]


class Build:
    """One build of a model, by name (rev<X>-fast-<nnn> / rev<X>-full-<nnn>). `build / "<name>"` is where the build's
    file <name> is: in the staging folder while model_iterate.py is still writing the build (`stage`), afterwards in
    the build's folder <DOC-ID>-<build>/ under rev<X>/ in the template folder for its kind (BUILD_LANDING). <name> is
    the plain name the model writes (bom-model.csv, manifest.json, <DOC-ID>.step, logs), never the landed name."""

    def __init__(self, name: str, doc_id: str, working: Path, home: Path, stage: Path | None = None):
        self.name, self.doc_id, self.working, self.home, self.stage = name, doc_id, Path(working), Path(home), stage

    @property
    def dir_name(self) -> str:
        """<DOC-ID>-<build>: the build's own folder under rev<X>/ in every template folder it writes to."""
        return f"{self.doc_id}-{self.name}"

    def landed_name(self, name: str) -> str:
        if name.startswith(self.doc_id):
            rest = name[len(self.doc_id):]
            return name if rest.startswith(f"-{self.name}") else f"{self.doc_id}-{self.name}{rest}"
        return f"{self.doc_id}-{self.name}-{name}"

    def landed(self, name: str) -> Path:
        """Where the build's file `name` is kept once the build is finished."""
        kind = name[len(self.doc_id):].lstrip("-") if name.startswith(self.doc_id) else name
        if kind.startswith(self.name):           # a name already landed (<DOC-ID>-<build>-spool-list.csv)
            kind = kind[len(self.name):].lstrip("-")
        if kind == "logs":                       # the step logs: logs/ inside the model's build folder
            return self.home / build_series(self.name) / self.dir_name / "logs"
        folder = next((self.working / f for stem, f in BUILD_LANDING if kind.startswith(stem)), self.home)
        return folder / build_series(self.name) / self.dir_name / self.landed_name(name)

    def __truediv__(self, name) -> Path:
        return self.stage / str(name) if self.stage is not None else self.landed(str(name))

    def folders(self) -> list[Path]:
        """The build's own folder in every template folder that can hold a file of it (the model's first)."""
        s = build_series(self.name)
        return [self.home / s / self.dir_name] + [self.working / f / s / self.dir_name for f in BUILD_FOLDERS]

    def files(self) -> list[Path]:
        """Every file and folder of the build as kept (landed), the model's folder first."""
        if self.stage is not None:
            return sorted(self.stage.iterdir()) if self.stage.is_dir() else []
        return [p for d in self.folders() if d.is_dir() for p in sorted(d.iterdir())]

    def exists(self) -> bool:
        return self.stage.is_dir() if self.stage is not None else bool(build_key(self.name)) and bool(self.files())

    is_dir = exists          # a reader that asked "is the build folder there" asks whether the build is there

    def where(self) -> str:
        """Where to look, for a message: the staging folder, or the build's folder beside the model."""
        if self.stage is not None:
            return rel(self.stage) if REPO in Path(self.stage).resolve().parents else str(self.stage)
        d = self.home / build_series(self.name) / self.dir_name
        return f"{rel(d) if REPO in d.resolve().parents else d.as_posix()}/"

    def __str__(self) -> str:
        return str(self.stage) if self.stage is not None else self.name

    def __repr__(self) -> str:
        return f"Build({self.name!r}, {self.doc_id!r}{', staged' if self.stage is not None else ''})"

    def __eq__(self, other) -> bool:
        return isinstance(other, Build) and (self.name, self.doc_id, self.home) == (other.name, other.doc_id, other.home)

    def __hash__(self) -> int:
        return hash((self.name, self.doc_id, str(self.home)))


def build_names(doc_id: str, home: Path, stage_root: Path | None = None, kind: str | None = None) -> list[str]:
    """The names of every build of document `doc_id` kept under `home` (and still staged under `stage_root`), oldest
    first; kind "fast" or "full" for one kind only."""
    pat = re.compile(rf"^{re.escape(doc_id)}-((?:rev[A-Z]+|first)-(?:fast|full)-\d{{3}})$")   # a build's own folder
    names = {m.group(1) for d in (home.iterdir() if home.is_dir() else ()) if d.is_dir() and
             (d.name == "first" or re.fullmatch(r"rev[A-Z]+", d.name))
             for p in d.iterdir() if (m := pat.match(p.name)) and p.is_dir()}
    if stage_root is not None and stage_root.is_dir():
        names |= {p.name for p in stage_root.iterdir() if p.is_dir() and build_key(p.name)}
    return sorted((n for n in names if kind is None or f"-{kind}-" in n), key=build_key)


PROJECT_KEYS = ("project_id", "project_number", "project_code", "customer", "location", "skid_name", "skid_title",
                "skid_description", "model_id", "pid_doc_id", "retired_model_id", "design_repo", "site_repo")
_FOUND = _active_project()
HAS_PROJECT = _FOUND is not None

# ---- project names: everything from here to _PROJECT_NAMES is about the active project. With no project yet the
# block runs once on a placeholder folder (so the names are known), then the names are removed and raise
# NoProjectError when used (module __getattr__ below).
_BEFORE_PROJECT = set(globals())
PROJECT = _FOUND if HAS_PROJECT else JOBS / "Project-0000-00-NONE-000"
ADMIN = PROJECT / "00_Project_Admin"
DESIGN_BASIS = PROJECT / "01_Design_Basis"
ENGINEERING = PROJECT / "02_Engineering"
WORKING = PROJECT / "03_Working_Design"
VENDOR_DATA = PROJECT / "04_Vendor_Data"
REVIEWS = PROJECT / "05_Reviews_Changes"
ISSUED = PROJECT / "06_Issued_Revisions"
FABRICATION_QA = PROJECT / "07_Fabrication_QA"
HANDOVER = PROJECT / "08_Handover"

DATA = WORKING / "PID" / "02_Tag_Lists"  # the six P&ID lists (was job/data/)
OPEN_ITEMS = DESIGN_BASIS / "06_Assumptions_Open_Items"   # pid-questions, equipment-concerns, open rule questions
CUSTOMER_REQUIREMENTS = DESIGN_BASIS / "01_Customer_Requirements"   # intake, holds.md, customer source files
REGISTERS = ADMIN / "07_Project_Controls" / "Registers"
DECISIONS = ADMIN / "05_Decision_Log"
DESIGN_RULES = DESIGN_BASIS / "05_Standards_Specifications" / "Design_Rules"   # level 3: this project only
SOURCES = VENDOR_DATA                    # supplier documents and CAD, one folder per tag (was job/sources/)
CAD = WORKING / "CAD"
# Project-only components (a one-off adapter, a customer-supplied item): same register columns and COMP-* folders as
# JOB_COMPONENTS; the job library is read first (harness/lib/components.py).
COMPONENTS = CAD / "05_Purchased_Components"
COMPONENT_REGISTER = COMPONENTS / "component-register.csv"

# Project identity: project.yaml in the project folder is the one place a project names itself; harness
# code takes IDs from here, never as literals, so a new project writes project.yaml and changes no harness code.
PROJECT_CONFIG = PROJECT / "project.yaml"

PROJECT_INFO = _read_project_config(PROJECT_CONFIG) if HAS_PROJECT else dict.fromkeys(PROJECT_KEYS, "")
PROJECT_ID = PROJECT_INFO["project_id"]          # <nnnn-nn>-<TYPE>-<nnn> (folder Project-<project_id>)
PROJECT_NUMBER = PROJECT_INFO["project_number"]  # CPME's short order number
PROJECT_CODE = PROJECT_INFO["project_code"]      # title block NUMBER cell, <nnnn-nn>
CUSTOMER = PROJECT_INFO["customer"]
PID_DOC_ID = PROJECT_INFO["pid_doc_id"]        # <project_id>-PID-001; filed under DRAWINGS / PID_DOC_ID
DESIGN_REPO = PROJECT_INFO["design_repo"]      # owner/name of this repo's origin (the job folder's repo)
SITE_REPO = PROJECT_INFO["site_repo"]          # owner/name of the presentation site repo

# The skid model source, one folder per MODEL-ID (model_id in project.yaml).
SKID_MODEL_ID = PROJECT_INFO["model_id"]
MODEL_HOME = CAD / MODEL_FOLDER          # the model: its source, one folder per MODEL-ID, and its builds' model files
SKID_MODEL = MODEL_HOME / SKID_MODEL_ID
FRAME_CALC = ENGINEERING / "06_Mechanical_Structural" / "frame-calc"   # frame_calc.py and its results
# Every model build, fast or full, has a number that is never reused (Bob, chat, 2026-11-12): rev<X>-fast-<nnn> and
# rev<X>-full-<nnn>, <X> the last filed revision the build starts from, one counter per letter shared by both kinds,
# one running list BUILD_LOG. Since 2026-12-08 a build's files are kept by kind in the template folders (Build,
# BUILD_LANDING above), not in a folder of their own; the names for the model in hand (SKID_BUILD, build(), builds())
# are set below, once the model is chosen. Before that every build was one folder in CAD/Builds.
# Weld sample boards (Bob, chat, 2026-11-25: "in one .glb, i would like you to create labled samples of every joint
# that we have on the skid"): weld-samples-<nnn>.glb / .md and weld-log.md, written by the model's weld_samples.py,
# never overwritten (gitignored). With the frame's fabricated parts since 2026-12-08.
WELD_SAMPLES = CAD / "03_Fabricated_Parts" / "Frame" / "Weld_Samples"
DESIGN_ALTERNATIVES = CAD / "08_Design_Alternatives"   # design studies kept beside the design (gitignored output)
MODELS = ISSUED / "Models"              # filed designs (TR-08)
SKID_FILED = MODELS / SKID_MODEL_ID      # filed revisions of the model (TR-08)
# History only: a retired model ID whose filed revisions stay untouched (TR-08) after its source moved to
# SKID_MODEL. Blank in project.yaml on a project that has none: then "" and None.
RETIRED_MODEL_ID = PROJECT_INFO["retired_model_id"]
RETIRED_MODEL = MODELS / RETIRED_MODEL_ID if RETIRED_MODEL_ID else None   # the old FILED folder
DRAWING_SOURCES = CAD / "06_Drawings" / "Generators"
# Filed drawings (TR-08); CPME_DRAWINGS_ROOT points a test run at a scratch folder.
DRAWINGS = Path(os.environ["CPME_DRAWINGS_ROOT"]) if os.environ.get("CPME_DRAWINGS_ROOT") else ISSUED / "Drawings"
# P&ID fast edits (model-to-pid.py --fast): rev<X>-fast-<nnn>/ folders, fast-log.md, fast-changes.yaml and the
# generator's working copy src/, in the P&ID's native working folder (gitignored there, not filed)
PID_FAST_EDITS = WORKING / "PID" / "01_Native"
ISSUE_INDEX = ISSUED / "00_Issue_Index"  # Issue_Register.csv; ISS-### packages sit beside it (Bob, 2026-10-26)

WORK = PROJECT / "_work"                    # gitignored working copies
PREVIEW = WORK / "preview"               # a generator's --preview output, for the agent's own check only
BUILD = WORK / "side-builds"             # side builds only (exploded parts); model builds are Build objects
BUILD_STAGE = WORK / "build-stage"       # a model build while model_iterate.py is still writing it, <build>/
FILING = WORK / "filing"
TRACKING = WORK / "tracking"
DAILY = WORK / "daily"                   # close-out output: commit body skeleton, candidate paths (closeout.py)
ACCEPT_WORK = WORK / "accept"            # model_accept.py state, one rev<X>/ per acceptance (REVW-001 F-014)
WELD_BEAD_CACHE = WORK / "weld-bead-cache"   # the model source's weld bead solid cache (REVW-001 F-015)
PORTAL_MEDIA = WORK / "portal-media"     # portal_media.py output, one rev<X>/ folder per filed model revision
# The work site is laid out as the published site (publish_site.py): the landing page at its root, tracker/ and
# mobile/ beside it, one shared assets/; so every link between the three works in the working copy too.
SITE_WORK = WORK / "site"
PORTAL_WORK = SITE_WORK / "tracker"      # build_portal.py working copy (the project tracker)
MOBILE_WORK = SITE_WORK / "mobile"       # build_portal.py --audience mobile working copy (Mobile Optimized)
LANDING_WORK = SITE_WORK                 # build_landing.py working copy (index.html at the site root)
# a project whose builders also make these two (harness/lib/site_revs.py portals(); most projects have neither):
QUOTING_WORK = SITE_WORK / "estimating"  # build_portal.py --audience fabricator working copy (Fabrication Estimating Portal)
CUSTOMER_WORK = SITE_WORK / "customer"   # build_portal.py --audience customer working copy (the customer site)
SITE_CHECK = WORK / "site-check"         # publish_site.py scratch: the staged site tree and the site repo's packager output
# the work builds' shared assets/ is the parent of each --out (WORK / "assets" for the three above)
PORTALS = ISSUED / "Portals"             # filed portal revisions (was job/reviews/)
PORTAL_FILED = PORTALS / "project-portal"  # filed portal revisions and the shared data store
LANDING_FILED = PORTALS / "portal-landing"   # presentation site landing page revisions
MOBILE_FILED = PORTALS / "mobile-portal"     # Mobile Optimized: the tracker for phones (Bob, 2026-10-17)
# Filed only on a project that has these portals (site_revs.portals()); the folders do not exist on one that has not
QUOTING_FILED = PORTALS / "quoting-portal"   # Fabrication Estimating Portal revisions (record ID quoting-portal)
CUSTOMER_FILED = PORTALS / "customer-portal" # the customer site, customer/ on the site; filed on Bob's word only
INTERNAL_REVIEWS = REVIEWS / "01_Internal_Reviews"   # gate packages, review renders, frame-calc reports
PRESENTATIONS = CAD / "09_Presentation"  # presentation builders and portal assets (was job/cad/Presentations/)
SITE_CONFIG = PRESENTATIONS / "site.yaml"    # site settings: hidden_models (model IDs kept off the site), hidden_pages
PRESENTATION_RENDERS = PRESENTATIONS / "Renders"   # presentation stills kept with the source; the landing page's photo
EQUIPMENT_SELECTION = VENDOR_DATA        # vendor references, <category>/<tag>/ (Drive store)
# Records the project tracker shows (build_portal.py; a record that does not exist gives an empty section)
QUESTION_LOG = ADMIN / "07_Project_Controls" / "question-log.md"   # Q-nnnn snapshot of Agent-to-Agent Questions.md
HOLDS = CUSTOMER_REQUIREMENTS / "holds.md"                        # customer HOLDs (TR-23)
EQUIPMENT_CONCERNS = OPEN_ITEMS / "equipment-concerns.md"         # TR-02 concerns
FRAME_CALC_RESULTS = FRAME_CALC.parent / "frame-calc-results.md"  # frame_calc.py results (closeout.py step 2)
FRAME_CALC_REPORTS = INTERNAL_REVIEWS / "frame-calc-report"       # filed frame calc reports, frame-calc-report-rev<X>.html
LSD_DRAWINGS = DRAWINGS / "line-segment-diagram"   # the line segment diagram's filed revisions
PFD_DRAWINGS = DRAWINGS / "process-flow-diagram"   # the process flow diagram's filed revisions
# Filed model revisions as the presentation builders read them: MODELS, or CPME_PORTAL_MODELS_ROOT for a test or a
# fixture build (never a filing: the builders only read model revisions, TR-08)
PORTAL_MODELS = Path(os.environ["CPME_PORTAL_MODELS_ROOT"]) if os.environ.get("CPME_PORTAL_MODELS_ROOT") else MODELS
# presentation site checkout, a sibling of this repo: publishing target only (its own folder and repo; publish_site.py)
PRESENTATION_SITE = REPO.parent / SITE_REPO.rsplit("/", 1)[-1]

_PROJECT_NAMES = frozenset(n for n in set(globals()) - _BEFORE_PROJECT if not n.startswith("_"))
del _BEFORE_PROJECT
if not HAS_PROJECT:
    for _n in _PROJECT_NAMES:
        del globals()[_n]
    del _n
    PROJECT = None
    PROJECT_INFO = {}

# ---- which model the model tools work on (Linear CPM-155; Bob, chat, 2026-10-29). Default: the project's skid model
# (model_id in project.yaml), everything above unchanged. A job-level model is chosen by ID: model_iterate.py,
# model_file.py and the model checks take --model-id <ID> and --config <CFG>, or the environment variables
# CPME_MODEL_ID / CPME_MODEL_CONFIG. This module takes both flags out of sys.argv when it is imported and puts them in
# the environment, so every script accepts them and every check a script starts inherits them. An ID with a folder
# in the job-level models folder (JOB_MODELS, the typicals folder's 03_Working_Design/CAD/<MODEL_FOLDER>/: models
# that serve every project in the job) is a
# job-level model; its configuration CFG (default B) is a document of its own, <MODEL-ID>-<CFG>, with its own
# letters. For a job-level model the names below are redirected (<typical> = TYPICAL, the job/Typical-* folder):
#     SKID_MODEL   JOB_MODELS/<MODEL-ID>/                         source (model.yaml, model.py, skidlib shim, exports)
#     MODEL_HOME, BUILD_WORKING   JOB_MODELS and the typicals folder's 03_Working_Design: where its builds are kept
#     SKID_BUILD   the latest full build of the document (current_build)
#     MODELS       <typical>/06_Issued_Revisions/Models/           filed; SKID_FILED = MODELS/<MODEL-ID>/, document
#                                                                  id MODEL_DOC_ID = <MODEL-ID>-<CFG>
#     DESIGN_RULES job/design-rules/   (a job-level model has no project level: its rules are the harness's and job's)
#     DATA         the list set named by `lists:` in the model's model.yaml (relative to the model folder)
JOB_MODELS = Path(os.environ["CPME_JOB_MODELS_ROOT"]) if os.environ.get("CPME_JOB_MODELS_ROOT") \
    else TYPICAL_WORKING / "CAD" / MODEL_FOLDER   # CPME_JOB_MODELS_ROOT points a test run at a scratch folder
JOB_MODELS_FILED = JOB_ISSUED / "Models"


def _take_arg(flag: str) -> str | None:
    """Remove `flag value` or `flag=value` from sys.argv and return the value (None when absent)."""
    argv = sys.argv
    for i in range(1, len(argv)):
        a = argv[i]
        if a == flag and i + 1 < len(argv):
            v = argv[i + 1]
            del argv[i:i + 2]
            return v
        if a.startswith(flag + "="):
            del argv[i]
            return a.split("=", 1)[1]
    return None


for _flag, _env in (("--model-id", "CPME_MODEL_ID"), ("--config", "CPME_MODEL_CONFIG")):
    _v = _take_arg(_flag)
    if _v is not None:
        os.environ[_env] = _v.strip()
MODEL_ID_ARG = os.environ.get("CPME_MODEL_ID", "").strip()
MODEL_CONFIG_ARG = os.environ.get("CPME_MODEL_CONFIG", "").strip().upper()
JOB_MODEL: Path | None = None            # the job-level model folder, or None (the project's model)
MODEL_LEVEL = "project"
MODEL_INFO: dict[str, str] = {}          # the job-level model's model.yaml
MODEL_CONFIG = ""                        # the configuration of a job-level model ("" for a project model)
if MODEL_ID_ARG and not (HAS_PROJECT and MODEL_ID_ARG == PROJECT_INFO.get("model_id")):
    if not (JOB_MODELS / MODEL_ID_ARG / "model.yaml").is_file():
        raise RuntimeError(f"model {MODEL_ID_ARG!r} is not the project's model_id and has no "
                           f"{JOB_MODELS}/{MODEL_ID_ARG}/model.yaml")
    JOB_MODEL = JOB_MODELS / MODEL_ID_ARG
    MODEL_LEVEL = "job"
    MODEL_INFO = _read_flat(JOB_MODEL / "model.yaml")
    MODEL_CONFIG = MODEL_CONFIG_ARG or "B"
    SKID_MODEL_ID = MODEL_ID_ARG
    SKID_MODEL = JOB_MODEL
    MODEL_DOC_ID = f"{SKID_MODEL_ID}-{MODEL_CONFIG}"
    MODEL_HOME = JOB_MODELS
    BUILD_WORKING = TYPICAL_WORKING
    BUILD_STAGE = JOB_WORK / "build-stage" / MODEL_DOC_ID
    MODELS = JOB_MODELS_FILED
    SKID_FILED = MODELS / SKID_MODEL_ID
    DESIGN_RULES = JOB_DESIGN_RULES
    DATA = (JOB_MODEL / MODEL_INFO.get("lists", "lists")).resolve()
    RETIRED_MODEL_ID, RETIRED_MODEL = "", None
elif HAS_PROJECT:
    MODEL_DOC_ID = SKID_MODEL_ID         # a project model is one document: its MODEL-ID
    BUILD_WORKING = WORKING              # the 03_Working_Design a build's takeoffs land in (BUILD_LANDING)
HAS_MODEL = HAS_PROJECT or JOB_MODEL is not None   # a model to build or check (the project's, or a job-level one)

# ---- the builds of the model in hand (Build, BUILD_LANDING above)
_MODEL_NAMES = frozenset({"MODEL_DOC_ID", "BUILD_WORKING", "BUILD_LOG", "SKID_BUILD"})


def build(name: str) -> Build:
    """The build `name` of the model in hand: staged when model_iterate.py is still writing it, else as kept."""
    stage = BUILD_STAGE / name
    return Build(name, MODEL_DOC_ID, BUILD_WORKING, MODEL_HOME, stage if stage.is_dir() else None)


def builds(kind: str | None = None) -> list[Build]:
    """Every build of the model in hand, oldest first (kind "fast" or "full" for one kind only)."""
    return [build(n) for n in build_names(MODEL_DOC_ID, MODEL_HOME, BUILD_STAGE, kind)]


def build_at(arg) -> Build:
    """A build from what a tool was given: a Build, a build name, or the folder of a build still being written."""
    if isinstance(arg, Build):
        return arg
    p = Path(str(arg))
    if p.is_dir():
        return Build(p.name, MODEL_DOC_ID, BUILD_WORKING, MODEL_HOME, p)
    return build(p.name)


def current_build() -> Build:
    """The full build the model tools read (SKID_BUILD): the one named in CPME_BUILD_DIR (set by model_iterate.py for
    the steps of the build it is running: its staging folder), else the latest kept rev<X>-full-<nnn>. A full build
    another session is still writing, or one that stopped part-way and is still staged, is never the answer: it is
    not finished. With no full build yet the build is called `none` and holds nothing, so a reader reports that
    there is nothing to read."""
    if os.environ.get("CPME_BUILD_DIR"):
        return build_at(os.environ["CPME_BUILD_DIR"])
    full = build_names(MODEL_DOC_ID, MODEL_HOME, None, "full")
    return build(full[-1]) if full else Build("none", MODEL_DOC_ID, BUILD_WORKING, MODEL_HOME)


if HAS_MODEL:
    # the running list of the document's builds, beside the model (gitignored); a job-level model's carries its
    # document id, because the configurations of one model share the folder
    BUILD_LOG = MODEL_HOME / (f"{MODEL_DOC_ID}-build-log.md" if JOB_MODEL is not None else "build-log.md")
    SKID_BUILD = current_build()


def __getattr__(name: str):
    """Module attribute fallback: a project name used while the job has no project yet."""
    if name in _PROJECT_NAMES or name in _MODEL_NAMES:
        raise NoProjectError(f"repo_paths.{name} is not available: {NO_PROJECT_HINT}")
    raise AttributeError(f"module 'repo_paths' has no attribute {name!r}")


def level_folder(level: str) -> Path:
    """The folder of a drawing level: "typical" = TYPICAL (job/Typical-*), "project" = PROJECT (NoProjectError when the
    job has none). The plan set tools work at either level (skill plan-set-fast)."""
    if level == "typical":
        return TYPICAL
    if level == "project":
        if not HAS_PROJECT:
            raise NoProjectError(f"repo_paths.level_folder('project'): {NO_PROJECT_HINT}")
        return _FOUND
    raise ValueError(f"level must be 'typical' or 'project', not {level!r}")


# Working drawings are kept by kind in the template's 06_Drawings folders (Bob, chat, 2026-12-08: fast edits "into
# 06_Drawings"): the drawing's kind is the type code in its document id (<prefix>-<CODE>-<nnn>). A drawing of any
# other kind, and the full plan set, is an assembly and installation drawing.
DRAWING_KINDS = (("GA", "General_Arrangement"), ("FRM", "Frame"), ("PSP", "Frame"), ("TNK", "Tanks"),
                 ("SPL", "Piping_Spools"), ("ISO", "Piping_Spools"))
DRAWING_KIND_DEFAULT = "Assembly_Installation"
DRAWING_FOLDERS = tuple(dict.fromkeys([f for _, f in DRAWING_KINDS] + [DRAWING_KIND_DEFAULT]))


def drawings_working(level: str) -> Path:
    """<level>/03_Working_Design/CAD/06_Drawings/: the generators and the working drawings, by kind."""
    return level_folder(level) / "03_Working_Design" / "CAD" / "06_Drawings"


def drawing_kind(doc_id: str) -> str:
    """The 06_Drawings folder for a drawing, from the type code in its document id."""
    return next((f for code, f in DRAWING_KINDS if re.search(rf"-{code}-\d", doc_id)), DRAWING_KIND_DEFAULT)


def fast_drawings(level: str, doc_id: str) -> Path:
    """<level>/03_Working_Design/CAD/06_Drawings/<kind>/: where the fast edits of drawing `doc_id` are kept, sorted by
    the model revision they were drawn from: rev<X>/<DOC-ID>/ holding the drawing's latest set PDF from that model
    revision; the full plan set (a doc_id with no type code) is rev<X>/<prefix>-Full Planset/ under
    Assembly_Installation (gitignored; CLAUDE.md, skill plan-set-fast)."""
    return drawings_working(level) / drawing_kind(doc_id)


def fast_drawing_roots(level: str) -> list[Path]:
    """Every 06_Drawings folder of the level that can hold fast edits (each sorted rev<X>/<DOC-ID>/)."""
    return [drawings_working(level) / f for f in DRAWING_FOLDERS]


def plan_set_sheets(level: str) -> Path:
    """<level>/_work/plan-set-sheets/: the sheet records of plan set fast edits, one <DOC-ID>/ folder each with its
    previous-sets/ (gitignored; skill plan-set-fast)."""
    return level_folder(level) / "_work" / "plan-set-sheets"


def skip_no_project(check: str) -> bool:
    """For a check's main(): True, after printing `<check>: PASS - not checked: no project yet`, when the job has no
    project yet (the check then returns 0); False when there is a project to check."""
    if HAS_PROJECT:
        return False
    print(f"{check}: PASS - not checked: no project yet")
    return True


def skip_no_model(check: str) -> bool:
    """skip_no_project for a model check: False when there is a model to check, the project's or a job-level one
    (--model-id); else True after printing the not-checked line."""
    if HAS_MODEL:
        return False
    return skip_no_project(check)


def require_project(script: str) -> None:
    """For a script that works on a project: exit 2 with a plain message when the job has none yet."""
    if not HAS_PROJECT:
        print(f"{script}: REFUSED - {NO_PROJECT_HINT}", file=sys.stderr)
        raise SystemExit(2)


def require_model(script: str) -> None:
    """For a model tool: a job-level model (--model-id) needs no project; otherwise as require_project. A --config
    given for the project's model is refused (a project model has no configurations)."""
    if JOB_MODEL is None:
        require_project(script)
        if MODEL_CONFIG_ARG:
            print(f"{script}: REFUSED - --config {MODEL_CONFIG_ARG} needs a job-level model (--model-id <ID> with a "
                  f"folder in {JOB_MODELS}); the project's model has no configurations", file=sys.stderr)
            raise SystemExit(2)


def add_model_args(ap) -> None:
    """Document --model-id / --config on a script's argparse (this module has already taken them out of sys.argv)."""
    ap.add_argument("--model-id", dest="_model_id", metavar="ID",
                    help="job-level model (a folder in the job-level models folder); default: the project's model")
    ap.add_argument("--config", dest="_model_config", metavar="CFG",
                    help="configuration of a job-level model: B, X or its switch string (default B)")


def rel(p: Path) -> str:
    """Repo-relative path with forward slashes, for records and messages."""
    return Path(p).resolve().relative_to(REPO).as_posix()
