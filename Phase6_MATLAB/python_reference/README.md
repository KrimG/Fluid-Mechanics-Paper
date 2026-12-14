Reference exporters import the Phase 5 `pipeflow_sim` read-only.
python export_reference.py <Phase5>/pipeflow_sim data
python export_detection_reference.py <Phase5>/pipeflow_sim data
Needs numpy, scipy (as in Phase 5 requirements). `data/` holds the exported .mat files used by the comparison tools.
