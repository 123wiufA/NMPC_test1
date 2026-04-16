"""精简闭环：名义植物 + 无滤波量测 + 收缩视界 NMPC。"""

from __future__ import annotations

from sun2024_core.api import (
    ScheduleBundle,
    load_schedule_npz,
    load_step1_npz,
    run_closed_loop,
    run_step2,
    run_step2_closed_loop,
)
from sun2024_core.closed_loop import closed_loop_demo
from sun2024_core.decision import mt_from_u, pack, unpack
from sun2024_core.nmpc import nmpc_step
from sun2024_core.params import SimParams

__all__ = [
    "ScheduleBundle",
    "SimParams",
    "closed_loop_demo",
    "load_schedule_npz",
    "load_step1_npz",
    "mt_from_u",
    "nmpc_step",
    "pack",
    "run_closed_loop",
    "run_step2",
    "run_step2_closed_loop",
    "unpack",
]

__version__ = "0.1.0"
