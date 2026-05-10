"""
ui_effects.py — Low-level visual effect primitives for the futuristic HUD.
Scanlines, bloom, neon pulses, RGB shift, energy rings, glitch strips.
All operations use NumPy vectorized math + OpenCV for GPU-friendly perf.
"""

import cv2
import numpy as np
import math
from utils import clamp


# ─── Scanline overlay ────────────────────────────────────────────────────────

_scanline_cache: dict[tuple[int, int], np.ndarray] = {}


def _get_scanline_mask(h: int, w: int, spacing: int = 3,
                       opacity: float = 0.07) -> np.ndarray:
    key = (h, w, spacing, int(opacity * 1000))
    if key not in _scanline_cache:
        mask = np.zeros((h, w), dtype=np.float32)
        mask[::spacing, :] = opacity
        _scanline_cache[key] = mask
    return _scanline_cache[key]


def apply_scanlines(canvas: np.ndarray, spacing: int = 3,
                    opacity: float = 0.07) -> np.ndarray:
    """Overlay CRT-style horizontal scanlines."""
    h, w = canvas.shape[:2]
    mask = _get_scanline_mask(h, w, spacing, opacity)
    dark = canvas.astype(np.float32)
    dark[:, :, 0] -= dark[:, :, 0] * mask
    dark[:, :, 1] -= dark[:, :, 1] * mask
    dark[:, :, 2] -= dark[:, :, 2] * mask
    return np.clip(dark, 0, 255).astype(np.uint8)


# ─── Bloom / soft glow ──────────────────────────────────────────────────────

def apply_bloom(canvas: np.ndarray, intensity: float = 0.45,
                kernel: int = 31) -> np.ndarray:
    """Soft bloom glow — bright areas bleed light."""
    k = kernel | 1  # ensure odd
    blurred = cv2.GaussianBlur(canvas, (k, k), 0)
    result = cv2.addWeighted(canvas, 1.0, blurred,
                             clamp(intensity, 0.0, 1.5), 0)
    return np.clip(result, 0, 255).astype(np.uint8)


# ─── RGB chromatic aberration ────────────────────────────────────────────────

def apply_rgb_shift(canvas: np.ndarray, shift: int = 2) -> np.ndarray:
    """Subtle chromatic aberration — shift R and B channels."""
    if shift == 0:
        return canvas
    out = canvas.copy()
    h, w = canvas.shape[:2]
    # Shift blue channel left, red channel right
    out[:, shift:, 0] = canvas[:, :w - shift, 0]      # B left
    out[:, :w - shift, 2] = canvas[:, shift:, 2]       # R right
    return out


# ─── Neon border pulse ──────────────────────────────────────────────────────

def draw_neon_border(canvas: np.ndarray, t: float,
                     color_bgr: tuple = (255, 180, 0),
                     thickness: int = 2, margin: int = 12):
    """Animated glowing border that pulses in opacity."""
    h, w = canvas.shape[:2]
    pulse = 0.5 + 0.5 * math.sin(t * 2.5)
    alpha = 0.25 + 0.55 * pulse
    c = tuple(int(v * alpha) for v in color_bgr)

    # Outer rect
    cv2.rectangle(canvas,
                  (margin, margin),
                  (w - margin, h - margin),
                  c, thickness, cv2.LINE_AA)
    # Inner glow rect
    inner_c = tuple(int(v * alpha * 0.4) for v in color_bgr)
    cv2.rectangle(canvas,
                  (margin + 4, margin + 4),
                  (w - margin - 4, h - margin - 4),
                  inner_c, 1, cv2.LINE_AA)


# ─── Corner hologram decorations ────────────────────────────────────────────

