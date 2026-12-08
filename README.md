# Anime AirDraw

**Real-time, gesture-controlled air drawing with a webcam. You draw with your index finger, and hand poses trigger particle and glow effects.**

Built with MediaPipe hand tracking, OpenCV and GPU post-processing (ModernGL). It also has a browser control panel with a live MJPEG stream.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?logo=opencv&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-Hands-0097A7)
![ModernGL](https://img.shields.io/badge/ModernGL-GLSL%20shaders-555)
[![tests](https://github.com/Sharmila2112/anime-airdraw/actions/workflows/tests.yml/badge.svg)](https://github.com/Sharmila2112/anime-airdraw/actions/workflows/tests.yml)

---

## What it does

| Gesture | Detected when | Effect |
|---|---|---|
| ☝️ **Draw** | Index finger up (or thumb–index pinch) | Draws a smoothed stroke with particle trails. Fast movement emits a shockwave. |
| ✊ **Fist (hold)** | No fingers up for ~40 frames | Charges an energy aura at the fingertip |
| 🖐️ **Open palm** | All five fingers up, after a charge | Releases an explosion of 120 particles and switches to the next colour |
| 🤚 **Swipe** | Hand turned sideways, index and middle down | Slash effect along the motion path |

## Computer-vision challenges and how they're handled

Raw hand landmarks from a webcam are noisy. Without filtering, drawn lines jitter and gestures flicker between states. The tracking layer (`hand_tracker.py`) deals with this in four ways:

- **Velocity-adaptive double-EMA smoothing.** A first exponential moving average follows the fingertip, and its smoothing factor adapts to speed: heavy smoothing when moving slowly (precise lines), light when moving fast (no lag). A second EMA pass removes the remaining jitter.
- **Gesture debouncing.** A gesture only changes after 3 consecutive frames agree, which stops single-frame misclassifications.
- **Predictive tracking.** If the hand is lost for up to 5 frames, its position is extrapolated so a stroke doesn't break on motion blur.
- **Low-latency capture.** The camera is read on its own thread with a buffer size of 1, so the processing loop always gets the newest frame instead of a queue of stale ones.

## Architecture

```mermaid
flowchart LR
    CAM[CameraThread<br/>latest frame only] --> HT[HandTracker<br/>MediaPipe Hands]
    HT --> SM[Adaptive smoothing<br/>+ gesture debounce]
    SM --> GL{Gesture state machine}
    GL -->|draw| R[Renderer<br/>stroke layer]
    GL -->|fist / palm / swipe| FX[EffectManager<br/>particles, aura, slash]
    R --> C[Compositor<br/>frame + strokes + effects]
    FX --> C
    C --> PP[PostProcessor<br/>GLSL bloom, ModernGL]
    PP --> WIN[OpenCV window]
    PP --> JPG[JPEG encode] --> WEB[WebServer :8420<br/>MJPEG stream + REST]
    UI[Browser control panel] <-->|/api/status, /api/settings| WEB
```

## Tech stack

| Area | Technology |
|---|---|
| Hand tracking | MediaPipe Hands (21 landmarks) |
| Image processing and rendering | OpenCV, NumPy |
| GPU effects | ModernGL with GLSL bright-pass + Kawase blur bloom (falls back to CPU output if no GPU context) |
| Control panel | Python `http.server` (standard library), MJPEG streaming, vanilla JS |
| Testing | pytest (web-server security functions) |

## Project structure

```text
├── main.py               # Capture → track → gesture logic → render loop
├── hand_tracker.py       # MediaPipe wrapper, smoothing, debouncing, prediction
├── renderer.py           # Stroke layer and colour handling
├── effects.py            # Particles, trails, aura, explosion, shockwave, glow
├── post_processing.py    # ModernGL bloom pipeline
├── web_server.py         # Control panel server: MJPEG stream + REST API
├── app_ui.py             # Shared AppState (and an optional Tkinter panel)
├── utils.py              # FPS counter, colour palette, geometry helpers
├── static/index.html     # Browser control panel
├── anime_effect_engine.html  # Standalone browser effects demo (served at /anime)
├── serve_anime.py        # Serves the browser demo on its own
├── tests/                # pytest suite
└── experimental modules  # hud_system, overlay_system, ui_renderer, aura_system,
                          # slash_effects, trail_system, gpu_particles: prototypes
                          # not wired into main.py yet
```

## Getting started

**Requirements:** Python 3.10–3.11 and a webcam. A GPU is optional (used for bloom).

```bash
git clone https://github.com/Sharmila2112/anime-airdraw.git
cd anime-airdraw
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

- An OpenCV window opens fullscreen with the effects.
- The control panel is at **http://localhost:8420**: live stream, colour, power mode, bloom, camera darkening and trail density.
- Keyboard: `C` clear · `N` next colour · `W` toggle the OpenCV window · `Q` / `Esc` quit.

The project uses MediaPipe's `solutions.hands` API. If a future MediaPipe release removes it, install an earlier 0.10.x version.

### Tests

```bash
pip install pytest
pytest -q
```

## Local API

The server listens on `127.0.0.1` only.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/stream` | MJPEG video stream |
| GET | `/api/snapshot` | Single JPEG frame |
| GET | `/api/status` | FPS, gesture and current settings (JSON) |
| POST | `/api/settings` | Update `color_idx`, `power_mode`, `bloom_strength`, `cam_darken`, `trail_count`, `show_fps` |
| POST | `/api/clear` | Clear the canvas |
| POST | `/api/quit` | Stop the app |

**Security.** No cross-origin access is granted. POSTs from other websites are rejected through an `Origin` check, settings are validated against an allow-list with ranges, and static file serving cannot leave `static/`. Without these checks, any web page open in the same browser could have driven the API.

## Roadmap

- [ ] Wire the HUD and overlay prototypes into the main loop
- [ ] Record a demo GIF
- [ ] Migrate to the MediaPipe Tasks `HandLandmarker` API
- [ ] Save drawings as PNG
- [ ] Unit tests for the smoothing and gesture classifier with recorded landmark sequences

## Author

**Sharmila Abdulrazak**, AI/ML Engineer
[Portfolio](https://portfolio-blush-one-fekkbazkqg.vercel.app/) · [LinkedIn](https://www.linkedin.com/in/sharmila-a-abdul-razak) · [GitHub](https://github.com/Sharmila2112)
