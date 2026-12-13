"""论文解析论断的可执行检验（论文第 2 节）。

这些测试就是可复现性契约：如果其中任何一个失败，该包就不再复现原稿。
"""
from __future__ import annotations

import math
import unittest

import numpy as np

from si_toolkit import core


class TestKernel(unittest.TestCase):
    """平滑阶跃核函数及其导数。"""

    def test_endpoints_and_midpoint(self) -> None:
        self.assertEqual(core.h3_kernel(0.0), 0.0)
        self.assertEqual(core.h3_kernel(1.0), 1.0)
        self.assertAlmostEqual(core.h3_kernel(0.5), 0.5, places=15)

    def test_peak_slope_is_one_and_a_half(self) -> None:
        # h'(t) = 6t(1-t) 在 t = 1/2 处达到峰值，值为 1.5
        self.assertAlmostEqual(core.h3_kernel_derivative(0.5), 1.5, places=15)
        grid = np.linspace(0.0, 1.0, 20001)
        self.assertAlmostEqual(
            float(np.max(core.h3_kernel_derivative(grid))), 1.5, places=12
        )

    def test_constants(self) -> None:
        self.assertAlmostEqual(core.SQRT3_OVER_18, math.sqrt(3) / 18, places=15)
        self.assertAlmostEqual(core.T_STAR, (3 - math.sqrt(3)) / 6, places=15)
        self.assertAlmostEqual(core.T_STAR, 0.2113248654, places=9)

    def test_canonical_contraction_is_analytic_value(self) -> None:
        # 解析值 1 - (t(0.8) - t(0.2)) / 0.6 = 0.290469...
        self.assertAlmostEqual(core.CANONICAL_CONTRACTION, 0.290469, places=6)

    def test_canonical_band_widths(self) -> None:
        w_t, w_p = core.canonical_band_widths()
        self.assertAlmostEqual(w_t, 0.6, places=12)
        self.assertAlmostEqual(w_p, 0.4257185, places=6)


class TestSixPointCurves(unittest.TestCase):
    """两种约定下的规范六点形式。"""

    def setUp(self) -> None:
        self.knots = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0)

    def test_poles_and_plateau_are_identical(self) -> None:
        for x in (-1.0, 0.0, 2.5, 3.0, 5.0, 6.0):
            self.assertAlmostEqual(
                float(core.six_point_linear(x, self.knots)),
                float(core.six_point_h3(x, self.knots)),
                places=12,
                msg=f"conventions differ at x={x}",
            )

    def test_ramp_midpoints(self) -> None:
        # [1, 2] 的线性中点是 0.5；核函数同样给出 h(0.5) = 0.5，
        # 但最大间隙 sqrt(3)/18 位于 t* = 0.2113 处
        self.assertAlmostEqual(
            float(core.six_point_linear(1.5, self.knots)), 0.5, places=12
        )
        x_star = 1.0 + core.T_STAR
        gap = abs(float(core.six_point_h3(x_star, self.knots))
                  - float(core.six_point_linear(x_star, self.knots)))
        self.assertAlmostEqual(gap, core.SQRT3_OVER_18, places=6)

    def test_degenerate_plateau(self) -> None:
        # x_L1 == x_R1（Table 1 允许）：零宽度的最适平台
        knots = (0.0, 1.0, 2.0, 2.0, 3.0, 4.0)
        self.assertAlmostEqual(float(core.six_point_h3(2.0, knots)), 1.0,
                               places=12)

    def test_input_validation(self) -> None:
        with self.assertRaises(ValueError):
            core.six_point_linear(1.0, (0.0, 1.0, 2.0))
        with self.assertRaises(ValueError):
            core.six_point_h3(1.0, (0.0, 2.0, 1.0, 3.0, 4.0, 5.0))


class TestGeneralConventions(unittest.TestCase):
    """任意列表曲线：线性与 PCHIP。"""

    def test_pchip_reduces_to_kernel_on_six_point_data(self) -> None:
        knots = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0)
        y = (0.0, 0.0, 1.0, 1.0, 0.0, 0.0)
        xg = np.linspace(0.0, 5.0, 4001)
        gap = np.max(np.abs(core.si_pchip(xg, knots, y)
                            - core.six_point_h3(xg, knots)))
        self.assertLess(gap, 1e-12)

    def test_pchip_is_clipped_to_unit_interval(self) -> None:
        # 非单调表可能把 PCHIP 推到 [0, 1] 之外；我们进行截断
        xk = (0.0, 1.0, 2.0, 3.0)
        yk = (0.0, 1.0, 0.0, 1.0)
        vals = core.si_pchip(np.linspace(0, 3, 501), xk, yk)
        self.assertGreaterEqual(float(vals.min()), 0.0)
        self.assertLessEqual(float(vals.max()), 1.0)

    def test_linear_matches_manual_interpolation(self) -> None:
        xk = (0.0, 2.0, 5.0)
        yk = (0.0, 1.0, 0.0)
        self.assertAlmostEqual(float(core.si_linear(1.0, xk, yk)), 0.5, places=12)
        self.assertAlmostEqual(float(core.si_linear(4.0, xk, yk)), 1 / 3, places=12)

    def test_input_validation(self) -> None:
        with self.assertRaises(ValueError):
            core.si_linear(1.0, (1.0, 1.0, 2.0), (0.0, 1.0, 0.0))
        with self.assertRaises(ValueError):
            core.si_pchip(1.0, (0.0, 1.0), (0.0,))


class TestIsoplethSolvers(unittest.TestCase):
    """解析约定与网格约定下的等值线位置。"""

    def test_kernel_isopleth_values(self) -> None:
        self.assertAlmostEqual(core.solve_kernel_isopleth(0.2), 0.28714, places=4)
        self.assertAlmostEqual(core.solve_kernel_isopleth(0.8), 0.71286, places=4)
        self.assertAlmostEqual(core.solve_kernel_isopleth(0.5), 0.5, places=12)

    def test_find_isopleths_on_callable(self) -> None:
        knots = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0)
        roots = core.find_isopleths(
            lambda v: float(core.six_point_h3(v, knots)), 1.0, 2.0, 0.2
        )
        self.assertEqual(len(roots), 1)
        self.assertAlmostEqual(roots[0], 1.0 + core.solve_kernel_isopleth(0.2),
                               places=3)

    def test_level_out_of_range(self) -> None:
        with self.assertRaises(ValueError):
            core.solve_kernel_isopleth(0.0)
        with self.assertRaises(ValueError):
            core.solve_kernel_isopleth(1.0)


class TestVerificationSuite(unittest.TestCase):
    """``si-toolkit check`` 报告的四个可执行检验。"""

    def test_all_checks_pass(self) -> None:
        results = core.run_all_verifications()
        self.assertEqual(len(results), 4)
        for r in results:
            self.assertTrue(r.passed, f"{r.name}: {r.detail}")

    def test_contraction_matches_paper_value(self) -> None:
        r = core.verify_contraction()
        # 论文：每个完整过渡收缩 29.0%；网格测量值 29.04%
        self.assertAlmostEqual(r.measured, 0.2904, places=3)
        self.assertLess(abs(r.measured - 0.2906), 0.001)

    def test_deviation_bound_and_location(self) -> None:
        r = core.verify_deviation_bound()
        self.assertAlmostEqual(r.measured, core.SQRT3_OVER_18, places=6)
        self.assertIn("0.2113", r.detail)

    def test_pchip_equivalence_is_machine_precision(self) -> None:
        r = core.verify_pchip_equivalence()
        self.assertLess(r.measured, 1e-12)


if __name__ == "__main__":
    unittest.main()
