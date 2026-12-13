"""用于用户提供 SI 曲线的 CSV 交换格式。

该格式刻意保持朴素：每个控制点一行，UTF-8 编码，逗号分隔，带表头。
任何能粘贴进电子表格的内容都能被读回。

必需列：``curve_id``、``x``、``y``。
可选列：``label``、``species``、``variable``、``unit``、``source``、
``note``（缺省时用默认值填充）。
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable, List, Sequence

from .types import Curve

__all__ = ["read_curve_csv", "write_curve_csv", "curve_from_rows"]

REQUIRED_COLUMNS = ("curve_id", "x", "y")
OPTIONAL_COLUMNS = ("label", "species", "variable", "unit", "source", "note")


def read_curve_csv(path: Path | str) -> List[Curve]:
    """从长格式 CSV 读取曲线。

    参数：
        path：每个控制点占一行的 CSV 文件。

    返回：
        每个不同的 ``curve_id`` 对应一条 :class:`~si_toolkit.types.Curve`，
        按首次出现顺序排列。

    异常：
        ValueError：若缺少必需列或某行格式错误。
    """
    path = Path(path)
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(
                f"{path}: missing required column(s) {', '.join(missing)}; "
                f"found {reader.fieldnames}"
            )
        grouped: dict[str, list[tuple[float, float]]] = {}
        meta: dict[str, dict[str, str]] = {}
        for lineno, row in enumerate(reader, start=2):
            cid = (row.get("curve_id") or "").strip()
            if not cid:
                raise ValueError(f"{path}:{lineno}: empty curve_id")
            try:
                x, y = float(row["x"]), float(row["y"])
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"{path}:{lineno}: x/y must be numbers ({exc})"
                ) from exc
            grouped.setdefault(cid, []).append((x, y))
            if cid not in meta:
                meta[cid] = {
                    k: (row.get(k) or "").strip()
                    for k in ("label", "species", "variable", "unit", "source", "note")
                }
    return curve_from_rows(
        [(cid, pts, meta[cid]) for cid, pts in grouped.items()]
    )


def curve_from_rows(
    rows: Sequence[tuple[str, Sequence[tuple[float, float]], dict[str, str]]]
) -> List[Curve]:
    """从 ``(id, [(x, y), ...], 元数据)`` 三元组构建曲线。

    参数：
        rows：由 :func:`read_curve_csv` 产生的三元组。

    返回：
        :class:`~si_toolkit.types.Curve` 列表。
    """
    out: List[Curve] = []
    for cid, pts, meta in rows:
        pts = sorted(pts, key=lambda p: p[0])
        out.append(Curve(
            curve_id=cid,
            label=meta.get("label") or cid,
            species=meta.get("species", ""),
            variable=meta.get("variable", ""),
            unit=meta.get("unit", ""),
            source=meta.get("source", "user-supplied CSV"),
            x=tuple(float(p[0]) for p in pts),
            y=tuple(float(p[1]) for p in pts),
            note=meta.get("note", ""),
        ))
    return out


def write_curve_csv(curves: Iterable[Curve], path: Path | str) -> Path:
    """将曲线写入 :func:`read_curve_csv` 可读取的长格式 CSV。

    参数：
        curves：要序列化的曲线。
        path：目标文件。

    返回：
        所写入的路径。
    """
    path = Path(path)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=("curve_id", "label", "species", "variable", "unit",
                        "source", "note", "x", "y"),
        )
        writer.writeheader()
        for c in curves:
            for x, y in zip(c.x, c.y):
                writer.writerow({
                    "curve_id": c.curve_id, "label": c.label,
                    "species": c.species, "variable": c.variable,
                    "unit": c.unit, "source": c.source, "note": c.note,
                    "x": repr(x), "y": repr(y),
                })
    return path
