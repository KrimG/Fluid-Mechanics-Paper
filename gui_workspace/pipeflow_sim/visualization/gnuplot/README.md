# PIPEFLOW SIM — Phase 5A: GNUplot scientific visualization

Read-only visualization of existing Phase 2/3 outputs. No hydraulic, sensor or localization code is run or changed.
Everything is written inside `visualization/gnuplot/` (`build/`, `output/`).

## Plots
| ID | Figure | Source (read-only) | Files |
|---|---|---|---|
| P1 | Pressure vs position (8 time snapshots) | `output/pressure_distribution.csv` | `p1_pressure_position` |
| P2 | Pressure vs time at 5 Phase-2 sensors | `output/sensor_measurements.csv` | `p2_pressure_time` |
| P3 | 3D surface P(x,t) | `output/pressure_distribution.csv` | `p3_pressure_surface` |
| P4 | Flow vs time (reservoir/inlet, valve, leak), L/s | `output/leak_results.csv` | `p4_flow_time` |
| P5 | Five-sensor `measured_Pa`: overlay + stacked, 0–6 s | `output_sensors/sensor_diagnostics.csv` | `p5a_sensor_overlay`, `p5b_sensor_stacked` |

**Scenario warning:** P1–P4 are the Phase 2 scenario; P5 is the Phase 3 sensor-model scenario. They are never combined in one figure and titles say which one is shown.

**P3 sampling:** the PNG uses the complete 201 × 301 grid. The PDF uses a configurable stride (default every 2nd node and 2nd time level, last node/time level always kept → 101 × 151 points). Change with `--pdf-stride SX ST` or `plots.p3_pressure_surface` in `config/plot_config.json`. The reduced data are checked against the matching subset of the original CSV.

**Registered but NOT generated** (`NOT AVAILABLE — NOT IMPLEMENTED`): raw vs filtered pressure, transient detection, cross-correlation, time-delay estimation.

## Windows installation
1. GNUplot ≥ 5.4 (6.0 recommended): download the installer from https://sourceforge.net/projects/gnuplot/files/gnuplot/ (e.g. `gp600-win64-mingw.exe`). In the installer tick **"Add application directory to your PATH environment variable"**.
   Manual PATH: Settings → System → About → Advanced system settings → Environment Variables → Path → New → `C:\Program Files\gnuplot\bin`. Open a *new* terminal.
2. Verify: `gnuplot --version` (expect `gnuplot 5.4`/`6.0`), and `gnuplot -e "set terminal"` should list `pngcairo` and `pdfcairo`.
   If a terminal is missing the runner falls back to `png` / `pdf` (libgd / pdflib) and skips a format when neither exists; the report only lists terminals actually used.
3. Python ≥ 3.9: `pip install numpy pandas`
4. Not on PATH? use `--gnuplot "C:\Program Files\gnuplot\bin\gnuplot.exe"`.

## Run (from the project root `pipeflow_sim`)
```
cd visualization\gnuplot
python run_visualization.py                       # all plots, PNG + PDF
python run_visualization.py --plots p3 p5 --formats png
python run_visualization.py --window-p5 0 10      # change time window (also --window-p2, --window-p4)
python run_visualization.py --pdf-stride 4 4
python run_visualization.py --selftest-damaged    # error-handling test on damaged copies in build\
```
Outputs: `output\png\*.png`, `output\pdf\*.pdf`, `output\reports\` (validation_report.md, sha256_comparison.txt, plot_registry.json/.csv, error_handling_test.md). Intermediate data/tables: `build\`.

## Validation performed on every run
* SHA-256 of the 78 files in `SHA256SUMS.txt` before and after (manifest is not self-hashed; run refuses to start if the baseline fails).
* Required columns, no NaN/inf, strictly regular time and position grids, complete 201×301 grid, sensor positions vs `sensors_x` in the configs and vs `placement_positions.csv`.
* GNUplot itself reads each data file and prints the points (15 digits); these are compared with values re-read from the original CSV by an independent `csv`-module reader (including Pa→kPa ÷1000, m³/s→L/s ×1000). Pass criterion `|plotted−source| ≤ abs + 1e-9·|source|`, with `abs = 1e-9` in the plotted unit (kPa, L/s, s, m) as the floor for values near zero.
* Invalid data → clear error, plot skipped, no figure, nothing fabricated.
