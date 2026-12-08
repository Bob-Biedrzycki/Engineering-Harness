# 02_Subassemblies

Holds drawings, exports and notes **derived from the model** for subassemblies (tanks, pump sets, major equipment, valve manifolds, frame): for example a subassembly
drawing, a fabricated-part DXF, or a spool sheet. It never holds model source. The one home of the model
source (build123d) is `CAD/01_Master_Assembly/<MODEL-ID>/` (Bob, chat, 2026-10-26; the folder carries the job's own name where `job/job.yaml` gives one).

A model build's lists for this folder are kept here by the build script, under `rev<X>/<DOC-ID>-<build>/` (one folder per build), read-only (README_Project_Guide.md, "A model build's files"; Bob, chat, 2026-12-08).

Kept in every project so filing stays the same; the folder may be removed later at Bob's word. To remove it,
delete it from `harness/templates/project-folder/` as well, so `harness/checks/project_layout.py` stops
expecting it.
