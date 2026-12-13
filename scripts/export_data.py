#!/usr/bin/env python3
"""将论文的数据表从审计 JSON 导出为随包发布的 CSV 文件。

溯源链（保留在仓库内，以便数据可以重新导出）：

    ecorest::HSImodels.RData            （原始 USFWS 控制点，不随包发布）
        -> r16_lib.py audit             （逐曲线几何信息，离线运行一次）
        -> r16_lib.json                 （审计结果，1 MB）
        -> src/si_toolkit/data/si_library_metrics.csv   （本脚本，1426 行）
        -> src/si_toolkit/data/si_library_branches.csv  （本脚本，分支）

CSV 位于包内，因此 wheel 安装时会随包发布；关于许可的讨论和完整的重新生成
步骤，请参见 DATA.md（仓库根目录）。

用法：
    python scripts/export_data.py [--audit-json PATH] [--data-dir PATH]
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

METRIC_COLUMNS = [
    "model", "variable", "species", "ecosystem",
    "n_knots", "n_branch", "canonical",
    "band_T", "band_P", "contraction", "ratio", "max_diff",
]
BRANCH_COLUMNS = [
    "model", "variable", "branch", "span", "w_T", "w_P",
    "d0.2", "d0.2_n", "d0.8", "d0.8_n",
]


def export(audit_json: Path, data_dir: Path) -> tuple[Path, Path]:
    """从审计 JSON 写出两个 CSV 表。

    参数：
        audit_json：r16_lib.json 的路径（离线审计结果）。
        data_dir：CSV 文件的目标目录。

    返回：
        (metrics_csv, branches_csv) 路径元组。
    """
    payload = json.loads(audit_json.read_text(encoding="utf-8"))
    curves = payload["curves"]

    metrics_path = data_dir / "si_library_metrics.csv"
    with metrics_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=METRIC_COLUMNS)
        writer.writeheader()
        for c in curves:
            writer.writerow({
                "model": c["model"],
                "variable": c["variable"],
                "species": c.get("species", ""),
                "ecosystem": c.get("ecosystem", ""),
                "n_knots": c["n_knots"],
                "n_branch": c["n_branch"],
                "canonical": int(bool(c.get("canonical"))),
                "band_T": _fmt(c.get("band_T")),
                "band_P": _fmt(c.get("band_P")),
                "contraction": _fmt(c.get("contraction")),
                "ratio": _fmt(c.get("ratio")),
                "max_diff": _fmt(c.get("max_diff")),
            })

    branches_path = data_dir / "si_library_branches.csv"
    with branches_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=BRANCH_COLUMNS)
        writer.writeheader()
        for c in curves:
            for k, b in enumerate(c.get("branch", [])):
                writer.writerow({
                    "model": c["model"],
                    "variable": c["variable"],
                    "branch": k,
                    "span": _fmt(b.get("span")),
                    "w_T": _fmt(b.get("w_T")),
                    "w_P": _fmt(b.get("w_P")),
                    "d0.2": _fmt(b.get("d0.2")),
                    "d0.2_n": _fmt(b.get("d0.2_n")),
                    "d0.8": _fmt(b.get("d0.8")),
                    "d0.8_n": _fmt(b.get("d0.8_n")),
                })
    return metrics_path, branches_path


def _fmt(value: object) -> str:
    """以完整往返精度渲染浮点数，None 渲染为空字符串。"""
    if value is None:
        return ""
    if isinstance(value, float):
        return repr(value)
    return str(value)


def main() -> None:
    here = Path(__file__).resolve().parent
    # 数据位于包内，因此 wheel 安装时也会随包发布
    default_dir = here.parent / "src" / "si_toolkit" / "data"
    default_audit = default_dir / "r16_lib.json"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-json", type=Path, default=default_audit,
                        help="path to r16_lib.json (default: %(default)s)")
    parser.add_argument("--data-dir", type=Path, default=default_dir,
                        help="destination directory (default: %(default)s)")
    args = parser.parse_args()
    m, b = export(args.audit_json, args.data_dir)
    n_m = sum(1 for _ in m.open(encoding="utf-8")) - 1
    n_b = sum(1 for _ in b.open(encoding="utf-8")) - 1
    print(f"wrote {m}  ({n_m} rows)")
    print(f"wrote {b}  ({n_b} rows)")


if __name__ == "__main__":
    main()
