"""允许 ``python -m si_toolkit`` 运行 CLI。"""
from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
