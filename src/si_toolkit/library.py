"""1426 条曲线的审计库：加载、筛选、汇总。

随包分发的 ``si_toolkit/data/si_library_metrics.csv`` 表格，是对 ecorest R 包
随附的 349 个官方 USFWS HSI 模型中所有表格化连续 SI 曲线的审计
（349 个模型 → 1426 条连续曲线 → 283 个至少含一条连续曲线的模型 →
137 个物种；精确的筛选规则见 ``DATA.md``（仓库根目录））。

随包只分发派生测量量（带宽、收缩率、偏差）以及曲线元数据；原始控制点
留在 ecorest 中，受其自身许可证约束。:meth:`LibraryTable.summary` 复现论文
中引用的每一个头条数字，单元测试会对这些数字进行断言。
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from . import paths
from .types import LibraryRecord

__all__ = ["LibraryTable", "load_library"]

#: 随包数据文件的默认位置（位于已安装包内部，
#: 因此 wheel 安装与仓库检出完全一致）。
DEFAULT_DATA_DIR = paths.data_dir()


def _as_float(text: str) -> float:
    return float(text) if text not in ("", "nan", "None") else float("nan")


@dataclass(frozen=True)
class LibraryTable:
    """一张带查询辅助函数的不可变审计 SI 曲线表。

    属性：
        records：审计后的曲线，每条一个 :class:`LibraryRecord`。
        branches：以 ``(model, variable)`` 为键的分支级明细。
    """

    records: Tuple[LibraryRecord, ...]
    branches: Tuple[Dict[str, object], ...] = ()

    # ------------------------------------------------------------- 基础
    def __len__(self) -> int:
        return len(self.records)

    def __iter__(self):
        return iter(self.records)

    def __getitem__(self, idx: int) -> LibraryRecord:
        return self.records[idx]

    @property
    def contractions(self) -> np.ndarray:
        """每条记录的曲线级收缩率。"""
        return np.array([r.contraction for r in self.records], dtype=float)

    @property
    def max_diffs(self) -> np.ndarray:
        """每条记录的最大逐点偏差。"""
        return np.array([r.max_diff for r in self.records], dtype=float)

    # ------------------------------------------------------------- 查询
    def filter(
        self,
        species: Optional[str] = None,
        model: Optional[str] = None,
        ecosystem: Optional[str] = None,
        knots: Optional[int | Sequence[int]] = None,
        canonical: Optional[bool] = None,
        min_contraction: Optional[float] = None,
        max_contraction: Optional[float] = None,
    ) -> "LibraryTable":
        """返回满足所有给定条件的记录子集。

        参数：
            species：对物种名做的不区分大小写子串匹配。
            model：对模型 id 做的不区分大小写子串匹配。
            ecosystem：对生态系统做的不区分大小写子串匹配。
            knots：一个或若干个断点数。
            canonical：限定为（或排除）规范形六点形式。
            min_contraction：保留收缩率 >= 该值的记录。
            max_contraction：保留收缩率 <= 该值的记录。

        返回：
            包含匹配记录的新 :class:`LibraryTable`。
        """
        if isinstance(knots, int):
            knots = (knots,)
        knot_set = set(knots) if knots is not None else None

        def ok(r: LibraryRecord) -> bool:
            if species and species.lower() not in r.species.lower():
                return False
            if model and model.lower() not in r.model.lower():
                return False
            if ecosystem and ecosystem.lower() not in r.ecosystem.lower():
                return False
            if knot_set is not None and r.n_knots not in knot_set:
                return False
            if canonical is not None and r.canonical != canonical:
                return False
            if min_contraction is not None and r.contraction < min_contraction:
                return False
            if max_contraction is not None and r.contraction > max_contraction:
                return False
            return True

        return LibraryTable(records=tuple(r for r in self.records if ok(r)))

    def search(self, query: str) -> "LibraryTable":
        """对模型、物种与变量名做子串搜索。

        参数：
            query：不区分大小写的子串。

        返回：
            包含匹配记录的新 :class:`LibraryTable`。
        """
        q = query.lower()
        keep = tuple(
            r for r in self.records
            if q in r.model.lower() or q in r.species.lower()
            or q in r.variable.lower()
        )
        return LibraryTable(records=keep)

    # ------------------------------------------------------------ 汇总
    def knot_counts(self) -> Dict[int, int]:
        """断点数的直方图，升序。"""
        out: Dict[int, int] = {}
        for r in self.records:
            out[r.n_knots] = out.get(r.n_knots, 0) + 1
        return dict(sorted(out.items()))

    def contraction_by_knots(self) -> Dict[int, Tuple[float, int]]:
        """每个断点数对应的中位收缩率与计数。

        返回：
            映射 ``n_knots -> (中位收缩率, 计数)``。
        """
        buckets: Dict[int, List[float]] = {}
        for r in self.records:
            buckets.setdefault(r.n_knots, []).append(r.contraction)
        return {k: (float(np.median(v)), len(v)) for k, v in sorted(buckets.items())}

    def histogram(
        self, bins: Sequence[float] = (-1.0, 0.0, 0.01, 0.21, 0.295, 1.0)
    ) -> Tuple[List[int], List[float]]:
        """按论文的分箱对曲线级收缩率做直方图。

        参数：
            bins：箱边界（默认匹配论文图 10 中使用的五类结果族：
                变宽、不可区分、1–21%、21–29.5%、超过 29.5%）。

        返回：
            ``(counts, edges)``，且 ``len(counts) == len(edges) - 1``。
        """
        counts, edges = np.histogram(self.contractions, bins=np.asarray(bins))
        return [int(c) for c in counts], [float(e) for e in edges]

    def summary(self) -> Dict[str, object]:
        """论文中引用的每一个头条统计量。

        返回：
            字典，键为 ``n``、``median``、``iqr``、``quantiles``、
            ``n_widen``、``n_zero``、``n_above_canonical``、``max``、``argmax``、
            ``canonical``、``knots``、``by_knots``、``max_diff`` 以及
            ``n_models`` / ``n_species`` / ``n_ecosystems``。
        """
        con = self.contractions
        md = self.max_diffs
        canon = [r for r in self.records if r.canonical]
        i_max = int(np.argmax(con)) if con.size else -1
        q = lambda v, p: float(np.percentile(v, p))  # noqa: E731
        return {
            "n": int(con.size),
            "median": float(np.median(con)),
            "iqr": (q(con, 25), q(con, 75)),
            "quantiles": {p: q(con, p) for p in (0, 5, 25, 50, 75, 95, 100)},
            "n_widen": int((con < -1e-6).sum()),
            "n_zero": int((np.abs(con) < 1e-6).sum()),
            "n_indistinguishable": int((np.abs(con) < 0.01).sum()),
            "n_above_canonical": int((con > 0.2906).sum()),
            "max": float(con.max()) if con.size else float("nan"),
            "argmax": self.records[i_max] if i_max >= 0 else None,
            "canonical": {
                "n": len(canon),
                "contraction_min": float(min(r.contraction for r in canon)) if canon else float("nan"),
                "contraction_max": float(max(r.contraction for r in canon)) if canon else float("nan"),
                "max_diff_max": float(max(r.max_diff for r in canon)) if canon else float("nan"),
            },
            "knots": self.knot_counts(),
            "by_knots": self.contraction_by_knots(),
            "max_diff": {
                "median": float(np.median(md)) if md.size else float("nan"),
                "max": float(md.max()) if md.size else float("nan"),
                "n_above_bound": int((md > np.sqrt(3.0) / 18.0).sum()),
            },
            "n_models": len({r.model for r in self.records}),
            "n_species": len({r.species for r in self.records if r.species}),
            "n_ecosystems": len({r.ecosystem for r in self.records if r.ecosystem}),
        }

    # ------------------------------------------------------------- 导出
    def to_rows(self) -> List[Dict[str, object]]:
        """以扁平字典形式返回记录（可直接用于 CSV）。"""
        return [
            {
                "model": r.model,
                "variable": r.variable,
                "species": r.species,
                "ecosystem": r.ecosystem,
                "n_knots": r.n_knots,
                "n_branch": r.n_branch,
                "canonical": int(r.canonical),
                "band_T": r.band_T,
                "band_P": r.band_P,
                "contraction": r.contraction,
                "ratio": r.ratio,
                "max_diff": r.max_diff,
            }
            for r in self.records
        ]


def load_library(
    data_dir: Path | str = DEFAULT_DATA_DIR,
    with_branches: bool = True,
) -> LibraryTable:
    """加载随包的审计表。

    参数：
        data_dir：包含 ``si_library_metrics.csv`` 的目录（当 ``with_branches``
            为真时，还包含 ``si_library_branches.csv``）。
        with_branches：同时加载分支级长表。

    返回：
        一个已填充数据的 :class:`LibraryTable`。

    异常：
        FileNotFoundError：若 metrics CSV 缺失。
    """
    data_dir = Path(data_dir)
    metrics_path = data_dir / "si_library_metrics.csv"
    if not metrics_path.exists():
        raise FileNotFoundError(
            f"audit table not found: {metrics_path}; run "
            "scripts/export_data.py to rebuild it from r16_lib.json"
        )
    records: List[LibraryRecord] = []
    with metrics_path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            records.append(LibraryRecord(
                model=row["model"],
                variable=row["variable"],
                species=row.get("species", ""),
                ecosystem=row.get("ecosystem", ""),
                n_knots=int(row["n_knots"]),
                n_branch=int(row["n_branch"]),
                canonical=bool(int(row["canonical"])),
                band_T=_as_float(row["band_T"]),
                band_P=_as_float(row["band_P"]),
                contraction=_as_float(row["contraction"]),
                ratio=_as_float(row["ratio"]),
                max_diff=_as_float(row["max_diff"]),
            ))

    branches: Tuple[Dict[str, object], ...] = ()
    if with_branches:
        bpath = data_dir / "si_library_branches.csv"
        if bpath.exists():
            with bpath.open(newline="", encoding="utf-8") as fh:
                branches = tuple(dict(r) for r in csv.DictReader(fh))
    return LibraryTable(records=tuple(records), branches=branches)


def branches_for(library: LibraryTable, model: str, variable: str) -> List[Dict[str, object]]:
    """一条曲线的分支级行。

    参数：
        library：一个已加载的 :class:`LibraryTable`。
        model：模型标识符。
        variable：模型内的变量名。

    返回：
        分支字典列表（未知时为空）。
    """
    return [
        b for b in library.branches
        if b["model"] == model and b["variable"] == variable
    ]
