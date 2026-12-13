"""可复用的 matplotlib 图形构建器，采用论文的视觉语言。

深色 = 经典分段线性约定（``SI_T``），红色 = 平滑约定（``SI_H3`` / PCHIP），
琥珀色阴影 = 模糊带 ``0.2 <= SI <= 0.8``。这些与手稿中图 6、图 10 和图 11
的约定相同，被抽取出来，使任意曲线都能通过一次调用完成渲染。

matplotlib 被延迟导入：包的其他部分（审计、库、CLI 查询）无需它即可工作。
"""
from __future__ import annotations

from typing import Optional, Sequence, Tuple

import numpy as np

from .audit import CurveAudit, audit_curve
from .core import BAND_HI, BAND_LO, si_linear, si_pchip
from .library import LibraryTable
from .types import Curve

__all__ = [
    "C_CLASSIC", "C_SMOOTH", "C_POINT", "C_NOTE", "C_BAND",
    "plot_curve_comparison",
    "plot_band_zoom",
    "plot_library_histogram",
    "plot_contraction_vs_knots",
    "figure_to_png_bytes",
]

#: 手稿的调色板（与图形脚本一致）。
C_CLASSIC = "#1a1a2e"
C_SMOOTH = "#c0392b"
C_POINT = "#0b5394"
C_NOTE = "#8c2d04"
C_BAND = "#f5b041"


def _pyplot():
    """导入并返回带有论文 rc 设置的 ``matplotlib.pyplot``。"""
    import matplotlib

    matplotlib.use("Agg")  # 无头环境安全：网页应用渲染到 PNG 缓冲区
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["STIXGeneral", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 9,
        "axes.linewidth": 0.8,
        "legend.fontsize": 8.5,
        "figure.dpi": 150,
    })
    return plt


def _sample(curve: Curve, n: int = 2001) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """密集网格及在其上采样的两种约定。"""
    xg = np.linspace(curve.x[0], curve.x[-1], n)
    return xg, si_linear(xg, curve.x, curve.y), si_pchip(xg, curve.x, curve.y)


def plot_curve_comparison(
    curve: Curve,
    ax=None,
    show_band: bool = True,
    show_points: bool = True,
    title: Optional[str] = None,
):
    """在两种约定下渲染一条曲线（手稿图 11 风格）。

    参数:
        curve: 要渲染的曲线。
        ax: 已有的 matplotlib 坐标轴（省略时新建图形）。
        show_band: 是否在 SI = 0.2/0.8 之间为模糊带着色。
        show_points: 是否标记控制点。
        title: 坐标轴标题（默认为曲线标签）。

    返回:
        ``(fig, ax)``。
    """
    plt = _pyplot()
    if ax is None:
        fig, ax = plt.subplots(figsize=(5.6, 3.2))
    else:
        fig = ax.figure
    xg, y_t, y_p = _sample(curve)
    if show_band:
        ax.axhspan(BAND_LO, BAND_HI, color=C_BAND, alpha=0.14, lw=0, zorder=0)
        for y in (BAND_LO, BAND_HI):
            ax.axhline(y, color="0.55", lw=0.7, ls=(0, (4, 2)), zorder=1)
    ax.plot(xg, y_t, color=C_CLASSIC, lw=1.8, label="classical (piecewise-linear)")
    ax.plot(xg, y_p, color=C_SMOOTH, lw=1.8, label="smoothed ($SI_{H_3}$)")
    if show_points:
        ax.plot(curve.x, curve.y, "o", ms=4.6, mfc=C_POINT, mec="white",
                mew=0.6, zorder=5)
    ax.set_xlim(curve.x[0] - 0.03 * (curve.x[-1] - curve.x[0]),
                curve.x[-1] + 0.03 * (curve.x[-1] - curve.x[0]))
    ax.set_ylim(-0.06, 1.09)
    unit = f" ({curve.unit})" if curve.unit and curve.unit != "-" else ""
    ax.set_xlabel(f"{curve.variable or 'x'}{unit}")
    ax.set_ylabel("Suitability Index (SI)")
    ax.set_title(title or curve.label, fontsize=9.5, pad=4)
    ax.legend(loc="center left", frameon=False, handlelength=1.5)
    return fig, ax


