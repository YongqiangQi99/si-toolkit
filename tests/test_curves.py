"""曲线注册表与 CSV 交换。"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from si_toolkit.curves import (CURVE_GROUPS, EXAMPLE_CURVES, curve_ids,
                               get_curve, list_curves)
from si_toolkit.io_utils import read_curve_csv, write_curve_csv
from si_toolkit.types import Curve


class TestRegistry(unittest.TestCase):
    """随包发布的示例曲线。"""

    def test_ids_are_unique_and_grouped(self) -> None:
        ids = curve_ids()
        self.assertEqual(len(ids), len(set(ids)))
        grouped = [i for ids_ in CURVE_GROUPS.values() for i in ids_]
        self.assertEqual(sorted(grouped), sorted(ids))

    def test_every_curve_is_valid(self) -> None:
        for c in list_curves():
            with self.subTest(curve=c.curve_id):
                self.assertEqual(len(c.x), len(c.y))
                self.assertGreaterEqual(c.n_knots, 3)
                self.assertTrue(all(b > a for a, b in zip(c.x, c.x[1:])))
                self.assertTrue(all(0.0 <= v <= 1.0 for v in c.y))
                self.assertTrue(c.source)

    def test_canonical_flags(self) -> None:
        for cid in ("f1", "f2", "carps_depth", "carps_velocity",
                    "eel_velocity", "eel_depth", "alewife_spawn_temp"):
            self.assertTrue(get_curve(cid).is_canonical, cid)
        self.assertFalse(get_curve("teal_visual_obstruction").is_canonical)
        self.assertFalse(get_curve("oyster_drill_abundance").is_canonical)
        self.assertFalse(get_curve("turtle_stream_distance").is_canonical)

    def test_manuscript_knots(self) -> None:
        # 原稿的 Table 1 / Table 2 / Table 3 / Figure 11
        self.assertEqual(get_curve("f1").x, (0.0, 1.0, 2.0, 3.0, 4.0, 5.0))
        self.assertEqual(get_curve("f2").x, (0.0, 1.0, 2.0, 2.5, 3.0, 4.0))
        self.assertEqual(get_curve("eel_velocity").x,
                         (0.0, 0.05, 0.18, 0.56, 0.70, 10.0))
        self.assertEqual(get_curve("eel_depth").x,
                         (0.0, 0.8, 1.5, 3.5, 5.8, 10.0))
        self.assertEqual(get_curve("carps_depth").x,
                         (0.0, 1.0, 5.0, 15.0, 30.0, 40.0))
        self.assertEqual(get_curve("carps_velocity").x,
                         (0.0, 0.2, 0.95, 1.3, 3.0, 4.0))
        self.assertEqual(get_curve("teal_visual_obstruction").y,
                         (0.0, 0.54, 1.0, 1.0))

    def test_unknown_id_raises_helpful_error(self) -> None:
        with self.assertRaises(KeyError) as ctx:
            get_curve("nope")
        self.assertIn("f1", str(ctx.exception))


class TestCurveValidation(unittest.TestCase):
    """Curve 数据类拒绝格式错误的表。"""

    def test_length_mismatch(self) -> None:
        with self.assertRaises(ValueError):
            Curve("t", "t", "", "v", "", "s", (0.0, 1.0, 2.0), (0.0, 1.0))

    def test_too_few_points(self) -> None:
        with self.assertRaises(ValueError):
            Curve("t", "t", "", "v", "", "s", (0.0, 1.0), (0.0, 1.0))

    def test_non_increasing_abscissae(self) -> None:
        with self.assertRaises(ValueError):
            Curve("t", "t", "", "v", "", "s", (0.0, 2.0, 1.0), (0.0, 1.0, 0.0))

    def test_ordinates_out_of_range(self) -> None:
        with self.assertRaises(ValueError):
            Curve("t", "t", "", "v", "", "s", (0.0, 1.0, 2.0), (0.0, 1.2, 1.0))


class TestCsvInterchange(unittest.TestCase):
    """通过长格式 CSV 的往返转换。"""

    def test_roundtrip(self) -> None:
        curves = [get_curve("f1"), get_curve("teal_visual_obstruction")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "curves.csv"
            write_curve_csv(curves, path)
            back = read_curve_csv(path)
        self.assertEqual([c.curve_id for c in back],
                         [c.curve_id for c in curves])
        for a, b in zip(curves, back):
            self.assertEqual(a.x, b.x)
            self.assertEqual(a.y, b.y)
            self.assertEqual(a.species, b.species)

    def test_rows_are_sorted_by_x(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.csv"
            path.write_text(
                "curve_id,x,y\nr,2,1\nr,0,0\nr,1,0.5\n", encoding="utf-8")
            (back,) = read_curve_csv(path)
        self.assertEqual(back.x, (0.0, 1.0, 2.0))

    def test_missing_required_column(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            path.write_text("id,x,y\nr,0,0\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_curve_csv(path)


if __name__ == "__main__":
    unittest.main()
