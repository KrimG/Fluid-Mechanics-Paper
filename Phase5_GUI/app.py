import json, os, subprocess, sys, tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import backend as be

import theme as T
from theme import BG, PANEL, FG, ACC
NAV_GROUPS = (("PYTHON", ("Dashboard", "Run", "Charts", "Sensors", "Leak results")),
              ("EXTERNAL ENGINES", ("GNUplot", "MATLAB", "Simulink", "Simscape 3D")),
              ("RESULTS", ("Comparisons", "Files")))
D5_NOTE = ("D5 echo localization: simulation only, not experimentally validated. It needs a healthy reference "
           "record, is sensitive to reference mismatch, and did not fully pass the noise-free position "
           "criterion at 850 m. Phase 4 is a separate model-based method.")

def open_os(path):
    try:
        if os.name == "nt": os.startfile(path)
        else: subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])
    except OSError as e:
        messagebox.showerror("Cannot open", str(e))

def table(parent, df, rows=8):
    for w in parent.winfo_children(): w.destroy()
    t = ttk.Treeview(parent, columns=[str(c) for c in df.columns], show="headings", height=rows)
    for c in t["columns"]:
        t.heading(c, text=c); t.column(c, width=130, stretch=False)
    t.tag_configure("odd", background="#1c2c37")
    for i, row in enumerate(df.head(500).itertuples(index=False)):
        t.insert("", "end", values=list(row), tags=("odd",) if i % 2 else ())
    for orient, cmd, opt, side in (("vertical", t.yview, "yscrollcommand", "right"), ("horizontal", t.xview, "xscrollcommand", "bottom")):
        s = ttk.Scrollbar(parent, orient=orient, command=cmd); t[opt] = s.set
        s.pack(side=side, fill="y" if side == "right" else "x")
    t.pack(fill="both", expand=True)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Pipe-flow simulation and leak detection"); self.geometry("1180x760"); self.minsize(980, 640)
        T.apply_theme(self)
        self.runner, self.last = be.Runner(), "No run in this session"
        side = tk.Frame(self, bg=T.SIDEBAR, width=210); side.pack(side="left", fill="y"); side.pack_propagate(False)
        tk.Label(side, text="PIPEFLOW SIM", bg=T.SIDEBAR, fg=ACC, anchor="w", padx=18,
                 font=(T.UI_FONT, 13, "bold")).pack(fill="x", pady=(18, 0))
        tk.Label(side, text="Pipe flow & leak detection", bg=T.SIDEBAR, fg=T.MUTED, anchor="w", padx=18,
                 font=(T.UI_FONT, 9)).pack(fill="x", pady=(0, 10))
        # status bar (bottom of the window) and page area
        bar = tk.Frame(self, bg=T.SIDEBAR, height=28); bar.pack(side="bottom", fill="x")
        self.status_dot = tk.Canvas(bar, width=10, height=10, bg=T.SIDEBAR, highlightthickness=0)
        self.status_dot.pack(side="left", padx=(14, 6), pady=9)
        self.status_oval = self.status_dot.create_oval(1, 1, 9, 9, fill=T.OK, outline=T.OK)
        self.status_text = ttk.Label(bar, text="Ready", style="Status.TLabel"); self.status_text.pack(side="left")
        ttk.Label(bar, text=str(be.data_root()), style="Status.TLabel").pack(side="right", padx=14)
        self.body = ttk.Frame(self, padding=(26, 20)); self.body.pack(side="left", fill="both", expand=True)
        self.pages, self.nav = {}, {}
        for group, names in NAV_GROUPS:
            tk.Label(side, text=group, bg=T.SIDEBAR, fg="#5d7482", anchor="w", padx=18,
                     font=(T.UI_FONT, 8, "bold")).pack(fill="x", pady=(14, 4))
            for name in names:
                self.pages[name] = ttk.Frame(self.body)
                self.nav[name] = T.NavButton(side, name, lambda n=name: self.show(n)); self.nav[name].pack(fill="x")
        self.build_run()
        self.show("Dashboard"); self.after(100, self.poll)

    def label(self, p, text, size=10):
        if size >= 17: kw = dict(style="H1.TLabel")
        elif size >= 13: kw = dict(style="H2.TLabel")
        elif size <= 9: kw = dict(style="Muted.TLabel", font=(T.UI_FONT, 9))
        else: kw = dict(font=(T.UI_FONT, size))
        w = ttk.Label(p, text=text, wraplength=900, justify="left", **kw)
        w.pack(anchor="w", pady=(14, 4) if size >= 13 else 4)
        return w

    def combo(self, p, values, command, caption=None, width=80, side=None):
        host = p
        if caption:
            host = ttk.Frame(p); host.pack(side=side or "top", anchor="w", padx=(0, 12), pady=(0, 6))
            ttk.Label(host, text=caption, style="Muted.TLabel", font=(T.UI_FONT, 9)).pack(anchor="w")
        c = ttk.Combobox(host, values=values, state="readonly", width=width)
        c.pack(anchor="w", pady=3) if not caption else c.pack(anchor="w")
        c.bind("<<ComboboxSelected>>", lambda e: command(c.get()))
        return c

    def show(self, name):
        for k, b in self.nav.items(): b.set_active(k == name)
        for p in self.pages.values(): p.pack_forget()
        page = self.pages[name]
        if name != "Run":
            for w in page.winfo_children(): w.destroy()
            {"Dashboard": self.dashboard, "Charts": self.charts, "Sensors": self.sensors,
             "Leak results": self.leak, "GNUplot": self.gnuplot_page, "MATLAB": self.matlab_page,
             "Simulink": self.simulink_page, "Simscape 3D": self.simscape_page,
             "Comparisons": self.comparisons_page, "Files": self.browser}[name](page)
        page.pack(fill="both", expand=True)

    def dashboard(self, p):
        self.label(p, "Pipe-flow simulation and leak detection", 18)
        self.label(p, "Python, GNUplot, MATLAB, Simulink and Simscape results in one place.", 9)
        engines = be.engine_status()
        busy = self.runner.busy
        row = ttk.Frame(p); row.pack(fill="x", pady=(14, 8))
        tiles = (("STATUS", "Running" if busy else "Ready", T.WARN if busy else T.OK),
                 ("LAST RUN", self.last, None),
                 ("CSV FILES", str(len(be.files(".csv"))), None),
                 ("PLOTS", str(len(be.files(".png"))), None))
        for i, (title, value, color) in enumerate(tiles):
            c = T.card(row); c.grid(row=0, column=i, sticky="nsew", padx=(0, 10 if i < 3 else 0))
            row.columnconfigure(i, weight=3 if title == "LAST RUN" else 1, uniform="t" if title != "LAST RUN" else "")
            ttk.Label(c.body, text=title, style="CardTitle.TLabel").pack(anchor="w")
            line = ttk.Frame(c.body, style="Card.TFrame"); line.pack(anchor="w", pady=(4, 0), fill="x")
            if color: T.dot(line, color).pack(side="left", padx=(0, 8))
            ttk.Label(line, text=value, style="CardValue.TLabel" if title != "LAST RUN" else "Card.TLabel",
                      wraplength=300 if title == "LAST RUN" else 0, justify="left").pack(side="left")
        c = T.card(p); c.pack(fill="x", pady=8)
        ttk.Label(c.body, text="RESULTS SHOWN FROM", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(c.body, text=str(be.data_root()), style="Card.TLabel", wraplength=900).pack(anchor="w", pady=(4, 10))
        ttk.Label(c.body, text="PYTHON WORKFLOWS", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(c.body, text="  ·  ".join(be.WORKFLOWS), style="Card.TLabel", wraplength=900, justify="left").pack(anchor="w", pady=(4, 0))
        self.label(p, "External engines", 13)
        grid = ttk.Frame(p); grid.pack(fill="x")
        for i, (name, value) in enumerate(engines.items()):
            found = "not found" not in value.lower()
            c = T.card(grid, padding=(14, 10)); c.grid(row=i // 3, column=i % 3, sticky="nsew", padx=(0, 10), pady=(0, 10))
            grid.columnconfigure(i % 3, weight=1, uniform="e")
            head = ttk.Frame(c.body, style="Card.TFrame"); head.pack(fill="x")
            T.dot(head, T.OK if found else T.MUTED).pack(side="left", padx=(0, 8))
            ttk.Label(head, text=name, style="Card.TLabel", font=(T.UI_FONT, 11, "bold")).pack(side="left")
            ttk.Label(head, text="Available" if found else "Not found", style="CardMuted.TLabel").pack(side="right")
            ttk.Label(c.body, text=value, style="CardMuted.TLabel", wraplength=250, justify="left").pack(anchor="w", pady=(6, 0))

    def build_run(self):
        p, d = self.pages["Run"], be.sensor_defaults()
        self.label(p, "Run a workflow", 18)
        self.label(p, "Runs happen in a workspace copy; shipped results are never changed.", 9)
        self.wf = self.combo(p, list(be.WORKFLOWS), self.options, caption="Workflow", width=50)
        self.wf.master.pack_configure(pady=(14, 4))
        self.opts = ttk.Frame(p); self.opts.pack(anchor="w")
        box = ttk.LabelFrame(p, text="Sensor simulation settings", padding=(14, 10)); box.pack(anchor="w", pady=10)
        self.vars = []
        defaults = [("Positions (m)", ",".join(map(str, d["positions_m"]))), ("Noise std (Pa)", d["spec"]["noise_std_Pa"]),
                    ("Seed", d["seed"]), ("Solver reaches", 200), ("Sampling rate (Hz)", d["spec"]["fs_Hz"])]
        for i, (text, val) in enumerate(defaults):
            v = tk.StringVar(value=val); self.vars.append(v)
            ttk.Label(box, text=text).grid(row=i, column=0, sticky="w", padx=(0, 16), pady=3)
            ttk.Entry(box, textvariable=v, width=34).grid(row=i, column=1, pady=3)
        bar = ttk.Frame(p); bar.pack(anchor="w", pady=(4, 0))
        for text, cmd, sty in (("Run", self.run, "Accent.TButton"), ("Cancel", self.runner.cancel, "Danger.TButton"),
                               ("Open output folder", lambda: open_os(be.data_root()), "TButton")):
            ttk.Button(bar, text=text, command=cmd, style=sty).pack(side="left", padx=(0, 8))
        self.prog = ttk.Progressbar(p, mode="indeterminate"); self.prog.pack(fill="x", pady=(14, 6))
        self.state_lbl = ttk.Label(p, text="Idle", style="Muted.TLabel"); self.state_lbl.pack(anchor="w")
        self.log = T.style_text(tk.Text(p, height=12)); self.log.pack(fill="both", expand=True, pady=(6, 0))
        self.wf.current(0); self.options(self.wf.get())

    def options(self, name):
        for w in self.opts.winfo_children(): w.destroy()
        self.flags = {f: tk.BooleanVar() for f in be.WORKFLOWS[name][1]}
        for f, v in self.flags.items(): ttk.Checkbutton(self.opts, text=f.lstrip("-").replace("-", " "), variable=v).pack(side="left")

    def run(self):
        if self.runner.busy: return messagebox.showinfo("Busy", "A simulation is already running.")
        name, extra = self.wf.get(), []
        if name == "Sensor simulation":
            try:
                pos, noise, seed, reaches, fs = [v.get() for v in self.vars]
                cfg = be.sensor_config(pos, noise, seed)
                if int(reaches) <= 0 or float(fs) <= 0: raise ValueError("Reaches and sampling rate must be positive.")
            except ValueError as e:
                return messagebox.showerror("Invalid input", str(e))
            path = be.WORK.parent / "sensors_gui.json"; path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(cfg), encoding="utf-8")
            extra = ["--config", str(path), "--reaches", reaches, "--fs", fs]
        if not messagebox.askokcancel("Run", f"Run {name}? Its earlier workspace results will be overwritten."): return
        self.log.delete("1.0", "end")
        self.runner.start(name, [f for f, v in self.flags.items() if v.get()], extra)
        self.state_lbl["text"] = f"Running: {name}"; self.prog.start()

    def poll(self):
        for _ in range(200):
            if self.runner.q.empty(): break
            kind, text = self.runner.q.get()
            if kind == "log": self.log.insert("end", text); self.log.see("end")
            else:
                self.last = self.state_lbl["text"] = text; self.prog.stop()
        busy = self.runner.busy
        self.status_dot.itemconfigure(self.status_oval, fill=T.WARN if busy else T.OK, outline=T.WARN if busy else T.OK)
        self.status_text["text"] = f"Running: {self.state_lbl['text'].replace('Running: ', '')}" if busy else f"Ready  ·  {self.last}"
        self.after(100, self.poll)

    def plot(self, p, preset=None):
        top, holder = ttk.Frame(p), ttk.Frame(p); top.pack(fill="x"); holder.pack(fill="both", expand=True)
        state = {}
        def draw(*_):
            df, x, y = state["df"], xc.get(), yc.get()
            for w in holder.winfo_children(): w.destroy()
            fig = Figure(facecolor=BG, layout="constrained"); ax = fig.add_subplot()
            T.style_axes(fig, ax)
            for key, g in (df.groupby("sensor") if "sensor" in df else [(y, df)]):
                ax.plot(g[x], g[y], label=key, lw=1.4)
            ax.set_xlabel(x); ax.set_ylabel(y); ax.legend(); T.style_legend(ax)
            c = FigureCanvasTkAgg(fig, holder); tb = NavigationToolbar2Tk(c, holder); T.style_toolbar(tb)
            c.get_tk_widget().configure(bg=BG)
            c.get_tk_widget().pack(fill="both", expand=True); c.draw()
        def load(name):
            try: df = pd.read_csv(be.data_root() / name)
            except Exception as e: return messagebox.showerror("Cannot read CSV", str(e))
            cols = list(df.select_dtypes("number"))
            if not cols or df.empty: return messagebox.showinfo("No data", "This file has nothing numeric to plot.")
            state["df"] = df; xc["values"] = yc["values"] = cols
            xc.set(cols[0]); yc.set("measured_Pa" if "measured_Pa" in cols else cols[-1]); draw()
        names = be.files(".csv")
        fc = self.combo(top, names, load, caption="CSV file", width=48, side="left")
        xc = self.combo(top, [], draw, caption="X axis", width=18, side="left")
        yc = self.combo(top, [], draw, caption="Y axis", width=18, side="left")
        if preset in names: fc.set(preset); load(preset)
        elif not names: self.label(p, "No CSV results yet. Run a simulation first.")

    def charts(self, p):
        self.label(p, "Charts", 18)
        self.label(p, "Plot any numeric columns from a result CSV.", 9)
        self.plot(p)

    def sensors(self, p):
        src = "output_sensors/sensor_observable.csv"; path = be.data_root() / src
        self.label(p, "Sensors", 18)
        if not path.exists(): return self.label(p, "No sensor data yet. Run Sensor simulation.")
        df = pd.read_csv(path)
        self.label(p, "Sensors in this data: " + ",  ".join(f"{r.sensor} at {r.x_m} m" for r in df[["sensor", "x_m"]].drop_duplicates().itertuples()), 9)
        t = ttk.Frame(p, height=180); t.pack(fill="x", pady=(6, 8)); table(t, df, rows=5)
        self.plot(p, src)

    def leak(self, p):
        path = be.data_root() / "output_phase4/leak_localization_results.csv"
        self.label(p, "Leak results", 18)
        self.label(p, "Phase 4 localization", 14)
        if path.exists():
            r = pd.read_csv(path).iloc[0]
            self.label(p, f"Status: {r.status}    Detected: {r.detected}\nEstimated position: {r.x_hat_m} m    95% interval: {r.ci_95} m\n"
                          f"Equivalent diameter: {r.d_hat_mm_at_Cd:.2f} mm (assumes Cd)    Detection statistic: {r.Lambda:.1f} (threshold {r.threshold:.2f})")
            self.label(p, "Reference position and error are listed in the Phase 4 validation CSV (Files page), for the supplied record only.")
        else: self.label(p, "No Phase 4 result yet. Run Phase 4 localization.")
        self.label(p, "D5 echo localization", 14)
        note = T.card(p); note.pack(fill="x", pady=4)
        ttk.Label(note.body, text="⚠  " + D5_NOTE, style="Card.TLabel", wraplength=860, justify="left").pack(anchor="w")
        box = ttk.Frame(p); names = [n for n in be.files(".csv") if "d5" in n or "phase4" in n]
        self.combo(p, names, lambda n: table(box, pd.read_csv(be.data_root() / n))); box.pack(fill="both", expand=True)

    def browser(self, p):
        names = be.files(".csv", ".json", ".txt", ".md", ".png")
        view = ttk.Frame(p)  # keep creation order: view first, file chooser second (test_gui.py relies on it)
        def pick(n):
            for w in view.winfo_children(): w.destroy()
            path = be.data_root() / n
            try:
                if n.endswith(".csv"): table(view, pd.read_csv(path))
                elif n.endswith(".png"):
                    from matplotlib.image import imread
                    fig = Figure(facecolor=BG); ax = fig.add_axes([0, 0, 1, 1]); ax.imshow(imread(path)); ax.axis("off")
                    FigureCanvasTkAgg(fig, view).get_tk_widget().pack(fill="both", expand=True)
                else:
                    t = T.style_text(tk.Text(view)); t.insert("1.0", path.read_text(encoding="utf-8", errors="replace")); t.pack(fill="both", expand=True)
            except Exception as e: messagebox.showerror("Cannot show file", str(e))
        c = self.combo(p, names, pick)
        head = self.label(p, "Files", 18); head.pack_configure(before=c)
        c.pack_configure(pady=(10, 6))
        ttk.Button(p, text="Open with default application", command=lambda: c.get() and open_os(be.data_root() / c.get())).pack(anchor="w", pady=(0, 8))
        view.pack(fill="both", expand=True)


    def external_run(self, label, command, cwd):
        if self.runner.busy:
            return messagebox.showinfo("Busy", "Another process is already running.")
        if not messagebox.askokcancel("Run external engine", f"Start {label}?\n\nThis may update that phase's output folder."):
            return
        self.log.delete("1.0", "end")
        self.runner.start_command(label, command, cwd)
        self.state_lbl["text"] = f"Running: {label}"
        self.prog.start()
        self.show("Run")

    def matlab_command(self, expression):
        exe = be.executable("matlab")
        return [exe, "-batch", expression] if exe else None

    def launch_matlab(self, label, expression, cwd):
        cmd = self.matlab_command(expression)
        if not cmd:
            messagebox.showwarning("MATLAB not found", "Install MATLAB and add matlab.exe to PATH. Existing outputs remain viewable.")
            return
        self.external_run(label, cmd, cwd)

    def show_image(self, parent, path, max_height=430):
        try:
            from matplotlib.image import imread
            fig = Figure(figsize=(9, 4.8), facecolor=BG)
            ax = fig.add_subplot(111)
            ax.imshow(imread(path)); ax.axis("off")
            fig.tight_layout()
            canvas = FigureCanvasTkAgg(fig, parent)
            parent._phase8_canvas = canvas
            canvas.get_tk_widget().pack(fill="both", expand=True)
            canvas.draw()
        except Exception as e:
            self.label(parent, f"Could not display {path.name}: {e}")

    def artifact_list(self, parent, base, suffixes=(".csv", ".png", ".pdf", ".mat")):
        base = Path(base)
        if not base.exists():
            self.label(parent, f"Folder not found: {base}")
            return
        files = sorted(x for x in base.rglob("*") if x.is_file() and x.suffix.lower() in suffixes)
        self.label(parent, f"{len(files)} result files in {base}")
        if not files:
            return
        choices = [str(x.relative_to(base)) for x in files]
        selected = tk.StringVar(value=choices[0])
        c = ttk.Combobox(parent, textvariable=selected, values=choices, state="readonly", width=90)
        c.pack(anchor="w", pady=4)
        view = ttk.Frame(parent); view.pack(fill="both", expand=True)
        def load(_=None):
            for w in view.winfo_children(): w.destroy()
            path = base / selected.get()
            try:
                if path.suffix.lower() == ".csv":
                    table(view, pd.read_csv(path))
                elif path.suffix.lower() == ".png":
                    self.show_image(view, path)
                else:
                    ttk.Label(view, text=f"{path.name} — open with the default application to inspect.").pack(anchor="w")
                    ttk.Button(view, text="Open file", command=lambda: open_os(path)).pack(anchor="w")
            except Exception as e:
                self.label(view, f"Cannot load {path.name}: {e}")
        c.bind("<<ComboboxSelected>>", load)
        load()

    def gnuplot_page(self, p):
        self.label(p, "GNUplot — scientific plots from the existing Phase 2/3 CSV data", 15)
        self.label(p, "P1–P4 use the Phase 2 scenario; P5 uses the Phase 3 sensor scenario. The GUI displays saved plots even when GNUplot is not installed.")
        status = be.executable("gnuplot")
        self.label(p, f"GNUplot executable: {status or 'Not found on PATH'}")
        bar = ttk.Frame(p); bar.pack(anchor="w", pady=4)
        ttk.Button(bar, style="Accent.TButton", text="Regenerate plots (GNUplot)", command=lambda: self.external_run(
            "GNUplot visualization",
            [sys.executable, "run_visualization.py", "--project-root", str(be.SIM), "--formats", "png"],
            be.GNUPLOT_DIR)).pack(side="left", padx=3)
        ttk.Button(bar, text="Open GNUplot output folder", command=lambda: open_os(be.GNUPLOT_DIR / "output")).pack(side="left", padx=3)
        self.artifact_list(p, be.GNUPLOT_DIR / "output" / "png", (".png",))

    def matlab_page(self, p):
        self.label(p, "MATLAB — Phase 6 numerical implementation and validation outputs", 15)
        self.label(p, f"MATLAB: {be.executable('matlab') or 'Not found on PATH'}")
        self.label(p, "The MATLAB implementation is a software implementation of the same simulation model, not experimental validation.")
        bar = ttk.Frame(p); bar.pack(anchor="w", pady=4)
        expr = f"cd('{be.MATLAB_DIR.as_posix()}'); main('tests',true,'plots',true); run_all_tests();"
        ttk.Button(bar, style="Accent.TButton", text="Run MATLAB + tests", command=lambda: self.launch_matlab("MATLAB Phase 6", expr, be.MATLAB_DIR)).pack(side="left", padx=3)
        ttk.Button(bar, text="Open Phase 6 folder", command=lambda: open_os(be.MATLAB_DIR)).pack(side="left", padx=3)
        self.artifact_list(p, be.MATLAB_DIR / "output")

    def simulink_page(self, p):
        self.label(p, "Simulink — Phase 6 dynamic model", 15)
        self.label(p, "Build/run the existing pipeflow_simulink model and compare its outputs with the MATLAB MOC solver. No hydraulic equations are replaced by the GUI.")
        self.label(p, f"MATLAB executable: {be.executable('matlab') or 'Not found on PATH'}")
        bar = ttk.Frame(p); bar.pack(anchor="w", pady=4)
        expr = (f"cd('{be.MATLAB_DIR.as_posix()}'); addpath(genpath(pwd)); "
                "run_pipeflow_simulink([],true); compare_matlab_simulink();")
        ttk.Button(bar, style="Accent.TButton", text="Build + run Simulink comparison", command=lambda: self.launch_matlab("Simulink build/run", expr, be.MATLAB_DIR)).pack(side="left", padx=3)
        ttk.Button(bar, text="Open Simulink model", command=lambda: open_os(be.MATLAB_DIR / "simulink" / "pipeflow_simulink.slx")).pack(side="left", padx=3)
        self.artifact_list(p, be.MATLAB_DIR / "output")

    def simscape_page(self, p):
        self.label(p, "Simscape 3D — Phase 7 geometry and saved scenario views", 15)
        self.label(p, "This is a 3D visualization of 1D hydraulic results on pipe geometry, not spatially resolved 3D CFD. Saved snapshots are available without MATLAB.")
        self.label(p, f"MATLAB + Simulink + Simscape: {'MATLAB executable found; toolbox/license check occurs in MATLAB' if be.executable('matlab') else 'MATLAB not found'}")
        bar = ttk.Frame(p); bar.pack(anchor="w", pady=4)
        expr = (f"cd('{(be.SIMSCAPE_DIR / 'tests').as_posix()}'); "
                "T=run_phase7_tests();")
        ttk.Button(bar, style="Accent.TButton", text="Run Phase 7 tests (MATLAB)", command=lambda: self.launch_matlab("Simscape Phase 7 tests", expr, be.SIMSCAPE_DIR / "tests")).pack(side="left", padx=3)
        ttk.Button(bar, text="Open Phase 7 folder", command=lambda: open_os(be.SIMSCAPE_DIR)).pack(side="left", padx=3)
        result = be.SIMSCAPE_DIR / "output" / "phase7_test_results.csv"
        if result.exists():
            self.label(p, "Latest recorded Phase 7 test statuses:")
            status_box = ttk.Frame(p); status_box.pack(fill="x", pady=4)
            try: table(status_box, pd.read_csv(result))
            except Exception as e: self.label(p, f"Could not read test status file: {e}")
        self.artifact_list(p, be.SIMSCAPE_DIR / "output" / "figures", (".png",))

    def comparisons_page(self, p):
        self.label(p, "Comparison center — saved cross-engine comparison reports", 15)
        self.label(p, "Comparisons are shown as recorded in the project outputs. D3/D4 share curves and an estimator; their agreement is not independent validation.")
        choices = [
            ("Python ↔ MATLAB", be.MATLAB_DIR / "output" / "python_vs_matlab_comparison.csv"),
            ("MATLAB ↔ Simulink", be.MATLAB_DIR / "output" / "matlab_vs_simulink.csv"),
            ("Phase 7 ↔ Phase 6", be.SIMSCAPE_DIR / "output" / "phase7_vs_phase6_comparison.csv"),
            ("Phase 7 arrival", be.SIMSCAPE_DIR / "output" / "phase7_vs_phase6_arrival.csv"),
            ("D3 sensor pairs", be.SIM / "visualization" / "phase5b_d3" / "output" / "reports" / "d3_pairs.csv"),
            ("D4 delays", be.SIM / "visualization" / "phase5b_d4" / "output" / "reports" / "d4_pairs.csv"),
        ]
        view = ttk.Frame(p); view.pack(fill="both", expand=True)
        for label, path in choices:
            row = ttk.Frame(p); row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=24).pack(side="left")
            if path.exists():
                ttk.Button(row, text="View", command=lambda q=path: self._show_csv(view, q)).pack(side="left")
            else:
                ttk.Label(row, text="Not generated / not found").pack(side="left")

    def _show_csv(self, parent, path):
        for w in parent.winfo_children(): w.destroy()
        try: table(parent, pd.read_csv(path))
        except Exception as e: self.label(parent, f"Cannot read {path}: {e}")

    def destroy(self):
        self.runner.cancel(); super().destroy()

if __name__ == "__main__":
    App().mainloop()
