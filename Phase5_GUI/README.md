# Phase 5: Tkinter GUI

**Windows:** install Python 3.10+ (with Tcl/Tk), extract the ZIP, double-click `Run_GUI.bat` (first start needs internet).
**Other:** `pip install -r pipeflow_sim/requirements.txt`, then `python Phase5_GUI/app.py`.

Pages: Dashboard, Run (workflow, options, sensor settings, log, cancel), Charts (any CSV), Sensors,
Leak results (Phase 4 and D5 kept separate), Files (CSV, PNG, JSON, text, reports).

Runs happen in `gui_workspace/`, a copy of `pipeflow_sim/`; shipped results are never changed.
Delete `gui_workspace` to return to the shipped baseline.
Sensor settings apply to the sensor simulation only; Phase 4 keeps its own config.

Troubleshooting: `No module named tkinter`: reinstall Python with Tcl/Tk. D3/D4 report failure after earlier
steps were re-run (their baseline comparison differs): delete `gui_workspace` and retry. GNUplot is optional.

Test: `python Phase5_GUI/test_gui.py` (runs every workflow; takes several minutes).


## Phase 8 integration
See [PHASE8_INTEGRATION.md](PHASE8_INTEGRATION.md) for the unified engine pages, external tool requirements,
launch instructions, and scientific-integrity notes. Start with `python Phase5_GUI/app.py` from the project root.
