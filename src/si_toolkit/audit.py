"""按论文的测量约定审计任意一张表格化 SI 曲线。

本模块是对离线审计脚本的忠实移植，该脚本生成了随包分发的
1426 行表格 ``si_toolkit/data/si_library_metrics.csv``；下面的常量与辅助
函数保持完全一致，因此对某条曲线重新审计会逐位复现已发表的数据。

约定（论文第 3.3 节与图 9）：

* 线性约定为 ``SI_T``（控制点之间的直线）；
* 平滑约定为 Fritsch–Butland 单调三次插值（PCHIP），
  在规范形六点数据上与核函数 ``SI_H3`` 一致；
* 两者都在横跨整张表格的 ``NGRID`` 个点的均匀网格上采样；
* *分支*（branch）是严格位于极点（SI = 0）与最适平台（SI = 1）之间的
  一段最长连续网格采样；
* 模糊带为 ``0.2 <= SI <= 0.8``；其宽度为分支内部模糊带的
  总 x 跨度；
* 曲线级收缩率为 ``1 - band_P / band_T``。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.interpolate import PchipInterpolator

from .core import si_linear, si_pchip
from .types import Curve

__all__ = [
    "NGRID",
    "THETAS",
    "BranchAudit",
    "CurveAudit",
    "audit_curve",
    "audit_records",
    "domain_shares",
    "transition_share",
    "audit_table",
]

#: 审计的网格分辨率（与论文背后的脚本一致）。
NGRID: int = 20001

#: 每个分支记录其位移的等值线水平。
THETAS: Tuple[float, ...] = (0.2, 0.5, 0.8)


@dataclass(frozen=True)
class BranchAudit:
    """一条曲线中单个过渡分支的审计结果。

    属性：
        span：分支的 x 跨度。
        w_T：线性约定下的模糊带宽度。
        w_P：平滑约定下的模糊带宽度。
        x_02_T：线性约定下 SI = 0.2 等值线（若未穿过则为 None）。
        x_08_T：线性约定下 SI = 0.8 等值线（若未穿过则为 None）。
        x_02_P：平滑约定下 SI = 0.2 等值线（若未穿过则为 None）。
        x_08_P：平滑约定下 SI = 0.8 等值线（若未穿过则为 None）。
        shifts：每个水平的有符号等值线位移（平滑 - 线性），
            以 x 为单位，按键 ``"0.2"``、``"0.5"``、``"0.8"`` 索引。
        shifts_norm：同样的位移除以分支跨度。
    """

    span: float
    w_T: float
    w_P: float
    x_02_T: Optional[float] = None
    x_08_T: Optional[float] = None
    x_02_P: Optional[float] = None
    x_08_P: Optional[float] = None
    shifts: Dict[str, float] = field(default_factory=dict)
    shifts_norm: Dict[str, float] = field(default_factory=dict)

    @property
    def contraction(self) -> float:
        """分支级相对收缩率 ``1 - w_P / w_T``。"""
        return 1.0 - self.w_P / self.w_T if self.w_T > 0 else 0.0


@dataclass(frozen=True)
class CurveAudit:
    """一条完整表格化曲线的审计结果。

    属性：
        n_knots：控制点数量。
        canonical：若为六点模式 (0, 0, 1, 1, 0, 0) 则为 True。
        max_diff：审计网格上逐点 |平滑 - 线性| 的最大值。
        band_T：线性约定下各分支模糊带宽度之和。
        band_P：平滑约定下同上。
        branches：各分支的明细。
    """

    n_knots: int
    canonical: bool
    max_diff: float
    band_T: float
    band_P: float
    branches: Tuple[BranchAudit, ...] = ()

    @property
    def ratio(self) -> float:
        """``band_P / band_T``（当曲线无模糊带时为 0）。"""
        return self.band_P / self.band_T if self.band_T > 0 else 0.0

    @property
    def contraction(self) -> float:
        """曲线级相对收缩率 ``1 - band_P / band_T``。"""
        return 1.0 - self.ratio if self.band_T > 0 else 0.0

    @property
    def n_branch(self) -> int:
        """过渡分支的数量。"""
        return len(self.branches)

    def as_dict(self) -> Dict[str, object]:
        """镜像随包 CSV 各列的扁平字典。"""
        return {
            "n_knots": self.n_knots,
            "canonical": self.canonical,
            "max_diff": self.max_diff,
            "band_T": self.band_T,
            "band_P": self.band_P,
            "n_branch": self.n_branch,
            "contraction": self.contraction,
            "ratio": self.ratio,
        }


def _branches(xg: np.ndarray, y: np.ndarray) -> List[Tuple[np.ndarray, np.ndarray]]:
    """严格位于极点与最适平台之间的最长连续区间（审计规则）。"""
    inside = (y > 1e-12) & (y < 1.0 - 1e-12)
    if not inside.any():
        return []
    edges = np.flatnonzero(np.diff(np.r_[0, inside.astype(int), 0]))
    return [(xg[a:b], y[a:b]) for a, b in zip(edges[::2], edges[1::2])]


def _band_width(xs: np.ndarray, vs: np.ndarray, lo: float = 0.2, hi: float = 0.8) -> float:
    """满足 ``lo <= SI <= hi`` 的区间的总 x 跨度（审计规则）。"""
    mask = (vs >= lo) & (vs <= hi)
    if not mask.any():
        return 0.0
    total, idx = 0.0, np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    for a, b in zip(idx[::2], idx[1::2]):
        total += float(xs[min(b, len(xs) - 1)] - xs[a])
    return total


def _isopleth_roots(xs: np.ndarray, vs: np.ndarray, theta: float) -> List[float]:
    """采样曲线上 ``theta`` 的穿越点（审计规则）。

    符号变化通过线性插值细化；恰好落在该水平上的网格采样被直接记录，
    因此恰好落在网格点上的穿越不会被丢失（与等值线相切的接触不产生根）。
    """
    roots: List[float] = []
    d = vs - theta
    s = np.sign(d)
    for i in np.flatnonzero(s[:-1] * s[1:] < 0):
        if vs[i + 1] != vs[i]:
            roots.append(float(xs[i] + (theta - vs[i]) * (xs[i + 1] - xs[i])
                               / (vs[i + 1] - vs[i])))
    for i in np.flatnonzero(np.abs(d) < 1e-12):
        roots.append(float(xs[i]))
    if len(roots) > 1:
        # 恰好落在网格采样上的穿越会被找到两次
        # （插值得到的与精确的）；合并这些近似重复项
        roots.sort()
        tol = max(0.5 * float(np.min(np.diff(xs))), 1e-12)
        merged = [roots[0]]
        for r in roots[1:]:
            if r - merged[-1] > tol:
                merged.append(r)
        roots = merged
    return roots


def _crossings_exact(
    fn, x_lo: float, x_hi: float, level: float
) -> List[float]:
    """用 Brent 方法求 ``level`` 在 ``[x_lo, x_hi]`` 内的精确穿越点。

    区间在细网格上扫描；每个符号变化都针对解析插值函数进行细化，
    因此带宽中不引入任何网格量化误差。做括号定位时跳过恰好落在该水平上
    的采样（否则单个穿越会被计数两次），改由其邻近的非零采样来括住它。
    """
    from scipy.optimize import brentq

    xs = np.linspace(x_lo, x_hi, 4001)
    d = np.array([float(fn(float(v))) - level for v in xs])
    s = np.sign(d)
    out: List[float] = []
    nz = np.flatnonzero(s != 0.0)
    for a, b in zip(nz[:-1], nz[1:]):
        if s[a] * s[b] < 0:
            out.append(float(brentq(lambda t: float(fn(t)) - level,
                                    xs[a], xs[b])))
    if len(out) > 1:  # 防止相切接触被计数两次
        out.sort()
        tol = 1e-9 * max(1.0, abs(x_hi - x_lo))
        out = [r for i, r in enumerate(out)
               if i == 0 or r - out[i - 1] > tol]
    return out


def _band_width_exact(fn, x_lo: float, x_hi: float) -> float:
    """精确模糊带宽度：0.2 与 0.8 穿越点之间的距离。

    距离取绝对值，因为在*下降*分支（六点曲线的右半段）上，0.8 穿越点位于
    0.2 穿越点的左侧。当分支未跨越整个模糊带（被截断的过渡）时回退到
    网格约定，此时带的边缘与分支端点重合。
    """
    lo = _crossings_exact(fn, x_lo, x_hi, 0.2)
    hi = _crossings_exact(fn, x_lo, x_hi, 0.8)
    if len(lo) == 1 and len(hi) == 1:
        return abs(hi[0] - lo[0])
    # 被截断的分支：在网格上度量带内部的子区间
    xs = np.linspace(x_lo, x_hi, 4001)
    return _band_width(xs, np.array([float(fn(float(v))) for v in xs]))


def audit_curve(
    xk: Sequence[float], yk: Sequence[float], ngrid: int = NGRID,
    method: str = "grid",
) -> CurveAudit:
    """审计一条表格化 SI 曲线。

    提供两种测量约定，与论文的两张表相对应：

    ``method="grid"``（默认）
        带宽在 ``ngrid`` 个点的均匀网格上测量，穿越点用线性插值——
        这是 1426 条曲线库审计（图 9 与 ``si_toolkit/data/``）背后的约定。
        网格量化在此可见：96 条规范形曲线分布在 0.2898–0.2910，
        而不是收敛到解析值。
    ``method="exact"``
        等值线穿越点针对解析插值函数用 Brent 方法求解，
        因此带宽不含网格误差——这是表 5 中六条算例曲线背后的约定，
        它们均读数为 29.0%。

    参数：
        xk：控制点横坐标，严格递增。
        yk：位于 [0, 1] 的控制点纵坐标。
        ngrid：网格分辨率（仅 ``method="grid"`` 使用）。
        method：``"grid"`` 或 ``"exact"``。

    返回：
        一个 :class:`CurveAudit`，包含带宽、收缩率与各分支的
        等值线位移。

    异常：
        ValueError：若控制点无效或 ``method`` 未知。
    """
    if method not in ("grid", "exact"):
        raise ValueError(f"unknown method {method!r}; use 'grid' or 'exact'")
    xa = np.asarray(xk, dtype=float)
    ya = np.asarray(yk, dtype=float)
    if xa.ndim != 1 or xa.shape != ya.shape or xa.size < 3:
        raise ValueError("xk/yk must be 1-D arrays of equal length (>= 3 points)")
    if not np.all(np.diff(xa) > 0):
        raise ValueError("xk must be strictly increasing")
    if ya.min() < 0.0 or ya.max() > 1.0:
        raise ValueError("yk must lie in [0, 1]")

    xg = np.linspace(xa[0], xa[-1], ngrid)
    y_lin = si_linear(xg, xa, ya)
    y_smo = np.clip(PchipInterpolator(xa, ya)(xg), 0.0, 1.0)

    branches_lin = _branches(xg, y_lin)
    branches_smo = _branches(xg, y_smo)
    if len(branches_lin) != len(branches_smo):
        raise ValueError(
            "the two conventions produce different branch structures "
            f"({len(branches_lin)} vs {len(branches_smo)}); the curve cannot "
            "be audited with this convention"
        )

    if method == "exact":
        fn_t = lambda v: float(si_linear(v, xa, ya))  # noqa: E731
        fn_p = lambda v: float(si_pchip(v, xa, ya))   # noqa: E731
        measure = lambda xs, vs, fn, a, b: _band_width_exact(  # noqa: E731
            fn, float(xs[0]), float(xs[-1]))
    else:
        fn_t = fn_p = None
        measure = lambda xs, vs, fn, a, b: _band_width(xs, vs)  # noqa: E731

    band_t = band_p = 0.0
    detail: List[BranchAudit] = []
    for (xs_t, vs_t), (xs_p, vs_p) in zip(branches_lin, branches_smo):
        wt = measure(xs_t, vs_t, fn_t, xs_t[0], xs_t[-1])
        wp = measure(xs_p, vs_p, fn_p, xs_p[0], xs_p[-1])
        band_t += wt
        band_p += wp
        span = float(xs_t[-1] - xs_t[0])
        roots: Dict[str, Dict[str, float]] = {"T": {}, "P": {}}
        for tag, xs, vs, fn in (("T", xs_t, vs_t, fn_t), ("P", xs_p, vs_p, fn_p)):
            for th in THETAS:
                if method == "exact":
                    r = _crossings_exact(fn, float(xs[0]), float(xs[-1]), th)
                else:
                    r = _isopleth_roots(xs, vs, th)
                if len(r) == 1:
                    roots[tag][f"{th:g}"] = r[0]
        shifts: Dict[str, float] = {}
        shifts_norm: Dict[str, float] = {}
        for th in THETAS:
            if f"{th:g}" in roots["T"] and f"{th:g}" in roots["P"]:
                d = roots["P"][f"{th:g}"] - roots["T"][f"{th:g}"]
                shifts[f"{th:g}"] = d
                shifts_norm[f"{th:g}"] = d / span if span > 0 else 0.0
        detail.append(BranchAudit(
            span=span, w_T=wt, w_P=wp,
            x_02_T=roots["T"].get("0.2"), x_08_T=roots["T"].get("0.8"),
            x_02_P=roots["P"].get("0.2"), x_08_P=roots["P"].get("0.8"),
            shifts=shifts, shifts_norm=shifts_norm))

    return CurveAudit(
        n_knots=int(xa.size),
        canonical=bool(xa.size == 6 and np.allclose(ya, [0, 0, 1, 1, 0, 0])),
        max_diff=float(np.max(np.abs(y_smo - y_lin))),
        band_T=band_t,
        band_P=band_p,
        branches=tuple(detail),
    )


def audit_records(
    curves: Sequence[Curve], ngrid: int = NGRID, method: str = "grid"
) -> List[CurveAudit]:
    """审计一系列 :class:`~si_toolkit.types.Curve` 对象。

    参数：
        curves：要审计的曲线。
        ngrid：网格分辨率（仅 ``method="grid"``）。
        method：``"grid"`` 或 ``"exact"``；参见 :func:`audit_curve`。

    返回：
        每条输入曲线对应一个 :class:`CurveAudit`，顺序相同。
    """
    return [audit_curve(c.x, c.y, ngrid=ngrid, method=method) for c in curves]


def domain_shares(
    audit: CurveAudit, domain: Tuple[float, float] | None = None
) -> Dict[str, float]:
    """将审计结果表示为变量耐受区间中的占比。

    这就是论文表 5 中所列的数值（"模糊带，线性 / 平滑"两列）：
    带宽除以定义域宽度。

    参数：
        audit：一个 :class:`CurveAudit`。
        domain：变量定义域的 ``(x_min, x_max)``，取为耐受区间
            ``[x_L0, x_R0]``（SI > 0 的区间）；
            极点被排除，因为其放置位置是任意的。

    返回：
        字典，包含 ``band_linear``、``band_smoothed`` 与 ``contraction``，
        均为定义域宽度的分数。
    """
    if domain is None:
        raise ValueError(
            "domain must be given explicitly as (x_min, x_max); use the "
            "tolerance range [x_L0, x_R0] (where SI > 0)")
    width = float(domain[1] - domain[0])
    if width <= 0:
        raise ValueError(f"invalid domain {domain}")
    return {
        "band_linear": audit.band_T / width,
        "band_smoothed": audit.band_P / width,
        "contraction": audit.contraction,
    }


def transition_share(
    xk: Sequence[float], domain: Tuple[float, float] | None = None
) -> float:
    """过渡带覆盖的耐受区间占比。

    对于六点表格，过渡带为 ``[x_L0, x_L1]`` 与 ``[x_R1, x_R0]``；
    这是论文第 3.4 节讨论的绝对税（absolute tax）的预测值。定义域默认为
    耐受区间 ``[x_L0, x_R0]``，即 SI > 0 的区间；极点 ``x_LP`` 与 ``x_RP``
    被排除，因为其放置位置是任意的，只会稀释该占比。

    参数：
        xk：六个控制点横坐标。
        domain：可选的变量定义域 ``(x_min, x_max)``；默认为
            耐受区间 ``(xk[1], xk[4])``。

    返回：
        过渡带覆盖的定义域宽度分数。
    """
    k = np.asarray(xk, dtype=float)
    if k.shape != (6,):
        raise ValueError("transition_share expects the six-point form")
    if domain is None:
        domain = (float(k[1]), float(k[4]))
    width = float(domain[1] - domain[0])
    if width <= 0:
        raise ValueError(f"invalid domain {domain}")
    return float((k[2] - k[1] + k[4] - k[3]) / width)


def audit_table(
    rows: Sequence[Tuple[str, Sequence[float], Sequence[float]]],
    ngrid: int = NGRID, method: str = "grid",
) -> Dict[str, CurveAudit]:
    """审计一张由 ``(id, x, y)`` 三元组给出的曲线表。

    参数：
        rows：标识符、横坐标、纵坐标的三元组。
        ngrid：网格分辨率（仅 ``method="grid"``）。
        method：``"grid"`` 或 ``"exact"``；参见 :func:`audit_curve`。

    返回：
        标识符到 :class:`CurveAudit` 的映射。
    """
    return {rid: audit_curve(x, y, ngrid=ngrid, method=method)
            for rid, x, y in rows}
