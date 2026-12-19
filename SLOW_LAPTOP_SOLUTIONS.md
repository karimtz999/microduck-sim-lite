# Microduck Simulation on a Slow Laptop — All Fixes & Workarounds

Practical guide for running the Microduck MuJoCo simulation on low-end Windows laptops (dual-core CPU, 8 GB RAM, Intel integrated graphics, no NVIDIA GPU). It covers setup, performance tuning, every failure mode seen so far, and what to do instead of local training.

Companion document: **`START_HERE_PLAYBACK_WINDOWS.md`** (full from-scratch setup).

---

## TL;DR — the 10 rules that make it work

1. Use the **playback-only** environment (`.venv-play`), **never** a full `uv sync` on the slow laptop.
2. Pin **`mujoco==3.10.0`** — MuJoCo 4.x makes `velstand.onnx` freeze (0.00 m/s).
3. Use **`--lin-vel-x 0.3`** — `velstand.onnx` does not start walking at 0.12–0.2 m/s in CPU rehearsal.
4. Keep **`--new-cmd-obs`** and the **BAM command delay** enabled (do not pass `--no-bam-delay` or `--no-bam`).
5. Close browsers, Docker Desktop, Teams, OneDrive and other RAM hogs before launching.
6. Use `play_windows.cmd` (wrapper handles Windows keyboard/Unicode/window issues).
7. Run **one viewer at a time**; kill stale `python.exe` viewers before retrying.
8. Expect **~0.15 m/s achieved for a 0.30 m/s command** — that is the policy, not a bug.
9. Do **not** train or render videos locally — use **Kaggle T4 x2** (free) and bring back the ONNX.
10. If the window is not visible, click it in the taskbar / use the wrapper's auto-foreground; if it is blank, update/reinstall the pinned MuJoCo.

---

## Reference machine (what "slow laptop" means here)

| Component | Value |
|---|---|
| Laptop | Dell Latitude 5480 |
| CPU | Intel Core i5-6200U (2 cores / 4 threads) |
| RAM | 8 GB (~2.5 GB free with the desktop idle) |
| GPU | Intel HD Graphics 520 (no CUDA, no NVIDIA) |
| OS | Windows 10 22H2 build 19045 |
| Disk free | ~25 GB |
| Viewer footprint | ~1.1–1.3 GB RAM, ~1 CPU core at 50 Hz |
| Result | Runs the pre-trained policy in real time at 50 Hz |

If your machine is similar, everything below applies. If it is weaker (4 GB RAM, HDD), use the headless check and expect to close everything else.

---

## 1. One-time setup (condensed)

Run in **PowerShell**:

```powershell
cd C:\Users\abdel\Pollen
git clone https://github.com/pollen-robotics/microduck_rl.git
cd microduck_rl

uv venv --python "C:\Program Files\Python312\python.exe" .venv-play
uv pip install --python .venv-play\Scripts\python.exe mujoco==3.10.0 onnxruntime==1.32.0 numpy==2.5.5 huggingface_hub colorama
uv pip install --python .venv-play\Scripts\python.exe "better-actuator-models @ git+https://github.com/Rhoban/bam.git@xl330m288t-mg-rl"

New-Item -ItemType Directory -Force policies | Out-Null
curl.exe -L -o policies\velstand.onnx https://huggingface.co/pollen-robotics/microduck-policies/resolve/main/velstand.onnx
curl.exe -L -o policies\roulade.onnx  https://huggingface.co/pollen-robotics/microduck-policies/resolve/main/roulade.onnx
```

Copy `scripts\infer_policy_win.py`, `scripts\headless_check.py` and `play_windows.cmd` from this folder if you cloned upstream fresh (upstream does not contain them; the full sources are in `START_HERE_PLAYBACK_WINDOWS.md`).

Verify:

```powershell
.venv-play\Scripts\python.exe -c "import mujoco, onnxruntime, numpy; print(mujoco.__version__, onnxruntime.__version__, numpy.__version__)"
# expected: 3.10.0 1.32.0 2.5.5

.venv-play\Scripts\python.exe scripts\headless_check.py policies\velstand.onnx --vx 0.3 --seconds 3
# expected: RESULT: WALKING ... upright.
```

Then run:

```powershell
.\play_windows.cmd
```

