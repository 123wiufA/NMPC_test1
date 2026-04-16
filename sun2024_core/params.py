"""动力学、溶解度与 NMPC 权重（无 MOO / 无滤波 / 无植物漂移配置）。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Kinetics:
    kb: float = 1.31e6
    b_exp: float = 6.23
    kg: float = 273.33
    g_exp: float = 1.54
    rho_c: float = 1.296e-12
    kv: float = 1.0


@dataclass
class SolubilityPoly:
    """C*(T) = a2*T^2 + a1*T + a0（与液相浓度同量纲）。"""

    a0: float = 1.3066
    a1: float = -9.0567e-3
    a2: float = 1.5846e-5


@dataclass
class NmpcWeights:
    w_target: float = 5
    w_du_base: float = 0.1


@dataclass
class SimParams:
    kinetics: Kinetics = field(default_factory=Kinetics)
    sol: SolubilityPoly = field(default_factory=SolubilityPoly)
    nmpc: NmpcWeights = field(default_factory=NmpcWeights)
    #: 加晶种初值用体积（原 MOO 约束中的 volume）
    batch_volume: float = 1.0
    mt_segments: int = 4
    mctr_steps: int = 12
    seed_l_um: float = 50.0
    c_sat_init_factor: float = 1.02
