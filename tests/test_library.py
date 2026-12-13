"""库头条统计量的复现（论文的 Figure 9）。"""
from __future__ import annotations

import unittest

from si_toolkit.library import LibraryTable, load_library


class TestLibraryLoading(unittest.TestCase):
    """随包发布的 1426 条曲线表。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.lib = load_library()

    def test_size_and_composition(self) -> None:
        self.assertEqual(len(self.lib), 1426)
        self.assertEqual(len({r.model for r in self.lib}), 283)
        self.assertEqual(len({r.species for r in self.lib if r.species}), 137)

    def test_summary_headlines(self) -> None:
        s = self.lib.summary()
        self.assertEqual(s["n"], 1426)
        self.assertAlmostEqual(s["median"], 0.2098, places=3)   # 21.0%
        self.assertAlmostEqual(s["iqr"][0], 0.0245, places=3)   # 2.5%
        self.assertAlmostEqual(s["iqr"][1], 0.2562, places=3)   # 25.6%
        self.assertEqual(s["n_widen"], 39)                      # 2.7%
        self.assertEqual(s["n_zero"], 138)                      # 9.7%
        self.assertEqual(s["n_above_canonical"], 109)           # 7.6%
        self.assertAlmostEqual(s["max"], 0.4842, places=3)      # 48.4%
        self.assertEqual(s["canonical"]["n"], 96)
        self.assertAlmostEqual(s["canonical"]["contraction_min"], 0.2898, places=3)
        self.assertAlmostEqual(s["canonical"]["contraction_max"], 0.2910, places=3)
        self.assertAlmostEqual(s["max_diff"]["max"], 0.2438, places=3)
        self.assertEqual(s["max_diff"]["n_above_bound"], 618)   # 43.3%

    def test_maximum_is_the_teal_curve(self) -> None:
        argmax = self.lib.summary()["argmax"]
        self.assertEqual(argmax.model, "bluewingedtealBreeding")
        self.assertEqual(argmax.variable, "avg.visual.obstruction.dm")

    def test_knot_histogram(self) -> None:
        knots = self.lib.knot_counts()
        self.assertEqual(sum(knots.values()), 1426)
        self.assertEqual(knots[3], 263)
        self.assertEqual(knots[4], 302)
        self.assertEqual(knots[6], 147)  # 其中 96 条为规范曲线

    def test_contraction_peaks_at_six_points(self) -> None:
        by = self.lib.contraction_by_knots()
        medians = {k: v[0] for k, v in by.items()}
        # 六点形式是众数族，且位于定理值处
        self.assertAlmostEqual(medians[6], 0.290, places=2)
        # 精细表收敛到无法区分
        self.assertLess(abs(medians[10]), 0.01)

    def test_outcome_histogram_matches_figure_10(self) -> None:
        counts, edges = self.lib.histogram()
        self.assertEqual(counts, [39, 221, 511, 638, 17])
        self.assertEqual(edges, [-1.0, 0.0, 0.01, 0.21, 0.295, 1.0])

    def test_branch_table_is_loaded(self) -> None:
        self.assertGreater(len(self.lib.branches), 2000)


class TestLibraryQueries(unittest.TestCase):
    """筛选与搜索。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.lib = load_library()

    def test_filter_by_knots(self) -> None:
        sub = self.lib.filter(knots=4)
        self.assertEqual(len(sub), 302)
        self.assertTrue(all(r.n_knots == 4 for r in sub))

    def test_filter_canonical(self) -> None:
        sub = self.lib.filter(canonical=True)
        self.assertEqual(len(sub), 96)
        self.assertTrue(all(r.canonical for r in sub))

    def test_filter_contraction_range(self) -> None:
        sub = self.lib.filter(min_contraction=0.29, max_contraction=0.295)
        self.assertTrue(all(0.29 <= r.contraction <= 0.295 for r in sub))
        # 1426 条曲线中有 230 条位于这个窄窗口内（规范的
        # 六点质量加上近规范的邻居）
        self.assertEqual(len(sub), 230)

    def test_filter_species_substring(self) -> None:
        # 注意：Anguilla 并不在源自 ecorest 的库中——论文中的
        # 鳗鱼曲线是作者自己的野外数据（见 data/DATA.md）
        sub = self.lib.filter(species="Alosa")
        self.assertGreater(len(sub), 0)
        self.assertTrue(all("Alosa" in r.species for r in sub))

    def test_search(self) -> None:
        sub = self.lib.search("teal")
        self.assertGreater(len(sub), 0)
        self.assertTrue(any(r.contraction > 0.48 for r in sub))

    def test_filter_is_immutable(self) -> None:
        before = len(self.lib)
        self.lib.filter(knots=3)
        self.assertEqual(len(self.lib), before)


class TestLibraryRecord(unittest.TestCase):
    """单条记录的字段类型。"""

    def test_first_record_fields(self) -> None:
        rec = load_library()[0]
        self.assertEqual(rec.model, "alewifeJuvAndSAEL")
        self.assertEqual(rec.species, "Alosa pseudoharengus")
        self.assertEqual(rec.n_knots, 6)
        self.assertTrue(rec.canonical)
        self.assertAlmostEqual(rec.contraction, 0.2903, places=3)
        self.assertAlmostEqual(rec.max_diff, 0.0962, places=3)


if __name__ == "__main__":
    unittest.main()
