"""
app_ui.py — Dark-themed Tkinter control panel for Anime AirDraw.
Runs alongside the OpenCV drawing window. Clean, modern, no clutter.
"""

import tkinter as tk
from tkinter import ttk
import threading


# ─── Shared state between UI and render loop ────────────────────────────────

class AppState:
    """Thread-safe shared state between UI panel and render loop."""

    def __init__(self):
        self._lock = threading.Lock()
        self.running = True
        self.color_idx = 0
        self.power_mode = 0
        self.bloom_strength = 0.4
        self.trail_count = 3
        self.cam_darken = 0.35
        self.show_fps = True
        self.clear_requested = False
        self.fps = 0.0
        self.gesture = "none"
        self.show_cv_window = True  # Toggle OpenCV window

        # MJPEG streaming frame buffer
        self._frame_lock = threading.Lock()
        self._latest_frame = None  # JPEG bytes

    def request_clear(self):
        with self._lock:
            self.clear_requested = True

    def consume_clear(self) -> bool:
        with self._lock:
            val = self.clear_requested
            self.clear_requested = False
            return val

    def update_status(self, fps: float, gesture: str):
        self.fps = fps
        self.gesture = gesture

    def set_frame(self, jpeg_bytes: bytes):
        """Store the latest rendered frame as JPEG bytes for streaming."""
        with self._frame_lock:
            self._latest_frame = jpeg_bytes

    def get_frame(self) -> bytes:
        """Get the latest JPEG frame for MJPEG streaming."""
        with self._frame_lock:
            return self._latest_frame


# ─── Color / mode definitions ───────────────────────────────────────────────

COLOR_NAMES = ["Cyan", "Orange", "Purple", "Green", "Pink", "Gold", "Blue", "Red"]
COLOR_HEX   = ["#00FFFF", "#FF5000", "#5000FF", "#00FF50", "#FF0078",
                "#FFC800", "#0078FF", "#FF1E1E"]

MODE_NAMES = ["Lightning ⚡", "Fire 🔥", "Void 🌀", "Chakra ☯", "Slash ⚔"]
MODE_COLORS = ["#FFE000", "#FF5030", "#D030D0", "#FFB800", "#FF3060"]


# ─── Dark theme colors ──────────────────────────────────────────────────────

BG         = "#0D0D14"
BG_PANEL   = "#14141F"
BG_BUTTON  = "#1E1E2E"
BG_HOVER   = "#2A2A40"
FG         = "#C8C8D8"
FG_DIM     = "#70708A"
ACCENT     = "#6C5CE7"
BORDER     = "#2A2A3A"


# ─── Control Panel ──────────────────────────────────────────────────────────

