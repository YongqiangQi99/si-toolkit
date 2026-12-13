"""定位包的资源文件，无论是否冻结。

``si_toolkit`` 在其模块旁边附带两棵资源树：``web/``（桌面应用的静态
文件）和 ``data/``（审计表）。在普通的源码检出或 pip 安装中，它们位于
``.py`` 文件旁边，因此 ``Path(__file__).parent`` 可以找到它们。

PyInstaller 打包则不同：模块从归档中加载，而资源放在可执行文件旁边——
自 PyInstaller 6 起，one-dir 构建会把除可执行文件之外的所有内容放入
``_internal`` 子目录。因此这里显式探测冻结布局，两个调用点
(:mod:`si_toolkit.app`, :mod:`si_toolkit.library`) 通过
:func:`package_dir` 而非 ``__file__`` 解析其资源。
"""
from __future__ import annotations

import sys
from pathlib import Path

__all__ = ["package_dir", "web_dir", "data_dir"]


def package_dir() -> Path:
    """存放 ``si_toolkit`` 资源树的目录。

    返回:
        在冻结构建中：包内解压出的 ``si_toolkit`` 目录（PyInstaller 6 的
        one-dir 布局为 ``_internal/si_toolkit``，one-file 布局为包根目录）。
        否则：本模块所在目录，即已安装/检出的包目录。
    """
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        for candidate in (Path(meipass) / "_internal" / "si_toolkit",
                          Path(meipass) / "si_toolkit"):
            if candidate.is_dir():
                return candidate
    return Path(__file__).resolve().parent


def web_dir() -> Path:
    """包含桌面应用静态文件（index.html、app.js、……）的目录。"""
    return package_dir() / "web"


def data_dir() -> Path:
    """包含随包审计表（CSV/JSON）的目录。"""
    return package_dir() / "data"
