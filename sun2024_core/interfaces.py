"""闭环抽象接口：便于替换 NMPC 或仿真后端。"""

from __future__ import annotations

from typing import Any, Protocol

import numpy as np

from sun2024_core.params import SimParams


class ClosedLoopRunner(Protocol):
    """收缩视界闭环：输入决策向量 ``u`` 与仿真参数，输出与 ``closed_loop_demo`` 一致。"""

    def __call__(
        self,
        p: SimParams,
        u: np.ndarray,
        *,
        live_plot: bool = False,
        live_pause_s: float = 0.08,
    ) -> dict[str, Any]:
        ...
