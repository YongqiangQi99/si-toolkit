#!/usr/bin/env python3
"""用随附的工具包逐行复现论文的表 5。

    python examples/reproduce_table5.py

表 5 用 *exact* 约定（解析插值上的 Brent 等值线）测量六条示例曲线，
这正是为何每个完整的过渡区间都精确读数为 29.0%。打印出的数值会与已发表
的数值进行对比；若任一行不一致，脚本将以非零退出码结束。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))

from si_toolkit.audit import audit_curve, domain_shares, transition_share
from si_toolkit.curves import get_curve

# （曲线 id、标签、单位、耐受区间）—— 与论文中打印的一致。
TABLE_4 = (
    ("f1", "Synthetic", "-", (1.0, 4.0)),
    ("f2", "Synthetic", "-", (1.0, 3.0)),
    ("eel_velocity", "Japanese eel, velocity", "m/s", (0.05, 0.70)),
    ("eel_depth", "Japanese eel, depth", "m", (0.8, 5.8)),
    ("carps_depth", "Carps, depth", "m", (1.0, 30.0)),
    ("carps_velocity", "Carps, velocity", "m/s", (0.2, 3.0)),
)

# 已发表数值（占耐受区间的百分比），用于对比。
PUBLISHED = {
    "f1": (66.7, 40.0, 28.4, 29.0),
    "f2": (75.0, 45.0, 31.9, 29.0),
    "eel_velocity": (41.5, 24.9, 17.7, 29.0),
    "eel_depth": (60.0, 36.0, 25.5, 29.0),
    "carps_depth": (65.5, 39.3, 27.9, 29.0),
    "carps_velocity": (87.5, 52.5, 37.3, 29.0),
}

HEADER = (f"{'SI curve':<28}{'domain':>14}{'transition':>12}"
          f"{'band, lin.':>12}{'band, sm.':>11}{'contraction':>13}")


def main() -> int:
    print(HEADER)
    print("-" * len(HEADER))
    ok = True
    for cid, label, unit, domain in TABLE_4:
        curve = get_curve(cid)
        audit = audit_curve(curve.x, curve.y, method="exact")
        share = domain_shares(audit, domain)
        row = (100 * transition_share(curve.x, domain),
               100 * share["band_linear"],
               100 * share["band_smoothed"],
               100 * share["contraction"])
        span = f"{domain[0]:g}-{domain[1]:g} {unit}".strip()
        print(f"{label:<28}{span:>14}{row[0]:>11.1f}%{row[1]:>11.1f}%"
              f"{row[2]:>10.1f}%{row[3]:>12.1f}%")
        pub = PUBLISHED[cid]
        for got, want, what in zip(row, pub,
                                   ("transition", "band_T", "band_P",
                                    "contraction")):
            if abs(got - want) > 0.06:  # 已发表数值四舍五入到 0.1
                print(f"  MISMATCH {cid} {what}: computed {got:.3f}, "
                      f"published {want:.1f}")
                ok = False
    print("-" * len(HEADER))
    print("RESULT:", "all six rows reproduce Table 5" if ok else "MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
