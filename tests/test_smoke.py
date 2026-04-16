"""最小闭环冒烟测试。"""

from __future__ import annotations

import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np

from sun2024_core.api import run_closed_loop
from sun2024_core.closed_loop import closed_loop_demo
from sun2024_core.control_targets import nominal_terminal_targets
from sun2024_core.decision import mt_from_u, pack
from sun2024_core.params import SimParams


class TestSmoke(unittest.TestCase):
    def test_mt_from_u(self) -> None:
        u = pack(0.04, 333.15, 3600.0, np.array([-1.0, -2.0, -3.0]))
        self.assertEqual(mt_from_u(u), 3)

    def test_run_closed_loop_from_npz(self) -> None:
        import tempfile

        p0 = SimParams()
        p0.mctr_steps = 2
        u = pack(0.04, 333.15, 1_800.0, np.full(p0.mt_segments, -6.0 / p0.mt_segments))
        with tempfile.NamedTemporaryFile(suffix=".npz", delete=False) as f:
            path = f.name
            np.savez(path, u=u)
        try:
            out = run_closed_loop(path, p=p0, mctr_steps=2)
            self.assertEqual(len(out["u_applied"]), 2)
        finally:
            Path(path).unlink(missing_ok=True)

    def test_closed_loop_runs(self) -> None:
        p = SimParams()
        p.mctr_steps = 3
        mt = p.mt_segments
        u = pack(0.04, 333.15, 1_800.0, np.full(mt, -6.0 / mt))
        mu0_t, mu3_t, r_tar = nominal_terminal_targets(u, p)
        self.assertGreater(mu0_t, 0.0)
        self.assertGreater(mu3_t, 0.0)
        self.assertGreater(r_tar, 0.0)
        out = closed_loop_demo(p, u, live_plot=False)
        self.assertIn("y_final", out)
        self.assertEqual(len(out["u_applied"]), p.mctr_steps)
        self.assertAlmostEqual(float(out["ratio_target"]), r_tar, places=9)


if __name__ == "__main__":
    unittest.main()
