import cv2
import numpy as np
import math
from utils import (StrokeBuffer, catmull_rom_chain, POWER_COLORS,
                   GLOW_MULTIPLIERS, clamp)
from effects import apply_glow


class Renderer:
    def __init__(self, width: int, height: int):
        self.w, self.h = width, height
        self.stroke_layer = np.zeros((height, width, 3), dtype=np.uint8)
        self.buffer = StrokeBuffer(max_strokes=128)
        self.color_idx = 0
        self.glow_mode = "normal"
        self._prev_committed = False

    @property
    def current_color(self) -> tuple:
        return POWER_COLORS[self.color_idx % len(POWER_COLORS)]

    def next_color(self):
        self.color_idx = (self.color_idx + 1) % len(POWER_COLORS)

    def set_color_idx(self, idx: int):
        self.color_idx = idx % len(POWER_COLORS)

    def begin_stroke(self):
        if not self._prev_committed:
            self.buffer.begin()
        self._prev_committed = False

    def add_point(self, x: int, y: int, velocity: float = 0.0):
        thickness = clamp(int(4 - velocity * 0.02), 2, 8)
        self.buffer.add_point(x, y, self.current_color, thickness)

    def end_stroke(self):
        self._commit_current()
        self._prev_committed = True

    def _commit_current(self):
        cur = self.buffer.current
        if len(cur) < 2:
            self.buffer.commit()
            return
        raw_pts = [(p[0], p[1]) for p in cur]
        smooth_pts = catmull_rom_chain(raw_pts, steps=6) if len(raw_pts) >= 4 else raw_pts
        color = cur[0][2]
        thickness = cur[0][3]
        self._draw_stroke_to_layer(smooth_pts, color, thickness)
        self.buffer.commit()

    def _draw_stroke_to_layer(self, pts: list, color: tuple, thickness: int):
        bgr = (color[2], color[1], color[0])
        halo_bgr = tuple(min(255, int(c * 0.4)) for c in bgr)
        for i in range(1, len(pts)):
            cv2.line(self.stroke_layer, pts[i - 1], pts[i],
                     halo_bgr, thickness + 6, cv2.LINE_AA)
            cv2.line(self.stroke_layer, pts[i - 1], pts[i],
                     bgr, thickness, cv2.LINE_AA)

    def clear_canvas(self):
        self.stroke_layer[:] = 0
        self.buffer.clear()

    def composite(self, cam_frame: np.ndarray,
                  effect_layer: np.ndarray,
                  glow: bool = True) -> np.ndarray:
        darkened = (cam_frame * 0.35).astype(np.uint8)
        out = cv2.add(darkened, self.stroke_layer)
        out = cv2.add(out, effect_layer)
        if glow:
            intensity = GLOW_MULTIPLIERS.get(self.glow_mode, 1.0)
            if intensity > 0.5:
                out = apply_glow(out, intensity)
        return out


class HUD:
    FONT_MONO = cv2.FONT_HERSHEY_PLAIN

    def __init__(self, width: int, height: int):
        self.w, self.h = width, height
        self._btn_clear = (width - 110, 10, width - 10, 50)

    def draw(self, canvas: np.ndarray, fps: float, gesture: str,
             color: tuple, color_idx: int, charge_pct: float = 0.0):
        H = canvas.shape[0]
        _panel(canvas, 8, 8, 210, 115)
        cv2.putText(canvas, f"FPS  {fps:4.0f}", (16, 30),
                    self.FONT_MONO, 1.3, (0, 220, 255), 1, cv2.LINE_AA)
        cv2.putText(canvas, f"MODE {gesture.upper()}", (16, 55),
                    self.FONT_MONO, 1.1, (180, 180, 255), 1, cv2.LINE_AA)
        bgr = (color[2], color[1], color[0])
        cv2.rectangle(canvas, (16, 68), (36, 88), bgr, -1)
        cv2.rectangle(canvas, (16, 68), (36, 88), (255, 255, 255), 1)
        cv2.putText(canvas, f"PWR #{color_idx + 1}", (42, 84),
                    self.FONT_MONO, 1.0, (200, 200, 200), 1, cv2.LINE_AA)
        if charge_pct > 0:
            bar_w = 180
            filled = int(bar_w * charge_pct)
            cv2.rectangle(canvas, (16, 96), (16 + bar_w, 106), (40, 40, 60), -1)
            bar_color = (0, int(255 * charge_pct), int(255 * (1 - charge_pct)))
            cv2.rectangle(canvas, (16, 96), (16 + filled, 106), bar_color, -1)
            cv2.putText(canvas, "KI", (200, 106),
                        self.FONT_MONO, 0.9, bar_color, 1, cv2.LINE_AA)
        x1, y1, x2, y2 = self._btn_clear
        _panel(canvas, x1, y1, x2, y2)
        cv2.putText(canvas, "CLEAR", (x1 + 8, y2 - 10),
                    self.FONT_MONO, 1.2, (0, 80, 255), 1, cv2.LINE_AA)
        legend = "[C] Clear  [N] Color  [Q] Quit  |  Fist=Charge  Palm=Explode  Swipe=Slash"
        cv2.putText(canvas, legend, (10, H - 10),
                    self.FONT_MONO, 0.9, (100, 100, 150), 1, cv2.LINE_AA)

    def hit_clear_button(self, x: int, y: int) -> bool:
        x1, y1, x2, y2 = self._btn_clear
        return x1 <= x <= x2 and y1 <= y <= y2


def _panel(canvas, x1, y1, x2, y2, alpha=0.45):
    sub = canvas[y1:y2, x1:x2]
    if sub.size == 0:
        return
    rect = np.zeros_like(sub)
    rect[:] = (20, 10, 40)
    canvas[y1:y2, x1:x2] = cv2.addWeighted(sub, 1 - alpha, rect, alpha, 0)
    cv2.rectangle(canvas, (x1, y1), (x2, y2), (80, 40, 160), 1, cv2.LINE_AA)
