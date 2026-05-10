"""
Anime AirDraw — Realtime hand-tracking air canvas
Run: py -3.11 main.py
Web UI: http://localhost:8420
Keys: C=clear  N=next color  Q/Esc=quit  W=toggle CV window
"""

import cv2
import numpy as np
import threading
import time
from collections import deque

from hand_tracker import HandTracker
from renderer import Renderer
from effects import EffectManager, apply_glow
from utils import FPSCounter, distance, clamp, POWER_COLORS
from post_processing import PostProcessor
from app_ui import AppState
from web_server import WebServer


CAM_INDEX       = 0
CAM_W, CAM_H    = 1280, 720
FLIP            = True
CHARGE_FRAMES   = 40
SHOCKWAVE_SPEED = 40.0
JPEG_QUALITY    = 75  # MJPEG stream quality (lower = faster)


class CameraThread(threading.Thread):
    def __init__(self, cam_index, w, h):
        super().__init__(daemon=True)
        backend = cv2.CAP_DSHOW if cv2.os.name == "nt" else cv2.CAP_ANY
        self._cap = cv2.VideoCapture(cam_index, backend)
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH,  w)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        self._cap.set(cv2.CAP_PROP_FPS, 60)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._frame = None
        self._lock  = threading.Lock()
        self._running = True

    def run(self):
        while self._running:
            ok, frame = self._cap.read()
            if ok:
                with self._lock:
                    self._frame = frame

    def read(self):
        with self._lock:
            return self._frame.copy() if self._frame is not None else None

    def stop(self):
        self._running = False
        self._cap.release()


def main():
    state = AppState()

    # Start web UI server
    server = WebServer(state, port=8420)
    server.start()

    # Camera
    cam = CameraThread(CAM_INDEX, CAM_W, CAM_H)
    cam.start()

    for _ in range(60):
        if cam.read() is not None:
            break
        time.sleep(0.05)

    frame0 = cam.read()
    if frame0 is None:
        print("[ERROR] Cannot open camera.")
        return

    h, w = frame0.shape[:2]

    tracker  = HandTracker(max_hands=1, detection_conf=0.7, tracking_conf=0.65)
    renderer = Renderer(w, h)
    effects  = EffectManager()
    fps_ctr  = FPSCounter(window=30)
    postfx   = PostProcessor(w, h)

    prev_index_pos   = None
    drawing          = False
    charge_frames    = 0
    charged          = False
    color_auto_timer = 0
    swipe_pts        = deque(maxlen=6)

    # JPEG encode params for MJPEG streaming
    jpeg_params = [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]

    if state.show_cv_window:
        cv2.namedWindow("Anime AirDraw", cv2.WINDOW_NORMAL)
        cv2.setWindowProperty("Anime AirDraw", cv2.WND_PROP_FULLSCREEN,
                              cv2.WINDOW_FULLSCREEN)

    effect_canvas = np.zeros((h, w, 3), dtype=np.uint8)

    while state.running:
        raw = cam.read()
        if raw is None:
            continue

        frame = cv2.flip(raw, 1) if FLIP else raw
        fps = fps_ctr.tick()

        # Sync from web UI
        renderer.set_color_idx(state.color_idx)
        if state.consume_clear():
            renderer.clear_canvas()
            effects.clear()

        detected = tracker.process(frame)
        gesture  = tracker.gesture() if detected else "none"
        ix, iy   = tracker.index_tip_smooth() if detected else (None, None)
        vel      = tracker.index_velocity(prev_index_pos) if detected else 0.0

        state.update_status(fps, gesture)

        # ── Gesture logic ──
        if gesture == "fist":
            charge_frames = min(charge_frames + 1, CHARGE_FRAMES * 2)
            if charge_frames >= CHARGE_FRAMES and not charged:
                charged = True
                if ix is not None:
                    effects.start_ki_charge(ix, iy, renderer.current_color)
            if drawing:
                renderer.end_stroke()
                drawing = False

        elif gesture == "open_palm" and charged:
            charged = False
            charge_frames = 0
            effects.stop_ki_charge()
            if ix is not None:
                effects.emit_explosion(ix, iy, renderer.current_color, count=120)
            renderer.next_color()
            state.color_idx = renderer.color_idx
            if drawing:
                renderer.end_stroke()
                drawing = False

        elif gesture == "swipe":
            swipe_pts.append((ix, iy) if ix is not None else None)
            valid = [p for p in swipe_pts if p is not None]
            if len(valid) >= 3:
                effects.emit_slash(valid[0][0], valid[0][1],
                                   valid[-1][0], valid[-1][1],
                                   renderer.current_color)
                swipe_pts.clear()
            if drawing:
                renderer.end_stroke()
                drawing = False

        elif gesture == "draw" and ix is not None:
            if not drawing:
                renderer.begin_stroke()
                drawing = True
            renderer.add_point(ix, iy, vel)
            effects.emit_trail(ix, iy, renderer.current_color,
                               count=state.trail_count)
            if vel > SHOCKWAVE_SPEED:
                effects.emit_shockwave(ix, iy, renderer.current_color)
            color_auto_timer += 1
            if color_auto_timer > 300:
                renderer.next_color()
                state.color_idx = renderer.color_idx
                color_auto_timer = 0

        else:
            if drawing:
                renderer.end_stroke()
                drawing = False
            if gesture != "fist":
                charge_frames = max(0, charge_frames - 2)
                if charge_frames == 0 and charged:
                    charged = False
                    effects.stop_ki_charge()

        # ── Render ──
        effect_canvas[:] = 0
        aura_intensity = 1.0 + (charge_frames / CHARGE_FRAMES) * 2.0 if charged else 1.0
        effects.update_and_draw(
            effect_canvas,
            aura_pos=(ix, iy),
            aura_color=renderer.current_color,
            aura_intensity=aura_intensity,
        )

        darkened = (frame * state.cam_darken).astype(np.uint8)
        out = cv2.add(darkened, renderer.stroke_layer)
        out = cv2.add(out, effect_canvas)
        out = apply_glow(out, 1.0)

        # GPU post-processing
        out = postfx.process(out, time.perf_counter(),
                             bloom_str=state.bloom_strength)

        if state.show_fps:
            cv2.putText(out, f"{fps:.0f}", (12, 24),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 160, 120),
                        1, cv2.LINE_AA)

        # ── Encode frame for MJPEG streaming ──
        ok_enc, jpeg_buf = cv2.imencode(".jpg", out, jpeg_params)
        if ok_enc:
            state.set_frame(jpeg_buf.tobytes())

        # ── Show in OpenCV window (if enabled) ──
        if state.show_cv_window:
            cv2.imshow("Anime AirDraw", out)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break
        elif key == ord("c"):
            renderer.clear_canvas()
            effects.clear()
        elif key == ord("n"):
            renderer.next_color()
            state.color_idx = renderer.color_idx
        elif key == ord("w"):
            state.show_cv_window = not state.show_cv_window
            if not state.show_cv_window:
                cv2.destroyAllWindows()
            else:
                cv2.namedWindow("Anime AirDraw", cv2.WINDOW_NORMAL)

        prev_index_pos = (ix, iy) if ix is not None else None

    state.running = False
    cam.stop()
    tracker.cleanup()
    postfx.cleanup()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
