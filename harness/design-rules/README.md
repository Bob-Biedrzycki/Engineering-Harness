# Design rules: harness, job and project

Design rules have three levels (Bob, chat, 2026-10-26). A **job** is
the product line and its repo; a **project** is one order in it.

| Level | File set | Holds | Example |
|---|---|---|---|
| 1. Harness | `harness/design-rules/*.yaml` | The rule and its value where the basis is a standard or CPME practice, so it applies to any CPME skid | PIPE-SVC-001 service classes; SAN-SLOPE-001 min slope 1/8 in/ft on hygienic lines; PIPE-CV-001 10 D |
| 2. Job | `job/design-rules/*.yaml` | Rules and values that hold for every project in the job | the job's product rules and its rules for each service class (`job/design-rules/README.md`) |
| 3. Project | `<project>/01_Design_Basis/05_Standards_Specifications/Design_Rules/*.yaml` | Where each rule applies on one project, and every value that depends on that project's lines, tags, equipment, customer HOLDs or DEC records | each line's service class; SAN-PIPE-001 governing code (B31.1, B31.9 or B31.3); where each job rule applies; the shipping envelope |

A rule keeps one id at every level. The harness entry carries the rule and value.
A job or project entry carries `rule_ref` to the level above it, plus its own scope
and values; a lower level narrows a higher one and never contradicts it. Cite rules
by id (e.g. SAN-DL-001), not by file. Which rules apply to a line is set by its
service class (PIPE-SVC-001): the class's company-wide rules here, plus the job's rules
for that class (`job/design-rules/piping.yaml`). The checks read harness, then job, then project.
`<project>` is the active project folder, `job/Project-<Project Number>-<Type>-<Top Level Version>/`
(`repo_paths.PROJECT`).

## Adding or changing a rule: ask Bob first

Bob, 2026-09-25: "In the future when a new rule is to be added to either i would
like to be asked which designation it belongs in."

- Before a new rule, or a new value field on an existing rule, is written at any
  level, the agent asks Bob whether it is **harness** (company-wide), **job** (all
  projects in this job) or **project** (this project only). The agent gives a
  recommendation in one line, with the reason, and waits for the answer.
  The recommendation comes from one test (`harness/knowledge/First Principles.md`,
  principle 2; Bob, 2026-11-11): harness if it holds for any CPME skid; job if it
  would hold for a different customer's order of the same product; project if it
  depends on one order's lines, tags, equipment, customer or decisions.
- In a live session the question goes to Bob in chat. A subagent without chat
  puts it in root `Agent-to-Agent Questions.md` with a copy in `Agent-to-Bob Questions.md`, and does not write the rule
  until the answer is recorded.
