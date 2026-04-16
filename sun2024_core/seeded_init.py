"""加晶种初值矩与液相浓度（单分散粒径）。"""

from __future__ import annotations

import numpy as np

from sun2024_core.params import SimParams, SolubilityPoly
from sun2024_core.plant import csat


def initial_seeded_state(
    p: SimParams,
    r_seed: float,
    t0: float,
    *,
    l_seed_um: float | None = None,
    c_sat_init_factor: float | None = None,
) -> np.ndarray:
    """y0 = [mu0, mu1, mu2, mu3, c_sol]。"""
    kin = p.kinetics
    sol = p.sol
    L = float(l_seed_um if l_seed_um is not None else p.seed_l_um)
    fac = float(c_sat_init_factor if c_sat_init_factor is not None else p.c_sat_init_factor)
    c0 = float(csat(t0, sol)) * fac
    V = p.batch_volume
    m_s = r_seed * c0 * V
    mu3 = m_s / (kin.kv * kin.rho_c)
    if L <= 0.0:
        raise ValueError("l_seed_um must be positive")
    mu0 = mu3 / (L**3)
    mu1 = mu0 * L
    mu2 = mu0 * L**2
    return np.array([mu0, mu1, mu2, mu3, c0], dtype=np.float64)
