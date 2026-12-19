#!/usr/bin/env python3
"""Quick headless check of Microduck CPU policy playback (no MuJoCo window).

Runs the same model + BAM actuators + command delay + ONNX policy setup as
scripts/infer_policy_win.py, steps physics directly, and prints how far the
robot moved. Useful on slow laptops or remote sessions to confirm that a policy
actually walks (and to compare MuJoCo / package versions) without opening a
window.

Usage:
    .venv-play\\Scripts\\python.exe scripts\\headless_check.py policies\\velstand.onnx --vx 0.3 --seconds 6
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src"))
os.chdir(REPO)
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="replace")

import infer_policy_win as W  # installs termios/tty stubs + import path on Windows

ip = W.ip
import mujoco
import numpy as np


def main():
    ap = argparse.ArgumentParser(description="Headless Microduck ONNX walking check")
    ap.add_argument("onnx", help="ONNX policy, e.g. policies\\velstand.onnx")
    ap.add_argument("--vx", type=float, default=0.3, help="forward velocity command (default 0.3)")
    ap.add_argument("--seconds", type=float, default=6.0, help="simulated seconds (default 6)")
    ap.add_argument("--no-bam-delay", action="store_true", help="disable BAM command delay")
    args = ap.parse_args()

    print(f"MuJoCo {getattr(mujoco, '__version__', '?')} | onnxruntime {__import__('onnxruntime').__version__} "
          f"| numpy {np.__version__}")
    bam_model = ip.load_bam_model(ip.BAM_KP_FW, 7.4, None)
    model, data, bam_ctrl, _ = ip.load_mujoco_with_bam(
        ip.MICRODUCK_XML, bam_model, 0.005, 0.1, ip.BAM_VIN_MIN,
        per_joint_motors=ip.BAM_PER_JOINT_MOTORS)
    policy = ip.PolicyInference(
        model, data, bam_ctrl=bam_ctrl,
        walking_onnx_path=args.onnx, standing_onnx_path=args.onnx,
        action_scale=1.0, new_cmd_obs=True, use_projected_gravity=True)
    policy.set_vel_cmd(args.vx, 0.0, 0.0)

    jid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "trunk_base_freejoint")
    qa = int(model.jnt_qposadr[jid])
    data.qpos[qa:qa + 3] = [0.0, 0.0, 0.125]
    data.qpos[qa + 3:qa + 7] = [1.0, 0.0, 0.0, 0.0]
    for i, qi in enumerate(policy.joint_qpos_indices):
        data.qpos[qi] = policy.default_pose[i]
    policy.set_mouth(ip.MOUTH_CLOSED)
    mj = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "mouth")
    if mj >= 0:
        data.qpos[model.jnt_qposadr[mj]] = policy.mouth_cmd
    bam_ctrl.reset(data.qpos)
    if not args.no_bam_delay:
        policy.bam_delay = ip.BamCommandDelay(ip.BAM_DELAY_MIN_LAG, ip.BAM_DELAY_MAX_LAG)
        policy.bam_delay.reset(policy.full_targets(policy.default_pose))
    policy.set_position_targets(policy.default_pose)
    mujoco.mj_forward(model, data)

    steps = int(args.seconds / 0.02)
    print(f"Stepping {args.seconds:.1f} s at 50 Hz (vx={args.vx:+.2f} m/s, delay={'off' if args.no_bam_delay else 'on'})...")
    xs, ys = [], []
    for k in range(steps):
        action = policy.infer()
        policy.apply_action(action)
        for _ in range(4):
            if policy.bam_delay is not None:
                policy.bam_delay.apply(bam_ctrl)
            bam_ctrl.update()
            mujoco.mj_step(model, data)
        xs.append(float(data.qpos[qa]))
        ys.append(float(data.qpos[qa + 1]))
        if (k + 1) % 50 == 0:
            qw = float(data.qpos[qa + 3])
            print(f"  t={(k + 1) * 0.02:4.1f}s  x={xs[-1]:+.3f} m  y={ys[-1]:+.3f} m  z={data.qpos[qa + 2] * 1000:5.1f} mm  qw={qw:+.2f}")

    dx, dy = xs[-1] - xs[0], ys[-1] - ys[0]
    dist = float(np.hypot(dx, dy))
    upright = float(data.qpos[qa + 3]) > 0.5
    if dist > 0.2 and upright:
        print(f"RESULT: WALKING — moved x={dx:+.3f} m, y={dy:+.3f} m in {args.seconds:.1f} s "
              f"(avg {dist / args.seconds:.2f} m/s), upright.")
    else:
        print(f"RESULT: STALLED/FELL — moved x={dx:+.3f} m, y={dy:+.3f} m in {args.seconds:.1f} s, "
              f"upright={upright}. For velstand.onnx try --vx 0.3 (low speeds stall in CPU rehearsal).")


if __name__ == "__main__":
    main()
