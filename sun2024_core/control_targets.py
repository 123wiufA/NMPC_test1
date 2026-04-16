"""
控制目标：由名义开环批轨迹（与 NMPC 内部模型一致）得到终点矩目标，用于收缩视界跟踪。

不含 MOO 标量化；仅做开环仿真得到 (mu0_f, mu3_f) 及 L43 比目标。
"""

from __future__ import annotations

import numpy as np

from sun2024_core.decision import unpack
from sun2024_core.params import SimParams
from sun2024_core.plant import ratio_l43, simulate_batch
from sun2024_core.seeded_init import initial_seeded_state


def nominal_terminal_targets(u: np.ndarray, p: SimParams) -> tuple[float, float, float]:
    """
    用名义动力学从决策向量 ``u`` 仿真整批，得到终点 ``mu0``、``mu3`` 及 ``(mu3/mu0)^{1/3}`` 目标。

    与闭环中 NMPC 预测模型一致（均为 ``p.kinetics`` / ``p.sol``）。
    """
    mt = p.mt_segments
    r_seed, t0, tf, delta_ts = unpack(u, mt)
    y0 = initial_seeded_state(p, r_seed, t0)
    _t_hist, y_hist = simulate_batch(y0, 0.0, tf, t0, tf, delta_ts, p)
    y_final = y_hist[-1]
    mu0_t = float(y_final[0])
    mu3_t = float(y_final[3])
    return mu0_t, mu3_t, ratio_l43(mu0_t, mu3_t)
