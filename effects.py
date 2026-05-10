import cv2
import numpy as np
import random
import math
from collections import deque
from utils import clamp


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color",
                 "size", "gravity", "kind")

    def __init__(self, x, y, color, kind="trail"):
        self.x = float(x)
        self.y = float(y)
        angle = random.uniform(0, math.tau)
        speed = random.uniform(1, 6) if kind != "trail" else random.uniform(0.5, 2.5)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.max_life = random.randint(12, 30) if kind == "trail" else random.randint(20, 50)
        self.life = self.max_life
        self.color = color
        self.size = random.uniform(1.5, 4.5)
        self.gravity = 0.12 if kind in ("explosion", "blast") else 0.0
        self.kind = kind

    def update(self) -> bool:
        self.x += self.vx
        self.y += self.vy
        self.vy += self.gravity
        self.vx *= 0.96
        self.vy *= 0.96
        self.life -= 1
        return self.life > 0

    def alpha_ratio(self) -> float:
        return self.life / self.max_life


class ParticleSystem:
    def __init__(self, max_particles: int = 3000):
        self._pool = []
        self.max_particles = max_particles

    def emit(self, x, y, color, count: int = 6, kind: str = "trail"):
        slots = self.max_particles - len(self._pool)
        for _ in range(min(count, slots)):
            self._pool.append(Particle(x, y, color, kind))

    def update_and_draw(self, canvas: np.ndarray):
        alive = []
        for p in self._pool:
            if p.update():
                alive.append(p)
                ratio = p.alpha_ratio()
                r = clamp(int(p.color[2] * ratio), 0, 255)
                g = clamp(int(p.color[1] * ratio), 0, 255)
                b = clamp(int(p.color[0] * ratio), 0, 255)
                px, py = int(p.x), int(p.y)
                sz = max(1, int(p.size * ratio))
                cv2.circle(canvas, (px, py), sz, (b, g, r), -1, cv2.LINE_AA)
        self._pool = alive

    def clear(self):
        self._pool.clear()


def apply_glow(canvas: np.ndarray, intensity: float = 1.0) -> np.ndarray:
    blurred = cv2.GaussianBlur(canvas, (21, 21), 0)
    glow = cv2.addWeighted(canvas, 1.0, blurred, clamp(intensity * 0.6, 0, 1.2), 0)
    return np.clip(glow, 0, 255).astype(np.uint8)


