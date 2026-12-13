"""桌面网页应用：``python -m si_toolkit serve``。

一个本地的单用户应用，由 Python 标准库（:mod:`http.server`）提供服务，
前端浏览器界面零依赖。有意弃用 Tkinter GUI：除 numpy/scipy 外无第三方
依赖，在 Windows/macOS/Linux 上行为一致，而且整个界面就是纯 HTTP + JSON，
这使它易于脚本化和测试（参见 ``tests/test_app.py``）。

布局::

    GET  /                          单页应用（web/index.html）
    GET  /app.js, /style.css        静态资源
    GET  /api/curves                示例曲线注册表
    GET  /api/curve/<id>            曲线 + 审计数值（两种约定）
    GET  /api/figure/curve/<id>     渲染 PNG（查询参数：style=curve|band）
    POST /api/audit                 审计一条用户提供的曲线（JSON 请求体）
    GET  /api/library/summary       1426 条曲线的总体统计
    GET  /api/library/query         筛选后的行（查询参数）
    GET  /api/figure/library        渲染 PNG（查询参数：kind=histogram|knots）
    GET  /api/check                 可执行定理验证
"""
from __future__ import annotations

import base64
import json
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import parse_qs, urlparse

from . import __version__
from .audit import audit_curve, domain_shares, transition_share
from . import paths
from .core import run_all_verifications
from .curves import CURVE_GROUPS, EXAMPLE_CURVES, get_curve, list_curves
from .library import load_library

__all__ = ["serve", "make_handler"]

WEB_DIR = paths.web_dir()
_LIBRARY_CACHE: dict = {}
_LIBRARY_LOCK = threading.Lock()


def _library():
    """加载一次审计表并缓存（线程安全）。"""
    with _LIBRARY_LOCK:
        if "table" not in _LIBRARY_CACHE:
            _LIBRARY_CACHE["table"] = load_library()
        return _LIBRARY_CACHE["table"]


def _figure_png(builder) -> str:
    """渲染图形并以 base64 data URI 返回。"""
    from .plotting import figure_to_png_bytes

    fig, _ = builder()
    try:
        raw = figure_to_png_bytes(fig)
    finally:
        import matplotlib.pyplot as plt

        plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def _curve_payload(curve_id: str) -> dict:
    """单条示例曲线的 JSON 载荷：元数据 + 审计 + 图形。"""
    curve = get_curve(curve_id)
    grid = audit_curve(curve.x, curve.y, method="grid")
    exact = audit_curve(curve.x, curve.y, method="exact")
    from .plotting import plot_band_zoom, plot_curve_comparison

    return {
        "curve": {
            "curve_id": curve.curve_id, "label": curve.label,
            "species": curve.species, "variable": curve.variable,
            "unit": curve.unit, "source": curve.source, "note": curve.note,
            "x": list(curve.x), "y": list(curve.y),
            "n_knots": curve.n_knots, "canonical": curve.is_canonical,
        },
        "audit": {
            "grid": grid.as_dict(), "exact": exact.as_dict(),
            "branches": [
                {
                    "span": b.span, "w_T": b.w_T, "w_P": b.w_P,
                    "contraction": b.contraction,
                    "x_02_T": b.x_02_T, "x_08_T": b.x_08_T,
                    "x_02_P": b.x_02_P, "x_08_P": b.x_08_P,
                    "shifts": b.shifts, "shifts_norm": b.shifts_norm,
                }
                for b in exact.branches
            ],
        },
        "figures": {
            "curve": _figure_png(lambda: plot_curve_comparison(curve)),
            "band": _figure_png(lambda: plot_band_zoom(curve, exact)),
        },
    }


