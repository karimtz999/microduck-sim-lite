# Microduck CPU Playback on Windows — Start From Scratch

Run the Microduck robot in MuJoCo on a normal Windows laptop (no NVIDIA GPU, no CUDA, no PyTorch) and drive it with the pre-trained ONNX policies from `pollen-robotics/microduck-policies`.

Tested on: Dell Latitude 5480, Windows 10 (19045), Intel i5-6200U, 8 GB RAM, Intel HD 520, Python 3.12.9, `mujoco==3.10.0`, `onnxruntime==1.32.0`, `numpy==2.5.5`, `better-actuator-models==1.0.1`.

> **Important:** this is a *playback-only* setup. It does **not** install `torch`, `mjlab` or `mujoco-warp`, and it cannot train policies (training needs an NVIDIA CUDA GPU — use Kaggle T4 x2 for that). See `SLOW_LAPTOP_SOLUTIONS.md` for slow-laptop fixes and the Kaggle route.

---

## 1. What you get

- A MuJoCo window showing the Microduck walking.
- A control overlay **inside the window** (controls + live speed/height).
- Keyboard works **directly in the MuJoCo window** (and in the console).
- The camera follows the robot so it never walks out of view.
- Pre-trained policies:
  - `velstand.onnx` — walk + stand still at zero command (default walk policy since v5).
  - `roulade.onnx` — forward roll trick (`R` key).
  - `alpha_walking.onnx` — older walking policy (optional).

---

## 2. Quick start (this PC is already set up)

Double-click:

```
C:\Users\abdel\Pollen\microduck_rl\play_windows.cmd
```

Or from PowerShell / CMD in `C:\Users\abdel\Pollen\microduck_rl`:

```powershell
.\play_windows.cmd
```

or run the Python command directly:

```powershell
.venv-play\Scripts\python.exe scripts\infer_policy_win.py --walking policies\velstand.onnx --standing policies\velstand.onnx --roulade policies\roulade.onnx --new-cmd-obs --lin-vel-x 0.3
```

The MuJoCo window comes to the front, the duck stands up, then starts walking forward within about 1 second.

---

## 3. Full setup from scratch (new PC)

All commands below are for **PowerShell** (Windows 10/11). Run them one block at a time.

### Step 1 — Install prerequisites

1. **Python 3.12 (64-bit)** from <https://www.python.org/downloads/> — during install tick **Add python.exe to PATH**. Check:

   ```powershell
   & 'C:\Program Files\Python312\python.exe' --version
   ```

   Expected: `Python 3.12.x`. (32-bit Python will not work — verify 64-bit with `python -c "import struct; print(struct.calcsize('P')*8)"` → `64`.)

2. **Git for Windows** — <https://git-scm.com/download/win>. Check `git --version`.

3. **uv** (fast Python package manager; optional but recommended):

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   Open a new terminal and check `uv --version`. If you do not want uv, use plain `pip` commands in Step 4 instead.

### Step 2 — Get the repository

```powershell
cd C:\Users\abdel\Pollen
git clone https://github.com/pollen-robotics/microduck_rl.git
cd C:\Users\abdel\Pollen\microduck_rl
```

The upstream repo does **not** include the Windows helper files. Copy these files from this working folder into the fresh clone:

- `scripts\infer_policy_win.py` (full source in Appendix A below)
- `scripts\headless_check.py` (optional headless test; source is in this repo)
- `play_windows.cmd` (full source in Appendix B below)

### Step 3 — Create the playback-only virtual environment

```powershell
uv venv --python "C:\Program Files\Python312\python.exe" .venv-play
```

Or with standard Python venv:

```powershell
& 'C:\Program Files\Python312\python.exe' -m venv .venv-play
```

### Step 4 — Install the playback packages (pinned versions!)

Use exactly these pins. `mujoco` **must stay on 3.10.x**: MuJoCo 4.x changes the physics and `velstand.onnx` freezes in place (0.00 m/s).

With uv:

```powershell
uv pip install --python .venv-play\Scripts\python.exe mujoco==3.10.0 onnxruntime==1.32.0 numpy==2.5.5 huggingface_hub colorama
uv pip install --python .venv-play\Scripts\python.exe "better-actuator-models @ git+https://github.com/Rhoban/bam.git@xl330m288t-mg-rl"
```

With plain pip (fallback):

```powershell
.venv-play\Scripts\python.exe -m pip install --upgrade pip
.venv-play\Scripts\python.exe -m pip install mujoco==3.10.0 onnxruntime==1.32.0 numpy==2.5.5 huggingface_hub colorama
.venv-play\Scripts\python.exe -m pip install "better-actuator-models @ git+https://github.com/Rhoban/bam.git@xl330m288t-mg-rl"
```

> PowerShell note: `uv` prints progress to stderr, so PowerShell may show red `NativeCommandError` text and `Exit code: 1` even when it succeeded. Check the installed list instead: `uv pip list --python .venv-play\Scripts\python.exe`.

