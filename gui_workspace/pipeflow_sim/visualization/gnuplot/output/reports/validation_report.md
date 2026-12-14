# Phase 5A numerical validation report

- Generated: 2026-12-13T19:51:50
- Package version: 5A.1.0; Python 3.15.2 on Windows
- GNUplot: gnuplot 6.0 patchlevel 5
- Terminals detected: cairolatex, epscairo, kittycairo, pdfcairo, png, pngcairo
- Tolerance: |plotted − source| ≤ abs + 1e-09·|source|; abs = 1e-9 in plotted unit (kPa, L/s, s, m)

## p1_pressure_position — Pressure versus position: **PASS**
Source: `output/pressure_distribution.csv`

- [PASS] grid 201 nodes (dx=5 m) x 301 time levels (dt=0.05 s), finite
- [PASS] P(x) snapshots: 201 gnuplot-read rows x 9 cols match source (rel 1e-09) max rel err 2.180e-16
- [PASS] p1_pressure_position.png written via 'pngcairo' 125865 bytes
- [PASS] p1_pressure_position.pdf written via 'pdfcairo' 25803 bytes
- note: Pa -> kPa: divide by 1000; snapshot times (s): 0, 1, 1.5, 2, 3, 5, 8, 12
- max relative error (gnuplot-read vs source CSV): 2.180e-16

## p2_pressure_time — Pressure versus time (Phase 2 sensors): **PASS**
Source: `output/sensor_measurements.csv`

- [PASS] 5 sensors x 3001 samples, dt=0.005 s, finite
- [PASS] Phase 2 sensor x [100.0, 300.0, 500.0, 700.0, 900.0] == config sensors_x [100.0, 300.0, 500.0, 700.0, 900.0]
- [PASS] Phase 2 sensor x are candidate positions in placement_positions.csv
- [PASS] sensor histories: 3001 gnuplot-read rows x 6 cols match source (rel 1e-09) max rel err 2.220e-16
- [PASS] p2_pressure_time.png written via 'pngcairo' 239172 bytes
- [PASS] p2_pressure_time.pdf written via 'pdfcairo' 95449 bytes
- max relative error (gnuplot-read vs source CSV): 2.220e-16

## p3_pressure_surface — 3D pressure distribution P(x,t): **PASS**
Source: `output/pressure_distribution.csv`

- [PASS] grid 201 nodes (dx=5 m) x 301 time levels (dt=0.05 s), finite
- [PASS] PNG full grid 201x301: 60501 gnuplot-read rows x 3 cols match source (rel 1e-09) max rel err 2.220e-16
- [PASS] PNG uses complete 201 x 301 grid (no downsampling) 60501 points
- [PASS] p3_pressure_surface.png written via 'pngcairo' 432556 bytes
- [PASS] PDF subset stride x=2, t=2 (101x151) vs original CSV subset: 15251 gnuplot-read rows x 3 cols match source (rel 1e-09) max rel err 2.218e-16
- [PASS] p3_pressure_surface.pdf written via 'pdfcairo' 535331 bytes
- note: PDF surface downsampled: stride_x=2 (every 10 m), stride_t=2 (every 0.1 s), last node/time level always included; 101x151 of 201x301 points. PNG is the full grid.
- max relative error (gnuplot-read vs source CSV): 2.220e-16

## p4_flow_time — Flow rate versus time: **PASS**
Source: `output/leak_results.csv`

- [PASS] 3001 time levels, dt=0.005 s, finite
- [PASS] flows (m3/s -> L/s, x1000): 3001 gnuplot-read rows x 4 cols match source (rel 1e-09) max rel err 2.220e-16
- [PASS] p4_flow_time.png written via 'pngcairo' 93317 bytes
- [PASS] p4_flow_time.pdf written via 'pdfcairo' 50165 bytes
- note: Reservoir/inlet = Q_inflow_m3s, valve = Q_valve_m3s, leak = Q_leak_m3s (leak_results.csv).
- max relative error (gnuplot-read vs source CSV): 2.220e-16

## p5_sensor_comparison — Five-sensor pressure comparison (Phase 3 measured_Pa): **PASS**
Source: `output_sensors/sensor_diagnostics.csv`

- [PASS] 5 sensors x 3201 samples, dt=0.005 s, finite
- [PASS] Phase 3 sensor x [100.0, 300.0, 500.0, 700.0, 900.0] == config sensors_x [100.0, 300.0, 500.0, 700.0, 900.0]
- [PASS] Phase 3 sensor x are candidate positions in placement_positions.csv
- [PASS] measured_Pa (Pa -> kPa): 3201 gnuplot-read rows x 6 cols match source (rel 1e-09) max rel err 2.220e-16
- [PASS] p5a_sensor_overlay.png written via 'pngcairo' 197867 bytes
- [PASS] p5a_sensor_overlay.pdf written via 'pdfcairo' 52109 bytes
- [PASS] p5b_sensor_stacked.png written via 'pngcairo' 163932 bytes
- [PASS] p5b_sensor_stacked.pdf written via 'pdfcairo' 53791 bytes
- note: Time window 0-6 s. Phase 3 scenario (not the Phase 2 scenario).
- max relative error (gnuplot-read vs source CSV): 2.220e-16

## Not available (registered, nothing generated)
- Raw versus filtered pressure: NOT AVAILABLE — NOT IMPLEMENTED
- Transient detection: NOT AVAILABLE — NOT IMPLEMENTED
- Cross-correlation: NOT AVAILABLE — NOT IMPLEMENTED
- Time-delay estimation: NOT AVAILABLE — NOT IMPLEMENTED

## SHA-256 verification
- Before: 78/78 match; After: 78/78 match; digests identical: True