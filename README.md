<div align="center">

# 🌊 PIPEFLOW SIM
### Transient Pipeline Flow & Leak Detection Simulation

**A multi-phase computational fluid mechanics project**  
Modeling pressure transients, pipeline leakage, and leak localization using the Method of Characteristics (MOC).

<br>

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![MATLAB](https://img.shields.io/badge/MATLAB-Integration-orange?style=for-the-badge&logo=mathworks&logoColor=white)
![GUI](https://img.shields.io/badge/Interface-Tkinter-2C3E50?style=for-the-badge)
![Status](https://img.shields.io/badge/Project-Academic%20Simulation-0A7B83?style=for-the-badge)

[🚀 Quick Start](#-quick-start) · [🖥️ Desktop GUI](#️-desktop-gui) · [🐍 Python Solver](#-run-the-python-solver) · [🧰 MATLAB--simulink--simscape](#-matlab--simulink--simscape) · [📁 Project Structure](#-project-structure)

</div>

---

## 📌 About the Project

PIPEFLOW SIM is an academic simulation project for studying unsteady flow in a pressurized pipeline. It models transient changes in hydraulic head and flow rate, including pressure-wave behavior caused by valve operation and the effects of a pipeline leak.

The core numerical solver uses the **Method of Characteristics (MOC)** to solve the one-dimensional transient-flow equations. Additional project phases provide leak-detection workflows, sensor simulations, result visualization, and integrations with MATLAB, Simulink, and Simscape.

### What can it do?

- Simulate transient pressure-head and flow-rate behavior in a pipeline.
- Model a leak using an orifice-based discharge relationship.
- Examine pressure-wave propagation and leak-reflection behavior.
- Estimate leak location from pressure-wave arrival information.
- Run numerical checks and save results as CSV and JSON files.
- Explore workflows and results through a Tkinter desktop interface.
- Access MATLAB, Simulink, and Simscape project components where the required software is installed.

> [!IMPORTANT]
> **Scientific scope:** the hydraulic parameters currently used by the core Python example are numerical test-case placeholders, not field measurements. Simulation and software-verification results must not be presented as experimental validation.

---

## 🚀 Quick Start

### Option A — Windows (recommended)

1. Download or clone this repository.
2. Make sure **Python 3.10 or newer** is installed.
3. Open the extracted project folder.
4. Double-click **`Run_GUI.bat`**.
5. On the first launch, the script creates a local `.venv` environment and installs the Python dependencies. An internet connection is required for this initial installation.
6. The Tkinter application opens when setup is complete.

```text
Fluid-Mechanics-Paper/
├── Run_GUI.bat
├── Phase5_GUI/
├── pipeflow_sim/
└── ...
```

Keep the command window open while using the application. It may display useful error messages if something goes wrong.

### Option B — Run on macOS / Linux

Open a terminal in the repository's root directory:

```bash
python3 -m venv .venv
```

Activate the environment:

```bash
# macOS / Linux
source .venv/bin/activate
```

Install the dependencies:

```bash
python -m pip install -r pipeflow_sim/requirements.txt
```

Launch the desktop application:

```bash
python Phase5_GUI/app.py
```

**Note:** Tkinter must be available in your Python installation. On some Linux distributions, it is provided by a separate system package.

---

## 🖥️ Desktop GUI

The unified desktop application is the easiest way to explore the project's available workflows.

### Launch

From the repository root:

```bash
python Phase5_GUI/app.py
```

On Windows, you can instead use `Run_GUI.bat`.

### Main sections

| Section | Purpose |
|---|---|
| **Dashboard** | Project overview and workflow entry point. |
| **Run** | Select and execute an available workflow, configure supported options, inspect logs, and cancel a run. |
| **Charts** | Open and inspect CSV-based plots and results. |
| **Sensors** | Access the sensor simulation workflow and its outputs. |
| **Leak Results** | Browse leak-detection results. Phase 4 and D5 results are kept separate. |
| **Files** | Browse generated CSV, PNG, JSON, text, and report files. |
| **GNUplot** | Browse saved plots and regenerate supported plots when GNUplot is installed. |
| **MATLAB** | Browse Phase 6 outputs and invoke the documented MATLAB batch workflow. |
| **Simulink** | Access model-building/running and comparison actions. |
| **Simscape 3D** | Browse Phase 7 figures and test records, and invoke its MATLAB test workflow. |
| **Comparisons** | Browse available comparison tables from the project's different implementations. |

### Important workspace behavior

The GUI runs Python workflows in **`gui_workspace/`**, which is a working copy of `pipeflow_sim/`. This is intended to keep the original shipped project results unchanged.

To reset the GUI workspace to the repository's shipped baseline:

1. Close the GUI.
2. Delete the `gui_workspace/` folder.
3. Launch the GUI again.

The application recreates the workspace when needed.

For detailed integration notes and external-tool requirements, see [`Phase5_GUI/PHASE8_INTEGRATION.md`](Phase5_GUI/PHASE8_INTEGRATION.md).

---

## 🐍 Run the Python Solver

The core MOC solver can also be run without opening the GUI.

### 1. Open the solver directory

```bash
cd pipeflow_sim
```

### 2. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Run the simulation and validation checks

```bash
python main.py
```

This runs the default numerical case, writes result files to `pipeflow_sim/output/`, executes the available validation tests, and attempts to generate diagnostic plots.

Useful alternatives:

```bash
# Run the solver and tests, but skip plotting
python main.py --no-plots

# Run the solver and write CSV/JSON output, but skip validation tests
python main.py --skip-tests

# Choose a different output directory
python main.py --outdir my_results
```

The program exits with status code `1` if a validation test is marked `FAIL`.

### What the solver calculates

The solver stores time-dependent hydraulic quantities, including:

- Hydraulic head, `H`
- Flow entering and leaving each node, `Qa` and `Qb`
- Leak discharge, `Q_leak`
- Valve opening history, `tau`
- Pressure and downstream velocity quantities exposed by the solver result

The grid uses nodes from the reservoir (`i = 0`) to the valve (`i = N`). The leak is represented at its configured grid node.

### Core numerical method

The implementation uses a Courant number of 1:

\[
\Delta x = \frac{L}{N},
\qquad
\Delta t = \frac{\Delta x}{a}
\]

The MOC solver advances the transient solution using the positive- and negative-characteristic relations, together with reservoir, valve, and leak-node boundary conditions.

For the detailed equations, indexing convention, assumptions, and model limitations, see [`pipeflow_sim/README.md`](pipeflow_sim/README.md).

---

## 🧰 MATLAB / Simulink / Simscape

These components are separate project phases and require the corresponding MathWorks software.

### Phase 6 — MATLAB & Simulink

Open MATLAB and run:

```matlab
cd Phase6_MATLAB

res = main();
results = run_all_tests();

build_pipeflow_simulink();
T = compare_matlab_simulink();
```

The commands are intended to run the MATLAB solver and tests, build the Simulink model, and compare the MATLAB and Simulink implementations.

**Read the Phase 6 status before interpreting results:** the repository documentation identifies the MATLAB implementation and Simulink builder as written but not yet executed in the original authoring environment. The acceptance gate therefore remains open until these commands are successfully run and their outputs are checked on a MATLAB installation.

Detailed instructions: [`Phase6_MATLAB/README.md`](Phase6_MATLAB/README.md).

### Phase 7 — Simscape

The documented test entry point is:

```matlab
cd Phase7_Simscape/tests
T = run_phase7_tests();
```

This workflow is intended to build the Simscape library, execute the scenarios and tests, and write outputs to `Phase7_Simscape/output/`.

**Important:** the Phase 7 README labels the first delivery as untested. Treat its results as unverified until the test suite has actually been executed successfully in MATLAB with Simulink and Simscape installed.

Detailed instructions: [`Phase7_Simscape/README.md`](Phase7_Simscape/README.md).

### Optional external tools

| Tool | Used for | Requirement |
|---|---|---|
| GNUplot | Regenerating supported plots | GNUplot 5.4+ available on `PATH` |
| MATLAB | Phase 6 and Phase 7 workflows | MATLAB available on `PATH` for GUI batch actions |
| Simulink | Model building and simulation | MATLAB with Simulink |
| Simscape | Physical-network model | MATLAB with Simulink and Simscape |

The GUI can browse already-saved results without MATLAB or GNUplot. Those external programs are needed when you want to regenerate or execute their corresponding workflows.

---

## 📁 Project Structure

```text
Fluid-Mechanics-Paper/
│
├── Run_GUI.bat                 # Windows setup and GUI launcher
├── README.md                   # This guide
│
├── Phase5_GUI/                 # Tkinter desktop application
│   ├── app.py
│   ├── backend.py
│   ├── theme.py
│   └── PHASE8_INTEGRATION.md
│
├── pipeflow_sim/               # Python MOC solver and workflows
│   ├── main.py
│   ├── requirements.txt
│   ├── core/                   # Hydraulic model, MOC solver, validation, I/O
│   ├── sensors/                # Sensor simulation components
│   ├── visualization/          # Detection and visualization workflows
│   ├── tools/                  # Plotting utilities
│   └── output/                 # Generated solver results
│
├── Phase6_MATLAB/              # MATLAB and Simulink implementation
│
├── Phase7_Simscape/            # Simscape model and test workflows
│
└── gui_workspace/              # GUI working copy; recreated when needed
```

The repository also contains saved outputs, comparison data, and checksum files. The structure above highlights the main entry points rather than listing every file.

---

## 🧪 Testing & Verification

### Python solver

From `pipeflow_sim/`:

```bash
python main.py
```

The run includes the validation routines in `core/validation.py` unless `--skip-tests` is supplied.

### GUI workflows

From the repository root:

```bash
python Phase5_GUI/test_gui.py
```

This test runs the available GUI backend workflows and may take several minutes.

### Phase 8 integration checks

```bash
python Phase5_GUI/test_phase8_integration.py
```

These checks cover integration paths, shipped result assets, and asynchronous external-process handling. They do **not** prove that MATLAB, Simulink, Simscape, or GNUplot has executed successfully on your computer.

### Interpreting verification correctly

- A passing numerical test demonstrates that a specified computational check met its criterion.
- Agreement between two implementations of the same equations is software cross-checking, not experimental validation.
- A saved plot or result file does not prove that the corresponding external software was executed during your current run.
- The Simscape 3D visualization is a 1D hydraulic result displayed on pipe geometry; it is not spatially resolved 3D CFD.

---

## 🛠️ Troubleshooting

| Problem | What to try |
|---|---|
| `No module named tkinter` | Install/reinstall Python with Tcl/Tk support enabled. |
| Missing Python package | Activate the project's environment and run `python -m pip install -r pipeflow_sim/requirements.txt` from the repository root. |
| `Run_GUI.bat` cannot create `.venv` | Check that Python is installed and available through the Windows Python launcher (`py`) or `python`. |
| GUI does not open | Launch it from a terminal with `python Phase5_GUI/app.py` and read the error output. |
| MATLAB action reports missing executable | Install MATLAB and make `matlab` available on your system `PATH`. |
| GNUplot action reports missing executable | Install GNUplot 5.4+ and make `gnuplot` available on your system `PATH`. |
| GUI results appear inconsistent with the shipped baseline | Close the GUI, delete `gui_workspace/`, and rerun the workflow from a clean workspace. |

If an issue persists, include the full terminal error message and the command you used.

---

## ⚠️ Model Assumptions & Limitations

The current core Python case is a numerical study, not a calibrated field installation.

Documented limitations include:

- Several hydraulic inputs (including friction factor, initial velocity, leak coefficient, and vapor-pressure reference) are placeholders.
- The core solver uses quasi-steady friction with a fixed friction factor.
- Cavitation is flagged through head checks; a full cavitation model is not implemented.
- Some empirical correlations and parameter-selection criteria remain unverified.
- Numerical verification does not replace comparison with laboratory or field measurements.

These limitations should be retained when using the simulation results in reports, presentations, or academic conclusions.

---

## 📚 Documentation

| Document | Description |
|---|---|
| [`pipeflow_sim/README.md`](pipeflow_sim/README.md) | MOC solver, equations, indexing, and numerical assumptions |
| [`Phase5_GUI/README.md`](Phase5_GUI/README.md) | Tkinter GUI usage |
| [`Phase5_GUI/PHASE8_INTEGRATION.md`](Phase5_GUI/PHASE8_INTEGRATION.md) | Unified GUI integration and external tools |
| [`Phase6_MATLAB/README.md`](Phase6_MATLAB/README.md) | MATLAB and Simulink instructions and status |
| [`Phase7_Simscape/README.md`](Phase7_Simscape/README.md) | Simscape installation and test instructions |

---

<div align="center">

### Built for computational fluid mechanics

*Transient flow · Pressure-wave analysis · Pipeline leak detection*

</div>