class ControlPanel:
    """Modern dark-themed control panel for Anime AirDraw."""

    def __init__(self, state: AppState):
        self.state = state
        self.root = tk.Tk()
        self.root.title("Anime AirDraw — Controls")
        self.root.configure(bg=BG)
        self.root.geometry("300x680")
        self.root.resizable(False, True)
        self.root.attributes("-topmost", True)

        # Try to set dark title bar on Windows
        try:
            self.root.attributes("-toolwindow", False)
        except:
            pass

        self._build_ui()
        self._start_status_update()

    def _build_ui(self):
        root = self.root

        # ── Title ──
        title = tk.Label(root, text="✦ ANIME AIRDRAW", font=("Segoe UI", 14, "bold"),
                         bg=BG, fg=ACCENT)
        title.pack(pady=(16, 4))

        subtitle = tk.Label(root, text="Control Panel", font=("Segoe UI", 9),
                            bg=BG, fg=FG_DIM)
        subtitle.pack(pady=(0, 12))

        self._separator(root)

        # ── Status display ──
        status_frame = tk.Frame(root, bg=BG_PANEL, highlightbackground=BORDER,
                                highlightthickness=1)
        status_frame.pack(fill="x", padx=16, pady=8)

        self.fps_label = tk.Label(status_frame, text="FPS: --",
                                  font=("Consolas", 11), bg=BG_PANEL, fg="#00C896")
        self.fps_label.pack(anchor="w", padx=12, pady=(8, 2))

        self.gesture_label = tk.Label(status_frame, text="Gesture: --",
                                      font=("Consolas", 10), bg=BG_PANEL, fg=FG_DIM)
        self.gesture_label.pack(anchor="w", padx=12, pady=(2, 8))

        # ── Color selection ──
        self._section_label(root, "DRAW COLOR")
        color_frame = tk.Frame(root, bg=BG)
        color_frame.pack(fill="x", padx=16, pady=4)

        self.color_btns = []
        for i in range(len(COLOR_NAMES)):
            row = i // 4
            col = i % 4
            btn = tk.Button(color_frame, text="", width=3, height=1,
                            bg=COLOR_HEX[i], activebackground=COLOR_HEX[i],
                            relief="flat", bd=0, cursor="hand2",
                            command=lambda idx=i: self._set_color(idx))
            btn.grid(row=row, column=col, padx=4, pady=3, sticky="nsew")
            self.color_btns.append(btn)

        for c in range(4):
            color_frame.columnconfigure(c, weight=1)

        self.color_name_label = tk.Label(root, text=COLOR_NAMES[0],
                                         font=("Segoe UI", 9), bg=BG, fg=FG_DIM)
        self.color_name_label.pack(pady=(2, 8))

        self._separator(root)

        # ── Power mode ──
        self._section_label(root, "POWER MODE")
        mode_frame = tk.Frame(root, bg=BG)
        mode_frame.pack(fill="x", padx=16, pady=4)

        self.mode_btns = []
        for i, name in enumerate(MODE_NAMES):
            btn = tk.Button(mode_frame, text=name, font=("Segoe UI", 9),
                            bg=BG_BUTTON, fg=FG, activebackground=BG_HOVER,
                            activeforeground=FG, relief="flat", bd=0,
                            cursor="hand2", anchor="w", padx=12, pady=4,
                            command=lambda idx=i: self._set_mode(idx))
            btn.pack(fill="x", pady=2)
            self.mode_btns.append(btn)

        self._separator(root)

        # ── Settings sliders ──
        self._section_label(root, "SETTINGS")

        self.bloom_var = tk.DoubleVar(value=self.state.bloom_strength)
        self._slider(root, "Bloom", self.bloom_var, 0.0, 1.0,
                     lambda v: setattr(self.state, 'bloom_strength', float(v)))

        self.darken_var = tk.DoubleVar(value=self.state.cam_darken)
        self._slider(root, "Cam Darken", self.darken_var, 0.1, 0.8,
                     lambda v: setattr(self.state, 'cam_darken', float(v)))

        self.trail_var = tk.IntVar(value=self.state.trail_count)
        self._slider(root, "Trail Density", self.trail_var, 1, 8,
                     lambda v: setattr(self.state, 'trail_count', int(float(v))))

        # ── FPS toggle ──
        self.fps_toggle = tk.BooleanVar(value=True)
        fps_check = tk.Checkbutton(root, text="Show FPS on canvas",
                                   variable=self.fps_toggle,
                                   font=("Segoe UI", 9), bg=BG, fg=FG_DIM,
                                   selectcolor=BG_BUTTON, activebackground=BG,
                                   activeforeground=FG,
                                   command=self._toggle_fps)
        fps_check.pack(anchor="w", padx=20, pady=(8, 4))

        self._separator(root)

        # ── Action buttons ──
        btn_frame = tk.Frame(root, bg=BG)
        btn_frame.pack(fill="x", padx=16, pady=12)

        clear_btn = tk.Button(btn_frame, text="🗑  Clear Canvas",
                              font=("Segoe UI", 10, "bold"),
                              bg="#3D1A1A", fg="#FF6B6B",
                              activebackground="#5A2020", activeforeground="#FF8888",
                              relief="flat", bd=0, cursor="hand2", pady=8,
                              command=self.state.request_clear)
        clear_btn.pack(fill="x", pady=2)

        quit_btn = tk.Button(btn_frame, text="✕  Quit",
                             font=("Segoe UI", 10),
                             bg=BG_BUTTON, fg=FG_DIM,
                             activebackground=BG_HOVER, activeforeground=FG,
                             relief="flat", bd=0, cursor="hand2", pady=6,
                             command=self._quit)
        quit_btn.pack(fill="x", pady=(6, 0))

        # ── Bottom credit ──
        credit = tk.Label(root, text="♦ Anime AirDraw Engine",
                          font=("Segoe UI", 8), bg=BG, fg="#3A3A4A")
        credit.pack(side="bottom", pady=8)

        # Highlight initial selections
        self._update_color_highlight(0)
        self._update_mode_highlight(0)

    def _section_label(self, parent, text):
        lbl = tk.Label(parent, text=text, font=("Segoe UI", 8, "bold"),
                       bg=BG, fg=FG_DIM)
        lbl.pack(anchor="w", padx=18, pady=(10, 2))

    def _separator(self, parent):
        sep = tk.Frame(parent, height=1, bg=BORDER)
        sep.pack(fill="x", padx=16, pady=6)

    def _slider(self, parent, label, var, from_, to_, command):
        frame = tk.Frame(parent, bg=BG)
        frame.pack(fill="x", padx=20, pady=2)
        lbl = tk.Label(frame, text=label, font=("Segoe UI", 9),
                       bg=BG, fg=FG_DIM, width=12, anchor="w")
        lbl.pack(side="left")
        slider = tk.Scale(frame, variable=var, from_=from_, to=to_,
                          orient="horizontal", bg=BG, fg=FG_DIM,
                          troughcolor=BG_BUTTON, highlightthickness=0,
                          sliderrelief="flat", bd=0, length=140,
                          showvalue=False, resolution=0.05 if isinstance(var, tk.DoubleVar) else 1,
                          command=command)
        slider.pack(side="right", fill="x", expand=True)

    def _set_color(self, idx):
        self.state.color_idx = idx
        self._update_color_highlight(idx)
        self.color_name_label.config(text=COLOR_NAMES[idx], fg=COLOR_HEX[idx])

    def _set_mode(self, idx):
        self.state.power_mode = idx
        self._update_mode_highlight(idx)

    def _update_color_highlight(self, active):
        for i, btn in enumerate(self.color_btns):
            if i == active:
                btn.config(relief="solid", bd=2, highlightbackground="white")
            else:
                btn.config(relief="flat", bd=0)

    def _update_mode_highlight(self, active):
        for i, btn in enumerate(self.mode_btns):
            if i == active:
                btn.config(bg=MODE_COLORS[i], fg="#000000")
            else:
                btn.config(bg=BG_BUTTON, fg=FG)

    def _toggle_fps(self):
        self.state.show_fps = self.fps_toggle.get()

    def _quit(self):
        self.state.running = False
        self.root.destroy()

    def _start_status_update(self):
        def _update():
            if not self.state.running:
                return
            self.fps_label.config(text=f"FPS: {self.state.fps:.0f}")
            g = self.state.gesture.upper()
            self.gesture_label.config(text=f"Gesture: {g}")
            self.root.after(200, _update)
        self.root.after(200, _update)

    def run(self):
        """Start the Tkinter event loop. Call from main thread."""
        try:
            self.root.mainloop()
        except:
            pass
        self.state.running = False
