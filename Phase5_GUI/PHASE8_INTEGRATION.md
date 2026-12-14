# Phase 8 — Unified GUI integration

This integration extends the existing Phase 5 Tkinter application. It does not replace the GUI,
rewrite the hydraulic solver, alter MATLAB/Simulink/Simscape models, or change scientific criteria.

## Launch

From the project root:

```bash
python Phase5_GUI/app.py
```

The existing Python workflow pages remain available. New pages expose:
- **GNUplot** — saved Phase 2/3 plots and a button to regenerate them with the existing GNUplot runner.
- **MATLAB** — Phase 6 outputs and a MATLAB batch action for `main` + `run_all_tests`.
- **Simulink** — build/run the existing `.slx` model and compare against the Phase 6 MATLAB solver.
- **Simscape 3D** — Phase 7 snapshot figures, recorded test statuses, and a MATLAB batch action for `run_phase7_tests`.
- **Comparisons** — saved Python/MATLAB, MATLAB/Simulink, Phase 6/7, D3, and D4 comparison tables.

## External tools

Python GUI and saved-output browsing do not require MATLAB or GNUplot. To regenerate outputs:
- Install GNUplot 5.4+ and make `gnuplot` available on PATH.
- Install MATLAB with Simulink and Simscape as needed, and make `matlab` available on PATH.
- MATLAB actions use `matlab -batch`; the GUI reports a missing executable rather than pretending the engine ran.

Tool availability is detected at runtime. A missing external engine does not hide already-generated plots, tables, or Simscape snapshots.

## Safety and scientific integrity

- Phase 6 and Phase 7 are called through their existing entry points; no model equations or thresholds are reimplemented in Tkinter.
- GNUplot remains a read-only visualization workflow over its existing CSV sources.
- Phase 7's 3D view represents 1D hydraulic results on pipe geometry; it is not spatially resolved 3D CFD.
- D3/D4 agreement is not independent validation because they share curves and an estimator.
- Simulation outputs are not experimental validation.
- Existing D5 Stage 0 status and all prior scientific results remain unchanged. No Stage 0-prime or later D5 stage is added.
- External runs may update only their phase-specific output folders. The original input data and model source files are not edited by the GUI integration.

## Verification

`test_phase8_integration.py` checks project paths, shipped result assets, and asynchronous external-process handling.
The Tkinter page smoke test should be run on a machine with a graphical display. MATLAB and GNUplot execution
must be verified on a machine where those programs and the required licenses/toolboxes are installed.