---

## 2. Performance setup for slow laptops

### 2.1 Free the RAM before launching

```powershell
Get-CimInstance Win32_OperatingSystem |
  Select-Object @{n='TotalGB';e={[math]::Round($_.TotalVisibleMemorySize/1MB,1)}},
                @{n='FreeGB';e={[math]::Round($_.FreePhysicalMemory/1MB,1)}}

Get-Process | Sort-Object WorkingSet64 -Descending |
  Select-Object -First 12 Name, Id, @{n='MB';e={[math]::Round($_.WorkingSet64/1MB)}}
```

Close the top consumers manually (save your work first). Typical hogs: Edge/Chrome (1–3 GB), Docker Desktop + WSL (1–4 GB), Teams, OneDrive, Spotify, Adobe apps, Windows Widgets.

If you want to close a browser from the terminal (this **will discard unsaved tabs**):

```powershell
Stop-Process -Name msedge   -Force -ErrorAction SilentlyContinue
Stop-Process -Name chrome   -Force -ErrorAction SilentlyContinue
Stop-Process -Name Docker Desktop -Force -ErrorAction SilentlyContinue
```

Docker/WSL is **not** needed for this simulation. Keep it closed.

### 2.2 Use the right power profile

```powershell
powercfg /list
powercfg /setactive SCHEME_MIN
```

`SCHEME_MIN` is the High Performance alias on most systems. If it errors, use the GUID printed by `powercfg /list` for High performance. Keep the charger plugged in; Windows may throttle the CPU on battery.

### 2.3 Keep the viewer window small

Drag the MuJoCo window corner to make it smaller (e.g. 800×600 instead of full screen). Rendering cost scales with pixels. The camera keeps the duck centered, so a small window is still perfectly usable.

Optional, force the GLFW backend explicitly:

```powershell
$env:MUJOCO_GL = 'glfw'
.\play_windows.cmd
```

### 2.4 Do not run the full training environment locally

Do **not** run these on the slow laptop:

```powershell
uv sync                 # installs torch + mujoco-warp + mjlab: multiple GB, heavy RAM
uv run train ...        # needs an NVIDIA CUDA GPU
uv run scripts/render_policy.py ...   # needs torch/mjlab + EGL; Linux/Kaggle job
```

The playback venv only needs ~150 MB of packages (plus ~250 MB for MuJoCo/ONNX Runtime). The full stack is many GB and will thrash an 8 GB machine.

### 2.5 Run one instance only

Two viewers = two physics loops = ~2.5 GB RAM and two CPU cores. Before relaunching, check for stale processes:

```powershell
Get-Process python -ErrorAction SilentlyContinue |
  Where-Object { $_.MainWindowTitle -like 'MuJoCo*' } |
  Select-Object Id, MainWindowTitle, @{n='MB';e={[math]::Round($_.WorkingSet64/1MB)}}
```

Close them with the window's X button, press `Q` in the console, or:

```powershell
Get-Process python -ErrorAction SilentlyContinue |
  Where-Object { $_.MainWindowTitle -like 'MuJoCo*' } |
  Stop-Process -Force
```

Never kill every `python.exe` blindly — you may kill unrelated work. Filter by the `MuJoCo` window title.

---

## 3. Symptom → fix table

