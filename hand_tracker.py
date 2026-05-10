"""
hand_tracker.py — Improved hand tracking with double-EMA smoothing,
predictive tracking, gesture debouncing, and velocity-adaptive filtering.
"""

import mediapipe as mp
import cv2
import numpy as np
from utils import SmoothPoint, distance

mp_hands = mp.solutions.hands

PIP = {8: 6, 12: 10, 16: 14, 20: 18}

# Gesture debounce: require N consecutive frames of same gesture
GESTURE_DEBOUNCE = 3
# Predictive tracking: extrapolate for N frames after hand loss
PREDICT_FRAMES = 5


class AdaptiveSmoother:
    """Double-EMA smoother with velocity-adaptive alpha.
    Slow movement → heavy smoothing (precision).
    Fast movement → light smoothing (responsiveness).
    """

    def __init__(self, alpha_slow=0.35, alpha_fast=0.75):
        self.alpha_slow = alpha_slow
        self.alpha_fast = alpha_fast
        self._x = self._y = None
        self._vx = self._vy = 0.0
        # Second EMA layer for extra smoothness
        self._sx = self._sy = None

    def update(self, x: float, y: float):
        if self._x is None:
            self._x, self._y = float(x), float(y)
            self._sx, self._sy = float(x), float(y)
            return self._x, self._y

        # Calculate raw velocity
        dx = x - self._x
        dy = y - self._y
        speed = np.hypot(dx, dy)

        # Adaptive alpha: more responsive at high speed
        t = min(1.0, speed / 40.0)
        alpha = self.alpha_slow + (self.alpha_fast - self.alpha_slow) * t

        # First EMA pass
        self._vx = alpha * dx + (1 - alpha) * self._vx
        self._vy = alpha * dy + (1 - alpha) * self._vy
        self._x += self._vx
        self._y += self._vy

        # Second EMA pass (smooths the smoothed output)
        beta = 0.6
        self._sx += beta * (self._x - self._sx)
        self._sy += beta * (self._y - self._sy)

        return self._sx, self._sy

    def predict(self):
        """Extrapolate next position from velocity."""
        if self._sx is None:
            return None, None
        return self._sx + self._vx, self._sy + self._vy

    def velocity(self):
        return np.hypot(self._vx, self._vy)

    def reset(self):
        self._x = self._y = None
        self._sx = self._sy = None
        self._vx = self._vy = 0.0


class HandTracker:
    def __init__(self, max_hands: int = 1, detection_conf: float = 0.7,
                 tracking_conf: float = 0.65):
        self._hands = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=max_hands,
            min_detection_confidence=detection_conf,
            min_tracking_confidence=tracking_conf,
        )
        self.smoother = AdaptiveSmoother(alpha_slow=0.35, alpha_fast=0.75)
        self._lm = None
        self._h = self._w = 1

        # Predictive tracking
        self._lost_frames = 0
        self._last_detected = False

        # Gesture debouncing
        self._gesture_buffer = []
        self._stable_gesture = "none"

    def process(self, bgr_frame: np.ndarray):
        self._h, self._w = bgr_frame.shape[:2]
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self._hands.process(rgb)
        rgb.flags.writeable = True

        if results.multi_hand_landmarks:
            self._lm = results.multi_hand_landmarks[0].landmark
            self._lost_frames = 0
            self._last_detected = True
        else:
            # Predictive tracking: keep using predicted position for a few frames
            if self._last_detected and self._lost_frames < PREDICT_FRAMES:
                self._lost_frames += 1
                # Keep _lm as last known — smoother will predict
                return True  # Pretend we still have a hand
            else:
                self._lm = None
                self._last_detected = False
                self.smoother.reset()
                self._gesture_buffer.clear()
                self._stable_gesture = "none"

        return self._lm is not None

    def _px(self, idx: int):
        lm = self._lm[idx]
        return int(lm.x * self._w), int(lm.y * self._h)

    def index_tip_smooth(self):
        if self._lm is None:
            # Use prediction during lost frames
            if self._lost_frames > 0 and self._lost_frames <= PREDICT_FRAMES:
                px, py = self.smoother.predict()
                if px is not None:
                    return int(px), int(py)
            return None, None
        rx, ry = self._px(8)
        sx, sy = self.smoother.update(rx, ry)
        return int(sx), int(sy)

    def _finger_up(self, tip_idx: int) -> bool:
        if self._lm is None:
            return False
        tip = self._lm[tip_idx]
        pip = self._lm[PIP.get(tip_idx, tip_idx - 2)]
        return tip.y < pip.y

    def _thumb_up(self) -> bool:
        if self._lm is None:
            return False
        tip = self._lm[4]
        ip  = self._lm[3]
        mcp = self._lm[2]
        return abs(tip.x - mcp.x) > abs(ip.x - mcp.x)

    def fingers_up(self) -> dict:
        return {
            "thumb":  self._thumb_up(),
            "index":  self._finger_up(8),
            "middle": self._finger_up(12),
            "ring":   self._finger_up(16),
            "pinky":  self._finger_up(20),
        }

    def _pinch_distance(self) -> float:
        """Distance between thumb tip and index tip (normalized)."""
        if self._lm is None:
            return 1.0
        thumb = self._lm[4]
        index = self._lm[8]
        return np.hypot(thumb.x - index.x, thumb.y - index.y)

    def gesture(self) -> str:
        """Gesture recognition with debouncing for stability."""
        raw = self._raw_gesture()

        # Add to debounce buffer
        self._gesture_buffer.append(raw)
        if len(self._gesture_buffer) > GESTURE_DEBOUNCE:
            self._gesture_buffer.pop(0)

        # Only switch gesture if last N frames agree
        if len(self._gesture_buffer) >= GESTURE_DEBOUNCE:
            if all(g == raw for g in self._gesture_buffer[-GESTURE_DEBOUNCE:]):
                self._stable_gesture = raw
            # Special case: allow instant switch TO "draw" for responsiveness
            elif raw == "draw" and self._gesture_buffer[-2] == "draw":
                self._stable_gesture = raw

        return self._stable_gesture

    def _raw_gesture(self) -> str:
        """Raw gesture detection without debouncing."""
        if self._lm is None:
            return "none"

        fu = self.fingers_up()
        count = sum(fu.values())

        if count == 0:
            return "fist"
        if count == 5:
            return "open_palm"

        # Pinch detection (thumb + index close together) as draw trigger
        pinch_dist = self._pinch_distance()
        if pinch_dist < 0.06 and not fu["middle"] and not fu["ring"]:
            return "draw"

        if fu["index"] and fu["middle"] and not fu["ring"] and not fu["pinky"]:
            return "two_fingers"
        if fu["index"] and not fu["middle"]:
            return "draw"

        wrist   = self._lm[0]
        mid_mcp = self._lm[9]
        if not fu["index"] and not fu["middle"] and abs(wrist.x - mid_mcp.x) > 0.15:
            return "swipe"

        return "idle"

    def index_velocity(self, prev) -> float:
        if prev is None or self._lm is None:
            return 0.0
        return distance(self._px(8), prev)

    def wrist(self):
        if self._lm is None:
            return None, None
        return self._px(0)

    def all_landmarks_px(self):
        if self._lm is None:
            return []
        return [self._px(i) for i in range(21)]

    def cleanup(self):
        self._hands.close()
