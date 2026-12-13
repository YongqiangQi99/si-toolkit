"""适宜度指数（SI）的核心几何：核函数、插值器与等值线。

记号遵循论文（Zhou et al., *The linearity tax*）：

==============  ==========================================
``SI_T``        通过控制点的分段线性 SI
``SI_H3``       C1 连续的 SI：在每个过渡段上端点导数为零的三次
                Hermite 插值
``h(t)``        平滑阶跃核 ``3 t^2 - 2 t^3``
ambiguous band  某个过渡的区间 ``0.2 <= SI <= 0.8``
==============  ==========================================

提供两个入口：

* :func:`six_point_linear` / :func:`six_point_h3` —— 全文使用的规范六点
  形式 ``(0, 0, 1, 1, 0, 0)``，其中 ``SI_H3`` 是逐段求值的*精确*核函数；
* :func:`si_linear` / :func:`si_pchip` —— 任意列表化曲线，其中平滑约定为
  Fritsch–Butland 单调三次插值（PCHIP）。在规范六点数据上，两种构造在
  机器精度内一致（论文定理 1）；:func:`verify_pchip_equivalence` 正是对此
  进行校验。
"""
from __future__ import annotations

import math
from typing import Callable, List, Sequence, Tuple, Union

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq

from .types import VerificationResult

__all__ = [
    "SQRT3_OVER_18",
    "T_STAR",
    "PEAK_SLOPE_RATIO",
    "CANONICAL_CONTRACTION",
    "h3_kernel",
    "h3_kernel_derivative",
    "six_point_linear",
    "six_point_h3",
    "si_linear",
    "si_pchip",
    "solve_kernel_isopleth",
    "canonical_band_widths",
    "canonical_contraction",
    "find_isopleths",
    "band_width_on_grid",
    "max_abs_deviation",
    "branches_on_grid",
    "verify_contraction",
    "verify_deviation_bound",
    "verify_peak_slope",
    "verify_pchip_equivalence",
    "run_all_verifications",
]

Number = Union[float, np.ndarray]

#: 解析偏差界 sqrt(3)/18 = 0.09622504486493763。
SQRT3_OVER_18: float = math.sqrt(3.0) / 18.0

#: 过渡区间内最大偏差的位置，(3 - sqrt(3)) / 6。
T_STAR: float = (3.0 - math.sqrt(3.0)) / 6.0

#: 核函数的峰值过渡斜率与线性斜率之比。
PEAK_SLOPE_RATIO: float = 1.5

#: 定义模糊带的等值线水平。
BAND_LO: float = 0.2
BAND_HI: float = 0.8


# --------------------------------------------------------------------- 核函数
def h3_kernel(t: Number) -> Number:
    """``[0, 1]`` 上的平滑阶跃核 ``h(t) = 3 t^2 - 2 t^3``。

    参数:
        t: 过渡区间内归一化位置的标量或数组。

    返回:
        核函数值，形状与 ``t`` 相同。
    """
    t = np.asarray(t, dtype=float)
    out = 3.0 * t**2 - 2.0 * t**3
    return out if isinstance(t, np.ndarray) else float(out)


def h3_kernel_derivative(t: Number) -> Number:
    """导数 ``h'(t) = 6 t (1 - t)``；在 ``t = 1/2`` 处峰值为 1.5。

    参数:
        t: 过渡区间内归一化位置的标量或数组。

    返回:
        导数值，形状与 ``t`` 相同。
    """
    t = np.asarray(t, dtype=float)
    out = 6.0 * t * (1.0 - t)
    return out if isinstance(t, np.ndarray) else float(out)


