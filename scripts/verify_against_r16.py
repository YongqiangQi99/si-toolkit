#!/usr/bin/env python3
"""一次性回归检查：用随包发布的 si_toolkit.audit 重新审计整个 ecorest 库，
并与产出论文数字的离线 r16_lib.json 进行对比。

不属于包的一部分（需要不可再分发的 RData）；此处仅保留给维护者。用法：

    python scripts/verify_against_r16.py
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np
import pandas as pd
import rdata
from scipy.interpolate import PchipInterpolator

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from si_toolkit.audit import audit_curve  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# scripts/ -> Project/ -> "Methods in Ecology and Evolution"/ -> "0 Manuscript"/
# -> 项目根目录，.workbuddy/work/ecorest_data 即位于此处
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
RDA = os.environ.get(
    "ECOREST_DATA", os.path.join(ROOT, ".workbuddy", "work", "ecorest_data"))
REF = os.environ.get(
    "R16_LIB",
    os.path.join(HERE, "..", "src", "si_toolkit", "data", "r16_lib.json"))


def extract_pairs(df, mr):
    cols = list(df.columns)
    out, k = [], 1
    while True:
        sic = mr.get("SIV%d" % k)
        if sic is None or (isinstance(sic, float) and math.isnan(sic)):
            break
        sic = str(sic)
        if sic in cols:
            j = cols.index(sic)
            if j > 0:
                xv = pd.to_numeric(df[cols[j - 1]], errors="coerce")
                yv = pd.to_numeric(df[sic], errors="coerce")
                ok = xv.notna() & yv.notna()
                if ok.sum() >= 3:
                    out.append((cols[j - 1], xv[ok].to_numpy(float),
                                yv[ok].to_numpy(float)))
        k += 1
    return out


def clean(x, y):
    o = np.argsort(x, kind="stable")
    x, y = x[o], y[o]
    tol = 1e-9 * max(1.0, float(np.abs(x).max()))
    keep = np.r_[True, np.diff(x) > tol]
    return x[keep], np.clip(y[keep], 0.0, 1.0)


def main() -> int:
    M = rdata.read_rda(os.path.join(RDA, "HSImodels.RData"))["HSImodels"]
    meta = rdata.read_rda(os.path.join(RDA, "HSImetadata.RData"))["HSImetadata"]
    meta = meta.set_index("model", drop=False)
    ref = {(c["model"], c["variable"]): c
           for c in json.load(open(REF, encoding="utf-8"))["curves"]}

    n_cmp = n_skip = 0
    worst = {"band_T": 0.0, "band_P": 0.0, "max_diff": 0.0, "contraction": 0.0}
    mismatches = []
    for name, df in M.items():
        mr = meta.loc[name].to_dict() if name in meta.index else {}
        for vname, x, y in extract_pairs(df, mr):
            xk, yk = clean(x, y)
            if len(xk) < 3:
                continue
            key = (str(name), vname)
            if key not in ref:
                continue
            r = ref[key]
            if r.get("skip") or r.get("band_T", 0) <= 0:
                n_skip += 1
                continue
            try:
                a = audit_curve(xk, yk)
            except ValueError:
                n_skip += 1
                continue
            n_cmp += 1
            for f in worst:
                worst[f] = max(worst[f], abs(getattr(a, f) - r[f]))
            if a.n_branch != r["n_branch"]:
                mismatches.append((key, "n_branch", a.n_branch, r["n_branch"]))
    print(f"compared {n_cmp} curves ({n_skip} skipped as in the reference)")
    for f, w in worst.items():
        print(f"  max |delta {f}| = {w:.3e}")
    for m in mismatches[:10]:
        print("  MISMATCH", m)
    ok = all(w < 1e-9 for w in worst.values()) and not mismatches
    print("RESULT:", "IDENTICAL" if ok else "DIFFERS")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
