# 平滑 SI 模型（Smoothed SI model）

生境适宜度指数（HSI）工具包，作者：周俊伟。

经典的生境适宜度指数（HSI）曲线用直线（`SI_T`）连接各控制点。把这两条直线斜坡替换为零端点导数的三次 Hermite 核 `SI_H3`（`h(t) = 3t² − 2t³`）无需任何参数，且标准单调三次插值（PCHIP）**本来就会返回**这一结果。本包就是这一论断的可执行形式：

| 论文中的论断 | 对应位置 |
| --- | --- |
| 核在每个完整过渡区间内把模糊带（0.2 ≤ SI ≤ 0.8）收缩 **29.0%** | `si_toolkit.core` |
| 最大偏差 `√3/18 ≈ 0.0962`，过渡斜率峰值 **1.5×**，在 `t* = (3−√3)/6` 处取得 | `si_toolkit.core` |
| **定理 1**：Fritsch–Butland PCHIP 在容许 SI 数据上返回零节点导数，即 PCHIP ≡ `SI_H3` | `si_toolkit.core` |
| 任意列表化曲线的审计（表 4–5、图 9–10 的数字） | `si_toolkit.audit` |
| 论文的十条示例曲线（表 2–3、图 10–11） | `si_toolkit.curves` |
| 对 283 个官方 USFWS HSI 模型（137 个物种）共 1426 条曲线的审计 | `si_toolkit.library` + `si_toolkit/data/` |
| 桌面应用 | `si-toolkit serve` |

一切离线运行，**没有 notebook**：论文中的数字由测试套件（`pytest`）断言，每个核心统计量都能从干净的源码检出中重新计算。

---

## 快速开始

```python
from si_toolkit import audit_curve, get_curve, load_library

# 1. 验证论文的解析论断（四个可执行检查）
from si_toolkit import run_all_verifications
for r in run_all_verifications():
    print(r.passed, r.name)          # True x4

# 2. 审计一条已发表曲线（表 3：四大家鱼，流速）
curve = get_curve("carps_velocity")
a = audit_curve(curve.x, curve.y, method="exact")
a.contraction                        # 0.290469  （论文：29.0%）

# 3. 整个库（第 3.3 节）
lib = load_library()
lib.summary()["median"]              # 0.2098    （论文：21.0%）
```

更完整的演示：`python examples/quickstart.py`（打印全部定理检查、一条曲线审计、库的核心统计量，并写出两张图）。`python examples/reproduce_table5.py` 逐行复现表 5，任何一行不一致即返回非零退出码。

## 命令行

```bash
si-toolkit check                 # 四个定理检查
si-toolkit curves                # 列出示例曲线
si-toolkit audit --id carps_velocity --method exact
si-toolkit audit --csv my_curves.csv --domain 0,4
si-toolkit library --summary     # 1426 条曲线审计的核心统计量
si-toolkit library --knots 6 --canonical
si-toolkit library --model teal --top 5
si-toolkit library --species Alosa          # 13 条西鲱/美洲鲥曲线
si-toolkit plot --id eel_depth --style band --out eel_depth.png
si-toolkit library-plot --kind histogram --out library.png
si-toolkit library-plot --kind knots --out density.png
si-toolkit export-audit --out audit.csv
si-toolkit serve                 # 桌面应用（见下）
```

不安装时 `python -m si_toolkit …` 等价可用。

## 桌面应用

零依赖网页应用（Python 标准库 `http.server` + 纯 JavaScript），三个页面：

* **曲线工作台（Curve studio）**——从十条示例曲线中选一条，或粘贴自己的控制点；两种插值约定、模糊带、逐分支等值线位移与审计表实时更新。
* **库（Library）**——1426 条曲线的审计表，可按断点数、规范形、物种、收缩率范围过滤，并给出直方图与"收缩率—密度"图。
* **定理（Theorems）**——四条解析论断及其可执行检查与常数。

应用默认绑定 `127.0.0.1`（可用 `--host` 修改），无需联网、不保存任何数据。

```bash
si-toolkit serve            # 在浏览器中打开 http://127.0.0.1:8765
```

## 你自己的曲线

长表格式 CSV，每个控制点一行（`curve_id, x, y` 外加可选元数据）：

```csv
curve_id,label,species,variable,unit,source,note,x,y
mycurve,My species curve,Salmo trutta,temperature,C,field survey,0,0.2
mycurve,My species curve,Salmo trutta,temperature,C,field survey,12,0.7
mycurve,My species curve,Salmo trutta,temperature,C,field survey,20,1.0
```

