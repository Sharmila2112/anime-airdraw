"""
aura_system.py — Cinematic energy aura, magic circles, embers, energy fog.
Doctor Strange portals + Jujutsu Kaisen cursed energy aesthetic.
"""
import cv2
import numpy as np
import math
import random
from utils import clamp


class Ember:
    __slots__ = ('x', 'y', 'vx', 'vy', 'life', 'ml', 'sz', 'br')

    def __init__(self, cx, cy, spread=80):
        self.x = cx + random.uniform(-spread, spread)
        self.y = cy + random.uniform(-spread, spread)
        self.vx = random.uniform(-0.4, 0.4)
        self.vy = random.uniform(-2.0, -0.3)
        self.ml = random.randint(30, 65)
        self.life = self.ml
        self.sz = random.uniform(1.0, 3.5)
        self.br = random.uniform(0.5, 1.0)

    def update(self) -> bool:
        self.x += self.vx + random.uniform(-0.2, 0.2)
        self.y += self.vy
        self.vy -= 0.008
        self.life -= 1
        return self.life > 0

    def draw(self, canvas, color_bgr):
        a = (self.life / self.ml) * self.br
        c = tuple(int(v * a) for v in color_bgr)
        r = max(1, int(self.sz * a))
        cv2.circle(canvas, (int(self.x), int(self.y)), r, c, -1, cv2.LINE_AA)


class MagicCircle:
    """Rotating concentric magic circle — Doctor Strange style."""

    def __init__(self):
        self.active = False
        self.cx = self.cy = 0.0
        self.intensity = 0.0
        self._target = 0.0

    def activate(self, cx, cy):
        self.active = True
        self.cx, self.cy = float(cx), float(cy)

    def deactivate(self):
        self._target = 0.0

    def update(self, cx=None, cy=None, target_intensity=1.0):
        if cx is not None:
            self.cx += (cx - self.cx) * 0.12
            self.cy += (cy - self.cy) * 0.12
        self._target = target_intensity if self.active else 0.0
        self.intensity += (self._target - self.intensity) * 0.08
        if self.intensity < 0.005:
            self.active = False

    def draw(self, canvas, t, color_bgr):
        if self.intensity < 0.01:
            return
        cx, cy = int(self.cx), int(self.cy)
        a = self.intensity
        c = tuple(int(v * a) for v in color_bgr)
        dim = tuple(max(0, int(v * a * 0.3)) for v in color_bgr)

        # Outer ring
        r1 = int(65 * (0.9 + 0.1 * math.sin(t * 2.5)))
        cv2.circle(canvas, (cx, cy), r1, c, 2, cv2.LINE_AA)

        # Middle ring (counter-rotate)
        r2 = int(45 * (0.92 + 0.08 * math.sin(t * 3.0)))
        cv2.circle(canvas, (cx, cy), r2, dim, 1, cv2.LINE_AA)

        # Inner ring
        r3 = int(25 * (0.85 + 0.15 * math.sin(t * 4.0)))
        cv2.circle(canvas, (cx, cy), r3, c, 1, cv2.LINE_AA)

        # Rune tick marks on outer ring
        n_marks = 12
        for i in range(n_marks):
            angle = t * 1.5 + (i / n_marks) * math.tau
            inner = r1 - 8
            outer = r1 + 5
            x1 = cx + int(math.cos(angle) * inner)
            y1 = cy + int(math.sin(angle) * inner)
            x2 = cx + int(math.cos(angle) * outer)
            y2 = cy + int(math.sin(angle) * outer)
            cv2.line(canvas, (x1, y1), (x2, y2), c, 1, cv2.LINE_AA)

        # Counter-rotating marks on middle ring
        for i in range(8):
            angle = -t * 2.2 + (i / 8) * math.tau
            x1 = cx + int(math.cos(angle) * (r2 - 5))
            y1 = cy + int(math.sin(angle) * (r2 - 5))
            x2 = cx + int(math.cos(angle) * (r2 + 4))
            y2 = cy + int(math.sin(angle) * (r2 + 4))
            cv2.line(canvas, (x1, y1), (x2, y2), dim, 1, cv2.LINE_AA)

        # Small triangle markers
        for i in range(3):
            angle = t * 0.8 + (i / 3) * math.tau
            px = cx + int(math.cos(angle) * (r1 + 14))
            py = cy + int(math.sin(angle) * (r1 + 14))
            sz = int(5 * a)
            pts = []
            for j in range(3):
                ta = angle + (j / 3) * math.tau
                pts.append((px + int(math.cos(ta) * sz),
                            py + int(math.sin(ta) * sz)))
            for j in range(3):
                cv2.line(canvas, pts[j], pts[(j+1) % 3], c, 1, cv2.LINE_AA)


