"""论文中使用的适宜度指数（SI）曲线。

下面每张表都逐字转载自手稿（表 1-3 与图 11）或 ecorest 审计（图 10）。
出处信息保存在每条 :class:`~si_toolkit.types.Curve` 的 ``source`` 字段中；
复用数据时请保留它。
"""
from __future__ import annotations

from typing import Dict, List, Tuple

from .types import Curve

__all__ = [
    "EXAMPLE_CURVES",
    "CURVE_GROUPS",
    "list_curves",
    "get_curve",
    "curve_ids",
]

#: 规范形六点模式的纵坐标，被下方大多数表格共用。
_CANONICAL_Y: Tuple[float, ...] = (0.0, 0.0, 1.0, 1.0, 0.0, 0.0)

EXAMPLE_CURVES: Dict[str, Curve] = {
    # ------------------------------------------------ 合成场（论文 表 1-2）
    "f1": Curve(
        curve_id="f1",
        label="F1 (synthetic covariate)",
        species="",
        variable="synthetic field F1",
        unit="-",
        source="Zhou et al. (this paper), Table 2",
        x=(0.0, 1.0, 2.0, 3.0, 4.0, 5.0),
        y=_CANONICAL_Y,
        note="canonical six-point form; the reference curve of Sections 2-3",
    ),
    "f2": Curve(
        curve_id="f2",
        label="F2 (synthetic covariate)",
        species="",
        variable="synthetic field F2",
        unit="-",
        source="Zhou et al. (this paper), Table 2",
        x=(0.0, 1.0, 2.0, 2.5, 3.0, 4.0),
        y=_CANONICAL_Y,
        note="same pattern with a non-uniform transition spacing",
    ),
    # ------------------------------------- 已发表的中国四大家鱼（论文 图 11）
    "carps_depth": Curve(
        curve_id="carps_depth",
        label="Four major Chinese carps - depth",
        species="Mylopharyngodon piceus, Ctenopharyngodon idella, "
                "Hypophthalmichthys molitrix, Aristichthys nobilis",
        variable="water depth",
        unit="m",
        source="Guo et al. 2011, tabulated in Zhou et al. (this paper), Fig. 11a",
        x=(0.0, 1.0, 5.0, 15.0, 30.0, 40.0),
        y=_CANONICAL_Y,
        note="transition zone occupies 65.5% of the tolerance range",
    ),
    "carps_velocity": Curve(
        curve_id="carps_velocity",
        label="Four major Chinese carps - velocity",
        species="Mylopharyngodon piceus, Ctenopharyngodon idella, "
                "Hypophthalmichthys molitrix, Aristichthys nobilis",
        variable="flow velocity",
        unit="m/s",
        source="Guo et al. 2011, tabulated in Zhou et al. (this paper), Fig. 11b",
        x=(0.0, 0.2, 0.95, 1.3, 3.0, 4.0),
        y=_CANONICAL_Y,
        note="the largest tax of the six worked curves (52.5% of the tolerance range)",
    ),
    # ------------------------------------------------- 日本鳗鲡（论文 表 3）
    "eel_velocity": Curve(
        curve_id="eel_velocity",
        label="Japanese eel - velocity",
        species="Anguilla japonica",
        variable="flow velocity",
        unit="m/s",
        source="Zhou et al. (this paper), Table 3",
        x=(0.0, 0.05, 0.18, 0.56, 0.70, 10.0),
        y=_CANONICAL_Y,
        note="the smallest tax of the six worked curves (24.9% of the tolerance range)",
    ),
    "eel_depth": Curve(
        curve_id="eel_depth",
        label="Japanese eel - depth",
        species="Anguilla japonica",
        variable="water depth",
        unit="m",
        source="Zhou et al. (this paper), Table 3",
        x=(0.0, 0.8, 1.5, 3.5, 5.8, 10.0),
        y=_CANONICAL_Y,
        note="same species, depth curve contracts 36.0% -> 25.5%",
    ),
    # ------------------------------------------- ecorest 原型曲线（论文 图 10）
    "alewife_spawn_temp": Curve(
        curve_id="alewife_spawn_temp",
        label="Alewife - spawning temperature",
        species="Alosa pseudoharengus",
        variable="average daily water temperature, spawning",
        unit="deg C",
        source="USFWS HSI model alewifeJuvAndSAEL via ecorest "
               "(McKay et al. 2026); Zhou et al. (this paper), Fig. 10b",
        x=(5.0, 10.0, 15.0, 20.0, 27.0, 30.0),
        y=_CANONICAL_Y,
        note="canonical six-point form; contraction 29.0%",
    ),
    "teal_visual_obstruction": Curve(
        curve_id="teal_visual_obstruction",
        label="Blue-winged teal - visual obstruction",
        species="Spatula discors",
        variable="visual obstruction",
        unit="dm",
        source="USFWS HSI model bluewingedtealBreeding via ecorest "
               "(McKay et al. 2026); Zhou et al. (this paper), Fig. 10b",
        x=(0.0, 0.12, 2.5, 4.0),
        y=(0.0, 0.54, 1.0, 1.0),
        note="4 points; the kink at SI = 0.54 sits inside the ambiguous band "
             "and is squeezed from both ends: 48.4% contraction, library maximum",
    ),
    "oyster_drill_abundance": Curve(
        curve_id="oyster_drill_abundance",
        label="Eastern oyster - drill abundance",
        species="Crassostrea virginica",
        variable="predator abundance (drills)",
        unit="1/m2",
        source="USFWS HSI model americanoysterGulfofMexModifier via ecorest "
               "(McKay et al. 2026); Zhou et al. (this paper), Fig. 10b",
        x=(0.0, 0.05, 0.1, 0.15, 0.3, 0.4, 0.5, 0.6, 0.75, 0.875, 1.0,
           1.2, 1.5, 1.8, 2.0),
        y=(1.0, 1.0, 0.9, 0.8, 0.6, 0.5, 0.4, 0.32, 0.25, 0.2, 0.15,
           0.1, 0.05, 0.03, 0.02),
        note="15 points: a fine table is its own interpolant, contraction 0.0%",
    ),
    "turtle_stream_distance": Curve(
        curve_id="turtle_stream_distance",
        label="Snapping turtle - distance to small stream",
        species="Chelydra serpentina",
        variable="distance to small stream",
        unit="km",
        source="USFWS HSI model snappingturtle via ecorest "
               "(McKay et al. 2026); Zhou et al. (this paper), Fig. 10b",
        x=(0.0, 5.0, 8.0),
        y=(1.0, 0.5, 0.5),
        note="3 points, decreasing: the smoothed convention widens the band "
             "by 11.6% (one of the 39 widening curves)",
    ),
}

