#!/usr/bin/env python3
"""si_toolkit 五分钟速览。

从仓库根目录运行：

    python examples/quickstart.py

它依次演示：

1. 可执行定理检查（论文的四条解析性论断）；
2. 审计一条已发表的曲线——表 3 中的鲤鱼流速曲线；
3. 查询 1426 条曲线的库审计；
4. 渲染论文所依据的双面板图形。

所有内容都打印到 stdout；唯一的副作用是在本脚本旁写入
``carps_velocity.png``。
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))

from si_toolkit import (audit_curve, get_curve, load_library,
                        run_all_verifications)
from si_toolkit.plotting import plot_curve_comparison, figure_to_png_bytes

HERE = os.path.dirname(os.path.abspath(__file__))


def section(title: str) -> None:
    print(f"\n{'-' * 64}\n{title}\n{'-' * 64}")


def main() -> None:
    # ------------------------------------------------------------------ 1
    section("1. Theorem checks (python -m si_toolkit check)")
    for r in run_all_verifications():
        flag = "PASS" if r.passed else "FAIL"
        print(f"  [{flag}] {r.name}: {r.detail}")

    # ------------------------------------------------------------------ 2
    section("2. Audit one curve (Table 3: carps, velocity)")
    curve = get_curve("carps_velocity")
    print(f"  {curve.label} -- {curve.source}")
    print(f"  {curve.n_knots} control points: x = {curve.x}")
    audit = audit_curve(curve.x, curve.y, method="exact")
    print(f"  ambiguous band, linear     : {audit.band_T:.4f}")
    print(f"  ambiguous band, smoothed   : {audit.band_P:.4f}")
    print(f"  contraction 1 - w_P/w_T    : {audit.contraction:.4f}"
          f"   (paper: 0.290)")
    print(f"  max |smoothed - linear|    : {audit.max_diff:.6f}")
    for i, b in enumerate(audit.branches, 1):
        shifts = ", ".join(f"{k}:{v:+.4f}" for k, v in b.shifts.items())
        print(f"    branch {i}: span {b.span:.3f}, w_T {b.w_T:.4f}, "
              f"w_P {b.w_P:.4f}  (shifts {shifts})")

    # ------------------------------------------------------------------ 3
    section("3. The 1426-curve library audit (Section 3.3)")
    lib = load_library()
    s = lib.summary()
    worst = s["argmax"]
    print(f"  curves                     : {s['n']} "
          f"({s['n_models']} models, {s['n_species']} species)")
    print(f"  median contraction         : {s['median']:.4f}"
          f"   (paper: 0.210)")
    print(f"  IQR                        : {s['iqr'][0]:.4f} - {s['iqr'][1]:.4f}")
    print(f"  curves that widen          : {s['n_widen']}"
          f"   (paper: 39, 2.7%)")
    print(f"  indistinguishable          : {s['n_zero']}"
          f"   (paper: 138, 9.7%)")
    print(f"  beyond the six-point value : {s['n_above_canonical']}"
          f"   (paper: 109, 7.6%)")
    print(f"  worst case                 : {s['max']:.4f} "
          f"({worst.model}, {worst.variable})")
    counts = lib.knot_counts()
    print(f"  break-point histogram      : "
          f"{ {k: counts[k] for k in sorted(counts)} }")

    # ------------------------------------------------------------------ 4
    section("4. Figure (paper Fig. 11 style)")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plot_curve_comparison(curve)
    out = os.path.join(HERE, "carps_velocity.png")
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {out}")

    # 双面板图形：曲线 + 模糊带放大图
    from si_toolkit.plotting import plot_band_zoom
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 3.4))
    plot_curve_comparison(curve, ax=a1)
    plot_band_zoom(curve, ax=a2)
    out2 = os.path.join(HERE, "carps_velocity_panels.png")
    fig.savefig(out2, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {out2}")

    print("\nDone. Try `python -m si_toolkit serve` for the desktop app.")


if __name__ == "__main__":
    main()