### Step 5 — Download the pre-trained ONNX policies

```powershell
cd C:\Users\abdel\Pollen\microduck_rl
New-Item -ItemType Directory -Force policies | Out-Null
curl.exe -L -o policies\velstand.onnx      https://huggingface.co/pollen-robotics/microduck-policies/resolve/main/velstand.onnx
curl.exe -L -o policies\roulade.onnx       https://huggingface.co/pollen-robotics/microduck-policies/resolve/main/roulade.onnx
curl.exe -L -o policies\alpha_walking.onnx https://huggingface.co/pollen-robotics/microduck-policies/resolve/main/alpha_walking.onnx
```

Alternatively with Python:

```powershell
.venv-play\Scripts\python.exe -c "from huggingface_hub import hf_hub_download as d; [d(repo_id='pollen-robotics/microduck-policies', filename=f, local_dir='policies') for f in ('velstand.onnx','roulade.onnx','alpha_walking.onnx')]"
```

Expected sizes: `velstand.onnx` 793705 bytes, `roulade.onnx` 793685 bytes, `alpha_walking.onnx` 793705 bytes. The repo is public — no Hugging Face token is needed for these files.

### Step 6 — Verify the installation

```powershell
.venv-play\Scripts\python.exe -c "import mujoco, onnxruntime, numpy, bam; print('mujoco', mujoco.__version__, '| ort', onnxruntime.__version__, '| numpy', numpy.__version__)"
```

Expected:

```
mujoco 3.10.0 | ort 1.32.0 | numpy 2.5.5
```

If you see `AttributeError: module 'mujoco' has no attribute '__version__'` or no `MjModel`, the environment has a broken/mixed MuJoCo install — fix with:

```powershell
uv pip install --python .venv-play\Scripts\python.exe --reinstall mujoco==3.10.0
```

Then run the **hidden-window walking check** (takes ~5 seconds, no GUI):

```powershell
.venv-play\Scripts\python.exe scripts\headless_check.py policies\velstand.onnx --vx 0.3 --seconds 3
```

Expected tail:

```
  t= 1.0s  x=+0.106 m  ...
  t= 2.0s  x=+0.250 m  ...
  t= 3.0s  x=+0.393 m  ...
RESULT: WALKING - moved x=+0.393 m, y=+0.064 m in 3.0 s (avg 0.13 m/s), upright.
```

If you see `STALLED` with `--vx 0.3`, jump to `SLOW_LAPTOP_SOLUTIONS.md` section "Duck does not walk / freezes".

### Step 7 — Run the viewer

```powershell
.\play_windows.cmd
```

or directly:

```powershell
.venv-play\Scripts\python.exe scripts\infer_policy_win.py --walking policies\velstand.onnx --standing policies\velstand.onnx --roulade policies\roulade.onnx --new-cmd-obs --lin-vel-x 0.3
```

---

## 4. Controls

Keys work **inside the MuJoCo window** (click it first) **or** in the console window.

| Key | Action |
|---|---|
| `UP` / `DOWN` | increase / decrease forward speed command (`lin_vel_x`, step 0.05, range -0.3 … 0.3 m/s) |
| `LEFT` / `RIGHT` | strafe left / right (`lin_vel_y`, ±0.2 m/s) |
| `A` / `E` | turn left / right (`ang_vel_z`, ±1.5 rad/s) |
| `SPACE` | coast — zero all commands (policy switches to standing) |
| `T` | pause / resume policy inference (motors hold last target while paused) |
| `R` | roulade / forward roll (auto-returns to walking after 2.0 s; press `SPACE` first for a clean standing start) |
| `P` | random push (sets trunk velocity to 1.0 m/s in a random direction) |
| `B` | toggle Body-pose mode: `UP/DOWN` Δz ±10 mm, `LEFT/RIGHT` Δpitch, `A/E` Δroll, `Z/S` Δyaw, `SPACE` reset |
| `H` | toggle Head mode: `Z/S` neck_pitch, `UP/DOWN` head_pitch, `LEFT/RIGHT` head_yaw, `A/E` head_roll, `SPACE` reset |
| `Q` | quit |

`G` (ground pick), `Y` (sit/sitstand/slope), `K` / `L` (kicks) only work if the matching ONNX policies are also passed via `--ground-pick`, `--sitstand` / `--sit`, `--kick-left`, `--kick-right`; the default `play_windows.cmd` does not load them.

The overlay in the MuJoCo window shows:

```
CONTROLS (this window or console):
  UP/DOWN walk faster/slower   LEFT/RIGHT strafe
  A/E turn    SPACE stop    T pause    R roulade    Q quit
speed 0.27 m/s   height 115 mm
```

`speed` is the instantaneous trunk speed in m/s; `height` is trunk height in mm.

---

## 5. What "working" looks like

Console telemetry prints once per second:

