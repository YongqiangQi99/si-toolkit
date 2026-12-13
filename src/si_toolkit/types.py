"""SI 工具包的共享数据类型。

这里的类型刻意保持小而不可变：它们是包其余部分所使用的词汇（曲线、带
几何、校验结果、库记录）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Tuple

__all__ = ["Curve", "BandGeometry", "VerificationResult", "LibraryRecord"]


@dataclass(frozen=True)
class Curve:
    """一条列表化的适宜度指数曲线。

    属性:
        curve_id: CLI 与 Web 应用使用的稳定标识符。
        label: 人类可读的标签（可能包含物种名）。
        species: 曲线所属的物种（合成曲线为 ""）。
        variable: SI 所依赖的环境变量。
        unit: 变量单位（若无量纲则为 ""）。
        source: 出处字符串；复用该表时务必引用它。
        x: 控制点横坐标，严格递增。
        y: 位于 [0, 1] 内的控制点纵坐标。
        note: 在探索器中显示的自由文本备注。
    """

    curve_id: str
    label: str
    species: str
    variable: str
    unit: str
    source: str
    x: Tuple[float, ...]
    y: Tuple[float, ...]
    note: str = ""

    def __post_init__(self) -> None:
        if len(self.x) != len(self.y):
            raise ValueError(
                f"curve {self.curve_id!r}: {len(self.x)} abscissae but "
                f"{len(self.y)} ordinates"
            )
        if len(self.x) < 3:
            raise ValueError(
                f"curve {self.curve_id!r}: at least 3 control points required, "
                f"got {len(self.x)}"
            )
        for a, b in zip(self.x, self.x[1:]):
            if not b > a:
                raise ValueError(
                    f"curve {self.curve_id!r}: abscissae must be strictly "
                    f"increasing ({a} -> {b})"
                )
        for v in self.y:
            if not 0.0 <= v <= 1.0:
                raise ValueError(
                    f"curve {self.curve_id!r}: ordinates must lie in [0, 1], "
                    f"got {v}"
                )

    @property
    def n_knots(self) -> int:
        """控制点数量。"""
        return len(self.x)

    @property
    def is_canonical(self) -> bool:
        """对规范六点 USFWS 模式 (0,0,1,1,0,0) 返回 True。"""
        return self.n_knots == 6 and list(self.y) == [0.0, 0.0, 1.0, 1.0, 0.0, 0.0]


@dataclass(frozen=True)
class BandGeometry:
    """一个分支内模糊带 0.2 <= SI <= 0.8 的几何。

    *分支*是曲线严格位于不适宜极点（SI = 0）与最适平台（SI = 1）之间的
    最大段——即一个过渡。

    属性:
        span: 所在分支以 x 计的宽度。
        width_T: 分段线性约定下的带宽度。
        width_P: 平滑约定下的带宽度。
        x_02_T: 线性约定下的左等值线（SI = 0.2）。
        x_08_T: 线性约定下的右等值线（SI = 0.8）。
        x_02_P: 平滑约定下的左等值线。
        x_08_P: 平滑约定下的右等值线。
    """

    span: float
    width_T: float
    width_P: float
    x_02_T: float
    x_08_T: float
    x_02_P: float
    x_08_P: float

    @property
    def contraction(self) -> float:
        """带宽度的相对收缩率 1 - w_P / w_T。"""
        if self.width_T <= 0.0:
            return 0.0
        return 1.0 - self.width_P / self.width_T

    @property
    def isopleth_shift_02(self) -> float:
        """SI = 0.2 等值线的带符号位移（平滑 - 线性）。"""
        return self.x_02_P - self.x_02_T


@dataclass(frozen=True)
class VerificationResult:
    """对论文中某一论断的一次可执行检查的结果。

    属性:
        name: 简短的论断标识符。
        measured: 本包测得的数值。
        expected: 论文中陈述的数值。
        tolerance: 比较所用的绝对容差。
        detail: 关于测量如何进行的人类可读说明。
    """

    name: str
    measured: float
    expected: float
    tolerance: float
    detail: str = ""

    @property
    def passed(self) -> bool:
        """当 |measured - expected| <= tolerance 时为 True。"""
        return abs(self.measured - self.expected) <= self.tolerance


@dataclass(frozen=True)
class LibraryRecord:
    """随包附带的 1426 条曲线审计表中的一行。

    属性:
        model: ecorest 模型标识符（例如 ``alewifeJuvAndSAEL``）。
        variable: 模型内部的环境变量名。
        species: 拉丁双名（元数据省略时为 ""）。
        ecosystem: 来自 ecorest 元数据的生态系统描述。
        n_knots: 列表化的控制点数量。
        n_branch: 过渡分支数（不含 0/1 平台）。
        canonical: 对规范六点模式为 True。
        band_T: 按分支求和的模糊带宽度，线性约定。
        band_P: 同上，平滑约定。
        contraction: 1 - band_P / band_T（曲线级）。
        ratio: band_P / band_T。
        max_diff: 审计网格上的最大逐点 |平滑 - 线性|。
    """

    model: str
    variable: str
    species: str
    ecosystem: str
    n_knots: int
    n_branch: int
    canonical: bool
    band_T: float
    band_P: float
    contraction: float
    ratio: float
    max_diff: float
    branch: Tuple[dict, ...] = field(default_factory=tuple)