| Symptom | Most likely cause | Fix |
|---|---|---|
| No window at all / terminal covers it | Window opened behind the terminal | Click the MuJoCo taskbar icon, `Alt+Tab`; use the updated wrapper (auto-foreground); or relaunch `play_windows.cmd` |
| Window exists but is blank/black | Broken/mixed MuJoCo install | Reinstall pinned MuJoCo (see §4.7) |
| Duck stands still forever, `fwd=+0.00/+0.30`, `trunk_z≈114.7 mm` | Command too low (0.12/0.2) for CPU rehearsal | Launch with `--lin-vel-x 0.3` (already in `play_windows.cmd`) |
| Policy outputs almost zero, duck frozen at any speed | MuJoCo 4.x installed | `uv pip install --python .venv-play\Scripts\python.exe --reinstall mujoco==3.10.0` |
| Duck walks but falls after a few seconds | Normal sim instability / too aggressive turning | Press `SPACE`, then `UP` to restart walking; turn with short `A`/`E` taps; restart if it fell badly |
| Duck spins in place | Turn command left at ±1.5 rad/s | Press `SPACE` (coast) or `A`/`E` to cancel |
| Keys do nothing | Focus is in the terminal, or old wrapper without viewer key callback | Click the MuJoCo window first; use the current `infer_policy_win.py` (Appendix A of the start guide) |
| Keys work in window but not console | Console not a TTY (started from an IDE/background task) | Run `play_windows.cmd` from a normal CMD/PowerShell window; window keys still work |
| `UnicodeEncodeError: 'charmap' codec can't encode character '\u0394'` | cp1252 console vs Δ/± in upstream prints | Use the wrapper (reconfigures stdout/stderr); or `$env:PYTHONIOENCODING='utf-8'; chcp 65001` |
| `NameError: name 'TCSAFLUSH' is not defined` / `ModuleNotFoundError: termios` | Running upstream `infer_policy.py` on Windows | Run `scripts/infer_policy_win.py`, not `infer_policy.py` |
| `ModuleNotFoundError: No module named 'bam'` | BAM actuator package missing | Install `better-actuator-models` from the pinned git branch (§1) |
| `ModuleNotFoundError: No module named 'mujoco'` | Wrong interpreter | Use `.venv-play\Scripts\python.exe` explicitly |
| `AttributeError: module 'mujoco' has no attribute 'MjModel'` / `__version__` missing | Half-uninstalled MuJoCo 4.x / namespace-package leftovers | `uv pip install --python .venv-play\Scripts\python.exe --reinstall mujoco==3.10.0` |
| `uv` prints red `NativeCommandError` but install worked | uv writes progress to stderr; PowerShell treats it as an error | Ignore, verify with `uv pip list --python .venv-play\Scripts\python.exe` |
| pip download stalls / times out | Slow network | Retry; uv reuses its cache; download policies with `curl.exe` (only ~0.8 MB each) |
| Laptop becomes unresponsive / disk thrashing | RAM exhausted, Windows swapping | Close apps, one viewer only, add virtual memory if needed, reboot |
| CPU 100 %, choppy motion | Dual-core saturated by other apps | Close background apps, High Performance plan, smaller window, one viewer |
| Viewer closes immediately | Python exception (missing package/ONNX) | Run the command directly in PowerShell to see the traceback; `play_windows.cmd` already pauses on error |

---

## 4. Detailed fixes

### 4.1 No window / nothing on screen

The MuJoCo passive viewer sometimes opens **behind** the terminal or is not focused.

1. Look at the taskbar for a window named **`MuJoCo : scene`** and click it.
2. Or press `Alt+Tab`.
3. The current `scripts/infer_policy_win.py` calls `ShowWindow` + `SetForegroundWindow` on startup, so the window comes to the front automatically.
4. If the window is minimized/offscreen, use `Win+Up` after focusing it, or right-click the taskbar icon → **Move** → arrow keys.
5. Confirm the process is alive and has a window:

   ```powershell
   Get-Process python -ErrorAction SilentlyContinue |
     Select-Object Id, Responding, MainWindowTitle, @{n='MB';e={[math]::Round($_.WorkingSet64/1MB)}}
   ```

   A healthy run shows `MainWindowTitle = MuJoCo : scene` and ~1000–1300 MB.

6. If the process exists but there is no window title, the viewer failed to create a GL context. Reinstall the pinned MuJoCo and check that your graphics driver is installed:

   ```powershell
   Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion
   ```

### 4.2 Duck does not walk / freezes (`fwd=+0.00`)

Two independent causes, check them in this order.

**A. Command too low for the CPU rehearsal.** `velstand.onnx` does not start walking from standstill at 0.12 or 0.2 m/s in `infer_policy.py`; it does at 0.3. This is documented in `docs/velstand_policy.md`.

```powershell
.venv-play\Scripts\python.exe scripts\infer_policy_win.py --walking policies\velstand.onnx --standing policies\velstand.onnx --roulade policies\roulade.onnx --new-cmd-obs --lin-vel-x 0.3
```

Try `0.25` … `0.4` if needed. At 0.3 the expected telemetry is `fwd=+0.15/+0.30` and `trunk_z` oscillating 113–120 mm.

