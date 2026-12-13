"""si_toolkit —— 平滑 SI 模型：一个生境适宜度指数（HSI）工具包。

作者：周俊伟。

三层结构，可独立使用：

1. :mod:`si_toolkit.core` —— 几何部分：平滑阶跃核、两种插值约定、等值线
   求解，以及对论文解析性论断（29.0% 带收缩率、sqrt(3)/18 偏差界、1.5 倍
   峰值斜率、PCHIP-核函数等价）的可执行检查。
2. :mod:`si_toolkit.curves` / :mod:`si_toolkit.audit` —— 论文所用的曲线，
   以及对任意列表化曲线测量线性税的审计，复现手稿的表 4 和图 10。
3. :mod:`si_toolkit.library` —— 对 ecorest 中 349 个官方 USFWS HSI 模型的
   1426 条曲线审计，复现每一项头条统计量。

快速开始::

    from si_toolkit import audit_curve, get_curve, load_library

    a = audit_curve(get_curve("carps_velocity").x,
                    get_curve("carps_velocity").y, method="exact")
    print(a.contraction)          # 0.2905

    lib = load_library()
    print(lib.summary()["median"])  # 0.2098

命令行::

    python -m si_toolkit check            # 校验定理
    python -m si_toolkit curves           # 列出示例曲线
    python -m si_toolkit serve            # 桌面 Web 应用
"""
from __future__ import annotations

__version__ = "1.0.0"
__all__ = [
    "__version__",
    "audit_curve",
    "audit_records",
    "domain_shares",
    "transition_share",
    "get_curve",
    "list_curves",
    "load_library",
    "LibraryTable",
    "Curve",
    "LibraryRecord",
    "VerificationResult",
    "run_all_verifications",
    "CANONICAL_CONTRACTION",
    "SQRT3_OVER_18",
]

from .audit import audit_curve, audit_records, domain_shares, transition_share
from .core import CANONICAL_CONTRACTION, SQRT3_OVER_18, run_all_verifications
from .curves import get_curve, list_curves
from .library import LibraryTable, load_library
from .types import Curve, LibraryRecord, VerificationResult
