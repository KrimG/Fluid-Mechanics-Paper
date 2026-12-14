"""Visual theme for the Tkinter GUI (colours, fonts, ttk styles, small widgets).

Presentation only: nothing in this module touches simulation, detection or any numerical result.
"""
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

# ---- palette (dark engineering theme) --------------------------------------------------------
BG       = "#111b22"   # page background
SIDEBAR  = "#0b1217"
CARD     = "#182630"
CARD2    = "#213340"   # raised controls / table headers
INPUT    = "#0f1920"
BORDER   = "#2c3f4d"
FG       = "#e8eef2"
MUTED    = "#8fa3b0"
ACC      = "#4fb3bf"
ACC_HOVER = "#74cbd5"
ACC_DIM  = "#1f5560"
OK       = "#0aac23"   # status colours: always shown with a text label next to them
WARN     = "#fbb315"
DANGER   = "#dc3c3d"
PANEL    = CARD        # kept for backward compatibility with the old constants

# Categorical series colours for plots (validated for the dark surface, fixed order)
SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]

UI_FONT = "Segoe UI"
MONO_FONT = "Consolas"


def _pick(root, wanted, fallback):
    have = set(tkfont.families(root))
    for name in wanted:
        if name in have:
            return name
    return fallback


def apply_theme(root):
    """Configure every ttk style used by the application. Call once after creating the root window."""
    global UI_FONT, MONO_FONT
    UI_FONT = _pick(root, ("Segoe UI", "Inter", "SF Pro Text", "Helvetica Neue", "Noto Sans", "DejaVu Sans"), "TkDefaultFont")
    MONO_FONT = _pick(root, ("Cascadia Mono", "Consolas", "SF Mono", "Menlo", "DejaVu Sans Mono"), "TkFixedFont")
    root.configure(bg=BG)

    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=BG, foreground=FG, fieldbackground=INPUT, bordercolor=BORDER,
                lightcolor=BORDER, darkcolor=BORDER, troughcolor=INPUT, focuscolor=BG,
                selectbackground=ACC_DIM, selectforeground=FG, font=(UI_FONT, 10))

    s.configure("TFrame", background=BG)
    s.configure("Card.TFrame", background=CARD)
    s.configure("Side.TFrame", background=SIDEBAR)

    # labels
    s.configure("TLabel", background=BG, foreground=FG)
    s.configure("Muted.TLabel", foreground=MUTED)
    s.configure("H1.TLabel", font=(UI_FONT, 20, "bold"))
    s.configure("H2.TLabel", font=(UI_FONT, 13, "bold"))
    s.configure("Card.TLabel", background=CARD)
    s.configure("CardMuted.TLabel", background=CARD, foreground=MUTED, font=(UI_FONT, 9))
    s.configure("CardTitle.TLabel", background=CARD, foreground=MUTED, font=(UI_FONT, 9, "bold"))
    s.configure("CardValue.TLabel", background=CARD, font=(UI_FONT, 16, "bold"))
    s.configure("Status.TLabel", background=SIDEBAR, foreground=MUTED, font=(UI_FONT, 9))

    # buttons
    s.configure("TButton", background=CARD2, foreground=FG, bordercolor=BORDER, focusthickness=0,
                padding=(14, 7), relief="flat", borderwidth=1)
    s.map("TButton", background=[("disabled", CARD), ("pressed", ACC_DIM), ("active", "#2b4252")],
          foreground=[("disabled", MUTED)], bordercolor=[("active", ACC)])
    s.configure("Accent.TButton", background=ACC, foreground="#06242a", bordercolor=ACC,
                font=(UI_FONT, 10, "bold"))
    s.map("Accent.TButton", background=[("disabled", CARD2), ("pressed", ACC_DIM), ("active", ACC_HOVER)],
          foreground=[("disabled", MUTED)], bordercolor=[("active", ACC_HOVER)])
    s.configure("Danger.TButton", background=CARD2, foreground="#ff8f8d", bordercolor="#5a2c2f")
    s.map("Danger.TButton", background=[("pressed", "#4a2124"), ("active", "#3a2326")],
          bordercolor=[("active", DANGER)])

    # inputs
    s.configure("TEntry", fieldbackground=INPUT, foreground=FG, insertcolor=FG, bordercolor=BORDER,
                lightcolor=BORDER, darkcolor=BORDER, padding=6)
    s.map("TEntry", bordercolor=[("focus", ACC)], lightcolor=[("focus", ACC)], darkcolor=[("focus", ACC)])
    s.configure("TCombobox", fieldbackground=INPUT, background=CARD2, foreground=FG, arrowcolor=MUTED,
                bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, padding=5)
    s.map("TCombobox", fieldbackground=[("readonly", INPUT)], foreground=[("readonly", FG)],
          selectbackground=[("readonly", INPUT)], selectforeground=[("readonly", FG)],
          bordercolor=[("focus", ACC)], arrowcolor=[("active", ACC)])
    root.option_add("*TCombobox*Listbox.background", INPUT)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", ACC_DIM)
    root.option_add("*TCombobox*Listbox.selectForeground", FG)
    root.option_add("*TCombobox*Listbox.font", (UI_FONT, 10))
    root.option_add("*TCombobox*Listbox.borderWidth", 0)
    s.configure("TCheckbutton", background=BG, foreground=FG, indicatorbackground=INPUT, indicatorcolor=INPUT,
                upperbordercolor=BORDER, lowerbordercolor=BORDER, padding=(2, 4))
    s.map("TCheckbutton", background=[("active", BG)], indicatorcolor=[("selected", ACC), ("!selected", INPUT)],
          foreground=[("active", ACC_HOVER)])

    s.configure("TLabelframe", background=BG, bordercolor=BORDER, relief="solid", borderwidth=1)
    s.configure("TLabelframe.Label", background=BG, foreground=ACC, font=(UI_FONT, 10, "bold"))
    s.configure("TSeparator", background=BORDER)

    s.configure("Horizontal.TProgressbar", troughcolor=INPUT, background=ACC, bordercolor=INPUT,
                lightcolor=ACC, darkcolor=ACC, thickness=6)

    for orient in ("Vertical", "Horizontal"):
        s.configure(f"{orient}.TScrollbar", background=CARD2, troughcolor=BG, bordercolor=BG,
                    lightcolor=CARD2, darkcolor=CARD2, arrowcolor=MUTED, gripcount=0, arrowsize=13)
        s.map(f"{orient}.TScrollbar", background=[("active", ACC_DIM)])

    s.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=FG, rowheight=26,
                bordercolor=BORDER, borderwidth=0, font=(UI_FONT, 10))
    s.map("Treeview", background=[("selected", ACC_DIM)], foreground=[("selected", FG)])
    s.configure("Treeview.Heading", background=CARD2, foreground=FG, relief="flat", padding=(8, 6),
                font=(UI_FONT, 9, "bold"), bordercolor=CARD2)
    s.map("Treeview.Heading", background=[("active", "#2b4252")])
    return s