#: CLI 与 Web 应用使用的逻辑分组。
CURVE_GROUPS: Dict[str, Tuple[str, ...]] = {
    "synthetic (paper Tables 1-2)": ("f1", "f2"),
    "published field curves (paper Table 3, Fig. 11)": (
        "carps_depth", "carps_velocity", "eel_velocity", "eel_depth"),
    "ecorest archetypes (paper Fig. 10)": (
        "alewife_spawn_temp", "teal_visual_obstruction",
        "oyster_drill_abundance", "turtle_stream_distance"),
}


def list_curves() -> List[Curve]:
    """所有示例曲线，按注册顺序。

    返回：
        :class:`~si_toolkit.types.Curve` 列表。
    """
    return list(EXAMPLE_CURVES.values())


def curve_ids() -> List[str]:
    """所有示例曲线的标识符，按注册顺序。"""
    return list(EXAMPLE_CURVES)


def get_curve(curve_id: str) -> Curve:
    """按标识符查找一条示例曲线。

    参数：
        curve_id：形如 ``"f1"`` 或 ``"carps_velocity"`` 的标识符。

    返回：
        匹配的 :class:`~si_toolkit.types.Curve`。

    异常：
        KeyError：若标识符未知（消息会列出有效 id）。
    """
    try:
        return EXAMPLE_CURVES[curve_id]
    except KeyError:
        raise KeyError(
            f"unknown curve {curve_id!r}; available: {', '.join(EXAMPLE_CURVES)}"
        ) from None
