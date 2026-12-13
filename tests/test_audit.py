"""论文审计表的复现（Table 5 和 Figure 10）。"""
from __future__ import annotations

import unittest

from si_toolkit.audit import (audit_curve, audit_records, domain_shares,
                              transition_share)
from si_toolkit.curves import EXAMPLE_CURVES, get_curve, list_curves

# 论文的 Table 5：（曲线 id、耐受区间、过渡占比、
# 模糊带线性、模糊带平滑）——全部以分数表示。
TABLE_4 = (
    ("f1", (1.0, 4.0), 0.667, 0.400, 0.284),
    ("f2", (1.0, 3.0), 0.750, 0.450, 0.319),
    ("eel_velocity", (0.05, 0.70), 0.415, 0.249, 0.177),
    ("eel_depth", (0.8, 5.8), 0.600, 0.360, 0.255),
    ("carps_depth", (1.0, 30.0), 0.655, 0.393, 0.279),
    ("carps_velocity", (0.2, 3.0), 0.875, 0.525, 0.373),
)

# 论文的 Figure 10b：原型曲线及其已发表的收缩率，
# 以库（网格）约定测量。
ARCHETYPES = (
    ("alewife_spawn_temp", 0.2903),
    ("teal_visual_obstruction", 0.4842),
    ("oyster_drill_abundance", 0.0000),
    ("turtle_stream_distance", -0.1161),
)


class TestTable4Reproduction(unittest.TestCase):
    """Table 5 的六条算例曲线，以精确等值线测量。"""

    def test_every_row(self) -> None:
        for cid, domain, share, band_t, band_p in TABLE_4:
            with self.subTest(curve=cid):
                curve = get_curve(cid)
                audit = audit_curve(curve.x, curve.y, method="exact")
                self.assertAlmostEqual(
                    transition_share(curve.x, domain), share, places=3,
                    msg="transition share of domain")
                d = domain_shares(audit, domain)
                self.assertAlmostEqual(d["band_linear"], band_t, places=3)
                self.assertAlmostEqual(d["band_smoothed"], band_p, places=3)
                # 每条完整过渡曲线都收缩 29.0%
                self.assertAlmostEqual(audit.contraction, 0.2905, places=3)

    def test_carps_velocity_transition_share_definition(self) -> None:
        # 结点 0, 0.2, 0.95, 1.3, 3, 4 -> 在耐受区间 0.2 到 3.0
        # （宽度 2.8）上的过渡 0.75 + 1.7
        curve = get_curve("carps_velocity")
        self.assertAlmostEqual(
            transition_share(curve.x, (0.2, 3.0)), 2.45 / 2.8, places=12)


class TestArchetypeReproduction(unittest.TestCase):
    """Figure 10b 的四个 ecorest 原型（网格约定）。"""

    def test_contractions(self) -> None:
        for cid, expected in ARCHETYPES:
            with self.subTest(curve=cid):
                curve = get_curve(cid)
                audit = audit_curve(curve.x, curve.y)
                self.assertAlmostEqual(audit.contraction, expected, places=3)

    def test_teal_kink_sits_inside_the_band(self) -> None:
        # 48.4% 的情形：断点位于 SI = 0.54，处于 0.2 <= SI <= 0.8 之内
        curve = get_curve("teal_visual_obstruction")
        self.assertIn(0.54, curve.y)
        audit = audit_curve(curve.x, curve.y)
        self.assertGreater(audit.contraction, 0.29)

    def test_oyster_is_fine_enough_to_be_indistinguishable(self) -> None:
        curve = get_curve("oyster_drill_abundance")
        audit = audit_curve(curve.x, curve.y)
        self.assertEqual(curve.n_knots, 15)
        self.assertAlmostEqual(audit.contraction, 0.0, places=6)

    def test_turtle_widens(self) -> None:
        curve = get_curve("turtle_stream_distance")
        audit = audit_curve(curve.x, curve.y)
        self.assertLess(audit.contraction, 0.0)