def draw_aura(canvas: np.ndarray, cx: int, cy: int, color: tuple,
              frame: int, intensity: float = 1.0):
    pulse = 0.8 + 0.2 * math.sin(frame * 0.25)
    radius = int(18 * pulse * intensity)
    thickness = max(1, int(3 * intensity))
    bgr = (color[2], color[1], color[0])
    dim = tuple(max(0, c // 3) for c in bgr)
    cv2.circle(canvas, (cx, cy), radius + 4, dim, thickness + 2, cv2.LINE_AA)
    cv2.circle(canvas, (cx, cy), radius,     bgr, thickness,     cv2.LINE_AA)
    core_r = max(2, int(5 * pulse))
    cv2.circle(canvas, (cx, cy), core_r, (255, 255, 255), -1, cv2.LINE_AA)


class SlashEffect:
    def __init__(self, x1, y1, x2, y2, color):
        self.pts = np.array([[x1, y1], [x2, y2]], dtype=np.float32)
        self.color = color
        self.life = 18
        self.max_life = 18

    def update(self) -> bool:
        self.life -= 1
        return self.life > 0

    def draw(self, canvas: np.ndarray):
        ratio = self.life / self.max_life
        thickness = max(1, int(6 * ratio))
        bgr = (int(self.color[2] * ratio),
               int(self.color[1] * ratio),
               int(self.color[0] * ratio))
        p1 = tuple(self.pts[0].astype(int))
        p2 = tuple(self.pts[1].astype(int))
        cv2.line(canvas, p1, p2, bgr, thickness, cv2.LINE_AA)
        off = np.array([5, -3], dtype=int)
        cv2.line(canvas,
                 tuple(self.pts[0].astype(int) + off),
                 tuple(self.pts[1].astype(int) + off),
                 tuple(c // 3 for c in bgr),
                 max(1, thickness - 2), cv2.LINE_AA)


class Shockwave:
    def __init__(self, cx, cy, color):
        self.cx, self.cy = cx, cy
        self.color = color
        self.radius = 5
        self.life = 22
        self.max_life = 22

    def update(self) -> bool:
        self.life -= 1
        self.radius += 9
        return self.life > 0

    def draw(self, canvas: np.ndarray):
        ratio = self.life / self.max_life
        bgr = (int(self.color[2] * ratio),
               int(self.color[1] * ratio),
               int(self.color[0] * ratio))
        cv2.circle(canvas, (self.cx, self.cy), int(self.radius), bgr,
                   max(1, int(3 * ratio)), cv2.LINE_AA)


class KiCharge:
    def __init__(self, cx, cy, color, frame: int):
        self.cx, self.cy = cx, cy
        self.color = color
        self.orbs = []
        for i in range(8):
            angle = (i / 8) * math.tau
            r = random.uniform(30, 55)
            self.orbs.append([angle, r, random.uniform(0.05, 0.12)])

    def draw(self, canvas: np.ndarray, frame: int):
        for orb in self.orbs:
            orb[0] += orb[2]
            ox = self.cx + int(math.cos(orb[0]) * orb[1])
            oy = self.cy + int(math.sin(orb[0]) * orb[1])
            bgr = (self.color[2], self.color[1], self.color[0])
            cv2.circle(canvas, (ox, oy), 4, bgr, -1, cv2.LINE_AA)
            cv2.circle(canvas, (ox, oy), 8, tuple(c // 3 for c in bgr), 1, cv2.LINE_AA)


class EffectManager:
    def __init__(self):
        self.particles = ParticleSystem(max_particles=3000)
        self.slashes = []
        self.shockwaves = []
        self.ki_charge = None
        self._frame = 0

    @property
    def frame(self):
        return self._frame

    def emit_trail(self, x, y, color, count=5):
        self.particles.emit(x, y, color, count, kind="trail")

    def emit_explosion(self, x, y, color, count=80):
        self.particles.emit(x, y, color, count, kind="explosion")
        self.shockwaves.append(Shockwave(x, y, color))

    def emit_slash(self, x1, y1, x2, y2, color):
        self.slashes.append(SlashEffect(x1, y1, x2, y2, color))
        self.particles.emit(x2, y2, color, 20, kind="slash")

    def start_ki_charge(self, x, y, color):
        self.ki_charge = KiCharge(x, y, color, self._frame)

    def stop_ki_charge(self):
        self.ki_charge = None

    def emit_shockwave(self, x, y, color):
        self.shockwaves.append(Shockwave(x, y, color))

    def update_and_draw(self, canvas: np.ndarray, aura_pos=None,
                        aura_color=(0, 255, 255), aura_intensity=1.0):
        self._frame += 1
        self.particles.update_and_draw(canvas)
        self.slashes = [s for s in self.slashes if s.update()]
        for s in self.slashes:
            s.draw(canvas)
        self.shockwaves = [sw for sw in self.shockwaves if sw.update()]
        for sw in self.shockwaves:
            sw.draw(canvas)
        if self.ki_charge is not None:
            self.ki_charge.draw(canvas, self._frame)
        if aura_pos and aura_pos[0] is not None:
            draw_aura(canvas, aura_pos[0], aura_pos[1],
                      aura_color, self._frame, aura_intensity)

    def clear(self):
        self.particles.clear()
        self.slashes.clear()
        self.shockwaves.clear()
        self.ki_charge = None
