import numpy as np
from collections import deque
import cv2
import time


POWER_COLORS = [
    (0,   255, 255),
    (255,  80,   0),
    (80,   0,  255),
    (0,   255,  80),
    (255,   0, 120),
    (255, 200,   0),
    (0,   120, 255),
    (255,  30,  30),
]

GLOW_MULTIPLIERS = {
    "normal":    1.0,
    "charge":    2.5,
    "explosion": 4.0,
    "slash":     1.8,
}


class SmoothPoint:
    def __init__(self, alpha: float = 0.55):
        self.alpha = alpha
        self._x = None
        self._y = None
        self._vx = 0.0
        self._vy = 0.0

    def update(self, x: float, y: float):
        if self._x is None:
            self._x, self._y = float(x), float(y)
            return self._x, self._y
        dx = x - self._x
        dy = y - self._y
        self._vx = self.alpha * dx + (1 - self.alpha) * self._vx
        self._vy = self.alpha * dy + (1 - self.alpha) * self._vy
        self._x += self._vx
        self._y += self._vy
        return self._x, self._y

    def predict(self):
        if self._x is None:
            return None, None
        return self._x + self._vx, self._y + self._vy

    def reset(self):
        self._x = self._y = None
        self._vx = self._vy = 0.0


class StrokeBuffer:
    def __init__(self, max_strokes: int = 128):
        self.strokes = []
        self.current = []
        self.max_strokes = max_strokes

    def begin(self):
        self.current = []

    def add_point(self, x: int, y: int, color: tuple, thickness: int):
        self.current.append((x, y, color, thickness))

    def commit(self):
        if len(self.current) > 1:
            self.strokes.append(self.current)
            if len(self.strokes) > self.max_strokes:
                self.strokes.pop(0)
        self.current = []

    def clear(self):
        self.strokes.clear()
        self.current = []


def catmull_rom_chain(points: list, steps: int = 8) -> list:
    if len(points) < 4:
        return points
    result = []
    pts = np.array([(p[0], p[1]) for p in points], dtype=float)
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for t in np.linspace(0, 1, steps, endpoint=False):
            t2, t3 = t * t, t * t * t
            q = 0.5 * (
                (2 * p1)
                + (-p0 + p2) * t
                + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                + (-p0 + 3 * p1 - 3 * p2 + p3) * t3
            )
            result.append((int(q[0]), int(q[1])))
    return result


def distance(a: tuple, b: tuple) -> float:
    return np.hypot(a[0] - b[0], a[1] - b[1])


class FPSCounter:
    def __init__(self, window: int = 30):
        self._times = deque(maxlen=window)

    def tick(self) -> float:
        now = time.perf_counter()
        self._times.append(now)
        if len(self._times) < 2:
            return 0.0
        return (len(self._times) - 1) / (self._times[-1] - self._times[0])


def clamp(v, lo, hi):
    return max(lo, min(hi, v))