- Moving an existing entry from one level to another is also asked first.
- Bob's answer is cited in the entry's basis (e.g. "designation: harness, Bob,
  chat, <date>").
- Rule owners: mechanical-piping-engineer (`piping.yaml`, `sanitary.yaml`, and the
  job's piping and product rules), electrical-engineer (`electrical-interface.yaml`),
  controls-engineer (`instrument-mounting.yaml`), the project engineer
  (`layout.yaml`, `structural.yaml`, `drafting.yaml`, `tagging.yaml`, `tolerancing.yaml`, `materials.yaml`). Bob approves.

## Designations of the rules in this repo

| Rule | Level | Basis of the designation |
|---|---|---|
| PIPE-SVC-001 service classes (`piping.yaml`) | harness; each line's class and each class's scope per project | Bob, chat, 2026-10-26: "The rules need to be specific to the function." Product rules for each class moved to the job level (Bob, chat, 2026-10-27). Steam and condensate `standards` (pipe, fitting and flange standards): harness, Bob, chat, 2026-10-30: "Company-wide" |
| SAN-SLOPE-001, SAN-DL-001, SAN-DL-002, SAN-DRAIN-001, SAN-RA-001, SAN-WELD-001, SAN-PP-001, SAN-FRAME-001, SAN-ACC-001 (`sanitary.yaml`) | harness (rule and value); line scope, drain points and each instrument's values per project | CPME practice |
| SAN-MAT-001 tube spec and walls, incl. 3.0 in, and `drain_piping` | harness; product-contact grade and gasket selection per project | CPME practice |
| SAN-PIPE-001 governing code | the rule harness; the code (B31.1, B31.9 or B31.3) a project value, `unknown` until the customer or AHJ sets it | Bob, chat, 2026-10-26 |
| PIPE-CV-001 pump-discharge check valve, 10 D (`layout.yaml`) | harness; scope per project | CPME practice |
| LAY-FORK-001 forks under the heaviest equipment (`layout.yaml`) | harness; the fork lane's members and entry end per project | CPME practice; worded by Bob, chat, 2026-10-26 |
| `maintenance_pull_space` valve actuator removal (`layout.yaml`) | harness; equipment service space per project | CPME practice |
| INST-SR-001 maker's straight run (`instrument-mounting.yaml`) | principle harness; per-instrument values per project | CPME practice |
| INST-POS-001, INST-LEAK-001 (hygienic clamp-mounted instruments) | harness | CPME practice |
| STR-PS-001 tube hanger and support bar (AWI hex hanger with collar on 3/4 in solid round 304, rev 9), STR-PS-002 support placement by three tests (span, held from one side with a clamped part out, pump; rev 12), incl. 3.0 in (`structural.yaml`) | harness; lines in scope, each line's collar and a part's approximate weight per project | CPME practice; rev 9 hanger make and bar, Bob, chat, 2026-11-23: "The support rule can move to the engineering harness."; rev 12 placement, Bob, chat, 2026-12-02: "I very much like the new pipe support logic and would like to applied company wide for any future revisions" (the support near every valve and elbow, the vertical guide and the even spacing are withdrawn at every level) |
| STR-FRAME-001 frame materials reference list (`structural.yaml`, `frame-materials.csv`) | harness | AISC Shapes Database v16.0; Bob, chat, 2026-11-06: "Company-wide" |
| MAT-LIB-001 construction materials list, MAT-FORM-001 how each material is worked (pipe and tube are never bent), MAT-LOOK-001 its surface in a picture (`materials.yaml`, read by `harness/lib/materials.py`) | harness; frame paint colour and product-contact grade per job or project | Bob, chat, 2026-11-09: "This could also live on the company level if you think that is the most appropriate place."; MAT-FORM-001 scope confirmed, Bob, chat, 2026-11-10 |
| MAT-DIM-001 pipe and fitting dimension tables (`fitting-dims/`, `rp.FITTING_DIMS`) | harness | ASME B36.10M, B16.9, B16.5, MSS SP-97; Bob, chat, 2026-11-10: "yes company level." |
| DRF-LBL-*, DRF-ARR-*, DRF-PLC-* P&ID drafting (`drafting.yaml`) | harness; a brand new P&ID only | CPME practice |
| DRF-FACE-001 what may print on a sheet (`drafting.yaml`, checked by `harness/checks/sheet_face.py`) | harness; every sheet that may leave CPME, from 2026-11-16 (filed revisions corrected at their next letter) | CPME practice; Bob, chat, 2026-11-16: "All other decisions that are mine have sound reccomondations that you made and can follow" (recommendation: harness). The customer's name is private on every sheet not made for that customer: harness, Bob, chat, 2026-11-17: "Yes, company-wide" |
| GDT-STD-001, GDT-DAT-001, GDT-DAT-002, GDT-FCF-001, GDT-FAST-001, GDT-PIPE-001, GDT-CAP-001, GDT-STK-001, GDT-REC-001 GD&T (`tolerancing.yaml`) | rules harness; general tolerances, shop capability and critical chains job (`job/design-rules/tolerancing.yaml`) | ASME Y14.5-2018; Bob, chat, 2026-11-06: "Harness, job values" |
| TAG-LOOP-001, TAG-ISA-001, TAG-EQ-001, TAG-ITEM-001, LINE-NUM-001 tag and line numbering (`tagging.yaml`) | harness; every project and every new P&ID from 2026-10-30, the typicals at their next revision | ISA-5.1; Bob, chat, 2026-10-30: "for the whole company and every project moving forward including this one" |
| `panel_working_clearance`, `disconnect` and the other electrical-interface fields (`electrical-interface.yaml`, values null) | harness; enclosure type and hazardous area per project | CPME practice |
| Shipping envelope and lift points (TR-18, TR-19) | shipping envelope and footprint job (`job/design-rules/layout.yaml`); lift points project (`layout.yaml` `lift_points`) | CPME practice; envelope moved to job, Bob, chat, 2026-10-29 |
| The job's product rules (`job/design-rules/`) | job; listed in `job/design-rules/README.md` | per that file |

Background for these rules: `harness/knowledge/Design Standards.md`; the job's own background is in `job/knowledge/`.
