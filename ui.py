"""
ui.py
=====

A simple Tkinter dashboard for the autonomous satellite tracker.

It shows a live status strip (state / satellite / az / el / range / next)
and a colour-coded scrolling log, with Start / Stop buttons. The actual
work is done by TrackingEngine (engine.py) on a background thread; this
window only displays what the engine reports.

Run:
    python ui.py

(Start the rotator first:  python fake_rotctld.py)
"""

import queue
import threading
import tkinter as tk
from tkinter import scrolledtext, ttk, messagebox
from datetime import datetime, timezone

from engine import TrackingEngine
from tracker import SatelliteTracker
from pipeline import DailyPipeline
from config import SAFETY
from utils import fmt_hms

# colour per log level
LEVEL_COLORS = {
    "info":  "#8ab4f8",
    "aos":   "#3fb950",
    "los":   "#f0a020",
    "track": "#c9d1d9",
    "hold":  "#e3b341",
    "warn":  "#f0a020",
    "error": "#ff6b6b",
}

STATE_COLORS = {
    "TRACKING": "#3fb950",
    "WAITING":  "#58a6ff",
    "HOLD":     "#e3b341",
    "IDLE":     "#8b949e",
    "ERROR":    "#ff6b6b",
    "STOPPED":  "#8b949e",
}


