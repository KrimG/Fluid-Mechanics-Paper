import json, os, subprocess, sys, tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import backend as be

BG, PANEL, FG, ACC = "#17232b", "#22333d", "#e6eef0", "#4fb3bf"
D5_NOTE = ("D5 echo localization: simulation only, not experimentally validated. It needs a healthy reference "
           "record, is sensitive to reference mismatch, and did not fully pass the noise-free position "
           "criterion at 850 m. Phase 4 is a separate model-based method.")

def open_os(path):
    try:
        if os.name == "nt": os.startfile(path)
        else: subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])
    except OSError as e:
        messagebox.showerror("Cannot open", str(e))

def table(parent, df):
    for w in parent.winfo_children(): w.destroy()
    t = ttk.Treeview(parent, columns=[str(c) for c in df.columns], show="headings", height=8)
    for c in t["columns"]:
        t.heading(c, text=c); t.column(c, width=130, stretch=False)
    for row in df.head(500).itertuples(index=False): t.insert("", "end", values=list(row))
    for orient, cmd, opt, side in (("vertical", t.yview, "yscrollcommand", "right"), ("horizontal", t.xview, "xscrollcommand", "bottom")):
        s = ttk.Scrollbar(parent, orient=orient, command=cmd); t[opt] = s.set
        s.pack(side=side, fill="y" if side == "right" else "x")
    t.pack(fill="both", expand=True)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Pipe-flow simulation and leak detection"); self.geometry("1100x720"); self.configure(bg=BG)
        s = ttk.Style(self); s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, fieldbackground=PANEL, font=("Segoe UI", 10))
        s.configure("TButton", background=PANEL, padding=6); s.map("TButton", background=[("active", ACC)])
        s.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG)
        s.map("TCombobox", fieldbackground=[("readonly", PANEL)])
        self.runner, self.last = be.Runner(), "No run in this session"
        side = tk.Frame(self, bg=PANEL); side.pack(side="left", fill="y")
        self.body = ttk.Frame(self, padding=12); self.body.pack(side="left", fill="both", expand=True)
        self.pages = {}
        for name in ("Dashboard", "Run", "Charts", "Sensors", "Leak results", "Files"):
            self.pages[name] = ttk.Frame(self.body)
            ttk.Button(side, text=name, width=16, command=lambda n=name: self.show(n)).pack(padx=8, pady=4)
        self.build_run()
        self.show("Dashboard"); self.after(100, self.poll)

    def label(self, p, text, size=10):
        ttk.Label(p, text=text, font=("Segoe UI", size), wraplength=850, justify="left").pack(anchor="w", pady=4)

    def combo(self, p, values, command):
        c = ttk.Combobox(p, values=values, state="readonly", width=80); c.pack(anchor="w", pady=3)
        c.bind("<<ComboboxSelected>>", lambda e: command(c.get()))
        return c

    def show(self, name):
        for p in self.pages.values(): p.pack_forget()
        page = self.pages[name]
        if name != "Run":
            for w in page.winfo_children(): w.destroy()
            {"Dashboard": self.dashboard, "Charts": self.charts, "Sensors": self.sensors,
             "Leak results": self.leak, "Files": self.browser}[name](page)
        page.pack(fill="both", expand=True)

    def dashboard(self, p):
        self.label(p, "Pipe-flow simulation and leak detection", 18)
        self.label(p, f"Status: {'running' if self.runner.busy else 'ready'}\nLast run: {self.last}\n"
                      f"Results shown from: {be.data_root()}\nModules: {', '.join(be.WORKFLOWS)}\n"
                      f"CSV files: {len(be.files('.csv'))}    Plots: {len(be.files('.png'))}")

    def build_run(self):
        p, d = self.pages["Run"], be.sensor_defaults()
        self.wf = self.combo(p, list(be.WORKFLOWS), self.options); self.opts = ttk.Frame(p); self.opts.pack(anchor="w")
        box = ttk.LabelFrame(p, text="Sensor simulation settings", padding=8); box.pack(anchor="w", pady=6)
        self.vars = []
        defaults = [("Positions (m)", ",".join(map(str, d["positions_m"]))), ("Noise std (Pa)", d["spec"]["noise_std_Pa"]),
                    ("Seed", d["seed"]), ("Solver reaches", 200), ("Sampling rate (Hz)", d["spec"]["fs_Hz"])]
        for i, (text, val) in enumerate(defaults):
            v = tk.StringVar(value=val); self.vars.append(v)
            ttk.Label(box, text=text).grid(row=i, column=0, sticky="w"); ttk.Entry(box, textvariable=v, width=30).grid(row=i, column=1)
        bar = ttk.Frame(p); bar.pack(anchor="w")
        for text, cmd in (("Run", self.run), ("Cancel", self.runner.cancel), ("Open output folder", lambda: open_os(be.data_root()))):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=3)
        self.prog = ttk.Progressbar(p, mode="indeterminate"); self.prog.pack(fill="x", pady=6)
        self.state_lbl = ttk.Label(p, text="Idle"); self.state_lbl.pack(anchor="w")
        self.log = tk.Text(p, bg=PANEL, fg=FG, height=12); self.log.pack(fill="both", expand=True)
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
        self.after(100, self.poll)

    def plot(self, p, preset=None):
        top, holder = ttk.Frame(p), ttk.Frame(p); top.pack(fill="x"); holder.pack(fill="both", expand=True)
        state = {}
        def draw(*_):
            df, x, y = state["df"], xc.get(), yc.get()
            for w in holder.winfo_children(): w.destroy()
            fig = Figure(facecolor=BG); ax = fig.add_subplot()
            for key, g in (df.groupby("sensor") if "sensor" in df else [(y, df)]):
                ax.plot(g[x], g[y], label=key, lw=1)
            ax.set_xlabel(x); ax.set_ylabel(y); ax.legend(); ax.grid(alpha=.3)
            ax.set_facecolor("white")
            for a in (ax.xaxis, ax.yaxis): a.label.set_color(FG); a.set_tick_params(colors=FG)
            c = FigureCanvasTkAgg(fig, holder); NavigationToolbar2Tk(c, holder)
            c.get_tk_widget().pack(fill="both", expand=True); c.draw()
        def load(name):
            try: df = pd.read_csv(be.data_root() / name)
            except Exception as e: return messagebox.showerror("Cannot read CSV", str(e))
            cols = list(df.select_dtypes("number"))
            if not cols or df.empty: return messagebox.showinfo("No data", "This file has nothing numeric to plot.")
            state["df"] = df; xc["values"] = yc["values"] = cols
            xc.set(cols[0]); yc.set("measured_Pa" if "measured_Pa" in cols else cols[-1]); draw()
        names = be.files(".csv")
        fc = self.combo(top, names, load); xc = self.combo(top, [], draw); yc = self.combo(top, [], draw)
        if preset in names: fc.set(preset); load(preset)
        elif not names: self.label(p, "No CSV results yet. Run a simulation first.")

    def charts(self, p):
        self.plot(p)

    def sensors(self, p):
        src = "output_sensors/sensor_observable.csv"; path = be.data_root() / src
        if not path.exists(): return self.label(p, "No sensor data yet. Run Sensor simulation.")
        df = pd.read_csv(path)
        self.label(p, "Sensors in this data: " + ",  ".join(f"{r.sensor} at {r.x_m} m" for r in df[["sensor", "x_m"]].drop_duplicates().itertuples()))
        t = ttk.Frame(p, height=180); t.pack(fill="x"); table(t, df)
        self.plot(p, src)

    def leak(self, p):
        path = be.data_root() / "output_phase4/leak_localization_results.csv"
        self.label(p, "Phase 4 localization", 14)
        if path.exists():
            r = pd.read_csv(path).iloc[0]
            self.label(p, f"Status: {r.status}    Detected: {r.detected}\nEstimated position: {r.x_hat_m} m    95% interval: {r.ci_95} m\n"
                          f"Equivalent diameter: {r.d_hat_mm_at_Cd:.2f} mm (assumes Cd)    Detection statistic: {r.Lambda:.1f} (threshold {r.threshold:.2f})")
            self.label(p, "Reference position and error are listed in the Phase 4 validation CSV (Files page), for the supplied record only.")
        else: self.label(p, "No Phase 4 result yet. Run Phase 4 localization.")
        self.label(p, "D5 echo localization", 14); self.label(p, D5_NOTE)
        box = ttk.Frame(p); names = [n for n in be.files(".csv") if "d5" in n or "phase4" in n]
        self.combo(p, names, lambda n: table(box, pd.read_csv(be.data_root() / n))); box.pack(fill="both", expand=True)

    def browser(self, p):
        names = be.files(".csv", ".json", ".txt", ".md", ".png")
        view = ttk.Frame(p)
        def pick(n):
            for w in view.winfo_children(): w.destroy()
            path = be.data_root() / n
            try:
                if n.endswith(".csv"): table(view, pd.read_csv(path))
                elif n.endswith(".png"):
                    from matplotlib.image import imread
                    fig = Figure(); ax = fig.add_axes([0, 0, 1, 1]); ax.imshow(imread(path)); ax.axis("off")
                    FigureCanvasTkAgg(fig, view).get_tk_widget().pack(fill="both", expand=True)
                else:
                    t = tk.Text(view, bg=PANEL, fg=FG); t.insert("1.0", path.read_text(encoding="utf-8", errors="replace")); t.pack(fill="both", expand=True)
            except Exception as e: messagebox.showerror("Cannot show file", str(e))
        c = self.combo(p, names, pick)
        ttk.Button(p, text="Open with default application", command=lambda: c.get() and open_os(be.data_root() / c.get())).pack(anchor="w")
        view.pack(fill="both", expand=True)

    def destroy(self):
        self.runner.cancel(); super().destroy()

if __name__ == "__main__":
    App().mainloop()
