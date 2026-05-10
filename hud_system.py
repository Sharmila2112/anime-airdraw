"""
hud_system.py — Futuristic holographic HUD with power modes, chakra meters,
energy bars, gesture panels, and animated glassmorphism elements.
"""

import cv2
import numpy as np
import math
import time
from utils import clamp, POWER_COLORS


# ─── Power Mode Definitions ─────────────────────────────────────────────────

POWER_MODES = {
    0: {"name": "LIGHTNING", "icon": "⚡", "color_bgr": (255, 220, 0),
        "accent_bgr": (255, 255, 100), "glow": (80, 60, 0)},
    1: {"name": "FIRE",      "icon": "🔥", "color_bgr": (0, 80, 255),
        "accent_bgr": (0, 120, 255), "glow": (0, 30, 80)},
    2: {"name": "VOID",      "icon": "🌀", "color_bgr": (200, 0, 180),
        "accent_bgr": (255, 50, 220), "glow": (60, 0, 55)},
    3: {"name": "CHAKRA",    "icon": "☯",  "color_bgr": (255, 180, 0),
        "accent_bgr": (255, 220, 80), "glow": (80, 55, 0)},
    4: {"name": "SLASH",     "icon": "⚔",  "color_bgr": (255, 0, 80),
        "accent_bgr": (255, 60, 120), "glow": (80, 0, 25)},
}


def _glasspanel(canvas, x1, y1, x2, y2, alpha=0.55,
                fill_bgr=(20, 10, 35), border_bgr=(100, 50, 180)):
    """Draw a glassmorphism panel with semi-transparent fill and neon border."""
    y1c, y2c = max(0, y1), min(canvas.shape[0], y2)
    x1c, x2c = max(0, x1), min(canvas.shape[1], x2)
    if y2c <= y1c or x2c <= x1c:
        return
    sub = canvas[y1c:y2c, x1c:x2c]
    overlay = np.full_like(sub, fill_bgr, dtype=np.uint8)
    cv2.addWeighted(sub, 1.0 - alpha, overlay, alpha, 0, dst=sub)
    canvas[y1c:y2c, x1c:x2c] = sub
    cv2.rectangle(canvas, (x1, y1), (x2, y2), border_bgr, 1, cv2.LINE_AA)


def _draw_text(canvas, text, pos, scale=0.9, color=(200, 200, 220),
               thickness=1, font=cv2.FONT_HERSHEY_SIMPLEX):
    cv2.putText(canvas, text, pos, font, scale, color, thickness, cv2.LINE_AA)


# ─── Circular Chakra Meter ──────────────────────────────────────────────────

