"""命令行：``python -m sun2024_core`` 或安装后的 ``sun2024-core``。"""

from __future__ import annotations

import argparse
from pathlib import Path

from sun2024_core.api import load_schedule_npz, run_closed_loop
from sun2024_core.params import SimParams
from sun2024_core.plant import ratio_l43
from sun2024_core.plotting import _can_show_interactive, plot_closed_loop, plot_control_increments


def main() -> None:
    ap = argparse.ArgumentParser(description="收缩视界 NMPC 闭环（名义模型、无滤波）")
    ap.add_argument(
        "--schedule",
        type=str,
        required=True,
        help="含 u 或 u_opt 的 .npz（历史 Step1 输出格式）",
    )
    ap.add_argument("--mctr", type=int, default=12, help="控制步数")
    ap.add_argument("--live", action="store_true", help="实时曲线（勿使用 MPLBACKEND=Agg）")
    ap.add_argument(
        "--show",
        action="store_true",
        help="结束后弹窗并阻塞（默认只保存 PNG）",
    )
    ap.add_argument(
        "--fig-dir",
        type=str,
        default="",
        help="图保存目录（默认：npz 所在目录下的 outputs/figures）",
    )
    args = ap.parse_args()

    npz = Path(args.schedule).resolve()
    _ = load_schedule_npz(npz)
    p = SimParams()
    p.mctr_steps = max(1, args.mctr)

    out = run_closed_loop(
        npz,
        p=p,
        live_plot=args.live,
        live_pause_s=0.12,
    )

    r_tar = float(out["ratio_target"])
    r_end = ratio_l43(float(out["y_final"][0]), float(out["y_final"][3]))
    print("Target L43 (nominal ref.):", r_tar)
    print("Final plant L43:", r_end, "| error:", r_end - r_tar)

    if args.fig_dir:
        fig_dir = Path(args.fig_dir)
    else:
        fig_dir = npz.parent / "outputs" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    want_show = bool(args.show) and _can_show_interactive()
    plot_closed_loop(out, save_path=fig_dir / "closed_loop_overview.png", show=want_show)
    plot_control_increments(out, save_path=fig_dir / "closed_loop_deltaT.png", show=want_show)
    print("Figures:", fig_dir)

    if want_show:
        import matplotlib.pyplot as plt

        plt.show(block=True)


if __name__ == "__main__":
    main()
