#!/usr/bin/env python3
"""冻结桌面应用（``si-toolkit.exe``）的入口点。

这就是 Inno Setup 安装程序放到用户机器上的东西：一个可在默认浏览器中启动
桌面应用的可执行文件，无需安装 Python。

行为与 ``si_toolkit.app.serve`` 的区别仅在于健壮性：

* 端口从候选列表（首选 8765）中选取，这样第二份应用副本、或占用该端口的
  无关服务都不会导致启动崩溃；
* ``--no-browser`` 只启动服务器而不打开浏览器（供测试使用，也供更愿意
  自行粘贴 URL 的用户使用）；
* matplotlib 被固定为非交互式的 Agg 后端——冻结应用只把图渲染成 PNG，
  从不渲染到屏幕。

用法：
    si-toolkit.exe                # 在默认浏览器中打开应用
    si-toolkit.exe --no-browser   # 只打印 URL
"""
from __future__ import annotations

import os
import sys

# 必须在进程中的任何位置导入 matplotlib 之前设置。
os.environ.setdefault("MPLBACKEND", "Agg")

from si_toolkit import __version__  # noqa: E402
from si_toolkit.app import serve  # noqa: E402

#: 按顺序尝试的端口；第一个空闲端口胜出。
CANDIDATE_PORTS = (8765, 8766, 8767, 8770, 8780, 8800, 8888)

WSAEADDRINUSE = 10048  # “地址已在使用”对应的 Windows 错误码


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    open_browser = "--no-browser" not in argv
    for port in CANDIDATE_PORTS:
        try:
            return serve(port=port, open_browser=open_browser)
        except OSError as exc:
            if getattr(exc, "winerror", None) != WSAEADDRINUSE:
                raise
            print(f"port {port} is already in use, trying the next one ...")
    print(f"si-toolkit: none of the ports {CANDIDATE_PORTS} is free; "
          f"stop the other program and try again.")
    return 1


if __name__ == "__main__":
    print(f"si-toolkit {__version__} -- starting the desktop app")
    raise SystemExit(main())
