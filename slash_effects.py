"""
slash_effects.py — Cinematic anime slash arcs, energy ribbons,
impact bursts, and pulse shockwaves. Arcane / Jujutsu Kaisen style.
"""
import cv2
import numpy as np
import math
import random
from utils import clamp


class EnergyRibbon:
    """Smooth flowing energy ribbon trail behind the fingertip."""

    def __init__(self, max_points=60):
        self._pts: list[tuple[float, float, float]] = []  # x, y, alpha
        self._max = max_points

    def add(self, x: float, y: float):
        self._pts.append((x, y, 1.0))
        if len(self._pts) > self._max:
            self._pts.pop(0)

    def clear(self):
        self._pts.clear()

    def update(self):
        alive = []
        for x, y, a in self._pts:
            a2 = a - 0.025
            if a2 > 0:
                alive.append((x, y, a2))
        self._pts = alive

    def draw(self, canvas, color_bgr):
        if len(self._pts) < 3:
            return
        for i in range(1, len(self._pts)):
            x0, y0, a0 = self._pts[i - 1]
            x1, y1, a1 = self._pts[i]
            a = (a0 + a1) * 0.5
            th = max(1, int(5 * a))
            c = tuple(int(v * a) for v in color_bgr)
            cv2.line(canvas, (int(x0), int(y0)), (int(x1), int(y1)),
                     c, th, cv2.LINE_AA)
        # Bright tip
        if self._pts:
            tx, ty, ta = self._pts[-1]
            cv2.circle(canvas, (int(tx), int(ty)), 4,
                       color_bgr, -1, cv2.LINE_AA)
            cv2.circle(canvas, (int(tx), int(ty)), 8,
                       tuple(v // 3 for v in color_bgr), 1, cv2.LINE_AA)


class CinematicSlash:
    """Anime energy slash arc — curved glowing sweep."""

    def __init__(self, x1, y1, x2, y2, color_bgr):
        self.color = color_bgr
        self.life = 20
        self.ml = 20
        # Build bezier arc
        mx = (x1 + x2) / 2 + random.uniform(-40, 40)
        my = (y1 + y2) / 2 + random.uniform(-40, 40)
        self.pts = []
        for t in np.linspace(0, 1, 18):
            px = (1-t)**2 * x1 + 2*(1-t)*t * mx + t**2 * x2
            py = (1-t)**2 * y1 + 2*(1-t)*t * my + t**2 * y2
            self.pts.append((int(px), int(py)))
        # Sparks at endpoint
        self.sparks = []
        for _ in range(15):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(3, 10)
            self.sparks.append([float(x2), float(y2),
                                math.cos(angle) * speed,
                                math.sin(angle) * speed,
                                random.randint(8, 18)])

    def alive(self) -> bool:
        return self.life > 0

    def update(self):
        self.life -= 1
        for s in self.sparks:
            s[0] += s[2]
            s[1] += s[3]
            s[2] *= 0.92
            s[3] *= 0.92
            s[4] -= 1

    def draw(self, canvas):
        r = self.life / self.ml
        # Main slash arc
        visible = int(len(self.pts) * min(1.0, (1.0 - r) * 3 + 0.3))
        for i in range(1, min(visible, len(self.pts))):
            a = r * (i / len(self.pts))
            th = max(1, int(6 * a))
            c = tuple(int(v * a) for v in self.color)
            cv2.line(canvas, self.pts[i-1], self.pts[i], c, th, cv2.LINE_AA)
        # Afterglow (thinner, dimmer duplicate offset)
        for i in range(1, min(visible, len(self.pts))):
            a = r * (i / len(self.pts)) * 0.3
            c = tuple(int(v * a) for v in self.color)
            p1 = (self.pts[i-1][0] + 3, self.pts[i-1][1] - 2)
            p2 = (self.pts[i][0] + 3, self.pts[i][1] - 2)
            cv2.line(canvas, p1, p2, c, max(1, int(3 * a)), cv2.LINE_AA)
        # Sparks
        for s in self.sparks:
            if s[4] > 0:
                sa = (s[4] / 18) * r
                sc = tuple(int(v * sa) for v in self.color)
                cv2.circle(canvas, (int(s[0]), int(s[1])), 2, sc, -1, cv2.LINE_AA)


class PulseWave:
    """Expanding energy pulse ring — palm release."""

    def __init__(self, cx, cy, color_bgr, max_r=150):
        self.cx, self.cy = cx, cy
        self.color = color_bgr
        self.radius = 8.0
        self.max_r = max_r
        self.life = 28
        self.ml = 28

    def alive(self) -> bool:
        return self.life > 0

    def update(self):
        self.life -= 1
        progress = 1.0 - (self.life / self.ml)
        self.radius = 8 + progress * self.max_r

    def draw(self, canvas):
        r = self.life / self.ml
        c = tuple(int(v * r) for v in self.color)
        th = max(1, int(4 * r))
        cv2.circle(canvas, (self.cx, self.cy), int(self.radius),
                   c, th, cv2.LINE_AA)
        # Inner ghost ring
        cv2.circle(canvas, (self.cx, self.cy), int(self.radius * 0.6),
                   tuple(v // 3 for v in c), max(1, th - 1), cv2.LINE_AA)


class SlashSystem:
    """Manages all cinematic slash/ribbon/pulse effects."""

    def __init__(self):
        self.ribbon = EnergyRibbon(max_points=50)
        self.slashes: list[CinematicSlash] = []
        self.pulses: list[PulseWave] = []

    def emit_slash(self, x1, y1, x2, y2, color_bgr):
        self.slashes.append(CinematicSlash(x1, y1, x2, y2, color_bgr))

    def emit_pulse(self, cx, cy, color_bgr):
        self.pulses.append(PulseWave(cx, cy, color_bgr))

    def update(self, ix=None, iy=None, drawing=False):
        if drawing and ix is not None:
            self.ribbon.add(ix, iy)
        self.ribbon.update()

        for s in self.slashes:
            s.update()
        self.slashes = [s for s in self.slashes if s.alive()]

        for p in self.pulses:
            p.update()
        self.pulses = [p for p in self.pulses if p.alive()]

    def draw(self, canvas, color_bgr):
        self.ribbon.draw(canvas, color_bgr)
        for s in self.slashes:
            s.draw(canvas)
        for p in self.pulses:
            p.draw(canvas)

    def clear(self):
        self.ribbon.clear()
        self.slashes.clear()
        self.pulses.clear()
