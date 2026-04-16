"""5 矩 + 浓度结晶动力学；分段线性降温轨迹。"""

from __future__ import annotations

import numpy as np
from scipy.integrate import solve_ivp

from sun2024_core.params import Kinetics, SimParams, SolubilityPoly


def csat(T: np.ndarray | float, sol: SolubilityPoly) -> np.ndarray | float:
    return sol.a2 * np.asarray(T) ** 2 + sol.a1 * np.asarray(T) + sol.a0


def sigma_of(T: np.ndarray | float, c: np.ndarray | float, sol: SolubilityPoly) -> np.ndarray | float:
    c_sat = csat(T, sol)
    return np.maximum(0.0, np.asarray(c) / c_sat - 1.0)


def rhs(
    t: float,
    y: np.ndarray,
    T_of_t,
    kin: Kinetics,
    sol: SolubilityPoly,
) -> np.ndarray:
    """y = [mu0, mu1, mu2, mu3, c_sol]."""
    mu0, mu1, mu2, _mu3, c_sol = y
    T = float(T_of_t(t))
    sig = float(sigma_of(T, c_sol, sol))
    B = kin.kb * sig ** kin.b_exp
    G = kin.kg * sig ** kin.g_exp
    return np.array(
        [
            B,
            G * mu0,
            2.0 * G * mu1,
            3.0 * G * mu2,
            -3.0 * G * kin.kv * kin.rho_c * mu2,
        ],
        dtype=np.float64,
    )


def nominal_dT_over_interval(
    t_start: float,
    duration: float,
    tf_batch: float,
    T0_init: float,
    delta_ts: np.ndarray,
) -> float:
    """
    名义分段降温曲线在区间 ``[t_start, t_start + duration]`` 上的温变 ``T(end) - T(start)``（冷却时为负）。

    批时间原点与 ``simulate_batch`` 一致：``t ∈ [0, tf_batch]`` 上 ``T(0)=T0_init``。
    """
    if duration <= 0.0:
        return 0.0
    Ta = temperature_piecewise(t_start, 0.0, tf_batch, T0_init, delta_ts)
    Tb = temperature_piecewise(t_start + duration, 0.0, tf_batch, T0_init, delta_ts)
    return float(Tb - Ta)


def temperature_piecewise(
    t: float,
    t0: float,
    tf: float,
    T0: float,
    delta_ts: np.ndarray,
) -> float:
    """T(t) 分段线性；delta_ts[k] 为第 k 段温降（冷却时为负）。"""
    if tf <= 0.0:
        return float(T0)
    mt = len(delta_ts)
    if mt == 0:
        return float(T0)
    dt_seg = tf / mt
    s = (t - t0) / dt_seg
    if s <= 0.0:
        return float(T0)
    if s >= mt:
        return float(T0 + float(np.sum(delta_ts)))
    k = int(np.floor(s))
    k = min(k, mt - 1)
    frac = s - k
    T_start = T0 + float(np.sum(delta_ts[:k]))
    return float(T_start + frac * delta_ts[k])


def simulate_batch(
    y0: np.ndarray,
    t_span_start: float,
    t_span_end: float,
    T0_init: float,
    tf_batch: float,
    delta_ts: np.ndarray,
    p: SimParams,
    *,
    kin: Kinetics | None = None,
    rtol: float = 1e-7,
    atol: float = 1e-9,
    max_step: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """从 t_span_start 积分到 t_span_end；降温曲线定义在 [0, tf_batch]，T(0)=T0_init。"""
    kin_eff = kin if kin is not None else p.kinetics
    sol = p.sol
    span = (t_span_start, t_span_end)
    y0 = np.asarray(y0, dtype=np.float64).ravel()

    def T_of_t(tau: float) -> float:
        return temperature_piecewise(tau, 0.0, tf_batch, T0_init, delta_ts)

    def fun(tau: float, y: np.ndarray) -> np.ndarray:
        return rhs(tau, y, T_of_t, kin_eff, sol)

    dur_span = max(t_span_end - t_span_start, 1e-12)
    opts = {"rtol": rtol, "atol": atol, "dense_output": True, "max_step": max_step if max_step is not None else dur_span / 200.0}
    sol_ivp = solve_ivp(fun, span, y0, method="BDF", **opts)
    if not sol_ivp.success:
        raise RuntimeError(sol_ivp.message)
    dur = max(t_span_end - t_span_start, 1e-12)
    t_eval = np.linspace(t_span_start, t_span_end, max(50, int(200 * dur / max(dur, 1.0))))
    t_eval = np.unique(np.clip(t_eval, t_span_start, t_span_end))
    y_eval = np.array([sol_ivp.sol(ti) for ti in t_eval])
    return t_eval, y_eval


def simulate_local_profile(
    y0: np.ndarray,
    t_start: float,
    duration: float,
    T_start: float,
    delta_ts_local: np.ndarray,
    p: SimParams,
    *,
    kin: Kinetics | None = None,
    rtol: float = 1e-7,
    atol: float = 1e-9,
) -> tuple[np.ndarray, np.ndarray]:
    """子视界分段曲线，视界长度为 duration（NMPC 子问题用）。"""
    kin_eff = kin if kin is not None else p.kinetics
    sol = p.sol
    span = (t_start, t_start + duration)
    y0 = np.asarray(y0, dtype=np.float64).ravel()

    def T_of_t(tau: float) -> float:
        return temperature_piecewise(tau, t_start, duration, T_start, delta_ts_local)

    def fun(tau: float, y: np.ndarray) -> np.ndarray:
        return rhs(tau, y, T_of_t, kin_eff, sol)

    sol_ivp = solve_ivp(
        fun,
        span,
        y0,
        method="BDF",
        rtol=rtol,
        atol=atol,
        dense_output=True,
        max_step=max(duration / 200.0, 1e-6),
    )
    if not sol_ivp.success:
        raise RuntimeError(sol_ivp.message)
    t_eval = np.linspace(t_start, t_start + duration, 40)
    y_eval = np.array([sol_ivp.sol(ti) for ti in t_eval])
    return t_eval, y_eval


def ratio_l43(mu0: float, mu3: float, eps: float = 1e-30) -> float:
    if mu0 <= eps:
        return 0.0
    return float((mu3 / mu0) ** (1.0 / 3.0))


def ratio_l43_vec(mu0: np.ndarray, mu3: np.ndarray, eps: float = 1e-30) -> np.ndarray:
    """与 ``ratio_l43`` 相同定义，对数组逐元素计算（粒径代理 L43）。"""
    m0 = np.asarray(mu0, dtype=np.float64)
    m3 = np.asarray(mu3, dtype=np.float64)
    out = np.zeros_like(m0, dtype=np.float64)
    ok = m0 > eps
    out[ok] = (m3[ok] / m0[ok]) ** (1.0 / 3.0)
    return out


def advance_one_segment(
    y: np.ndarray,
    t_start: float,
    segment_duration: float,
    T_start: float,
    delta_t_segment: float,
    p: SimParams,
    *,
    kin: Kinetics | None = None,
) -> tuple[np.ndarray, float]:
    """单段局部曲线积分；返回 (y_end, T_end)。"""
    _t_hist, y_hist = simulate_local_profile(
        y,
        t_start,
        segment_duration,
        T_start,
        np.array([delta_t_segment], dtype=np.float64),
        p,
        kin=kin,
    )
    T_end = T_start + delta_t_segment
    return y_hist[-1], T_end