class TestAuditMechanics(unittest.TestCase):
    """约定、分支结构与错误处理。"""

    def test_decreasing_branch_band_width_is_positive(self) -> None:
        # 回归：在下降坡道上，0.8 等值线位于 0.2 等值线的左侧；
        # 宽度是距离，永不为负
        xk = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0)
        yk = (0.0, 0.0, 1.0, 1.0, 0.0, 0.0)
        audit = audit_curve(xk, yk, method="exact")
        self.assertEqual(audit.n_branch, 2)
        left, right = audit.branches      # 左侧上升，右侧下降
        for b in audit.branches:
            self.assertGreater(b.w_T, 0.0)
            self.assertGreater(b.w_P, 0.0)
            # 宽度是等值线之间的距离，两个方向取符号均可
            self.assertAlmostEqual(abs(b.x_08_T - b.x_02_T), b.w_T, places=12)
            self.assertAlmostEqual(abs(b.x_08_P - b.x_02_P), b.w_P, places=12)
        self.assertLess(left.x_02_T, left.x_08_T)        # 上升分支
        self.assertGreater(right.x_02_T, right.x_08_T)   # 下降分支
        self.assertLess(left.x_02_P, left.x_08_P)
        self.assertGreater(right.x_02_P, right.x_08_P)

    def test_two_branches_sum_to_curve_band(self) -> None:
        xk = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0)
        yk = (0.0, 0.0, 1.0, 1.0, 0.0, 0.0)
        audit = audit_curve(xk, yk)
        self.assertEqual(audit.n_branch, 2)
        self.assertAlmostEqual(audit.band_T,
                               sum(b.w_T for b in audit.branches), places=12)
        self.assertAlmostEqual(audit.band_P,
                               sum(b.w_P for b in audit.branches), places=12)

    def test_isopleth_shifts_are_recorded(self) -> None:
        cv = EXAMPLE_CURVES["carps_velocity"]
        audit = audit_curve(cv.x, cv.y)
        for b in audit.branches:
            for level in ("0.2", "0.5", "0.8"):
                self.assertIn(level, b.shifts_norm)

    def test_exact_method_survives_isopleths_on_grid_points(self) -> None:
        # 回归：carps 流速坡道把三条等值线都恰好落在 4001 点的扫描网格上；
        # 朴素的符号差分会把这种穿越计数两次并悄悄丢弃（精确带宽度退化为
        # 网格回退）。精确收缩率必须保持解析值。
        cv = EXAMPLE_CURVES["carps_velocity"]
        audit = audit_curve(cv.x, cv.y, method="exact")
        self.assertAlmostEqual(audit.contraction, 0.290469, places=6)
        for b in audit.branches:
            for level in ("0.2", "0.5", "0.8"):
                self.assertIn(level, b.shifts)
        # 线性约定：0.6 * 0.75 + 0.6 * 1.7 = 1.47 恰好；
        # 平滑：解析 PCHIP 穿越，无网格量化
        self.assertAlmostEqual(audit.band_T, 1.47, places=12)
        self.assertAlmostEqual(audit.band_P, 1.0430104454579692, places=12)

    def test_as_dict_keys(self) -> None:
        f1 = EXAMPLE_CURVES["f1"]
        audit = audit_curve(f1.x, f1.y)
        d = audit.as_dict()
        for key in ("n_knots", "canonical", "max_diff", "band_T", "band_P",
                    "n_branch", "contraction", "ratio"):
            self.assertIn(key, d)

    def test_audit_records_order(self) -> None:
        curves = list_curves()
        audits = audit_records(curves)
        self.assertEqual(len(audits), len(curves))
        for c, a in zip(curves, audits):
            self.assertEqual(a.n_knots, c.n_knots)
            self.assertEqual(a.canonical, c.is_canonical)

    def test_input_validation(self) -> None:
        with self.assertRaises(ValueError):
            audit_curve((0.0, 1.0), (0.0, 1.0))          # 点数太少
        with self.assertRaises(ValueError):
            audit_curve((0.0, 2.0, 1.0), (0.0, 1.0, 0.0))  # 未递增
        with self.assertRaises(ValueError):
            audit_curve((0.0, 1.0, 2.0), (0.0, 1.5, 1.0))  # y 超出范围
        with self.assertRaises(ValueError):
            audit_curve((0.0, 1.0, 2.0), (0.0, 1.0, 0.0), method="bogus")


if __name__ == "__main__":
    unittest.main()
