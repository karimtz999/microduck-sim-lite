#!/usr/bin/env python3
"""Windows launcher for scripts/infer_policy.py (CPU MuJoCo + ONNX playback).

infer_policy.py imports Unix-only `termios`/`tty` at module import and reads
single keypresses from stdin with select()+os.read. On Windows this launcher
stubs those two modules before importing it and swaps its TerminalInput for an
msvcrt-based key reader. Everything else (physics, BAM actuators, policies,
viewer loop) is the unmodified upstream script.

Extras added here for Windows usability:
  * keyboard works both in the console AND in the MuJoCo viewer window
    (via launch_passive's key_callback),
  * the passive viewer camera tracks the robot's trunk,
  * an on-screen overlay shows the controls and live speed/height,
  * the viewer window is brought to the foreground on startup.

Run from anywhere (the script chdirs to the repo root):
    .venv-play\\Scripts\\python.exe scripts\\infer_policy_win.py --walking policies\\velstand.onnx --standing policies\\velstand.onnx --new-cmd-obs --lin-vel-x 0.3
"""

import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src"))

if os.name == "nt":
    for _name in ("termios", "tty"):
        if _name not in sys.modules:
            try:
                __import__(_name)
            except Exception:  # ImportError on termios; NameError on tty (Windows)
                sys.modules[_name] = types.ModuleType(_name)

import infer_policy as ip  # noqa: E402