def plot_band_zoom(
    curve: Curve,
    audit: Optional[CurveAudit] = None,
    ax=None,
    title: Optional[str] = None,
):
    """放大第一个过渡区间，并标注模糊带宽度。

    绘制过渡区间、两种约定、模糊带，以及在坐标轴下方以尺寸链形式标注的
    两个模糊带宽度（手稿图 6 风格，简化版）。

    参数:
        curve: 要渲染的曲线。
        audit: 预先计算的 :class:`~si_toolkit.audit.CurveAudit`（省略时按需计算）。
        ax: 已有的 matplotlib 坐标轴。
        title: 坐标轴标题。

    返回:
        ``(fig, ax)``。
    """
    plt = _pyplot()
    if audit is None:
        audit = audit_curve(curve.x, curve.y)
    if not audit.branches:
        raise ValueError(f"curve {curve.curve_id!r} has no transition branch")
    if ax is None:
        fig, ax = plt.subplots(figsize=(5.6, 3.2))
    else:
        fig = ax.figure
    xg, y_t, y_p = _sample(curve, 4001)
    # 第一个分支区间，带少量边距
    x_lp, x_l0 = curve.x[0], curve.x[1]
    x_l1, x_r1 = curve.x[2], curve.x[3]
    lo, hi = x_l0 - 0.12 * (x_l1 - x_l0), x_l1 + 0.12 * (x_l1 - x_l0)
    m = (xg >= lo) & (xg <= hi)
    ax.axhspan(BAND_LO, BAND_HI, color=C_BAND, alpha=0.16, lw=0, zorder=0)
    ax.plot(xg[m], y_t[m], color=C_CLASSIC, lw=1.8, label="classical")
    ax.plot(xg[m], y_p[m], color=C_SMOOTH, lw=1.8, label="smoothed")
    ax.plot(curve.x, curve.y, "o", ms=4.2, mfc=C_POINT, mec="white", mew=0.6,
            zorder=5)
    ax.set_ylim(-0.30, 1.12)
    ax.set_xlim(lo, hi)
    ax.set_xlabel(f"{curve.variable or 'x'}")
    ax.set_ylabel("SI")
    ax.set_title(title or f"{curve.label} — left transition", fontsize=9.5, pad=4)

    # 尺寸链：线性模糊带（外）和平滑模糊带（内）
    br = audit.branches[0]
    if br.x_02_T is None or br.x_02_P is None:
        raise ValueError(
            f"curve {curve.curve_id!r}: the first branch does not cross the "
            "0.2 isopleth; the band-zoom style needs a full transition"
        )
    y_out, y_in = -0.10, -0.20
    ax.annotate("", xy=(br.x_02_T, y_out), xytext=(br.x_08_T, y_out),
                arrowprops=dict(arrowstyle="<->", color=C_CLASSIC, lw=0.9,
                                shrinkA=0, shrinkB=0))
    ax.annotate("", xy=(br.x_02_P, y_in), xytext=(br.x_08_P, y_in),
                arrowprops=dict(arrowstyle="<->", color=C_SMOOTH, lw=0.9,
                                shrinkA=0, shrinkB=0))
    ax.text(0.5 * (br.x_02_T + br.x_08_T), y_out - 0.045,
            f"{br.w_T:.3f}", ha="center", va="top", fontsize=8,
            color=C_CLASSIC)
    ax.text(0.5 * (br.x_02_P + br.x_08_P), y_in - 0.045,
            f"{br.w_P:.3f}", ha="center", va="top", fontsize=8,
            color=C_SMOOTH)
    ax.text(0.02, 0.97,
            f"contraction {audit.contraction * 100:.1f}%",
            transform=ax.transAxes, fontsize=8, color=C_NOTE, va="top")
    return fig, ax