```python
from si_toolkit.io_utils import read_curve_csv
from si_toolkit import audit_curve

curves = read_curve_csv("my_curves.csv")
for c in curves:
    a = audit_curve(c.x, c.y)
    print(c.curve_id, a.contraction)
```

提供两种测量约定并显式报告，因为论文两者都用：

* `method="grid"`——在均匀的 20 001 点网格上、以线性插值交点测量带宽。这是 1426 条曲线库审计所用的约定（96 条规范曲线因网格离散化而散布在 0.2898–0.2910，而非坍缩到解析值）。
* `method="exact"`——用 Brent 法对解析插值式求等值线。这是表 5 所用的约定，每条完整过渡都精确读作 29.0%。

## 数据

`src/si_toolkit/data/` 随包发布的是**审计结果**（而非原始控制点），并随 wheel 一起安装（`pip install .` 也会带上数据）：

* `si_library_metrics.csv`——每条被审计曲线一行（1426 行）：模型、变量、物种、生态系统、断点数、分支数、规范形标志、带宽、收缩率、比值、最大偏差。
* `si_library_branches.csv`——每个过渡分支一行（2100 行）：跨度、带宽，以及 0.2/0.8 等值线位移。
* `r16_lib.json`——导出上述两个 CSV 所用的完整离线审计结果。

底层控制点是 **ecorest** R 包（CRAN，GPL 系列许可）的汇编，本仓库有意**不**再分发它们（本仓库为 MIT 许可）；派生测量是审计的数值结果、非受保护表达，可自由再分发。`DATA.md`（仓库根目录）记录了溯源链，以及若你接受 ecorest 许可、如何从 ecorest 重建原始表。

表 3 的日本鳗鲡曲线是作者自己的野外数据，**不属于** ecorest 库（这正是 `si-toolkit library` 查询 `Anguilla` 返回空的原因）。

## 测试

```bash
pip install .[dev]
pytest                       # 74 个测试，约 2.5 分钟
```

测试套件断言的是论文中的数字，而不只是代码行为：

* 四个定理检查（29.0% 收缩率、`√3/18` 界、1.5× 斜率峰值、PCHIP–核等价）；
* 表 5 的全部六行（exact 约定）；
* 图 10 的四条原型曲线（grid 约定），含 48.4% 的蓝翼鸭案例与变宽的龟案例；
* 库的核心统计量（1426 条曲线、中位数 21.0%、IQR 2.5–25.6%、39 条变宽、138 条不可区分、109 条超过六点值、96 条规范曲线落在 0.2898–0.2910）；
* CLI 冒烟测试与桌面应用 API 的实时 HTTP 测试。

`scripts/verify_against_r16.py`（需要不可再分发的 ecorest `.RData`，见 `DATA.md`）重新审计全部 1426 条曲线并与 `r16_lib.json` 逐位比较——目前每个量都报告 `max |delta| = 0.000e+00`。

## 仓库结构

```
Project/
├── pyproject.toml            # src 布局、控制台脚本 si-toolkit
├── README.md  DATA.md  LICENSE  CITATION.cff
├── src/si_toolkit/
│   ├── core.py               # 核函数、约定、等值线、定理检查
│   ├── curves.py             # 论文的十条示例曲线
│   ├── audit.py              # 任意列表化曲线的 grid/exact 审计
│   ├── library.py            # 1426 条曲线审计表与查询
│   ├── plotting.py           # 论文风格绘图（matplotlib）
│   ├── io_utils.py           # 长表曲线 CSV 读写
│   ├── paths.py              # 资源定位（wheel 与冻结均安全）
│   ├── app.py                # 桌面网页应用（标准库 http.server）
│   ├── cli.py                # si-toolkit 命令行
│   ├── web/                  # index.html、app.js、style.css
│   └── data/                 # 审计结果（CSV + JSON），见 DATA.md
├── examples/                 # quickstart.py、reproduce_table5.py
├── scripts/                  # export_data.py、verify_against_r16.py
├── packaging/                # 桌面构建：spec、入口、setup.iss、图标
└── tests/                    # 复现论文数字的 74 个测试
```

## 引用

```bibtex
@software{si_toolkit,
  title  = {si-toolkit: Smoothed SI model},
  author = {Zhou, Junwei},
  year   = {2026},
  note   = {Version 1.0.0},
  doi    = {10.5281/zenodo.0000000}   # 发布后替换为存档 DOI
}
```

在 Zenodo 归档一次发行版（与 GitHub 关联，一键），并替换 `CITATION.cff`、本 README 与论文"代码可用性"声明中的 DOI。

## 许可证

MIT——见 `LICENSE`。ecorest 控制点**不含**在内；见 `DATA.md`。
