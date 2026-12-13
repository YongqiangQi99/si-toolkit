"""CLI 冒烟测试与桌面应用的 HTTP 接口。"""
from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path

from si_toolkit.app import make_handler
from si_toolkit.cli import main
from http.server import ThreadingHTTPServer


class TestCli(unittest.TestCase):
    """每个子命令都返回 0 并写出其承诺的内容。"""

    def test_check(self) -> None:
        self.assertEqual(main(["check"]), 0)

    def test_curves_list_and_show(self) -> None:
        self.assertEqual(main(["curves"]), 0)
        self.assertEqual(main(["curves", "--id", "carps_velocity"]), 0)

    def test_audit_example_and_domain(self) -> None:
        self.assertEqual(main(["audit", "--id", "carps_velocity"]), 0)
        self.assertEqual(
            main(["audit", "--id", "carps_velocity", "--method", "exact",
                  "--domain", "0,4"]), 0)

    def test_library_summary_and_query(self) -> None:
        self.assertEqual(main(["library", "--summary"]), 0)
        self.assertEqual(main(["library", "--knots", "4", "--top", "3"]), 0)
        self.assertEqual(main(["library", "--species", "Anguilla"]), 0)

    def test_plot_commands_write_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            curve_png = Path(tmp) / "curve.png"
            band_png = Path(tmp) / "band.png"
            hist_png = Path(tmp) / "hist.png"
            self.assertEqual(
                main(["plot", "--id", "alewife_spawn_temp", "--out",
                      str(curve_png)]), 0)
            self.assertEqual(
                main(["plot", "--id", "teal_visual_obstruction",
                      "--style", "band", "--out", str(band_png)]), 0)
            self.assertEqual(
                main(["library-plot", "--kind", "histogram", "--out",
                      str(hist_png)]), 0)
            for p in (curve_png, band_png, hist_png):
                self.assertTrue(p.is_file(), p)
                self.assertGreater(p.stat().st_size, 5000, p)
                with p.open("rb") as fh:
                    self.assertEqual(fh.read(8), b"\x89PNG\r\n\x1a\n")

    def test_export_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "audit.csv"
            self.assertEqual(main(["export-audit", "--out", str(out),
                                   "--method", "exact"]), 0)
            lines = out.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 11)  # 表头 + 10 条曲线
            self.assertTrue(lines[0].startswith("curve_id,"))


class TestApp(unittest.TestCase):
    """桌面应用的 HTTP API，在真实套接字上测试。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler())
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def _get(self, path: str):
        """GET 一个路径，返回 (status, parsed_json_or_bytes)。"""
        url = f"http://127.0.0.1:{self.port}{path}"
        with closing(urllib.request.urlopen(url, timeout=30)) as resp:
            raw = resp.read()
            ctype = resp.headers.get("Content-Type", "")
            if "application/json" in ctype:
                return resp.status, json.loads(raw)
            return resp.status, raw

    def _post(self, path: str, payload: dict):
        """POST JSON，返回 (status, parsed_json)。"""
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with closing(urllib.request.urlopen(req, timeout=30)) as resp:
            return resp.status, json.loads(resp.read())

    def test_index_and_assets(self) -> None:
        status, html = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"si_toolkit", html)
        for asset in ("/app.js", "/style.css"):
            status, raw = self._get(asset)
            self.assertEqual(status, 200)
            self.assertGreater(len(raw), 500)

    def test_curves_endpoint(self) -> None:
        _, data = self._get("/api/curves")
        self.assertEqual(len(data["curves"]), 10)
        self.assertIn("synthetic (paper Tables 1-2)", data["groups"])

    def test_curve_endpoint_with_figures(self) -> None:
        _, data = self._get("/api/curve/carps_velocity")
        self.assertTrue(data["curve"]["canonical"])
        self.assertAlmostEqual(data["audit"]["exact"]["contraction"],
                               0.2905, places=3)
        for key in ("curve", "band"):
            self.assertTrue(data["figures"][key].startswith("data:image/png;base64,"))

    def test_library_endpoints(self) -> None:
        _, summary = self._get("/api/library/summary")
        self.assertEqual(summary["n"], 1426)
        self.assertAlmostEqual(summary["median"], 0.2098, places=3)
        _, rows = self._get("/api/library/query?knots=4&limit=5")
        self.assertEqual(rows["total"], 302)
        self.assertEqual(len(rows["rows"]), 5)
        self.assertAlmostEqual(rows["rows"][0]["contraction"], 0.4842, places=3)

    def test_figure_endpoints_return_png(self) -> None:
        for path in ("/api/figure/library?kind=histogram",
                     "/api/figure/library?kind=knots",
                     "/api/figure/curve/f1?style=band"):
            _, raw = self._get(path)
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", path)

    def test_check_endpoint(self) -> None:
        _, data = self._get("/api/check")
        self.assertEqual(len(data["results"]), 4)
        self.assertTrue(all(r["passed"] for r in data["results"]))

    def test_post_audit_custom_curve(self) -> None:
        _, data = self._post("/api/audit", {
            "id": "teal", "x": [0, 0.12, 2.5, 4], "y": [0, 0.54, 1, 1],
            "method": "exact", "domain": [0, 4],
        })
        self.assertAlmostEqual(data["audit"]["contraction"], 0.4842, places=3)
        self.assertTrue(data["figure"].startswith("data:image/png;base64,"))

    def test_post_audit_six_point_reports_transition_share(self) -> None:
        # 规范六点形式还会返回 Table 5 的量：
        # 过渡占比与耐受区间的带占比
        _, data = self._post("/api/audit", {
            "id": "f1", "x": [0, 1, 2, 3, 4, 5], "y": [0, 0, 1, 1, 0, 0],
            "method": "exact", "domain": [1, 4],
        })
        self.assertAlmostEqual(data["transition_share"], 2 / 3, places=12)
        self.assertAlmostEqual(
            data["domain_shares"]["band_linear"], 0.40, places=3)
        self.assertAlmostEqual(
            data["domain_shares"]["band_smoothed"], 0.284, places=3)
        self.assertAlmostEqual(
            data["domain_shares"]["contraction"], 0.2905, places=3)

    def test_unknown_route_and_bad_body(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/nope")
        self.assertEqual(ctx.exception.code, 404)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._post("/api/audit", {"x": [0, 1], "y": [0]})
        self.assertEqual(ctx.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