**B. Wrong MuJoCo version.** MuJoCo 4.x changes contact/constraint behavior enough that the policy outputs collapse to near zero and the duck stands frozen.

```powershell
.venv-play\Scripts\python.exe -c "import mujoco; print(mujoco.__version__)"
# must print 3.10.0
```

Fix:

```powershell
uv pip install --python .venv-play\Scripts\python.exe --reinstall mujoco==3.10.0
uv pip list --python .venv-play\Scripts\python.exe | findstr mujoco
```

Only `mujoco 3.10.0` should be listed. If you see `mujoco-core`, `mujoco-studio` or `mujoco-studio-wasm` at 4.x, reinstall as above (do not mix 4.x and 3.10 files in the same environment).

**C. BAM delay disabled.** Policies were trained with a 3–6 physics-step command delay. Do **not** pass `--no-bam-delay` (velstand stands still without it). Do not pass `--no-bam` either; the XML PD actuators are not what the policy was trained with.

**D. Wrong observation type.** Do not pass `--raw-accelerometer`; policies use projected gravity (the default in the wrapper).

Quick no-GUI confirmation:

```powershell
.venv-play\Scripts\python.exe scripts\headless_check.py policies\velstand.onnx --vx 0.3 --seconds 3
```

- `RESULT: WALKING` → the policy/environment is fine; the problem is the viewer/flags.
- `RESULT: STALLED` → environment problem: check MuJoCo version and that you used `--vx 0.3`.

### 4.3 Duck falls over or is unstable

The CPU rehearsal is not a perfect match to the training simulator; occasional falls happen, especially while turning at 1.5 rad/s.

- Press `SPACE` to zero all commands and let the standing policy recover.
- Use short taps of `A`/`E` for turning; don't hold a full-speed turn while walking.
- Start from `--lin-vel-x 0.3`; very low commands can cause gait-onset instability.
- If it fell and cannot get up, press `Q` and relaunch `play_windows.cmd`.
- Keep the simulation at real-time speed (the script sleeps to hold 50 Hz). Running other heavy apps can cause irregular timing and more falls.
- Do not add `--foot-friction` / `--foot-solref` overrides unless you are deliberately testing them.

### 4.4 Keyboard does not control the robot

The upstream script reads keys from the **console**. The Windows wrapper adds support for the **MuJoCo window** too.

- Click the MuJoCo window once, then press arrows/letters.
- Or click the black console window (`play_windows.cmd` window) and press keys there.
- If you launched Python from an IDE, a background task or a non-interactive shell, console keys are disabled (the wrapper prints a warning); use the MuJoCo window keys.
- `T` pauses policy inference (motors hold position). Press `T` again to resume.
- `SPACE` sets all commands to zero and the standing policy takes over; that can look like "controls stopped".
- Make sure you are running `scripts/infer_policy_win.py` (not upstream `infer_policy.py`).

### 4.5 Unicode / codec errors

Symptom:

```
UnicodeEncodeError: 'charmap' codec can't encode character '\u0394' ...
```

The upstream help text contains `Δ`, `±`, `°`, `—`. Fixes:

- Use the wrapper (it calls `sys.stdout.reconfigure(errors="replace")`), or
- In the console before launching:

  ```powershell
  $env:PYTHONIOENCODING = 'utf-8'
  chcp 65001
  ```

### 4.6 `termios` / `tty` errors

`infer_policy.py` imports Unix-only modules. On Windows, run the wrapper:

```powershell
.venv-play\Scripts\python.exe scripts\infer_policy_win.py --walking policies\velstand.onnx ...
```

The wrapper stubs `termios`/`tty` and replaces the key reader with an `msvcrt` one. Do not patch the upstream file.

### 4.7 Broken MuJoCo install

Symptoms:

- `module 'mujoco' has no attribute 'MjModel'`
- `module 'mujoco' has no attribute '__version__'`
- Blank viewer
- `mujoco 4.2.0` in `uv pip list` instead of `3.10.0`

Fix:

```powershell
uv pip install --python .venv-play\Scripts\python.exe --reinstall mujoco==3.10.0
.venv-play\Scripts\python.exe -c "import mujoco; m=mujoco.MjModel.from_xml_path('src/mjlab_microduck/robot/microduck/scene.xml'); print('ok', m.njnt, m.nu)"
```

