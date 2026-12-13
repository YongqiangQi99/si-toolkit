# 数据溯源、许可与再生成

本文件记录 `src/si_toolkit/data/` 中随包发布的审计结果的溯源与许可。该目录存放的是论文库审计的**结果**，并**不**存放原始控制点——原因（许可）见下。

## 这里有什么

| 文件 | 行数 | 内容 |
| --- | --- | --- |
| `si_library_metrics.csv` | 1426 | 每条被审计 SI 曲线一行：`model`、`variable`、`species`、`ecosystem`、`n_knots`、`n_branch`、`canonical`、`band_T`、`band_P`、`contraction`、`ratio`、`max_diff` |
| `si_library_branches.csv` | 2100 | 每个过渡分支一行：`span`、`w_T`、`w_P`，以及 `0.2`/`0.8` 等值线位移 `d0.2`、`d0.2_n`、`d0.8`、`d0.8_n`（按分支跨度归一化） |
| `r16_lib.json` | 1426 | 完整的离线审计记录（每条曲线的几何量 + 0.2/0.5/0.8 三个层级的逐分支细节）；两个 CSV 是它的机械导出 |

列约定（与论文完全一致）：

* `band_T`——经典分段线性约定下模糊带（`0.2 ≤ SI ≤ 0.8`）的宽度，对曲线的各过渡分支求和，以变量自身单位计。
* `band_P`——平滑约定（Fritsch–Butland 单调三次 / PCHIP，在规范数据上与 `SI_H3` 重合）下的同量宽度。
* `contraction = 1 − band_P / band_T`——该曲线的"线性税"。
* `max_diff`——审计网格上的最大逐点偏差 `|平滑 − 线性|`。
* 所有测量都在每条曲线自身列表范围内的均匀 **20 001 点网格**上进行，等值线用线性插值（库约定；表 5 的 exact 约定此处不用）。

## 溯源链

```
ecorest::HSImodels.RData      原始 USFWS 控制点（不随包发布，GPL 系列许可）
  -> r16_lib.py               离线审计，运行一次（NGRID = 20001）
  -> r16_lib.json             审计结果，1 MB（随包发布在 src/si_toolkit/data/）
  -> scripts/export_data.py
  -> src/si_toolkit/data/si_library_metrics.csv
  -> src/si_toolkit/data/si_library_branches.csv
```

## 为什么不随包发布原始控制点

这 1426 条曲线是随 **ecorest** R 包（CRAN，GPL 系列许可）分发的 USFWS 生境适宜度指数模型。本仓库是 MIT 许可，而控制点表在该许可下是受保护汇编，故此处不再分发。*派生测量*（带宽、收缩率、偏差、等值线位移）是审计的数值结果——非受保护表达——可自由再分发。

若你接受 ecorest 许可，几分钟即可重建原始表：

1. 安装 R（≥ 4.0）与该包：

   ```r
   install.packages("ecorest")
   ```

2. 提取审计所用的两个对象：

   ```r
   library(ecorest)
   data("HSImodels", package = "ecorest")     # 模型数据框列表
   data("HSImetadata", package = "ecorest")   # 模型 -> 物种/变量映射
   save(HSImodels, HSImetadata, file = "HSImodels.RData")
   ```

   （`HSImodels.RData` 与 `HSImetadata.RData` 正是离线审计所读取的内容；把它们放在同一目录，并将 `ECOREST_DATA` 指向该目录。）

3. 用随包代码路径对它们运行工具包的审计。审计本身在 `si_toolkit.audit`，与离线脚本约定一致；抽取胶水（哪些列与哪个 SI 变量配对、重复横坐标的去重）复现在 `scripts/verify_against_r16.py` 中，它还会把结果与随包的 `r16_lib.json` 比较：

   ```bash
   ECOREST_DATA=/path/to/dir python scripts/verify_against_r16.py
   # compared 1426 curves (0 skipped as in the reference)
   #   max |delta band_T| = 0.000e+00
   #   ...
   # RESULT: IDENTICAL
   ```

   该脚本是最强的回归检查：用随包代码从原始表重新推导每一个论文数字。

包 API（`si_toolkit.library.load_library`、`LibraryTable.filter`、`LibraryTable.search`、…）直接基于随包的 CSV 工作，日常使用无需上述步骤。

## 审计范围

* 从 **283 个模型**、覆盖 **137 个物种**（物种名沿用 ecorest 元数据；缺失则为空）审计的 1426 条 SI 曲线。
* 96 条曲线具有规范六点形 `(0, 0, 1, 1, 0, 0)`；因断点位置不同，它们收缩 0.2898–0.2910（解析值为 0.290469；散布来自网格离散化）。
* 核心结果：收缩率中位数 0.2098，IQR 0.0245–0.2562；39 条曲线（2.7%）*变宽*；138 条（9.7%）在 `|Δ| < 1e-6` 下不可区分；109 条（7.6%）超过六点值；极端案例是 `bluewingedtealBreeding / avg.visual.obstruction.dm`，达 0.4842。

## 已知缺口

表 3 的**日本鳗鲡曲线**（流速与水深）是作者自己的野外测量，**不属于** ecorest 库——这正是不查 `Anguilla` 返回空的原因。这两条曲线仍随 `si_toolkit.curves`（`eel_velocity`、`eel_depth`）发布并标注来源，因此表 5 仅凭本仓库即可完整复现。

## 从 JSON 重新生成 CSV

```bash
python scripts/export_data.py   # 重写 src/si_toolkit/data/ 下的两个 CSV
```