```
[vel 1s avg] achieved/cmd  fwd=+0.15/+0.30  lat=+0.01/+0.00 m/s  yaw=-0.02/+0.00 rad/s   trunk_z=117.3 mm
```

- **First 1–2 s:** stands up / settles at trunk height ~115 mm (may show `fwd=+0.10/+0.30` on the first line).
- **Then:** walks forward steadily; trunk height oscillates ~113–120 mm as the legs step.
- **`fwd ≈ +0.15` for a `+0.30` command is normal** — this policy tracks about half the commanded speed (documented in `docs/velstand_policy.md`), and it walks around 0.13–0.15 m/s in the CPU rehearsal. That is not an error.
- **`fwd=+0.00/+0.30` forever with `trunk_z=114.7 mm` constant** means it stalled — see the slow-laptop/troubleshooting guide.

Why `--lin-vel-x 0.3` and not 0.12 or 0.2? `velstand.onnx` has a known low-speed onset issue in `infer_policy.py` CPU rehearsal: it does not start walking from standstill at 0.2 m/s and below, but does at 0.3. `docs/velstand_policy.md` says the same.

---

## 6. Useful flags (upstream `infer_policy.py`)

| Flag | Meaning |
|---|---|
| `--walking FILE` | walking policy ONNX |
| `--standing FILE` | standing policy ONNX (`velstand.onnx` covers both) |
| `--roulade FILE` | roulade policy ONNX |
| `--new-cmd-obs` | unified 13D command observation (61D obs) — required for `velstand.onnx` and `roulade.onnx` |
| `--lin-vel-x 0.3` | initial forward velocity command |
| `--lin-vel-y`, `--ang-vel-z` | initial lateral / turn commands |
| `--action-scale`, `--mouth`, `--kp-fw`, `--vin`, `--vin-drop-gain` | override policy/actuator parameters (defaults are fine) |
| `--no-bam-delay` | disable the 3–6 physics-step BAM command delay — **do not use**: velstand stands still without it |
| `--no-bam` | fall back to XML PD actuators instead of BAM — **not** what the policies were trained with; don't use for normal playback |
| `--plastic-gears` | use all-plastic XL330 models (default is the production mix: metal-gear on hip pitches, knees, neck pitch) |
| `--debug` | print observations/actions/positions every control step (slow) |
| `--save-csv FILE` | save observations + actions to CSV |
| `--record FILE` | standby recording mode (policy enabled after 1 s) |

Do **not** pass `--raw-accelerometer`: policies were trained with projected gravity, and that is the default in the wrapper path.

---

## 7. Files in this playback kit

| File | Purpose |
|---|---|
| `play_windows.cmd` | double-click launcher (sets the correct flags and runs the wrapper) |
| `scripts/infer_policy_win.py` | Windows launcher: stubs `termios`/`tty`, `msvcrt` + viewer-window key input, Unicode-safe stdout, camera tracking, HUD overlay, brings window to front, calls upstream `scripts/infer_policy.py` unmodified |
| `scripts/headless_check.py` | no-window diagnostic: steps physics and reports whether the ONNX policy walks |
| `policies/velstand.onnx` | walk + stand policy |
| `policies/roulade.onnx` | forward-roll policy |
| `policies/alpha_walking.onnx` | older walking policy (optional) |
| `.venv-play/` | playback-only Python environment (not needed on a fresh PC until you recreate it) |
| `SLOW_LAPTOP_SOLUTIONS.md` | troubleshooting + performance guide for slow laptops |

---

## 8. Quick troubleshooting index

| Problem | See |
|---|---|
| Window not visible / behind terminal | `SLOW_LAPTOP_SOLUTIONS.md` § "No window / nothing on screen" |
| Duck stands still, `fwd=+0.00` | § "Duck does not walk / freezes" |
| Duck falls over / tips | § "Duck falls over" |
| Laptop hot, choppy, swapping | § "Low RAM / laptop crawling" |
| Keys don't work | § "Keyboard does not control the robot" |
| Install/download fails | § "Install or download problems" |
| Need to train or render a video | § "Training, fine-tuning and video rendering" |

---

## Appendix A — `scripts/infer_policy_win.py` (full source)

```python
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
```

---

## Appendix B — `play_windows.cmd` (full source)

```bat
@echo off
setlocal
cd /d "%~dp0"
title Microduck MuJoCo Playback
echo Starting Microduck in MuJoCo CPU playback...
echo.
echo Keys work in the MuJoCo window itself (or in THIS black window):
echo   UP / DOWN arrows : walk faster / slower
echo   LEFT / RIGHT     : strafe        A / E : turn left / right
echo   SPACE            : coast (stop)  T     : pause/resume policy
echo   R                : roulade (forward roll)
echo   Q                : quit
echo.
.venv-play\Scripts\python.exe scripts\infer_policy_win.py --walking policies\velstand.onnx --standing policies\velstand.onnx --roulade policies\roulade.onnx --new-cmd-obs --lin-vel-x 0.3
if errorlevel 1 pause
endlocal
```
