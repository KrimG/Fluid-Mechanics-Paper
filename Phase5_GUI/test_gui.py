import time, backend as be, app
from tkinter import messagebox
messagebox.askokcancel = lambda *a: True
w = app.App()
for n in w.pages: w.show(n); w.update()
try: be.sensor_config("5,4", 1, 1); raise SystemExit("validation failed")
except ValueError: pass
for name in be.WORKFLOWS:
    w.wf.set(name); w.options(name); w.run()
    while w.runner.busy or not w.runner.q.empty(): w.update(); time.sleep(.05)
    w.update(); print(w.last, flush=True)
    if "completed" not in w.last: print(w.log.get("end-15l", "end"))
for n in w.pages: w.show(n); w.update()
for suffix in (".csv", ".png", ".md"):
    w.show("Files"); c = w.pages["Files"].winfo_children()[1]; c.set(be.files(suffix)[0]); c.event_generate("<<ComboboxSelected>>"); w.update()
w.destroy(); print("GUI smoke test done")