Expected: `ok 16 15`. If the reinstall cannot overwrite files because a viewer is still running, close the viewer first (Windows locks loaded DLLs), then reinstall.

### 4.8 Install / download problems

- `uv` red text and exit code 1 on PowerShell is usually harmless stderr noise. Verify with `uv pip list`.
- If a package is missing, install again explicitly:

  ```powershell
  uv pip install --python .venv-play\Scripts\python.exe mujoco==3.10.0 onnxruntime==1.32.0 numpy==2.5.5
  uv pip install --python .venv-play\Scripts\python.exe "better-actuator-models @ git+https://github.com/Rhoban/bam.git@xl330m288t-mg-rl"
  ```

- Git-based install requires Git for Windows (`git --version`).
- Slow/blocked PyPI: retry (uv caches downloads), or use a mirror if your network requires one.
- Policies are public; no Hugging Face token needed. If `curl.exe` is missing (very old Windows), use the Python `huggingface_hub` snippet in the start guide.
- Confirm Python is 64-bit:

  ```powershell
  .venv-play\Scripts\python.exe -c "import struct; print(struct.calcsize('P')*8)"
  # 64
  ```

### 4.9 Low RAM / laptop crawling

- Close browsers, Docker Desktop, WSL, Teams, OneDrive, Spotify, games.
- Keep only: terminal + MuJoCo viewer (~1.2 GB).
- Do not run `uv sync` or a training job in parallel.
- Check free memory and the page file:

  ```powershell
  Get-CimInstance Win32_OperatingSystem | Select-Object @{n='FreeGB';e={[math]::Round($_.FreePhysicalMemory/1MB,1)}}
  Get-CimInstance Win32_PageFileUsage | Select-Object Name, AllocatedBaseSize, CurrentUsage
  ```

- If free RAM is below ~500 MB, the machine will swap and the simulation will stutter/fall. Close more apps or reboot.
- Windows can grow the page file automatically; if it is disabled, re-enable **System Properties → Advanced → Performance → Advanced → Virtual memory**.
- Disable the MuJoCo viewer's extra UI panels: `infer_policy.py` already launches with `show_left_ui=False, show_right_ui=False`, so the overlay is the only extra drawing.

### 4.10 CPU / GPU load, choppy motion

- Plug in the charger and use High Performance power mode (§2.2).
- Close CPU hogs: antivirus scans, Windows Update, browsers with many tabs, OBS, video calls.
- Shrink the viewer window (§2.3).
- The simulation is intentionally real-time (50 Hz). If the CPU cannot keep up, motion slows but the physics remains stable; the script prints telemetry once per simulated second, so slow wall-clock is normal on weak CPUs.
- Integrated Intel HD 520 is enough for this scene; if the window is black, update the Intel graphics driver.
- Do not enable MuJoCo's shadow/reflection options or high-resolution rendering; defaults are already light.

### 4.11 Remote / headless / SSH

No display available? Use the headless check:

```powershell
.venv-play\Scripts\python.exe scripts\headless_check.py policies\velstand.onnx --vx 0.3 --seconds 6
```

It runs the same physics/policy path and prints position/height per second. On Linux servers without a display, the viewer will not open; use the headless check or Kaggle for rendering.

### 4.12 Training, fine-tuning and video rendering

**Do not train on the slow laptop.** Training uses `mjlab` + MuJoCo Warp + PyTorch and requires an NVIDIA CUDA GPU. CPU training is impractically slow, and installing the stack can exhaust 8 GB RAM and 25 GB disk.

Use **Kaggle** with **GPU T4 x2** (free tier) and Internet enabled:

```bash
git clone https://github.com/pollen-robotics/microduck_rl.git
cd microduck_rl
uv sync

# 1) smoke test (cheap, catches config errors)
uv run train Mjlab-Velocity-Flat-MicroDuck --env.scene.num-envs 64 --agent.max_iterations 5

# 2) fine-tune from a published training bundle (see docs/training_checkpoints.md)
MICRODUCK_WARM_START=1 uv run train <TASK_ID> \
  --init-checkpoint hf://pollen-robotics/microduck-training/bundles/<experiment>/<run>_<iteration> \
  --env.scene.num-envs 1024

# 3) export ONNX (normalizer is baked in — never hand-convert)
uv run scripts/export.py <TASK_ID> --checkpoint-file <path/to/model_XXXX.pt> --onnx-file /kaggle/working/policy.onnx
```

