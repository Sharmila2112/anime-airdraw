"""
ui_renderer.py — Master UI renderer that orchestrates the HUD, overlay effects,
and composites everything with the existing Renderer pipeline.
Drop-in enhancement for the existing rendering system.
"""

import cv2
import numpy as np
import math
import time
from utils import clamp
from hud_system import FuturisticHUD, POWER_MODES
from overlay_system import OverlaySystem


class UIRenderer:
    """
    Master UI orchestrator. Wraps the existing Renderer and adds the
    complete futuristic HUD + overlay pipeline on top.

    Usage in main.py:
        from ui_renderer import UIRenderer
        ui = UIRenderer(w, h)
        ...
        # After renderer.composite():
        output = ui.render(output, fps, gesture, color, color_idx,
                           charge_pct, landmarks, velocity, detected)
    """

    def __init__(self, width: int, height: int):
        self.w, self.h = width, height
        self.hud = FuturisticHUD(width, height)
        self.overlay = OverlaySystem(width, height)
        self._start = time.perf_counter()
        self._frame_count = 0
        self._power_mode_idx = 0

    def _t(self) -> float:
        return time.perf_counter() - self._start

    def cycle_power_mode(self):
        """Cycle to next power mode (call on key press 'M')."""
        self._power_mode_idx = (self._power_mode_idx + 1) % len(POWER_MODES)
        self.hud.set_power_mode(self._power_mode_idx)
        mode = POWER_MODES[self._power_mode_idx]
        self.hud.notify(f"{mode['name']} MODE")

    def get_power_color_bgr(self) -> tuple:
        return POWER_MODES[self._power_mode_idx % len(POWER_MODES)]["color_bgr"]

    def render(self, canvas: np.ndarray, fps: float, gesture: str,
               color: tuple, color_idx: int, charge_pct: float = 0.0,
               landmarks: list = None, velocity: float = 0.0,
               detected: bool = False) -> np.ndarray:
        """
        Full UI render pass. Call AFTER renderer.composite().
        Returns the final frame with all UI layers applied.
        """
        t = self._t()
        self._frame_count += 1
        power_bgr = self.get_power_color_bgr()

        # Get hand position from landmarks
        hand_pos = (None, None)
        if landmarks and len(landmarks) > 8:
            hand_pos = landmarks[8]  # index fingertip

        # 1) Overlay effects (reticle, borders, scanlines, bloom, etc.)
        canvas = self.overlay.render(
            canvas, t,
            gesture=gesture,
            hand_pos=hand_pos,
            landmarks=landmarks,
            power_color_bgr=power_bgr,
            velocity=velocity,
        )

        # 2) HUD panels (status, energy bars, chakra, etc.)
        self.hud.draw(
            canvas, fps, gesture, color, color_idx,
            charge_pct=charge_pct,
            landmarks=landmarks,
            velocity=velocity,
            detected=detected,
        )

        return canvas

    def hit_clear_button(self, x: int, y: int) -> bool:
        return self.hud.hit_clear_button(x, y)