def draw_corner_decorations(canvas: np.ndarray, t: float,
                            color_bgr: tuple = (255, 180, 0),
                            size: int = 40, margin: int = 14):
    """Draw futuristic L-bracket corners with animated tick marks."""
    h, w = canvas.shape[:2]
    pulse = 0.6 + 0.4 * math.sin(t * 3.0)
    c = tuple(int(v * pulse) for v in color_bgr)
    th = 2

    corners = [
        (margin, margin, 1, 1),                  # top-left
        (w - margin, margin, -1, 1),              # top-right
        (margin, h - margin, 1, -1),              # bottom-left
        (w - margin, h - margin, -1, -1),         # bottom-right
    ]

    for cx, cy, dx, dy in corners:
        # Horizontal arm
        cv2.line(canvas, (cx, cy), (cx + dx * size, cy), c, th, cv2.LINE_AA)
        # Vertical arm
        cv2.line(canvas, (cx, cy), (cx, cy + dy * size), c, th, cv2.LINE_AA)

        # Small animated tick
        tick_len = int(8 + 4 * math.sin(t * 5.0 + cx * 0.01))
        cv2.line(canvas,
                 (cx + dx * (size // 2), cy),
                 (cx + dx * (size // 2), cy + dy * tick_len),
                 c, 1, cv2.LINE_AA)


# ─── Energy pulse ring ──────────────────────────────────────────────────────

class EnergyPulseRing:
    """Expanding neon ring that fades out — emitted on gestures."""

    def __init__(self, cx: int, cy: int, color_bgr: tuple,
                 max_radius: int = 120, lifetime: int = 30):
        self.cx, self.cy = cx, cy
        self.color = color_bgr
        self.max_radius = max_radius
        self.lifetime = lifetime
        self.max_life = lifetime
        self.radius = 5.0

    def alive(self) -> bool:
        return self.lifetime > 0

    def update(self):
        self.lifetime -= 1
        progress = 1.0 - (self.lifetime / self.max_life)
        self.radius = 5.0 + progress * self.max_radius

    def draw(self, canvas: np.ndarray):
        if not self.alive():
            return
        ratio = self.lifetime / self.max_life
        c = tuple(int(v * ratio) for v in self.color)
        th = max(1, int(3 * ratio))
        cv2.circle(canvas, (self.cx, self.cy), int(self.radius),
                   c, th, cv2.LINE_AA)
        # Ghost ring
        ghost_r = int(self.radius * 0.7)
        ghost_c = tuple(int(v * ratio * 0.3) for v in self.color)
        cv2.circle(canvas, (self.cx, self.cy), ghost_r,
                   ghost_c, 1, cv2.LINE_AA)


# ─── Glitch scanline strip ──────────────────────────────────────────────────

def draw_glitch_strip(canvas: np.ndarray, t: float, intensity: float = 0.3):
    """Random horizontal displacement strips — cyberpunk glitch effect."""
    if intensity < 0.01:
        return
    h, w = canvas.shape[:2]
    import random
    n_strips = max(1, int(4 * intensity))
    for _ in range(n_strips):
        y_start = random.randint(0, h - 8)
        strip_h = random.randint(2, 6)
        shift = random.randint(-int(8 * intensity), int(8 * intensity))
        if shift == 0:
            continue
        strip = canvas[y_start:y_start + strip_h, :].copy()
        if shift > 0:
            canvas[y_start:y_start + strip_h, shift:] = strip[:, :w - shift]
        else:
            canvas[y_start:y_start + strip_h, :w + shift] = strip[:, -shift:]


# ─── Animated hex grid background pattern ───────────────────────────────────

def draw_hex_grid(canvas: np.ndarray, t: float,
                  color_bgr: tuple = (60, 30, 10), spacing: int = 80):
    """Subtle animated hexagonal grid in background."""
    h, w = canvas.shape[:2]
    alpha = 0.15 + 0.08 * math.sin(t * 1.5)
    c = tuple(int(v * alpha) for v in color_bgr)

    offset = int(t * 5) % spacing
    for y in range(-spacing, h + spacing, spacing):
        for x in range(-spacing, w + spacing, spacing):
            cx = x + (spacing // 2 if (y // spacing) % 2 else 0) + offset
            cy = y
            pts = []
            for i in range(6):
                angle = math.pi / 3.0 * i + math.pi / 6.0
                px = int(cx + math.cos(angle) * (spacing // 3))
                py = int(cy + math.sin(angle) * (spacing // 3))
                pts.append((px, py))
            for i in range(6):
                cv2.line(canvas, pts[i], pts[(i + 1) % 6], c, 1, cv2.LINE_AA)


# ─── Targeting reticle ──────────────────────────────────────────────────────

def draw_targeting_reticle(canvas: np.ndarray, cx: int, cy: int, t: float,
                           color_bgr: tuple = (0, 220, 255),
                           radius: int = 45):
    """Anime-style rotating targeting reticle around a point."""
    if cx is None or cy is None:
        return

    spin = t * 2.0
    pulse = 0.8 + 0.2 * math.sin(t * 4.0)
    r = int(radius * pulse)

    # Outer broken circle (4 arcs)
    c = color_bgr
    dim_c = tuple(max(0, v // 3) for v in c)
    for i in range(4):
        start_angle = int(math.degrees(spin + i * math.pi / 2))
        cv2.ellipse(canvas, (cx, cy), (r, r), 0,
                    start_angle, start_angle + 60, c, 2, cv2.LINE_AA)

    # Inner ring
    inner_r = int(r * 0.55)
    cv2.circle(canvas, (cx, cy), inner_r, dim_c, 1, cv2.LINE_AA)

    # Crosshair lines
    gap = inner_r + 3
    line_len = 12
    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        cv2.line(canvas,
                 (cx + dx * gap, cy + dy * gap),
                 (cx + dx * (gap + line_len), cy + dy * (gap + line_len)),
                 c, 1, cv2.LINE_AA)

    # Center dot
    cv2.circle(canvas, (cx, cy), 3, (255, 255, 255), -1, cv2.LINE_AA)


# ─── Motion-reactive vignette ───────────────────────────────────────────────

_vignette_cache: dict[tuple[int, int], np.ndarray] = {}


def _get_vignette(h: int, w: int) -> np.ndarray:
    key = (h, w)
    if key not in _vignette_cache:
        Y, X = np.ogrid[:h, :w]
        cx, cy = w / 2, h / 2
        dist = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        max_dist = np.sqrt(cx ** 2 + cy ** 2)
        mask = np.clip(dist / max_dist, 0, 1).astype(np.float32)
        _vignette_cache[key] = mask
    return _vignette_cache[key]


def apply_vignette(canvas: np.ndarray, strength: float = 0.4) -> np.ndarray:
    """Dark vignette around edges for cinematic feel."""
    h, w = canvas.shape[:2]
    mask = _get_vignette(h, w)
    darken = 1.0 - mask * strength
    out = canvas.astype(np.float32)
    out[:, :, 0] *= darken
    out[:, :, 1] *= darken
    out[:, :, 2] *= darken
    return np.clip(out, 0, 255).astype(np.uint8)
