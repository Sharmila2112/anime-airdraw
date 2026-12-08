"""Security tests for the local control-panel server (no camera or GPU needed)."""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from web_server import apply_settings, is_same_origin, resolve_static_path  # noqa: E402


class State:
    running = True
    color_idx = 0
    bloom_strength = 0.4
    trail_count = 3
    show_fps = True


def test_apply_settings_accepts_valid_values():
    s = State()
    applied = apply_settings(s, {"color_idx": 5, "bloom_strength": 0.8, "trail_count": "6", "show_fps": False})
    assert sorted(applied) == ["bloom_strength", "color_idx", "show_fps", "trail_count"]
    assert (s.color_idx, s.bloom_strength, s.trail_count, s.show_fps) == (5, 0.8, 6, False)


def test_apply_settings_rejects_unknown_and_out_of_range():
    s = State()
    applied = apply_settings(s, {"running": False, "color_idx": 99, "bloom_strength": "x", "show_fps": "yes"})
    assert applied == []
    assert s.running is True and s.color_idx == 0 and s.show_fps is True


def test_apply_settings_ignores_non_dict_body():
    assert apply_settings(State(), ["color_idx", 1]) == []


def test_static_path_cannot_escape_static_dir(tmp_path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("ok")
    assert resolve_static_path(str(static), "/index.html") == os.path.realpath(static / "index.html")
    assert resolve_static_path(str(static), "/../secret.txt") is None
    # On Windows backslashes are separators (traversal -> None); on Linux they are
    # ordinary filename characters, so the path stays inside static/. Either is safe.
    result = resolve_static_path(str(static), "/..\\..\\secret.txt")
    assert result is None or result.startswith(os.path.realpath(static))


def test_same_origin_check():
    assert is_same_origin(None, 8420)
    assert is_same_origin("http://localhost:8420", 8420)
    assert is_same_origin("http://127.0.0.1:8420", 8420)
    assert not is_same_origin("https://evil.example", 8420)
    assert not is_same_origin("http://localhost:9999", 8420)