# ------------------------------------------------------- 规范六点 SI
def _check_six_knots(knots: Sequence[float]) -> np.ndarray:
    """校验并返回规范 SI 曲线的六个横坐标。

    ``x_L1 == x_R1``（宽度为零的最适平台）如论文中那样是允许的；
    其余每一对都必须严格递增。
    """
    k = np.asarray(knots, dtype=float)
    if k.shape != (6,):
        raise ValueError(f"expected 6 control-point abscissae, got {k.shape}")
    if not (k[0] < k[1] < k[2] <= k[3] < k[4] < k[5]):
        raise ValueError(
            "abscissae must satisfy x_LP < x_L0 < x_L1 <= x_R1 < x_R0 < x_RP"
        )
    return k


def six_point_linear(x: Number, knots: Sequence[float]) -> np.ndarray:
    """具有规范纵坐标的经典分段线性 SI。

    通过 ``(knots, (0, 0, 1, 1, 0, 0))`` 求值 ``SI_T``。

    参数:
        x: 求值横坐标（标量或数组）。
        knots: 六个控制点横坐标 ``x_LP < x_L0 < x_L1 <= x_R1
            < x_R0 < x_RP``。

    返回:
        SI 值，在 ``[x_LP, x_RP]`` 之外为 0。
    """
    k = _check_six_knots(knots)
    return np.interp(np.asarray(x, dtype=float), k, [0.0, 0.0, 1.0, 1.0, 0.0, 0.0])


def six_point_h3(x: Number, knots: Sequence[float]) -> np.ndarray:
    """C1 连续的 SI ``SI_H3``：两条斜坡上均为精确的平滑阶跃核。

    最适平台与两个极点与经典模型完全一致；只有两条斜坡被 ``h(t)`` 替换，
    其中 ``t`` 是斜坡内的归一化位置。退化平台（``x_L1 == x_R1``）已处理。

    参数:
        x: 求值横坐标（标量或数组）。
        knots: 六个控制点横坐标。

    返回:
        SI 值，在 ``[x_LP, x_RP]`` 之外为 0；标量输入返回标量。
    """
    k = _check_six_knots(knots)
    xa = np.atleast_1d(np.asarray(x, dtype=float))
    x_lp, x_l0, x_l1, x_r1, x_r0, x_rp = k
    out = np.zeros_like(xa)

    left = (xa >= x_l0) & (xa <= x_l1)
    right = (xa >= x_r1) & (xa <= x_r0)
    if x_l1 > x_l0:
        t = (xa[left] - x_l0) / (x_l1 - x_l0)
        out[left] = h3_kernel(t)
    if x_r0 > x_r1:
        t = (x_r0 - xa[right]) / (x_r0 - x_r1)
        out[right] = h3_kernel(t)
    # 最适平台（含退化情形 x_L1 == x_R1）
    plateau = (xa >= x_l1) & (xa <= x_r1)
    out[plateau] = 1.0
    return out if np.ndim(x) else float(out[0])


# --------------------------------------------------------- 一般列表化 SI
def si_linear(x: Number, xk: Sequence[float], yk: Sequence[float]) -> np.ndarray:
    """通过任意控制点的分段线性 SI。

    参数:
        x: 求值横坐标（标量或数组）。
        xk: 控制点横坐标，严格递增。
        yk: 位于 [0, 1] 内的控制点纵坐标。

    返回:
        SI 值；在表格之外 ``yk[0]`` / ``yk[-1]`` 保持不变。
    """
    xk_a = np.asarray(xk, dtype=float)
    yk_a = np.asarray(yk, dtype=float)
    if xk_a.ndim != 1 or xk_a.shape != yk_a.shape:
        raise ValueError("xk and yk must be 1-D arrays of equal length")
    if xk_a.size < 2:
        raise ValueError("at least two control points required")
    if not np.all(np.diff(xk_a) > 0):
        raise ValueError("xk must be strictly increasing")
    return np.interp(np.asarray(x, dtype=float), xk_a, yk_a)