# ---- small helpers ---------------------------------------------------------------------------
def style_text(widget):
    """Dark, monospace Text widget used for logs and plain-text file viewing."""
    widget.configure(bg=INPUT, fg=FG, insertbackground=FG, selectbackground=ACC_DIM, selectforeground=FG,
                     relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER,
                     highlightcolor=ACC, padx=10, pady=8, font=(MONO_FONT, 10), wrap="word")
    return widget


def card(parent, padding=(16, 12)):
    """Bordered surface. Returns the outer frame; put children in `.body`."""
    outer = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1, bd=0)
    outer.body = ttk.Frame(outer, style="Card.TFrame", padding=padding)
    outer.body.pack(fill="both", expand=True)
    return outer


def dot(parent, color, bg=CARD, size=10):
    c = tk.Canvas(parent, width=size, height=size, bg=bg, highlightthickness=0, bd=0)
    c.create_oval(1, 1, size - 1, size - 1, fill=color, outline=color)
    return c


class NavButton(tk.Frame):
    """Sidebar entry with hover state and an accent bar when active."""

    def __init__(self, parent, text, command):
        super().__init__(parent, bg=SIDEBAR, cursor="hand2")
        self.bar = tk.Frame(self, width=3, bg=SIDEBAR)
        self.bar.pack(side="left", fill="y")
        self.lbl = tk.Label(self, text=text, bg=SIDEBAR, fg=MUTED, anchor="w", padx=14, pady=8,
                            font=(UI_FONT, 10))
        self.lbl.pack(side="left", fill="x", expand=True)
        self.active = False
        for w in (self, self.lbl, self.bar):
            w.bind("<Button-1>", lambda e: command())
            w.bind("<Enter>", lambda e: self._paint(True))
            w.bind("<Leave>", lambda e: self._paint(False))

    def _paint(self, hover=False):
        if self.active:
            bg, fg, bar = CARD, FG, ACC
        elif hover:
            bg, fg, bar = "#14212a", FG, SIDEBAR
        else:
            bg, fg, bar = SIDEBAR, MUTED, SIDEBAR
        self.configure(bg=bg); self.lbl.configure(bg=bg, fg=fg); self.bar.configure(bg=bar)

    def set_active(self, flag):
        self.active = flag
        self._paint(False)


# ---- matplotlib ------------------------------------------------------------------------------
def style_axes(fig, ax):
    """Dark figure/axes styling; leaves the plotted data untouched."""
    fig.set_facecolor(BG)
    ax.set_facecolor(CARD)
    ax.set_prop_cycle(color=SERIES)
    for sp in ax.spines.values():
        sp.set_color(BORDER)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.xaxis.label.set_color(FG); ax.yaxis.label.set_color(FG)
    ax.grid(True, color=BORDER, alpha=.6, lw=.6)
    ax.set_axisbelow(True)


def style_legend(ax):
    leg = ax.get_legend()
    if leg:
        leg.get_frame().set_facecolor(CARD2); leg.get_frame().set_edgecolor(BORDER)
        for t in leg.get_texts():
            t.set_color(FG)


def style_toolbar(toolbar):
    """Dark matplotlib navigation toolbar (icons are recoloured for the dark background)."""
    def cfg(widget, **opts):
        for k, v in opts.items():          # tolerate options a given widget class does not have
            try:
                widget.configure(**{k: v})
            except tk.TclError:
                pass
    cfg(toolbar, bg=BG)
    for child in toolbar.winfo_children():
        cfg(child, bg=BG, fg=FG, activebackground=CARD2, activeforeground=FG, selectcolor=CARD2,
            bd=0, highlightthickness=0, relief="flat", overrelief="flat")
        if isinstance(child, tk.Frame) and not isinstance(child, (tk.Button, tk.Checkbutton)):
            cfg(child, bg=BORDER)          # thin separators
        if isinstance(child, tk.Label):
            cfg(child, fg=MUTED)
    recolor = getattr(toolbar, "_set_image_for_button", None)
    if recolor:
        for btn in getattr(toolbar, "_buttons", {}).values():
            try:
                recolor(btn)               # re-render the icons now that the button colours are dark
            except Exception:
                pass