def _draw_arc_meter(canvas, cx, cy, radius, value, max_val, t,
                    color_bgr=(0, 220, 255), label="", thickness=3):
    """Circular arc gauge — anime chakra/power meter."""
    ratio = clamp(value / max(max_val, 0.001), 0.0, 1.0)
    start_angle = -225
    sweep = int(270 * ratio)
    pulse = 0.85 + 0.15 * math.sin(t * 3.0)
    c = tuple(int(v * pulse) for v in color_bgr)
    dim_c = tuple(max(0, v // 4) for v in color_bgr)

    # Background arc
    cv2.ellipse(canvas, (cx, cy), (radius, radius), 0,
                start_angle, start_angle + 270, dim_c, thickness, cv2.LINE_AA)
    # Value arc
    if sweep > 0:
        cv2.ellipse(canvas, (cx, cy), (radius, radius), 0,
                    start_angle, start_angle + sweep, c, thickness, cv2.LINE_AA)
    # Percentage text
    pct_text = f"{int(ratio * 100)}%"
    ts = cv2.getTextSize(pct_text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
    _draw_text(canvas, pct_text,
               (cx - ts[0] // 2, cy + ts[1] // 2),
               scale=0.5, color=c)
    if label:
        ls = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.35, 1)[0]
        _draw_text(canvas, label,
                   (cx - ls[0] // 2, cy + radius + 14),
                   scale=0.35, color=(150, 150, 170))


# ─── Floating energy bar ────────────────────────────────────────────────────

def _draw_energy_bar(canvas, x, y, w, h, value, max_val, t,
                     color_bgr=(0, 220, 255), label="ENERGY"):
    """Horizontal neon energy bar with animated fill."""
    ratio = clamp(value / max(max_val, 0.001), 0.0, 1.0)
    dim_c = tuple(max(0, v // 5) for v in color_bgr)
    pulse = 0.8 + 0.2 * math.sin(t * 4.0 + y * 0.01)
    c = tuple(int(v * pulse) for v in color_bgr)
    bright_c = tuple(min(255, int(v * 1.3)) for v in c)

    # Label
    _draw_text(canvas, label, (x, y - 4), scale=0.35, color=(160, 160, 180))
    # Background
    _glasspanel(canvas, x, y, x + w, y + h, alpha=0.5,
                fill_bgr=(15, 8, 25), border_bgr=dim_c)
    # Filled portion
    fill_w = int(w * ratio)
    if fill_w > 0:
        cv2.rectangle(canvas, (x + 1, y + 1),
                      (x + fill_w - 1, y + h - 1), c, -1)
        # Bright leading edge
        edge_x = x + fill_w - 2
        if edge_x > x + 1:
            cv2.line(canvas, (edge_x, y + 1), (edge_x, y + h - 1),
                     bright_c, 1, cv2.LINE_AA)


# ─── FuturisticHUD class ────────────────────────────────────────────────────

class FuturisticHUD:
    """Full cinematic HUD overlay system."""

    FONT = cv2.FONT_HERSHEY_SIMPLEX
    FONT_SM = cv2.FONT_HERSHEY_PLAIN

    def __init__(self, width: int, height: int):
        self.w, self.h = width, height
        self._start_time = time.perf_counter()
        self._power_mode_idx = 0
        self._energy = 80.0
        self._max_energy = 100.0
        self._chakra = 60.0
        self._max_chakra = 100.0
        self._combo_count = 0
        self._last_gesture = "none"
        self._gesture_timer = 0.0
        self._btn_clear = (width - 130, 14, width - 18, 54)
        self._notification_queue: list[tuple[str, float]] = []
        self._prev_gesture = "none"
        # Smooth animated values
        self._energy_display = 80.0
        self._chakra_display = 60.0

    @property
    def power_mode(self) -> dict:
        idx = self._power_mode_idx % len(POWER_MODES)
        return POWER_MODES[idx]

    def set_power_mode(self, idx: int):
        self._power_mode_idx = idx % len(POWER_MODES)

    def cycle_power_mode(self):
        self._power_mode_idx = (self._power_mode_idx + 1) % len(POWER_MODES)

    def notify(self, text: str):
        self._notification_queue.append((text, time.perf_counter()))

    def _t(self) -> float:
        return time.perf_counter() - self._start_time

    def update_state(self, gesture: str, velocity: float,
                     charge_pct: float, detected: bool):
        """Update HUD state from main loop data."""
        t = self._t()

        # Energy reacts to drawing velocity
        if gesture == "draw":
            self._energy = clamp(self._energy - 0.08 * max(1, velocity * 0.05),
                                 0, self._max_energy)
        else:
            self._energy = clamp(self._energy + 0.15, 0, self._max_energy)

        # Chakra fills on charge, drains on explosions
        if gesture == "fist":
            self._chakra = clamp(self._chakra + 0.4, 0, self._max_chakra)
        elif gesture == "open_palm" and self._prev_gesture == "fist":
            self._chakra = clamp(self._chakra - 25, 0, self._max_chakra)
            self._combo_count += 1
            self.notify("RELEASE!")
        elif gesture == "swipe":
            self._combo_count += 1
            self.notify("SLASH!")

        # Smooth animated display values
        self._energy_display += (self._energy - self._energy_display) * 0.12
        self._chakra_display += (self._chakra - self._chakra_display) * 0.12

        self._last_gesture = gesture
        self._gesture_timer = t if gesture != "none" else self._gesture_timer
        self._prev_gesture = gesture

    def draw(self, canvas: np.ndarray, fps: float, gesture: str,
             color: tuple, color_idx: int, charge_pct: float = 0.0,
             landmarks: list = None, velocity: float = 0.0,
             detected: bool = False):
        """Render the full HUD overlay onto the canvas."""
        t = self._t()
        mode = self.power_mode
        accent = mode["color_bgr"]

        self.update_state(gesture, velocity, charge_pct, detected)

        # ── Top-left status panel ──
        self._draw_status_panel(canvas, t, fps, gesture, color,
                                color_idx, accent)

        # ── Top-right power mode indicator ──
        self._draw_power_mode_panel(canvas, t, accent)

        # ── Right side energy bars ──
        self._draw_energy_bars(canvas, t, charge_pct, accent)

        # ── Bottom-left chakra meter ──
        self._draw_chakra_meter(canvas, t, accent)

        # ── Clear button ──
        self._draw_clear_button(canvas, t)

        # ── Bottom bar ──
        self._draw_bottom_bar(canvas, t, accent)

        # ── Notifications ──
        self._draw_notifications(canvas, t, accent)

        # ── Combo counter ──
        if self._combo_count > 0:
            self._draw_combo(canvas, t, accent)

    # ── Individual panel renderers ───────────────────────────────────────

    def _draw_status_panel(self, canvas, t, fps, gesture, color,
                           color_idx, accent):
        pw, ph = 230, 140
        _glasspanel(canvas, 10, 10, 10 + pw, 10 + ph,
                    alpha=0.6, border_bgr=accent)

        # Title line
        _draw_text(canvas, "SYSTEM STATUS", (18, 30),
                   scale=0.45, color=accent)
        cv2.line(canvas, (18, 35), (18 + pw - 16, 35),
                 tuple(v // 3 for v in accent), 1, cv2.LINE_AA)

        # FPS
        fps_color = (0, 255, 120) if fps > 30 else (0, 180, 255) if fps > 15 else (0, 0, 255)
        _draw_text(canvas, f"FPS", (18, 56),
                   scale=0.4, color=(140, 140, 160))
        _draw_text(canvas, f"{fps:5.1f}", (55, 56),
                   scale=0.45, color=fps_color)

        # Gesture
        gest_upper = gesture.upper()
        _draw_text(canvas, "GESTURE", (18, 78),
                   scale=0.4, color=(140, 140, 160))

        gest_colors = {
            "DRAW": (0, 255, 255), "FIST": (0, 80, 255),
            "OPEN_PALM": (0, 255, 80), "SWIPE": (255, 0, 120),
            "TWO_FINGERS": (255, 200, 0), "IDLE": (120, 120, 140),
            "NONE": (80, 80, 100),
        }
        gc = gest_colors.get(gest_upper, (180, 180, 200))
        _draw_text(canvas, gest_upper, (90, 78), scale=0.45, color=gc)

        # Active color swatch
        bgr = (color[2], color[1], color[0])
        cv2.rectangle(canvas, (18, 90), (38, 110), bgr, -1)
        cv2.rectangle(canvas, (18, 90), (38, 110), (255, 255, 255), 1)
        _draw_text(canvas, f"PWR #{color_idx + 1}", (44, 106),
                   scale=0.4, color=(200, 200, 210))

        # Power mode name
        mode = self.power_mode
        _draw_text(canvas, f"MODE: {mode['name']}", (18, 130),
                   scale=0.4, color=mode["color_bgr"])

        # Animated dot indicator
        dot_pulse = int(4 + 2 * math.sin(t * 5))
        cv2.circle(canvas, (pw - 4, 24), dot_pulse, accent, -1, cv2.LINE_AA)

    def _draw_power_mode_panel(self, canvas, t, accent):
        pw, ph = 200, 70
        x = self.w - pw - 14
        _glasspanel(canvas, x, 60, x + pw, 60 + ph,
                    alpha=0.55, border_bgr=accent)

        mode = self.power_mode
        _draw_text(canvas, "ACTIVE MODE", (x + 8, 80),
                   scale=0.35, color=(140, 140, 160))

        # Mode name with glow effect
        pulse = 0.7 + 0.3 * math.sin(t * 3.0)
        mc = tuple(int(v * pulse) for v in mode["color_bgr"])
        _draw_text(canvas, mode["name"], (x + 8, 105),
                   scale=0.65, color=mc, thickness=2)

        # Small animated bars
        for i in range(5):
            bar_h = int(8 + 12 * abs(math.sin(t * 4.0 + i * 0.8)))
            bx = x + pw - 16 - i * 8
            by = 60 + ph - 6 - bar_h
            cv2.rectangle(canvas, (bx, by), (bx + 4, 60 + ph - 6),
                          mc, -1)

    def _draw_energy_bars(self, canvas, t, charge_pct, accent):
        bar_x = self.w - 220
        bar_w = 190
        bar_h = 14

        _draw_energy_bar(canvas, bar_x, 150, bar_w, bar_h,
                         self._energy_display, self._max_energy, t,
                         color_bgr=(0, 220, 255), label="ENERGY")

        _draw_energy_bar(canvas, bar_x, 185, bar_w, bar_h,
                         self._chakra_display, self._max_chakra, t,
                         color_bgr=(255, 180, 0), label="CHAKRA")

        # Ki charge bar (only when charging)
        if charge_pct > 0:
            ki_color = (0, int(255 * charge_pct),
                        int(255 * (1 - charge_pct)))
            _draw_energy_bar(canvas, bar_x, 220, bar_w, bar_h,
                             charge_pct, 1.0, t,
                             color_bgr=ki_color, label="KI CHARGE")

    def _draw_chakra_meter(self, canvas, t, accent):
        cx = 70
        cy = self.h - 90
        _draw_arc_meter(canvas, cx, cy, 42,
                        self._chakra_display, self._max_chakra, t,
                        color_bgr=accent, label="CHAKRA", thickness=3)

        # Secondary smaller ring
        _draw_arc_meter(canvas, cx + 110, cy, 30,
                        self._energy_display, self._max_energy, t,
                        color_bgr=(0, 220, 255), label="PWR", thickness=2)

    def _draw_clear_button(self, canvas, t):
        x1, y1, x2, y2 = self._btn_clear
        pulse = 0.6 + 0.4 * math.sin(t * 2.5)
        border_c = (int(80 * pulse), int(40 * pulse), int(200 * pulse))
        _glasspanel(canvas, x1, y1, x2, y2, alpha=0.6,
                    fill_bgr=(30, 10, 50), border_bgr=border_c)
        _draw_text(canvas, "CLEAR", (x1 + 14, y2 - 12),
                   scale=0.55, color=(100, 60, 255))

    def _draw_bottom_bar(self, canvas, t, accent):
        y = self.h - 28
        bar_alpha = 0.4
        _glasspanel(canvas, 0, y, self.w, self.h, alpha=bar_alpha,
                    fill_bgr=(10, 5, 20), border_bgr=(60, 30, 100))

        legend = ("C Clear  |  N Color  |  M Mode  |  Q Quit  |  "
                  "Fist=Charge  Palm=Release  Swipe=Slash")
        _draw_text(canvas, legend, (12, self.h - 8),
                   scale=0.38, color=(110, 110, 140))

        # Time indicator
        elapsed = self._t()
        mins = int(elapsed) // 60
        secs = int(elapsed) % 60
        time_str = f"{mins:02d}:{secs:02d}"
        _draw_text(canvas, time_str, (self.w - 65, self.h - 8),
                   scale=0.4, color=accent)

    def _draw_notifications(self, canvas, t, accent):
        now = time.perf_counter()
        alive = []
        y_off = self.h // 2 - 40
        for text, spawn_time in self._notification_queue:
            age = now - spawn_time
            if age > 1.5:
                continue
            alive.append((text, spawn_time))
            alpha = 1.0 - (age / 1.5)
            scale_f = 1.0 + age * 0.5
            c = tuple(int(v * alpha) for v in accent)
            ts = cv2.getTextSize(text, self.FONT, scale_f, 2)[0]
            tx = (self.w - ts[0]) // 2
            ty = y_off - int(age * 40)
            _draw_text(canvas, text, (tx, ty),
                       scale=scale_f, color=c, thickness=2)
        self._notification_queue = alive

    def _draw_combo(self, canvas, t, accent):
        x = self.w - 140
        y = self.h - 120
        _glasspanel(canvas, x, y, x + 120, y + 50,
                    alpha=0.5, border_bgr=accent)
        _draw_text(canvas, "COMBO", (x + 8, y + 18),
                   scale=0.35, color=(140, 140, 160))
        pulse = 0.8 + 0.2 * math.sin(t * 6.0)
        cc = tuple(int(v * pulse) for v in accent)
        _draw_text(canvas, f"x{self._combo_count}", (x + 8, y + 42),
                   scale=0.7, color=cc, thickness=2)

    def hit_clear_button(self, x: int, y: int) -> bool:
        if x is None or y is None:
            return False
        x1, y1, x2, y2 = self._btn_clear
        return x1 <= x <= x2 and y1 <= y <= y2