if os.name == "nt":
    import ctypes
    import msvcrt
    import queue
    import threading
    import time

    # One queue shared by the console key reader and the viewer key callback.
    _KEY_QUEUE = queue.Queue()

    # GLFW key codes -> infer_policy symbolic key names.
    _GLFW_SPECIAL = {
        265: "up", 264: "down", 263: "left", 262: "right",
        32: " ", 81: "q", 82: "r", 84: "t",
    }

    def _viewer_key_callback(keycode):
        """Feed keypresses typed in the MuJoCo window to the policy controls."""
        if 65 <= keycode <= 90:
            name = chr(keycode).lower()
        else:
            name = _GLFW_SPECIAL.get(keycode)
        if name:
            _KEY_QUEUE.put(name)

    class WinTerminalInput:
        """Drop-in replacement for infer_policy.TerminalInput using msvcrt."""

        # msvcrt: arrow keys arrive as a two-char prefix ('\\xe0' or '\\x00')
        # followed by one of these letters.
        _SPECIAL = {"H": "up", "P": "down", "K": "left", "M": "right"}

        def __init__(self):
            self._queue = _KEY_QUEUE
            self.enabled = sys.stdin.isatty()
            self._stop = threading.Event()

        def __enter__(self):
            if not self.enabled:
                print("WARNING: stdin is not a TTY — console keyboard control disabled")
                print("         (keys typed in the MuJoCo window still work)")
                return self
            threading.Thread(target=self._reader, daemon=True).start()
            return self

        def __exit__(self, *exc):
            self._stop.set()

        def _reader(self):
            while not self._stop.is_set():
                if msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    if ch in ("\x00", "\xe0"):
                        code = msvcrt.getwch() if msvcrt.kbhit() else ""
                        name = self._SPECIAL.get(code)
                        if name:
                            self._queue.put(name)
                        continue
                    if ch == "\x03":  # Ctrl+C
                        raise KeyboardInterrupt
                    self._queue.put(ch.lower() if ch.isalpha() else ch)
                else:
                    time.sleep(0.02)

        def get_keys(self):
            keys = []
            while True:
                try:
                    keys.append(self._queue.get_nowait())
                except queue.Empty:
                    return keys

    ip.TerminalInput = WinTerminalInput

    _HUD_HELP = (
        "CONTROLS (this window or console):\n"
        "  UP/DOWN walk faster/slower   LEFT/RIGHT strafe\n"
        "  A/E turn    SPACE stop    T pause    R roulade    Q quit"
    )

    def _bring_window_to_front(title="MuJoCo : scene"):
        """Show the passive viewer window in front of the terminal."""
        try:
            user32 = ctypes.windll.user32
            user32.FindWindowW.restype = ctypes.c_void_p
            hwnd = user32.FindWindowW(None, title)
            if not hwnd:
                return
            HWND_TOPMOST = ctypes.c_void_p(-1)
            HWND_NOTOPMOST = ctypes.c_void_p(-2)
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            SWP_SHOWWINDOW = 0x0040
            flags = SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
            user32.ShowWindow(ctypes.c_void_p(hwnd), 9)  # SW_RESTORE
            user32.SetWindowPos(ctypes.c_void_p(hwnd), HWND_TOPMOST, 0, 0, 0, 0, flags)
            user32.SetWindowPos(ctypes.c_void_p(hwnd), HWND_NOTOPMOST, 0, 0, 0, 0, flags)
            user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
        except Exception:
            pass

    class _TrackingViewer:
        """Context-manager proxy around the passive viewer handle.

        Adds camera tracking, an on-screen control/status overlay, and routes
        viewer-window keypresses into the policy key queue.
        """

        def __init__(self, handle, model, data):
            self._handle = handle
            self._model = model
            self._data = data
            mj = ip.mujoco
            self._trunk_qpos = 0
            self._trunk_qvel = 0
            try:
                jid = mj.mj_name2id(model, mj.mjtObj.mjOBJ_JOINT, "trunk_base_freejoint")
                if jid >= 0:
                    self._trunk_qpos = int(model.jnt_qposadr[jid])
                    self._trunk_qvel = int(model.jnt_dofadr[jid])
            except Exception:
                pass

        def __getattr__(self, name):
            return getattr(self._handle, name)

        def __enter__(self):
            self._handle.__enter__()
            try:
                mj = ip.mujoco
                bid = mj.mj_name2id(self._model, mj.mjtObj.mjOBJ_BODY, "trunk_base")
                if bid >= 0:
                    self._handle.cam.type = mj.mjtCamera.mjCAMERA_TRACKING
                    self._handle.cam.trackbodyid = bid
                    self._handle.cam.lookat[:] = [0.0, 0.0, 0.05]
                    self._handle.cam.distance = 1.0
                    self._handle.cam.elevation = -18.0
                    self._handle.cam.azimuth = 160.0
            except Exception as exc:  # never let a camera tweak break playback
                print(f"Camera tracking skipped: {exc}")
            _bring_window_to_front()
            self._update_overlay()
            return self

        def __exit__(self, *exc):
            return self._handle.__exit__(*exc)

        def _update_overlay(self):
            try:
                mj = ip.mujoco
                q = self._data.qpos
                v = self._data.qvel
                speed = float((v[self._trunk_qvel] ** 2 + v[self._trunk_qvel + 1] ** 2) ** 0.5)
                height_mm = float(q[self._trunk_qpos + 2]) * 1000.0
                status = f"speed {speed:.2f} m/s   height {height_mm:.0f} mm"
                self._handle.set_texts(
                    (mj.mjtFontScale.mjFONTSCALE_150, mj.mjtGridPos.mjGRID_TOPLEFT,
                     _HUD_HELP + "\n" + status, "")
                )
            except Exception:
                pass

        def sync(self, *args, **kwargs):
            self._update_overlay()
            return self._handle.sync(*args, **kwargs)

    _orig_launch_passive = ip.mujoco.viewer.launch_passive

    def _tracking_launch_passive(model, data, *args, **kwargs):
        kwargs.setdefault("key_callback", _viewer_key_callback)
        return _TrackingViewer(_orig_launch_passive(model, data, *args, **kwargs), model, data)

    ip.mujoco.viewer.launch_passive = _tracking_launch_passive


if __name__ == "__main__":
    # The upstream script prints Unicode symbols (Δ, ±, …) that the default
    # Windows code page (cp1252/cp437) cannot encode. Replace instead of crash.
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(errors="replace")
    os.chdir(REPO)
    ip.main()
