"""对外 API：从 ``.npz`` 读入决策向量并运行闭环（默认 ``closed_loop_demo``）。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from sun2024_core.closed_loop import closed_loop_demo
from sun2024_core.decision import mt_from_u
from sun2024_core.interfaces import ClosedLoopRunner
from sun2024_core.params import SimParams


@dataclass
class ScheduleBundle:
    """``.npz`` 中的最小集合（``u`` 或 ``u_opt``）。"""

    u: np.ndarray
    jmin: np.ndarray | None = None
    jmax: np.ndarray | None = None


def load_schedule_npz(path: str | Path) -> ScheduleBundle:
    """读取 ``step1_terminal_targets.npz`` / ``u_opt_last.npz`` 等（``u`` 或 ``u_opt``）。"""
    path = Path(path)
    data = np.load(path, allow_pickle=True)
    if "u" in data.files:
        u = np.asarray(data["u"], dtype=np.float64).ravel()
    elif "u_opt" in data.files:
        u = np.asarray(data["u_opt"], dtype=np.float64).ravel()
    else:
        raise KeyError(f"{path} 需含 'u' 或 'u_opt'，当前: {list(data.files)}")
    jmin = np.asarray(data["jmin"], dtype=np.float64) if "jmin" in data.files else None
    jmax = np.asarray(data["jmax"], dtype=np.float64) if "jmax" in data.files else None
    return ScheduleBundle(u=u, jmin=jmin, jmax=jmax)


def run_closed_loop(
    schedule_npz: str | Path,
    *,
    p: SimParams | None = None,
    runner: ClosedLoopRunner | None = None,
    live_plot: bool = False,
    live_pause_s: float = 0.12,
    mctr_steps: int | None = None,
) -> dict[str, Any]:
    """
    加载 ``.npz`` 中的 ``u``，调用 ``runner``（默认 ``closed_loop_demo``）。

    真实仿真与 NMPC 均为名义模型；量测无滤波。
    """
    bundle = load_schedule_npz(schedule_npz)
    prm = p or SimParams()
    prm.mt_segments = mt_from_u(bundle.u)
    if mctr_steps is not None:
        prm.mctr_steps = max(1, int(mctr_steps))
    fn: ClosedLoopRunner = runner or closed_loop_demo
    return fn(
        prm,
        bundle.u,
        live_plot=live_plot,
        live_pause_s=live_pause_s,
    )


# 与旧 Step2 命名兼容
load_step1_npz = load_schedule_npz
run_step2 = run_closed_loop
run_step2_closed_loop = run_closed_loop
