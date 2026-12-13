"""命令行界面：``python -m si_toolkit <command>``。

仅使用标准库（argparse），因此该工具可在一个干净、可复现的环境中运行——
numpy 和 scipy 是仅有的第三方依赖，而 matplotlib 只有绘图命令才需要。

命令：
    check          运行论文定理的可执行验证
    curves         列出示例曲线（或用审计信息显示其中一条）
    audit          审计一条示例曲线或用户 CSV
    library        查询随附的 1426 条曲线审计表
    plot           将曲线对比 / 模糊带放大图渲染为 PNG
    library-plot   将库级图形渲染为 PNG
    export-audit   将示例曲线的审计结果写入 CSV
    serve          启动桌面网页应用
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from . import __version__
from .audit import audit_curve, domain_shares, transition_share
from .core import run_all_verifications
from .curves import EXAMPLE_CURVES, get_curve, list_curves
from .library import load_library

__all__ = ["main", "build_parser"]


def build_parser() -> argparse.ArgumentParser:
    """构建参数解析器。

    返回:
        配置好的 :class:`argparse.ArgumentParser`。
    """
    p = argparse.ArgumentParser(
        prog="si_toolkit",
        description="Smoothed SI model: a Habitat Suitability Index (HSI) "
                    "toolkit (周俊伟) with monotone-cubic smoothing, "
                    "kernel geometry, curve audit and the 1426-curve "
                    "ecorest library.",
    )
    p.add_argument("--version", action="version",
                   version=f"si_toolkit {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="verify the paper's analytic claims")

    pc = sub.add_parser("curves", help="list example curves")
    pc.add_argument("--id", dest="curve_id", default=None,
                    help="show one curve with its audit numbers")

    pa = sub.add_parser("audit", help="audit a curve (example or user CSV)")
    pa.add_argument("--id", dest="curve_id", default=None,
                    help="example curve identifier")
    pa.add_argument("--csv", dest="csv_path", default=None,
                    help="user CSV in long format (curve_id, x, y, ...)")
    pa.add_argument("--method", choices=("grid", "exact"), default="grid",
                    help="measurement convention (default: %(default)s)")
    pa.add_argument("--domain", default=None,
                    help="variable domain 'lo,hi' for domain-share reporting")

    pl = sub.add_parser("library", help="query the shipped audit table")
    pl.add_argument("--species", default=None, help="substring filter")
    pl.add_argument("--model", default=None, help="substring filter")
    pl.add_argument("--ecosystem", default=None, help="substring filter")
    pl.add_argument("--knots", default=None,
                    help="break-point count(s), comma separated")
    pl.add_argument("--canonical", action="store_true",
                    help="only canonical six-point curves")
    pl.add_argument("--min-contraction", type=float, default=None)
    pl.add_argument("--max-contraction", type=float, default=None)
    pl.add_argument("--top", type=int, default=10,
                    help="rows to print (default: %(default)s)")
    pl.add_argument("--summary", action="store_true",
                    help="print the headline statistics instead of rows")

    pp = sub.add_parser("plot", help="render a figure to PNG")
    pp.add_argument("--id", dest="curve_id", required=True,
                    help="example curve identifier")
    pp.add_argument("--style", choices=("curve", "band"), default="curve",
                    help="figure style (default: %(default)s)")
    pp.add_argument("--out", required=True, help="output PNG path")

    plp = sub.add_parser("library-plot", help="render a library figure to PNG")
    plp.add_argument("--kind", choices=("histogram", "knots"), default="histogram",
                     help="figure kind (default: %(default)s)")
    plp.add_argument("--out", required=True, help="output PNG path")

    pe = sub.add_parser("export-audit", help="export example-curve audit to CSV")
    pe.add_argument("--out", required=True, help="output CSV path")
    pe.add_argument("--method", choices=("grid", "exact"), default="grid")

    ps = sub.add_parser("serve", help="start the desktop web app")
    ps.add_argument("--port", type=int, default=8765)
    ps.add_argument("--host", default="127.0.0.1")
    ps.add_argument("--no-browser", action="store_true",
                    help="do not open the browser automatically")
    return p


# ------------------------------------------------------------------ 命令
def _cmd_check(args: argparse.Namespace) -> int:
    """运行并打印所有定理验证。"""
    print(f"si_toolkit {__version__} - executable verification\n")
    ok = True
    for r in run_all_verifications():
        ok &= r.passed
        print(f"  [{'PASS' if r.passed else 'FAIL'}] {r.name}")
        print(f"         measured {r.measured:.8f}   expected {r.expected:.8f}"
              f"   (tol {r.tolerance:g})")
        if r.detail:
            print(f"         {r.detail}")
    print("\nall checks passed" if ok else "\nSOME CHECKS FAILED")
    return 0 if ok else 1


def _cmd_curves(args: argparse.Namespace) -> int:
    """列出示例曲线，或用审计信息显示其中一条。"""
    if args.curve_id is None:
        print(f"{'id':26s} {'knots':>5s}  {'variable':38s} {'source'}")
        for c in list_curves():
            print(f"{c.curve_id:26s} {c.n_knots:5d}  {c.variable[:38]:38s} "
                  f"{c.source[:40]}")
        return 0
    c = get_curve(args.curve_id)
    a = audit_curve(c.x, c.y)
    print(f"{c.label}\n  species : {c.species or '(synthetic)'}")
    print(f"  variable: {c.variable}" + (f" [{c.unit}]" if c.unit else ""))
    print(f"  source  : {c.source}")
    print(f"  knots   : {c.n_knots}"
          f"{'  (canonical six-point form)' if c.is_canonical else ''}")
    print(f"  x = {list(c.x)}")
    print(f"  y = {list(c.y)}")
    print(f"  audit   : contraction {a.contraction:+.4f}, "
          f"band {a.band_T:.4f} -> {a.band_P:.4f}, "
          f"max |delta| {a.max_diff:.4f}, branches {a.n_branch}")
    if c.note:
        print(f"  note    : {c.note}")
    return 0


def _cmd_audit(args: argparse.Namespace) -> int:
    """审计一条示例曲线或用户 CSV 中的每条曲线。"""
    from .io_utils import read_curve_csv

    targets = []
    if args.csv_path:
        targets = read_curve_csv(args.csv_path)
        print(f"auditing {len(targets)} curve(s) from {args.csv_path} "
              f"[method={args.method}]\n")
    elif args.curve_id:
        targets = [get_curve(args.curve_id)]
    else:
        print("nothing to audit: pass --id or --csv", file=sys.stderr)
        return 2

    domain = None
    if args.domain:
        lo, hi = (float(v) for v in args.domain.split(","))
        domain = (lo, hi)

    rows = []
    for c in targets:
        a = audit_curve(c.x, c.y, method=args.method)
        row = {
            "curve": c.curve_id, "knots": a.n_knots,
            "canonical": a.canonical, "branches": a.n_branch,
            "band_T": round(a.band_T, 6), "band_P": round(a.band_P, 6),
            "contraction": round(a.contraction, 6),
            "max_diff": round(a.max_diff, 6),
        }
        if domain is not None and c.n_knots == 6:
            d = domain_shares(a, domain)
            row["domain_band_linear_%"] = round(100 * d["band_linear"], 2)
            row["domain_band_smoothed_%"] = round(100 * d["band_smoothed"], 2)
            row["transition_share_%"] = round(
                100 * transition_share(c.x, domain), 2)
        rows.append(row)

    keys = list(rows[0])
    widths = {k: max(len(k), *(len(str(r[k])) for r in rows)) for k in keys}
    print("  ".join(k.ljust(widths[k]) for k in keys))
    print("  ".join("-" * widths[k] for k in keys))
    for r in rows:
        print("  ".join(str(r[k]).ljust(widths[k]) for k in keys))
    return 0


def _cmd_library(args: argparse.Namespace) -> int:
    """查询随附的 1426 条曲线审计表。"""
    lib = load_library()
    if args.summary:
        s = lib.summary()
        print(f"curves                : {s['n']}")
        print(f"models / species      : {s['n_models']} / {s['n_species']}")
        print(f"median contraction    : {s['median']:.4f} "
              f"(IQR {s['iqr'][0]:.4f}-{s['iqr'][1]:.4f})")
        print(f"widening curves       : {s['n_widen']} "
              f"({100 * s['n_widen'] / s['n']:.1f}%)")
        print(f"no measurable change  : {s['n_zero']} "
              f"({100 * s['n_zero'] / s['n']:.1f}%)  [|contraction| < 1e-6]")
        print(f"near-zero (<1%)       : {s['n_indistinguishable']} "
              f"({100 * s['n_indistinguishable'] / s['n']:.1f}%)")
        print(f"above 29.1%           : {s['n_above_canonical']} "
              f"({100 * s['n_above_canonical'] / s['n']:.1f}%)")
        print(f"maximum contraction   : {s['max']:.4f} "
              f"({s['argmax'].model} / {s['argmax'].variable})")
        print(f"canonical six-point   : {s['canonical']['n']} curves, "
              f"contraction {s['canonical']['contraction_min']:.4f}-"
              f"{s['canonical']['contraction_max']:.4f}")
        print(f"max |delta|           : median {s['max_diff']['median']:.4f}, "
              f"max {s['max_diff']['max']:.4f}, "
              f"{s['max_diff']['n_above_bound']} above sqrt(3)/18")
        print(f"break-point histogram : {s['knots']}")
        return 0

    knots = None
    if args.knots:
        knots = [int(v) for v in args.knots.split(",")]
    sub = lib.filter(
        species=args.species, model=args.model, ecosystem=args.ecosystem,
        knots=knots, canonical=True if args.canonical else None,
        min_contraction=args.min_contraction, max_contraction=args.max_contraction,
    )
    print(f"{len(sub)} of {len(lib)} curves match\n")
    print(f"{'model':34s} {'variable':34s} {'knots':>5s} {'contraction':>11s} "
          f"{'max|d|':>8s}")
    for r in sorted(sub.records, key=lambda r: -r.contraction)[:args.top]:
        print(f"{r.model[:34]:34s} {r.variable[:34]:34s} {r.n_knots:5d} "
              f"{r.contraction:11.4f} {r.max_diff:8.4f}")
    return 0


def _cmd_plot(args: argparse.Namespace) -> int:
    """将曲线图形渲染为 PNG。"""
    import matplotlib.pyplot as plt  # noqa: F401（确保导入后端）

    from .plotting import figure_to_png_bytes, plot_band_zoom, plot_curve_comparison

    curve = get_curve(args.curve_id)
    if args.style == "curve":
        fig, _ = plot_curve_comparison(curve)
    else:
        fig, _ = plot_band_zoom(curve)
    out = Path(args.out)
    out.write_bytes(figure_to_png_bytes(fig))
    print(f"wrote {out}")
    return 0


def _cmd_library_plot(args: argparse.Namespace) -> int:
    """将库级图形渲染为 PNG。"""
    from .plotting import (figure_to_png_bytes, plot_contraction_vs_knots,
                           plot_library_histogram)

    lib = load_library()
    if args.kind == "histogram":
        fig, _ = plot_library_histogram(lib)
    else:
        fig, _ = plot_contraction_vs_knots(lib)
    out = Path(args.out)
    out.write_bytes(figure_to_png_bytes(fig))
    print(f"wrote {out}")
    return 0


def _cmd_export_audit(args: argparse.Namespace) -> int:
    """将所有示例曲线的审计结果导出为 CSV。"""
    import csv

    out = Path(args.out)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["curve_id", "label", "species", "variable", "unit",
                         "source", "n_knots", "canonical", "n_branch",
                         "band_T", "band_P", "contraction", "max_diff"])
        for c in list_curves():
            a = audit_curve(c.x, c.y, method=args.method)
            writer.writerow([c.curve_id, c.label, c.species, c.variable,
                             c.unit, c.source, a.n_knots, int(a.canonical),
                             a.n_branch, f"{a.band_T:.6f}", f"{a.band_P:.6f}",
                             f"{a.contraction:.6f}", f"{a.max_diff:.6f}"])
    print(f"wrote {out} ({len(list_curves())} curves, method={args.method})")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    """启动桌面网页应用。"""
    from .app import serve

    return serve(host=args.host, port=args.port,
                 open_browser=not args.no_browser)


_COMMANDS = {
    "check": _cmd_check,
    "curves": _cmd_curves,
    "audit": _cmd_audit,
    "library": _cmd_library,
    "plot": _cmd_plot,
    "library-plot": _cmd_library_plot,
    "export-audit": _cmd_export_audit,
    "serve": _cmd_serve,
}


def main(argv: Optional[Sequence[str]] = None) -> int:
    """``si-toolkit`` 控制台脚本的入口点。

    参数:
        argv: 参数向量（默认为 ``sys.argv[1:]``）。

    返回:
        进程退出码。
    """
    args = build_parser().parse_args(argv)
    return _COMMANDS[args.command](args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