class GroundStationUI:
    def __init__(self, root):
        self.root = root
        self.engine = None
        self.queue = queue.Queue()
        self._tracker = None
        self._tracker_lock = threading.Lock()

        root.title("PES Ground Station — Autonomous Tracker")
        root.geometry("940x600")
        root.configure(bg="#0d1117")

        self._build_status_strip()
        self._build_controls()
        self._build_log()

        root.protocol("WM_DELETE_WINDOW", self._on_close)
        root.after(100, self._drain_queue)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_status_strip(self):
        strip = tk.Frame(self.root, bg="#161b22")
        strip.pack(fill="x", padx=10, pady=(10, 4))

        self.vars = {k: tk.StringVar(value="—")
                     for k in ("state", "target", "az", "el", "range", "next")}
        self._cells = {}

        cells = [
            ("STATE", "state"), ("SATELLITE", "target"), ("AZIMUTH", "az"),
            ("ELEVATION", "el"), ("RANGE", "range"), ("NEXT", "next"),
        ]
        for col, (label, key) in enumerate(cells):
            strip.grid_columnconfigure(col, weight=1)
            box = tk.Frame(strip, bg="#161b22")
            box.grid(row=0, column=col, sticky="nsew", padx=10, pady=8)
            tk.Label(box, text=label, fg="#6e7681", bg="#161b22",
                     font=("Segoe UI", 8, "bold")).pack(anchor="w")
            val = tk.Label(box, textvariable=self.vars[key], fg="#e6edf3",
                           bg="#161b22", font=("Consolas", 14, "bold"))
            val.pack(anchor="w")
            self._cells[key] = val

    def _build_controls(self):
        bar = tk.Frame(self.root, bg="#0d1117")
        bar.pack(fill="x", padx=10, pady=4)

        self.day_btn = tk.Button(bar, text="☀  Start Day  (Full Auto)", width=24,
                                 command=self._start_day, bg="#238636", fg="white",
                                 activebackground="#2ea043", relief="flat",
                                 font=("Segoe UI", 10, "bold"), cursor="hand2")
        self.day_btn.pack(side="left")

        self.start_btn = tk.Button(bar, text="▶  Track only", width=13,
                                   command=self._start, bg="#30363d", fg="white",
                                   activebackground="#3c444d", relief="flat",
                                   font=("Segoe UI", 10), cursor="hand2")
        self.start_btn.pack(side="left", padx=8)

        self.stop_btn = tk.Button(bar, text="■  Stop", width=14, state="disabled",
                                  command=self._stop, bg="#da3633", fg="white",
                                  activebackground="#f85149", relief="flat",
                                  font=("Segoe UI", 10, "bold"), cursor="hand2")
        self.stop_btn.pack(side="left", padx=8)

        self.sched_btn = tk.Button(bar, text="🛰  Upcoming Passes", width=20,
                                   command=self._show_schedule, bg="#1f6feb", fg="white",
                                   activebackground="#388bfd", relief="flat",
                                   font=("Segoe UI", 10, "bold"), cursor="hand2")
        self.sched_btn.pack(side="right")

    def _build_log(self):
        self.log = scrolledtext.ScrolledText(
            self.root, bg="#010409", fg="#c9d1d9", insertbackground="#c9d1d9",
            font=("Consolas", 10), relief="flat", wrap="none", height=24)
        self.log.pack(fill="both", expand=True, padx=10, pady=(4, 10))
        for level, color in LEVEL_COLORS.items():
            self.log.tag_config(level, foreground=color)
        self.log.tag_config("time", foreground="#484f58")
        self.log.configure(state="disabled")

    # ------------------------------------------------------------------
    # Engine callbacks  (run on the engine thread -> just enqueue)
    # ------------------------------------------------------------------
    def _on_log(self, level, msg):
        self.queue.put(("log", level, msg))

    def _on_status(self, status):
        self.queue.put(("status", status))

    # ------------------------------------------------------------------
    # UI thread: drain the queue and update widgets
    # ------------------------------------------------------------------
    def _drain_queue(self):
        try:
            while True:
                item = self.queue.get_nowait()
                if item[0] == "log":
                    self._append_log(item[1], item[2])
                else:
                    self._update_status(item[1])
        except queue.Empty:
            pass
        self.root.after(100, self._drain_queue)

    def _append_log(self, level, msg):
        stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"{stamp}  ", "time")
        self.log.insert("end", f"{msg}\n", level)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _update_status(self, s):
        state = s.get("state", "—")
        self.vars["state"].set(state)
        self._cells["state"].config(fg=STATE_COLORS.get(state, "#e6edf3"))

        self.vars["target"].set(s.get("target", "—"))
        self.vars["az"].set(f"{s['az']:.1f}°" if "az" in s else "—")
        self.vars["el"].set(f"{s['el']:.1f}°" if "el" in s else "—")
        self.vars["range"].set(f"{s['rng']:.0f} km" if "rng" in s else "—")

        if "next_los" in s:
            self.vars["next"].set(f"LOS {s['next_los']}")
        elif "countdown" in s:
            aos = s.get("next_aos", "")
            self.vars["next"].set(f"AOS {aos} ({s['countdown']}s)")
        else:
            self.vars["next"].set("—")

    # ------------------------------------------------------------------
    # Buttons
    # ------------------------------------------------------------------
    def _start_day(self):
        """The single daily button: refresh TLEs + sync Gpredict, then track."""
        self.day_btn.config(state="disabled")
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self._append_log("info", "──  START DAY: full daily automation  ──")
        threading.Thread(target=self._run_day, daemon=True).start()

    def _run_day(self):
        ok = DailyPipeline(self._on_log).run()
        if not ok:
            self.root.after(0, self._day_aborted)
            return
        # fresh TLEs are now on disk -> drop the cached tracker so the
        # engine reloads the updated orbits, then begin tracking
        with self._tracker_lock:
            self._tracker = None
        self._start_engine()

    def _day_aborted(self):
        self.day_btn.config(state="normal")
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        messagebox.showerror(
            "Start Day aborted",
            "Could not reach SatNOGS to refresh the TLEs.\n\n"
            "Tracking was NOT started, to avoid pointing the dish with "
            "stale orbital data.\n\n"
            "Check the internet connection and click Start Day again.")

    def _start(self):
        if self.engine and self.engine.is_running():
            return
        self.day_btn.config(state="disabled")
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self._append_log("info", "Starting engine (existing TLEs)…")
        # build + start off the UI thread (loading TLEs takes a moment)
        threading.Thread(target=self._start_engine, daemon=True).start()

    def _start_engine(self):
        tracker = self._get_tracker()
        self.engine = TrackingEngine(
            tracker=tracker,
            log_callback=self._on_log, status_callback=self._on_status)
        self.engine.start()

    def _stop(self):
        self.stop_btn.config(state="disabled")
        self.day_btn.config(state="normal")
        self.start_btn.config(state="normal")
        self._append_log("info", "Stopping…")
        if self.engine:
            threading.Thread(target=self.engine.stop, daemon=True).start()

    # ------------------------------------------------------------------
    # Upcoming Passes (predict) — a table of what we'll see next
    # ------------------------------------------------------------------
    def _get_tracker(self):
        """Shared SatelliteTracker (built once, reused by predict + engine)."""
        with self._tracker_lock:
            if self._tracker is None:
                self._tracker = SatelliteTracker()
            return self._tracker

    def _show_schedule(self):
        win = tk.Toplevel(self.root)
        win.title(f"Upcoming Passes — above {SAFETY['min_elevation']:.0f}° — IST")
        win.geometry("640x460")
        win.configure(bg="#0d1117")
        tk.Label(win, text="Computing upcoming passes…", fg="#c9d1d9",
                 bg="#0d1117", font=("Segoe UI", 11)).pack(pady=24)
        threading.Thread(target=self._compute_schedule, args=(win,),
                         daemon=True).start()

    def _compute_schedule(self, win):
        err = None
        rows = None
        try:
            rows = self._get_tracker().upcoming_passes(SAFETY["min_elevation"])
        except Exception as e:
            err = str(e)
        self.root.after(0, self._populate_schedule, win, rows, err)

    def _populate_schedule(self, win, rows, err):
        if not win.winfo_exists():
            return
        for w in win.winfo_children():
            w.destroy()

        tk.Label(win,
                 text=f"Next pass per satellite, above {SAFETY['min_elevation']:.0f}° — "
                      f"times in IST, soonest first",
                 fg="#8b949e", bg="#0d1117",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=(12, 6))

        if err:
            tk.Label(win, text=f"Error: {err}", fg="#ff6b6b",
                     bg="#0d1117", wraplength=600).pack(padx=12, pady=10)
            return
        if not rows:
            tk.Label(win, text="No passes above the floor in the next 24 h.",
                     fg="#e3b341", bg="#0d1117").pack(padx=12, pady=10)
            return

        style = ttk.Style(win)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Sched.Treeview", background="#010409",
                        fieldbackground="#010409", foreground="#c9d1d9",
                        rowheight=26, font=("Consolas", 10), borderwidth=0)
        style.configure("Sched.Treeview.Heading", background="#161b22",
                        foreground="#8b949e", font=("Segoe UI", 9, "bold"))
        style.map("Sched.Treeview", background=[("selected", "#1f6feb")])

        cols = ("#", "Satellite", "AOS", "LOS", "Max El")
        widths = {"#": 40, "Satellite": 190, "AOS": 120, "LOS": 120, "Max El": 90}
        tree = ttk.Treeview(win, columns=cols, show="headings", style="Sched.Treeview")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=widths[c],
                        anchor="w" if c == "Satellite" else "center")
        for i, r in enumerate(rows, 1):
            tree.insert("", "end", values=(
                i, r["sat"].name, fmt_hms(r["aos"]), fmt_hms(r["los"]),
                f"{r['max_el']:.0f}°"))
        tree.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _on_close(self):
        if self.engine:
            self.engine.stop()
        self.root.destroy()


def main():
    root = tk.Tk()
    GroundStationUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