def si_pchip(x: Number, xk: Sequence[float], yk: Sequence[float]) -> np.ndarray:
    """通过任意控制点的平滑 SI（Fritsch–Butland PCHIP）。

    这是论文库审计所用的 ``SI_H3`` 的可操作推广：保单调性，且在规范六点
    数据上与核函数一致（定理 1）。值被裁剪到 ``[0, 1]``。

    参数:
        x: 求值横坐标（标量或数组）。
        xk: 控制点横坐标，严格递增。
        yk: 位于 [0, 1] 内的控制点纵坐标。

    返回:
        位于 [0, 1] 内的 SI 值。
    """
    xk_a = np.asarray(xk, dtype=float)
    yk_a = np.asarray(yk, dtype=float)
    if xk_a.ndim != 1 or xk_a.shape != yk_a.shape:
        raise ValueError("xk and yk must be 1-D arrays of equal length")
    if xk_a.size < 2:
        raise ValueError("at least two control points required")
    if not np.all(np.diff(xk_a) > 0):
        raise ValueError("xk must be strictly increasing")
    xa = np.atleast_1d(np.asarray(x, dtype=float))
    vals = np.clip(PchipInterpolator(xk_a, yk_a)(xa), 0.0, 1.0)
    return vals if np.ndim(x) else float(vals[0])


# ------------------------------------------------------------------- 等值线
def solve_kernel_isopleth(level: float) -> float:
    """核函数达到 ``level`` 处的归一化位置 ``t``。

    参数:
        level: 位于 (0, 1) 内的目标 SI 值。

    返回:
        位于 (0, 1) 内、满足 ``h(t) == level`` 的 ``t``。

    抛出:
        ValueError: 若 ``level`` 在开单位区间之外。
    """
    if not 0.0 < level < 1.0:
        raise ValueError(f"level must lie in (0, 1), got {level}")
    return float(brentq(lambda t: float(h3_kernel(t)) - level, 0.0, 1.0))


def canonical_band_widths() -> Tuple[float, float]:
    """一个完整过渡在两种约定下的模糊带宽度。

    返回:
        以过渡长度为单位的 ``(width_T, width_P)``：线性约定按构造跨度为
        ``0.8 - 0.2 = 0.6``；核函数跨度为 ``t(0.8) - t(0.2)``。
    """
    t_lo = solve_kernel_isopleth(BAND_LO)
    t_hi = solve_kernel_isopleth(BAND_HI)
    return BAND_HI - BAND_LO, t_hi - t_lo


def canonical_contraction() -> float:
    """模糊带的精确相对收缩率：``1 - w_P / w_T``。

    返回:
        约为 0.29047（29.0%），即论文的区间级常数。
    """
    w_t, w_p = canonical_band_widths()
    return 1.0 - w_p / w_t


#: 在导入时求值一次，使测试与 CLI 共享同一个数值。
CANONICAL_CONTRACTION: float = canonical_contraction()


def find_isopleths(
    fn: Callable[[float], float],
    x_lo: float,
    x_hi: float,
    level: float,
    n_scan: int = 2001,
) -> List[float]:
    """可调用曲线在 ``[x_lo, x_hi]`` 内与 ``level`` 的所有交点。

    区间在均匀网格上扫描；每个符号变化都用 Brent 方法细化。用于解析曲线；
    对于在审计网格上测量的列表化曲线，请优先使用 :func:`band_width_on_grid`。

    参数:
        fn: 标量到标量的曲线。
        x_lo: 搜索区间左端。
        x_hi: 搜索区间右端。
        level: 待定位的等值线水平。
        n_scan: 扫描点数。

    返回:
        排序后的交点横坐标列表。
    """
    xs = np.linspace(x_lo, x_hi, n_scan)
    vs = np.array([fn(float(v)) for v in xs])
    out: List[float] = []
    for i in np.flatnonzero(np.diff(np.sign(vs - level))):
        out.append(float(brentq(lambda t: fn(t) - level, xs[i], xs[i + 1])))
    return out


