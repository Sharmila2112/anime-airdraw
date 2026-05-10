"""
overlay_system.py — Composites all UI layers: scanlines, bloom, reticle,
corner decorations, hand landmark viz, hex grid, vignette, neon borders.
"""

import cv2
import numpy as np
import math
from ui_effects import (
    apply_scanlines, apply_bloom, apply_rgb_shift,
    draw_neon_border, draw_corner_decorations,
    EnergyPulseRing, draw_glitch_strip, draw_hex_grid,
    draw_targeting_reticle, apply_vignette,
)
from utils import clamp


# ─── Hand landmark connections (MediaPipe topology) ─────────────────────────

_HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),       # thumb
    (0, 5), (5, 6), (6, 7), (7, 8),       # index
    (0, 9), (9, 10), (10, 11), (11, 12),  # middle
    (0, 13), (13, 14), (14, 15), (15, 16),# ring
    (0, 17), (17, 18), (18, 19), (19, 20),# pinky
    (5, 9), (9, 13), (13, 17),             # palm
]


def _draw_hand_landmarks(canvas: np.ndarray, landmarks: list, t: float,
                         color_bgr: tuple = (0, 220, 255)):
    """Draw futuristic hand skeleton with glowing joints."""
    if not landmarks or len(landmarks) < 21:
        return

    pulse = 0.7 + 0.3 * math.sin(t * 4.0)
    bone_c = tuple(int(v * pulse * 0.5) for v in color_bgr)
    joint_c = tuple(int(v * pulse) for v in color_bgr)

    # Draw bones
    for a, b in _HAND_CONNECTIONS:
        if a < len(landmarks) and b < len(landmarks):
            pt1, pt2 = landmarks[a], landmarks[b]
            cv2.line(canvas, pt1, pt2, bone_c, 2, cv2.LINE_AA)

    # Draw joints
    tips = {4, 8, 12, 16, 20}
    for i, pt in enumerate(landmarks):
        r = 5 if i in tips else 3
        cv2.circle(canvas, pt, r, joint_c, -1, cv2.LINE_AA)
        if i in tips:
            cv2.circle(canvas, pt, r + 4,
                       tuple(v // 3 for v in joint_c), 1, cv2.LINE_AA)


# ─── OverlaySystem ──────────────────────────────────────────────────────────

class OverlaySystem:
    """Manages all overlay visual effects and composites them onto frames."""

    def __init__(self, width: int, height: int):
        self.w, self.h = width, height
        self._pulse_rings: list[EnergyPulseRing] = []
        self._show_scanlines = True
        self._show_bloom = True
        self._show_hex_grid = True
        self._show_vignette = True
        self._show_corners = True
        self._show_border = True
        self._show_reticle = True
        self._show_landmarks = True
        self._glitch_intensity = 0.0
        self._glitch_decay = 0.92

    # ── Pulse ring emitter ───────────────────────────────────────────────

    def emit_pulse(self, cx: int, cy: int, color_bgr: tuple,
                   max_radius: int = 100, lifetime: int = 25):
        if len(self._pulse_rings) < 12:
            self._pulse_rings.append(
                EnergyPulseRing(cx, cy, color_bgr, max_radius, lifetime))

    def trigger_glitch(self, intensity: float = 0.6):
        self._glitch_intensity = clamp(intensity, 0.0, 1.0)

    # ── Main render call ─────────────────────────────────────────────────

    def render(self, canvas: np.ndarray, t: float,
               gesture: str = "none",
               hand_pos: tuple = (None, None),
               landmarks: list = None,
               power_color_bgr: tuple = (255, 180, 0),
               velocity: float = 0.0) -> np.ndarray:
        """Apply all overlay effects and return composited frame."""

        # 1) Hex grid background
        if self._show_hex_grid:
            draw_hex_grid(canvas, t, color_bgr=(60, 35, 15), spacing=90)

        # 2) Hand landmark visualization
        if self._show_landmarks and landmarks:
            _draw_hand_landmarks(canvas, landmarks, t, power_color_bgr)

        # 3) Targeting reticle on index finger
        if self._show_reticle and hand_pos[0] is not None:
            draw_targeting_reticle(canvas, hand_pos[0], hand_pos[1], t,
                                  color_bgr=power_color_bgr, radius=50)

        # 4) Energy pulse rings
        alive_rings = []
        for ring in self._pulse_rings:
            ring.update()
            if ring.alive():
                ring.draw(canvas)
                alive_rings.append(ring)
        self._pulse_rings = alive_rings

        # 5) Auto-emit pulses on gesture events
        if gesture in ("swipe", "open_palm") and hand_pos[0] is not None:
            self.emit_pulse(hand_pos[0], hand_pos[1], power_color_bgr)

        # 6) Trigger glitch on high velocity
        if velocity > 35:
            self.trigger_glitch(min(0.5, velocity * 0.01))

        # 7) Neon border
        if self._show_border:
            draw_neon_border(canvas, t, color_bgr=power_color_bgr,
                             thickness=2, margin=8)

        # 8) Corner decorations
        if self._show_corners:
            draw_corner_decorations(canvas, t, color_bgr=power_color_bgr,
                                    size=45, margin=10)

        # 9) Glitch strips
        if self._glitch_intensity > 0.01:
            draw_glitch_strip(canvas, t, self._glitch_intensity)
            self._glitch_intensity *= self._glitch_decay

        # 10) Scanlines
        if self._show_scanlines:
            canvas = apply_scanlines(canvas, spacing=3, opacity=0.06)

        # 11) Bloom
        if self._show_bloom:
            canvas = apply_bloom(canvas, intensity=0.35, kernel=25)

        # 12) Vignette
        if self._show_vignette:
            canvas = apply_vignette(canvas, strength=0.35)

        # 13) RGB shift on fast movement
        if velocity > 20:
            shift = min(3, int(velocity * 0.04))
            canvas = apply_rgb_shift(canvas, shift)

        return canvas
