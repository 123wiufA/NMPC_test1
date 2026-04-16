"""
收缩视界 NMPC：终点矩比跟踪 + 控制正则（内部预测仅用名义 ``SimParams`` 动力学）。
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import minimize

from sun2024_core.params import SimParams
from sun2024_core.plant import ratio_l43, simulate_local_profile


def control_increments(delta_ts: np.ndarray) -> float:
    if len(delta_ts) < 2:
        return float(np.sum(delta_ts**2))
    d = np.diff(delta_ts)
    return float(np.sum(d**2))


def nmpc_step(
    y: np.ndarray,
    t_k: float,
    T_cur: float,
    tf: float,
    _T0_batch: float,
    _r_seed: float,
    p: SimParams,
    mu0_target: float,
    mu3_target: float,
    u_prev_delta: float | None,
) -> tuple[np.ndarray, float]:
    """
    在 [t_k, tf] 上优化剩余分段温降向量；子问题内前向仿真仅用 ``p.kinetics``。

    量测：调用方直接传入当前全状态 ``y``（无滤波）。
    """
    mctr = p.mctr_steps
    dt_ctrl = tf / mctr
    k = int(round(t_k / dt_ctrl))
    k = max(0, min(mctr - 1, k))
    rem = mctr - k
    if rem <= 0:
        return np.zeros(0), 0.0

    span = tf - t_k
    if span <= 0.0:
        return np.zeros(0), 0.0

    ratio_target = ratio_l43(mu0_target, mu3_target)
    kin_predict = p.kinetics

    def simulate_from_here(u_seg: np.ndarray) -> np.ndarray:
        sub_tf = tf - t_k
        return simulate_local_profile(y, t_k, sub_tf, T_cur, u_seg, p, kin=kin_predict)[1][-1]

    def objective(u_flat: np.ndarray) -> float:
        u_seg = np.asarray(u_flat, dtype=np.float64)
        yf = simulate_from_here(u_seg)
        r_end = ratio_l43(float(yf[0]), float(yf[3]))
        err = (r_end - ratio_target) ** 2
        du = control_increments(u_seg)
        w_du = p.nmpc.w_du_base
        if u_prev_delta is not None and len(u_seg) > 0:
            du += (u_seg[0] - u_prev_delta) ** 2
        scale = 1.0
        try:
            scale = 10.0 ** np.floor(np.log10(max(err, 1e-30)))
        except Exception:
            scale = 1.0
        w_du_eff = w_du * scale / max(rem, 1)
        return p.nmpc.w_target * err + w_du_eff * du

    lb = np.full(rem, -25.0)
    ub = np.zeros(rem)
    x0 = np.full(rem, -2.0)
    res = minimize(objective, x0, method="SLSQP", bounds=list(zip(lb, ub)), options={"maxiter": 40, "ftol": 1e-6})
    u_opt = np.asarray(res.x, dtype=np.float64)
    return u_opt, float(res.fun)