def plot_library_histogram(
    library: LibraryTable,
    ax=None,
    bins: Sequence[float] = (-1.0, 0.0, 0.01, 0.21, 0.295, 1.0),
    title: str = "ambiguous-band contraction across the library",
):
    """曲线级收缩率的直方图（手稿图 9a 风格）。

    参数:
        library: 已加载的审计表。
        ax: 已有的 matplotlib 坐标轴。
        bins: 分箱边界（默认：图 10 的五类结果）。
        title: 坐标轴标题。

    返回:
        ``(fig, ax)``。
    """
    plt = _pyplot()
    if ax is None:
        fig, ax = plt.subplots(figsize=(5.6, 3.2))
    else:
        fig = ax.figure
    con = library.contractions
    counts, edges = np.histogram(con, bins=np.asarray(bins))
    colors = ["#7f8c8d", "#95a5a6", "#f5b041", "#c0392b", "#641e16"]
    centers = 0.5 * (edges[:-1] + edges[1:])
    ax.bar(centers, counts, width=np.diff(edges) * 0.92, color=colors,
           edgecolor="white", lw=0.6)
    med = float(np.median(con))
    ax.axvline(med, color=C_CLASSIC, lw=1.1, ls="-")
    ax.axvline(0.2906, color=C_SMOOTH, lw=1.1, ls=(0, (4, 2)))
    # 标签位于条形上方：深色文字不会落在深红色条形上
    ax.set_ylim(0, max(counts) * 1.16)
    y_lab = max(counts) * 1.05
    ax.text(med, y_lab, f"median {med * 100:.1f}% ", fontsize=8,
            color=C_CLASSIC, va="bottom", ha="right")
    ax.text(0.2906, y_lab, " six-point 29.1%", fontsize=8, color=C_SMOOTH,
            va="bottom", ha="left")
    ax.set_xlabel("band-width contraction  $1 - w_{H_3}/w_T$")
    ax.set_ylabel("number of curves")
    ax.set_title(title, fontsize=9.5, pad=4)
    return fig, ax


def plot_contraction_vs_knots(
    library: LibraryTable,
    ax=None,
    title: str = "contraction against tabulation density",
):
    """按断点数量统计的收缩率中位数与 IQR（图 9b 风格）。

    参数:
        library: 已加载的审计表。
        ax: 已有的 matplotlib 坐标轴。
        title: 坐标轴标题。

    返回:
        ``(fig, ax)``。
    """
    plt = _pyplot()
    if ax is None:
        fig, ax = plt.subplots(figsize=(5.6, 3.2))
    else:
        fig = ax.figure
    by = library.contraction_by_knots()
    ks = sorted(by)
    meds = [by[k][0] for k in ks]
    q25 = [float(np.percentile(
        [r.contraction for r in library if r.n_knots == k], 25)) for k in ks]
    q75 = [float(np.percentile(
        [r.contraction for r in library if r.n_knots == k], 75)) for k in ks]
    ax.fill_between(ks, q25, q75, color=C_SMOOTH, alpha=0.18, lw=0,
                    label="interquartile range")
    ax.plot(ks, meds, "o-", color=C_CLASSIC, ms=4, lw=1.4, label="median")
    ax.axhline(0.2906, color=C_SMOOTH, lw=1.0, ls=(0, (4, 2)))
    ax.text(ks[0], 0.295, "six-point value 29.1%", fontsize=8, color=C_SMOOTH,
            va="bottom")
    ax.set_xlabel("break points in the tabulated curve")
    ax.set_ylabel("band-width contraction")
    ax.set_title(title, fontsize=9.5, pad=4)
    ax.legend(frameon=False, loc="upper right")
    return fig, ax


def figure_to_png_bytes(fig, dpi: int = 150) -> bytes:
    """将图形渲染为 PNG 字节（供网页应用使用）。

    参数:
        fig: matplotlib 图形。
        dpi: 分辨率。

    返回:
        PNG 文件内容。
    """
    import io

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
    buf.seek(0)
    return buf.getvalue()