class CinematicAura:
    """Volumetric energy aura that follows the hand — layered soft glow."""

    def __init__(self):
        self.cx = self.cy = 0.0
        self.intensity = 0.0
        self._target = 0.0

    def update(self, cx, cy, target_intensity=1.0):
        if cx is not None:
            self.cx += (cx - self.cx) * 0.18
            self.cy += (cy - self.cy) * 0.18
        self._target = target_intensity
        self.intensity += (self._target - self.intensity) * 0.1

    def draw(self, canvas, t, color_bgr):
        if self.intensity < 0.02:
            return
        cx, cy = int(self.cx), int(self.cy)
        a = self.intensity

        # Layer 1: Large soft outer glow
        overlay = np.zeros_like(canvas)
        r_outer = int(90 * (0.85 + 0.15 * math.sin(t * 2.0)) * a)
        c_outer = tuple(int(v * 0.15 * a) for v in color_bgr)
        cv2.circle(overlay, (cx, cy), r_outer, c_outer, -1, cv2.LINE_AA)
        blurred = cv2.GaussianBlur(overlay, (51, 51), 0)
        cv2.add(canvas, blurred, dst=canvas)

        # Layer 2: Medium energy ring
        r_mid = int(50 * (0.9 + 0.1 * math.sin(t * 3.5)))
        c_mid = tuple(int(v * 0.5 * a) for v in color_bgr)
        cv2.circle(canvas, (cx, cy), r_mid, c_mid, 2, cv2.LINE_AA)

        # Layer 3: Bright inner core
        r_core = int(12 * (0.8 + 0.2 * math.sin(t * 5.0)))
        bright = tuple(min(255, int(v * 1.2 * a)) for v in color_bgr)
        cv2.circle(canvas, (cx, cy), r_core, bright, -1, cv2.LINE_AA)
        cv2.circle(canvas, (cx, cy), r_core // 2, (255, 255, 255), -1, cv2.LINE_AA)

        # Radiating energy wisps
        n_wisps = 6
        for i in range(n_wisps):
            angle = t * 1.8 + (i / n_wisps) * math.tau
            wobble = math.sin(t * 4.0 + i * 1.3) * 8
            length = int((35 + wobble) * a)
            x1 = cx + int(math.cos(angle) * 15)
            y1 = cy + int(math.sin(angle) * 15)
            x2 = cx + int(math.cos(angle) * length)
            y2 = cy + int(math.sin(angle) * length)
            wisp_c = tuple(int(v * 0.6 * a) for v in color_bgr)
            cv2.line(canvas, (x1, y1), (x2, y2), wisp_c, 2, cv2.LINE_AA)


class AuraSystem:
    """Master aura manager — embers, magic circle, volumetric aura."""

    # Cinematic color palette per power mode (BGR)
    PALETTES = {
        0: (255, 220, 0),    # Lightning — cyan-gold
        1: (50, 100, 255),   # Fire — orange-red
        2: (220, 50, 200),   # Void — purple
        3: (100, 220, 255),  # Chakra — amber
        4: (100, 50, 255),   # Slash — crimson
    }

    def __init__(self):
        self.aura = CinematicAura()
        self.magic_circle = MagicCircle()
        self.embers: list[Ember] = []
        self._max_embers = 120
        self._power_idx = 0

    @property
    def color_bgr(self) -> tuple:
        return self.PALETTES.get(self._power_idx, (255, 180, 0))

    def set_power(self, idx: int):
        self._power_idx = idx % len(self.PALETTES)

    def update(self, cx, cy, gesture: str, velocity: float,
               charge_pct: float, detected: bool, t: float):
        """Update all aura subsystems from hand state."""
        if not detected or cx is None:
            self.aura.update(None, None, 0.0)
            self.magic_circle.deactivate()
            return

        # Aura intensity scales with velocity
        speed_factor = clamp(velocity / 30.0, 0.3, 2.5)
        aura_target = speed_factor

        if gesture == "fist":
            aura_target = 1.5 + charge_pct * 2.0
            if charge_pct > 0.3 and not self.magic_circle.active:
                self.magic_circle.activate(cx, cy)
            self.magic_circle.update(cx, cy, charge_pct * 2.0)
        elif gesture == "draw":
            aura_target = 0.6 + speed_factor * 0.5
            self.magic_circle.deactivate()
            self.magic_circle.update()
        else:
            self.magic_circle.deactivate()
            self.magic_circle.update()

        self.aura.update(cx, cy, aura_target)

        # Emit embers
        ember_rate = int(2 + velocity * 0.15 + charge_pct * 4)
        for _ in range(min(ember_rate, self._max_embers - len(self.embers))):
            self.embers.append(Ember(cx, cy, spread=int(40 + velocity * 2)))

        self.embers = [e for e in self.embers if e.update()]

    def draw(self, canvas, t):
        """Draw all aura effects onto canvas."""
        c = self.color_bgr

        # Embers (behind aura)
        for e in self.embers:
            e.draw(canvas, c)

        # Volumetric aura
        self.aura.draw(canvas, t, c)

        # Magic circle
        self.magic_circle.draw(canvas, t, c)
