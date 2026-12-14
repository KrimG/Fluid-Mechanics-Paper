# Phase 7 limitations
1. Not executed by the author: no MATLAB in the authoring environment. Simscape-language syntax, block parameter names (`q_specify`, `pA_priority`, ...), `ssc_build` library naming, `add_line` branching on physical ports and simlog access are written from knowledge of earlier releases and may need small fixes in R2026b. Each failure is reported by the tests as FAIL with the MATLAB message; send it back.
2. 1-D hydraulics only. No spatially resolved CFD; the 3D scene is a visualization of 1-D results on to-scale length geometry.
3. Multibody not used. The full-pipe 3D view exaggerates the transverse dimensions (default radius x50, axes not equal-aspect) because 1000 m x 0.2 m is otherwise invisible; a 1:1:1 detail panel at the leak shows true scale.
4. Reservoir and valve are schematic symbols (Phase 6 defines no physical dimensions for them).
5. Straight, horizontal pipe; no elevation, no wall compliance beyond the imposed wave speed, no cavitation model (gauge pressure may go negative; Phase 6 flags this, Phase 7 does not).
6. Sensors are ideal pressure probes (no noise, no sample-and-hold). D1–D5 detection is not re-run on Phase 7 data.
7. Simulation-only; no experimental validation. Phase 6 README still contains outdated "not executed" statements; they were not edited.