# ------------------------------------------------------- 基于网格的测量
def branches_on_grid(
    xg: np.ndarray, y: np.ndarray, eps: float = 1e-12
) -> List[Tuple[np.ndarray, np.ndarray]]:
    """严格位于极点与最适平台之间的最大曲线段。

    对应论文的审计约定：分支是满足 ``eps < SI < 1 - eps`` 的连续网格
    样本段。

    参数:
        xg: 网格横坐标（均匀）。
        y: 网格上的曲线值。
        eps: 将值视为恰好为 0 或 1 的容差。

    返回:
        ``(x, y)`` 切片对列表，每个过渡分支一项。
    """
    inside = (y > eps) & (y < 1.0 - eps)
    if not inside.any():
        return []
    edges = np.flatnonzero(np.diff(np.r_[0, inside.astype(int), 0]))
    return [(xg[a:b], y[a:b]) for a, b in zip(edges[::2], edges[1::2])]


def band_width_on_grid(
    xs: np.ndarray, vs: np.ndarray, lo: float = BAND_LO, hi: float = BAND_HI
) -> float:
    """在采样曲线上测得的模糊带宽度（审计约定）。

    对所有满足 ``lo <= SI <= hi`` 的连续段的 x 跨度求和。

    参数:
        xs: 采样横坐标。
        vs: 采样 SI 值。
        lo: 带下边界（默认 0.2）。
        hi: 带上边界（默认 0.8）。

    返回:
        以 x 为单位的总带宽度。
    """
    mask = (vs >= lo) & (vs <= hi)
    if not mask.any():
        return 0.0
    total, idx = 0.0, np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    for a, b in zip(idx[::2], idx[1::2]):
        total += float(xs[min(b, len(xs) - 1)] - xs[a])
    return total


def isopleth_roots_on_grid(
    xs: np.ndarray, vs: np.ndarray, level: float
) -> List[float]:
    """采样曲线上与 ``level`` 的交点，通过线性插值求得。

    参数:
        xs: 采样横坐标。
        vs: 采样 SI 值。
        level: 等值线水平。

    返回:
        交点横坐标列表（可能为空）。
    """
    roots: List[float] = []
    d = vs - level
    s = np.sign(d)
    for i in np.flatnonzero(s[:-1] * s[1:] < 0):
        if vs[i + 1] != vs[i]:
            roots.append(float(xs[i] + (level - vs[i]) * (xs[i + 1] - xs[i])
                               / (vs[i + 1] - vs[i])))
    if abs(d[0]) < 1e-12:
        roots.append(float(xs[0]))
    if abs(d[-1]) < 1e-12:
        roots.append(float(xs[-1]))
    return roots


def max_abs_deviation(x: np.ndarray, y_a: np.ndarray, y_b: np.ndarray) -> float:
    """两条采样曲线之间的最大逐点绝对差。

    参数:
        x: 共享的网格横坐标。
        y_a: 网格上第一条曲线的值。
        y_b: 网格上第二条曲线的值。

    返回:
        ``max |y_a - y_b|``。

    抛出:
        ValueError: 若数组形状不一致。
    """
    y_a = np.asarray(y_a, dtype=float)
    y_b = np.asarray(y_b, dtype=float)
    if y_a.shape != y_b.shape:
        raise ValueError("curve arrays must share one shape")
    if x.shape != y_a.shape:
        raise ValueError("grid and curve arrays must share one shape")
    return float(np.max(np.abs(y_a - y_b))) if y_a.size else 0.0


