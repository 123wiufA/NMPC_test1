"""
闭环：真实环境仿真与 NMPC 内部模型均为同一套矩方程（``p.kinetics``），无参数漂移。

量测：每步将全状态 ``y`` 直接反馈给 NMPC（无滤波）。
"""

from __future__ import annotations

import numpy as np

from sun2024_core.control_targets import nominal_terminal_targets
from sun2024_core.decision import unpack
from sun2024_core.nmpc import nmpc_step
from sun2024_core.params import SimParams
from sun2024_core.plant import (
    advance_one_segment,
    nominal_dT_over_interval,
    ratio_l43,
    ratio_l43_vec,
    simulate_batch,
    temperature_piecewise,
)
from sun2024_core.seeded_init import initial_seeded_state


def closed_loop_demo(
    p: SimParams,
    u_schedule: np.ndarray,
    *,
    live_plot: bool = False,
    live_pause_s: float = 0.08,
) -> dict:
    """
    ``u_schedule``：与历史格式相同的决策向量 ``[r_seed, T0, tf, delta_T×mt]``，用于定义名义批终点目标。

    植物仿真与 NMPC 优化均使用 ``p.kinetics`` / ``p.sol``。

    **第一个控制周期**：施加的名义温降为 ``u`` 对应开环曲线在 ``[0, dt]`` 上的温变（与名义轨迹一致），
    自第二步起再解 NMPC（第一步尚无上一拍闭环控制量，且与常见“先按名义批走一拍”一致）。
    """
    mt = p.mt_segments
    r_seed, T0_init, tf, delta_ts_ref = unpack(u_schedule, mt)
    mu0_t, mu3_t, ratio_target = nominal_terminal_targets(u_schedule, p)

    y_true = initial_seeded_state(p, r_seed, T0_init)
    t_nom, y_nom = simulate_batch(y_true, 0.0, tf, T0_init, tf, delta_ts_ref, p)
    ratio_nom_dense = ratio_l43_vec(y_nom[:, 0], y_nom[:, 3])
    dt = tf / p.mctr_steps
    t_k = 0.0
    T_cur = float(T0_init)
    u_prev = -2.0
    ratios: list[float] = []
    temps: list[float] = [T_cur]
    u_applied: list[float] = []
    mu0_hist: list[float] = [float(y_true[0])]
    mu3_hist: list[float] = [float(y_true[3])]
    c_hist: list[float] = [float(y_true[4])]
    live = None
    if live_plot:
        from sun2024_core.plotting import LiveClosedLoopPlot

        live = LiveClosedLoopPlot(ratio_target, tf, pause_s=live_pause_s)
    for _k in range(p.mctr_steps):
        if _k == 0:
            d_first = nominal_dT_over_interval(t_k, dt, tf, T0_init, delta_ts_ref)
        else:
            u_seq, _ = nmpc_step(y_true, t_k, T_cur, tf, T0_init, r_seed, p, mu0_t, mu3_t, u_prev)
            if u_seq.size == 0:
                d_first = 0.0
            else:
                d_first = float(u_seq[0])
        u_applied.append(d_first)
        y_true, T_cur = advance_one_segment(
            y_true,
            t_k,
            dt,
            T_cur,
            d_first,
            p,
            kin=p.kinetics,
        )
        u_prev = d_first
        t_k += dt
        ratios.append(ratio_l43(float(y_true[0]), float(y_true[3])))
        temps.append(T_cur)
        mu0_hist.append(float(y_true[0]))
        mu3_hist.append(float(y_true[3]))
        c_hist.append(float(y_true[4]))

        if live is not None:
            ts = np.arange(len(temps), dtype=np.float64) * dt
            tc = np.arange(1, len(ratios) + 1, dtype=np.float64) * dt
            T_nom_s = np.array([temperature_piecewise(float(ti), 0.0, tf, T0_init, delta_ts_ref) for ti in ts])
            r_nom_s = np.interp(ts, t_nom, ratio_nom_dense)
            c_nom_s = np.interp(ts, t_nom, y_nom[:, 4])
            mu0_s = np.asarray(mu0_hist, dtype=np.float64)
            mu3_s = np.asarray(mu3_hist, dtype=np.float64)
            r_plant_s = ratio_l43_vec(mu0_s, mu3_s)
            live.update(
                t_sample=ts,
                T_plant=np.asarray(temps, dtype=np.float64),
                T_nominal=T_nom_s,
                t_ctrl=tc,
                ratio_plant=r_plant_s,
                ratio_nominal=r_nom_s,
                c_trace=np.asarray(c_hist, dtype=np.float64),
                c_nominal=c_nom_s,
                u_applied=np.asarray(u_applied, dtype=np.float64),
                step_idx=_k + 1,
                n_steps=p.mctr_steps,
                u_last=d_first,
            )

    if live is not None:
        live.close()

    t_sample = np.linspace(0.0, tf, p.mctr_steps + 1)
    t_ctrl = (np.arange(p.mctr_steps, dtype=np.float64) + 1.0) * dt
    T_nominal_trace = np.array(
        [temperature_piecewise(float(ti), 0.0, tf, T0_init, delta_ts_ref) for ti in t_sample],
        dtype=np.float64,
    )
    mu0_n = np.interp(t_sample, t_nom, y_nom[:, 0])
    mu3_n = np.interp(t_sample, t_nom, y_nom[:, 3])
    ratio_nominal_trace = ratio_l43_vec(mu0_n, mu3_n)
    c_nominal_trace = np.interp(t_sample, t_nom, y_nom[:, 4])
    mu0_p = np.asarray(mu0_hist, dtype=np.float64)
    mu3_p = np.asarray(mu3_hist, dtype=np.float64)
    ratio_plant_trace = ratio_l43_vec(mu0_p, mu3_p)
    return {
        "y_final": y_true,
        "tf": tf,
        "dt_ctrl": dt,
        "t_sample": t_sample,
        "t_ctrl": t_ctrl,
        "ratio_trace": np.asarray(ratios),
        "ratio_plant_trace": ratio_plant_trace,
        "ratio_nominal_trace": ratio_nominal_trace,
        "ratio_target": ratio_target,
        "T_trace": np.asarray(temps),
        "T_nominal_trace": T_nominal_trace,
        "u_applied": np.asarray(u_applied, dtype=np.float64),
        "mu0_trace": np.asarray(mu0_hist, dtype=np.float64),
        "mu3_trace": np.asarray(mu3_hist, dtype=np.float64),
        "c_trace": np.asarray(c_hist, dtype=np.float64),
        "c_nominal_trace": c_nominal_trace,
        "t_nominal_batch": t_nom,
        "y_nominal_batch": y_nom,
        "targets": (mu0_t, mu3_t),
    }