def _audit_payload(body: dict) -> dict:
    """从 JSON 请求体审计一条用户提供的曲线。"""
    curve_id = str(body.get("id", "user-curve"))[:64] or "user-curve"
    x = [float(v) for v in body["x"]]
    y = [float(v) for v in body["y"]]
    method = str(body.get("method", "exact"))
    if method not in ("grid", "exact"):
        raise ValueError("method must be 'grid' or 'exact'")
    audit = audit_curve(x, y, method=method)
    payload = {
        "id": curve_id,
        "n_knots": audit.n_knots,
        "canonical": audit.canonical,
        "audit": audit.as_dict(),
        "branches": [
            {"span": b.span, "w_T": b.w_T, "w_P": b.w_P,
             "contraction": b.contraction, "shifts_norm": b.shifts_norm}
            for b in audit.branches
        ],
    }
    domain = body.get("domain")
    if domain and len(x) == 6:
        payload["domain_shares"] = domain_shares(audit, (float(domain[0]), float(domain[1])))
        payload["transition_share"] = transition_share(x, (float(domain[0]), float(domain[1])))
    return payload


def make_handler():
    """构建请求处理类（闭包捕获应用状态）。"""

    class Handler(BaseHTTPRequestHandler):
        """桌面应用的 JSON API + 静态文件。"""

        server_version = f"si_toolkit/{__version__}"

        # ------------------------------------------------------------ 辅助函数
        def _send_json(self, obj, status: int = 200) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, raw: bytes, ctype: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_file(self, path: Path) -> None:
            if not path.is_file():
                self._send_json({"error": f"not found: {path.name}"}, 404)
                return
            ctype = {
                ".html": "text/html; charset=utf-8",
                ".js": "text/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8",
            }.get(path.suffix, "application/octet-stream")
            self._send_bytes(path.read_bytes(), ctype)

        def log_message(self, fmt, *args):  # 更安静的日志
            """每个请求向 stderr 输出一行日志。"""
            import sys

            sys.stderr.write("  %s - %s\n" % (self.address_string(), fmt % args))

        # --------------------------------------------------------------- GET
        def do_GET(self) -> None:
            """路由 GET 请求。"""
            parsed = urlparse(self.path)
            route = parsed.path.rstrip("/") or "/"
            query = parse_qs(parsed.query)
            try:
                if route == "/":
                    self._send_file(WEB_DIR / "index.html")
                elif route in ("/app.js", "/style.css"):
                    self._send_file(WEB_DIR / route.lstrip("/"))
                elif route == "/api/curves":
                    self._send_json({
                        "version": __version__,
                        "curves": [
                            {"curve_id": c.curve_id, "label": c.label,
                             "species": c.species, "variable": c.variable,
                             "unit": c.unit, "n_knots": c.n_knots,
                             "canonical": c.is_canonical, "note": c.note}
                            for c in list_curves()
                        ],
                        "groups": {g: list(ids)
                                   for g, ids in CURVE_GROUPS.items()},
                    })
                elif route.startswith("/api/curve/"):
                    self._send_json(_curve_payload(route.split("/")[-1]))
                elif route.startswith("/api/figure/curve/"):
                    from .plotting import plot_band_zoom, plot_curve_comparison

                    curve = get_curve(route.split("/")[-1])
                    style = (query.get("style") or ["curve"])[0]
                    if style == "band":
                        exact = audit_curve(curve.x, curve.y, method="exact")
                        png = _figure_png(lambda: plot_band_zoom(curve, exact))
                    else:
                        png = _figure_png(lambda: plot_curve_comparison(curve))
                    self._send_bytes(
                        base64.b64decode(png.split(",", 1)[1]), "image/png")
                elif route == "/api/library/summary":
                    lib = _library()
                    summary = lib.summary()
                    # LibraryRecord 无法 JSON 序列化；保留前端需要的字段，
                    # 并按名称标识 argmax。
                    summary["argmax"] = {
                        "model": summary["argmax"].model,
                        "variable": summary["argmax"].variable,
                        "species": summary["argmax"].species,
                        "contraction": summary["argmax"].contraction,
                    }
                    self._send_json(summary)
                elif route == "/api/library/query":
                    lib = _library()
                    knots = query.get("knots", [None])[0]
                    sub = lib.filter(
                        species=query.get("species", [None])[0],
                        model=query.get("model", [None])[0],
                        ecosystem=query.get("ecosystem", [None])[0],
                        knots=[int(v) for v in knots.split(",")]
                        if knots else None,
                        canonical=query.get("canonical", [None])[0] == "1"
                        or None,
                        min_contraction=_f(query.get("min_contraction")),
                        max_contraction=_f(query.get("max_contraction")),
                    )
                    limit = int(query.get("limit", ["50"])[0])
                    self._send_json({
                        "total": len(sub),
                        "rows": [
                            {"model": r.model, "variable": r.variable,
                             "species": r.species, "ecosystem": r.ecosystem,
                             "n_knots": r.n_knots, "canonical": r.canonical,
                             "contraction": round(r.contraction, 4),
                             "max_diff": round(r.max_diff, 4)}
                            for r in sorted(sub.records,
                                            key=lambda r: -r.contraction)[:limit]
                        ],
                    })
                elif route == "/api/figure/library":
                    from .plotting import (plot_contraction_vs_knots,
                                           plot_library_histogram)

                    lib = _library()
                    kind = (query.get("kind") or ["histogram"])[0]
                    if kind == "knots":
                        png = _figure_png(lambda: plot_contraction_vs_knots(lib))
                    else:
                        png = _figure_png(lambda: plot_library_histogram(lib))
                    self._send_bytes(
                        base64.b64decode(png.split(",", 1)[1]), "image/png")
                elif route == "/api/check":
                    self._send_json({
                        "results": [
                            {"name": r.name, "measured": r.measured,
                             "expected": r.expected, "tolerance": r.tolerance,
                             "detail": r.detail, "passed": r.passed}
                            for r in run_all_verifications()
                        ]
                    })
                else:
                    self._send_json({"error": f"unknown route {route}"}, 404)
            except KeyError as exc:
                self._send_json({"error": f"unknown identifier: {exc}"}, 404)
            except (ValueError, FileNotFoundError) as exc:
                self._send_json({"error": str(exc)}, 400)
            except Exception as exc:  # pragma: no cover - 防御性处理
                self._send_json({"error": f"{type(exc).__name__}: {exc}"}, 500)

        # -------------------------------------------------------------- POST
        def do_POST(self) -> None:
            """路由 POST 请求（自定义曲线审计）。"""
            parsed = urlparse(self.path)
            route = parsed.path.rstrip("/")
            if route != "/api/audit":
                self._send_json({"error": f"unknown route {route}"}, 404)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length) or b"{}")
                payload = _audit_payload(body)
                # 也渲染自定义曲线
                from .types import Curve
                from .plotting import plot_curve_comparison

                curve = Curve(
                    curve_id=payload["id"], label=payload["id"], species="",
                    variable=str(body.get("variable", "x")),
                    unit=str(body.get("unit", "")),
                    source="user input (this session)",
                    x=tuple(float(v) for v in body["x"]),
                    y=tuple(float(v) for v in body["y"]),
                )
                payload["figure"] = _figure_png(
                    lambda: plot_curve_comparison(curve))
                self._send_json(payload)
            except (ValueError, KeyError, TypeError) as exc:
                self._send_json({"error": f"{type(exc).__name__}: {exc}"}, 400)

    return Handler


def _f(values) -> Optional[float]:
    """将第一个查询值转为 float，否则返回 None。"""
    if not values or values[0] in ("", None):
        return None
    return float(values[0])


def serve(host: str = "127.0.0.1", port: int = 8765,
          open_browser: bool = True) -> int:
    """启动桌面应用并阻塞运行，直到被中断。

    参数:
        host: 要绑定的接口（默认仅 localhost）。
        port: TCP 端口。
        open_browser: 是否在启动时打开默认浏览器。

    返回:
        进程退出码（正常关闭时为 0）。
    """
    handler = make_handler()
    server = ThreadingHTTPServer((host, port), handler)
    url = f"http://{host}:{port}/"
    print(f"si_toolkit {__version__} desktop app")
    print(f"  serving {url}  (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()
    return 0