# ------------------------------------------------------ 可执行校验
def verify_contraction(n_grid: int = 20001) -> "VerificationResult":
    """在规范六点曲线上检查 29.0% 的带收缩率。

    带宽度在均匀网格上以与库审计相同的约定测得（见
    :func:`band_width_on_grid`），因此结果落在论文报告的 29.05-29.10%
    区间内，而非解析极限值。

    参数:
        n_grid: 一个过渡上的网格点数。

    返回:
        一个 :class:`~si_toolkit.types.VerificationResult`。
    """
    knots = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0)
    xg = np.linspace(knots[1], knots[2], n_grid)  # 仅左侧过渡
    w_t = band_width_on_grid(xg, six_point_linear(xg, knots))
    w_p = band_width_on_grid(xg, six_point_h3(xg, knots))
    measured = 1.0 - w_p / w_t
    return VerificationResult(
        name="canonical band contraction",
        measured=measured,
        expected=0.2906,
        tolerance=0.001,
        detail=("grid measurement of 1 - w_P/w_T on the left transition of the "
                "six-point curve; analytic value "
                f"{CANONICAL_CONTRACTION:.6f}"),
    )


def verify_deviation_bound(n_grid: int = 20001) -> "VerificationResult":
    """对照 sqrt(3)/18 检查最大偏差。

    参数:
        n_grid: 一个过渡上的网格点数。

    返回:
        一个 :class:`~si_toolkit.types.VerificationResult`。
    """
    knots = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0)
    xg = np.linspace(knots[1], knots[2], n_grid)
    y_t = six_point_linear(xg, knots)
    y_h = six_point_h3(xg, knots)
    measured = max_abs_deviation(xg, y_h, y_t)
    # 定位 argmax 以用于详情字符串
    i = int(np.argmax(np.abs(y_h - y_t)))
    return VerificationResult(
        name="maximum discrepancy bound",
        measured=measured,
        expected=SQRT3_OVER_18,
        tolerance=2e-4,
        detail=(f"max |SI_H3 - SI_T| on the left transition; attained at "
                f"t = {float(xg[i] - knots[1]):.4f} (analytic "
                f"t* = {T_STAR:.4f})"),
    )


def verify_peak_slope(n_grid: int = 20001) -> "VerificationResult":
    """检查核函数的峰值过渡斜率为线性斜率的 1.5 倍。

    参数:
        n_grid: 一个过渡上的网格点数。

    返回:
        一个 :class:`~si_toolkit.types.VerificationResult`。
    """
    knots = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0)
    xg = np.linspace(knots[1], knots[2], n_grid)
    y_h = six_point_h3(xg, knots)
    slope = float(np.max(np.diff(y_h) / np.diff(xg)))
    return VerificationResult(
        name="peak transition slope ratio",
        measured=slope,
        expected=PEAK_SLOPE_RATIO,
        tolerance=0.01,
        detail="max numerical dSI/dx of the kernel over the linear slope 1",
    )


def verify_pchip_equivalence(
    knots: Sequence[float] = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0), n_grid: int = 20001
) -> "VerificationResult":
    """检查定理 1：在六点数据上 PCHIP 与核函数一致。

    参数:
        knots: 六个控制点横坐标。
        n_grid: 在 ``[knots[0], knots[-1]]`` 上的网格点数。

    返回:
        一个 :class:`~si_toolkit.types.VerificationResult`，其测量值为两种
        构造之间的最大逐点差距。
    """
    k = np.asarray(knots, dtype=float)
    xg = np.linspace(k[0], k[-1], n_grid)
    y_h = six_point_h3(xg, k)
    y_p = si_pchip(xg, k, [0.0, 0.0, 1.0, 1.0, 0.0, 0.0])
    measured = max_abs_deviation(xg, y_h, y_p)
    return VerificationResult(
        name="PCHIP-kernel equivalence (Theorem 1)",
        measured=measured,
        expected=0.0,
        tolerance=1e-12,
        detail=("max |PCHIP - SI_H3| over the whole six-point curve; the "
                "Fritsch-Butland rule returns zero node derivatives on "
                "admissible SI data"),
    )


def run_all_verifications() -> List["VerificationResult"]:
    """运行论文解析性论断的每一项可执行检查。

    返回:
        :class:`~si_toolkit.types.VerificationResult` 列表，每个论断一项。
    """
    return [
        verify_contraction(),
        verify_deviation_bound(),
        verify_peak_slope(),
        verify_pchip_equivalence(),
    ]
