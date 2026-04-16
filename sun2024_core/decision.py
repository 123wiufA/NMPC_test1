"""决策向量打包/解包（与历史 Step1 .npz 格式兼容，不依赖 MOO）。"""

from __future__ import annotations

import numpy as np


def mt_from_u(u: np.ndarray) -> int:
    """由决策向量长度推断分段数 ``mt``（``u = [r_seed, t0, tf, delta×mt]``，长度为 ``3+mt``）。"""
    n = int(np.asarray(u, dtype=np.float64).ravel().size)
    m = n - 3
    if m < 1:
        raise ValueError(f"决策向量长度至少为 4（当前 {n}）")
    return m


def unpack(x: np.ndarray, mt: int) -> tuple[float, float, float, np.ndarray]:
    r_seed = float(x[0])
    t0 = float(x[1])
    tf = float(x[2])
    delta_ts = np.asarray(x[3 : 3 + mt], dtype=np.float64)
    return r_seed, t0, tf, delta_ts


def pack(r_seed: float, t0: float, tf: float, delta_ts: np.ndarray) -> np.ndarray:
    return np.concatenate([[r_seed, t0, tf], np.asarray(delta_ts, dtype=np.float64).ravel()])