Download the resulting `.onnx` from `/kaggle/working`, put it in `policies\`, and run it locally with:

```powershell
.venv-play\Scripts\python.exe scripts\infer_policy_win.py --walking policies\my_policy.onnx --standing policies\my_policy.onnx --new-cmd-obs --lin-vel-x 0.3
```

Video rendering (`scripts/render_policy.py`) also needs the full torch/mjlab stack and EGL, so run it on Kaggle/Linux, not on the laptop:

```bash
MUJOCO_GL=egl uv run scripts/render_policy.py velstand policies/velstand.onnx out.mp4
```

More details: `README.md`, `docs/training_checkpoints.md`, `AGENTS.md`.

---

## 5. PowerShell command cheat sheet

```powershell
# --- go to the project ---
cd C:\Users\abdel\Pollen\microduck_rl

# --- run the simulation ---
.\play_windows.cmd

# --- run with an explicit command (same thing) ---
.venv-play\Scripts\python.exe scripts\infer_policy_win.py --walking policies\velstand.onnx --standing policies\velstand.onnx --roulade policies\roulade.onnx --new-cmd-obs --lin-vel-x 0.3

# --- headless walking check (no window) ---
.venv-play\Scripts\python.exe scripts\headless_check.py policies\velstand.onnx --vx 0.3 --seconds 3

# --- package versions ---
.venv-play\Scripts\python.exe -c "import mujoco, onnxruntime, numpy; print('mujoco', mujoco.__version__, '| ort', onnxruntime.__version__, '| numpy', numpy.__version__)"
uv pip list --python .venv-play\Scripts\python.exe

# --- fix MuJoCo version ---
uv pip install --python .venv-play\Scripts\python.exe --reinstall mujoco==3.10.0

# --- system info ---
Get-CimInstance Win32_OperatingSystem | Select-Object @{n='TotalGB';e={[math]::Round($_.TotalVisibleMemorySize/1MB,1)}}, @{n='FreeGB';e={[math]::Round($_.FreePhysicalMemory/1MB,1)}}
Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion
Get-PSDrive C
powercfg /list

# --- find/kill only MuJoCo viewer processes ---
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like 'MuJoCo*' } | Select-Object Id, MainWindowTitle
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like 'MuJoCo*' } | Stop-Process -Force

# --- top RAM consumers ---
Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 12 Name, Id, @{n='MB';e={[math]::Round($_.WorkingSet64/1MB)}}
```

---

## 6. What is normal (don't "fix" these)

| Observation | Meaning |
|---|---|
| `fwd=+0.15/+0.30` | Normal: policy tracks about half the commanded speed |
| `trunk_z` between 113 and 120 mm while walking | Normal stepping/bobbing |
| `trunk_z ≈ 114.7 mm`, `fwd=+0.00` at 0.12–0.2 m/s | Low-speed stall in CPU rehearsal — use 0.3 |
| First telemetry line shows `fwd=+0.10/+0.30` | Gait onset; it speeds up on the next lines |
| Slight yaw drift `yaw=-0.02…-0.08` | Normal for this policy in CPU sim |
| Viewer uses ~1.1–1.3 GB RAM | Normal |
| `uv` shows red stderr / exit code 1 on PowerShell | Usually harmless; verify installed packages |
| `WARNING: stdin is not a TTY` | Console keys disabled, but MuJoCo-window keys still work |

---

## 7. If all else fails — reset cleanly

```powershell
cd C:\Users\abdel\Pollen\microduck_rl

# 1) close any running viewer
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like 'MuJoCo*' } | Stop-Process -Force

# 2) verify/repair the playback environment
uv pip install --python .venv-play\Scripts\python.exe --reinstall mujoco==3.10.0
.venv-play\Scripts\python.exe scripts\headless_check.py policies\velstand.onnx --vx 0.3 --seconds 3

# 3) relaunch
.\play_windows.cmd
```

If the headless check says `WALKING` but the window is still empty, the problem is graphics/driver/window focus, not the policy. If the headless check says `STALLED`, the problem is the Python environment or the ONNX file — re-check the pinned versions and re-download `velstand.onnx`.
