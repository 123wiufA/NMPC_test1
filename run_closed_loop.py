"""演示：内置决策向量跑闭环（无需 Step1/MOO）。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np

from sun2024_core.api import load_schedule_npz
from sun2024_core.closed_loop import closed_loop_demo
from sun2024_core.decision import mt_from_u, pack
from sun2024_core.params import SimParams
from sun2024_core.plant import ratio_l43
from sun2024_core.plotting import _can_show_interactive, plot_closed_loop, plot_control_increments


def main() -> None:
    ap = argparse.ArgumentParser(
        description="闭环演示：可用现有 .npz（u / u_opt）作为初始决策，或省略则用内置向量。",
    )
    ap.add_argument(
        "--schedule",
        "-s",
        type=str,
        default="",
        help="含 u 或 u_opt 的 .npz（如 Step1 的 step1_terminal_targets.npz、u_opt_last.npz）；省略则使用内置演示 u",
    )
    ap.add_argument(
        "--mctr",
        type=int,
        default=None,
        help="NMPC 控制步数（默认：提供 .npz 时为 12，否则为 6）",
    )
    ap.add_argument("--live", action="store_true", help="实时刷新曲线（勿使用 MPLBACKEND=Agg）")
    ap.add_argument(
        "--show",
        action="store_true",
        help="仿真结束后弹出图窗并阻塞（需关闭窗口后进程才退出；默认只保存 PNG 不弹窗）",
    )
    args = ap.parse_args()

    p = SimParams()
    if args.schedule:
        sched_path = Path(args.schedule).expanduser().resolve()
        bundle = load_schedule_npz(sched_path)
        u = bundle.u
        p.mt_segments = mt_from_u(u)
        p.mctr_steps = max(1, int(args.mctr)) if args.mctr is not None else 12
    else:
        p.mctr_steps = max(1, int(args.mctr)) if args.mctr is not None else 6
        mt = p.mt_segments
        r_seed = 0.04
        T0 = 333.15
        tf = 3_600.0
        delta_ts = np.full(mt, -12.0 / mt)
        u = pack(r_seed, T0, tf, delta_ts)
    out = closed_loop_demo(p, u, live_plot=args.live, live_pause_s=0.1)
    print("Final ratio (L43 proxy):", ratio_l43(float(out["y_final"][0]), float(out["y_final"][3])))
    print("Target (mu0, mu3):", out["targets"])
    r_tar = float(out["ratio_target"])
    r_end = ratio_l43(float(out["y_final"][0]), float(out["y_final"][3]))
    print("Target L43 (nominal ref):", r_tar)
    print("Final plant L43:", r_end, "| error:", r_end - r_tar)

    out_dir = Path(__file__).resolve().parent / "outputs" / "figures"
    want_show = bool(args.show) and _can_show_interactive()
    plot_closed_loop(out, save_path=out_dir / "closed_loop_overview.png", show=want_show)
    plot_control_increments(out, save_path=out_dir / "closed_loop_deltaT.png", show=want_show)
    print("Figures saved under:", out_dir)
    if want_show:
        import matplotlib.pyplot as plt

        plt.show(block=True)


if __name__ == "__main__":
    main()
