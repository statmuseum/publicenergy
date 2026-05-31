
import numpy as np
import pandas as pd
from scipy.optimize import linprog
from utils import PROCESSED_DIR, ensure_project_dirs, read_csv_required, require_columns, save_csv

ensure_project_dirs()

def dea_input_vrs(group, input_col="annual_electric_kWh", output_cols=None):
    if output_cols is None:
        output_cols = ["연면적"]
    group = group.copy()
    group["DEA_score"] = np.nan
    valid_mask = (
        pd.to_numeric(group[input_col], errors="coerce").gt(0)
        & group[output_cols].apply(pd.to_numeric, errors="coerce").gt(0).all(axis=1)
    )
    valid = group.loc[valid_mask].copy()
    n = len(valid)
    if n < 3:
        return group

    scores = []
    X = valid[[input_col]].values.astype(float)
    Y = valid[output_cols].values.astype(float)

    for i in range(n):
        c = np.zeros(n + 1)
        c[-1] = 1

        A_ub = []
        b_ub = []

        row = np.zeros(n + 1)
        row[:n] = X[:, 0]
        row[-1] = -X[i, 0]
        A_ub.append(row)
        b_ub.append(0)

        for j in range(Y.shape[1]):
            row = np.zeros(n + 1)
            row[:n] = -Y[:, j]
            A_ub.append(row)
            b_ub.append(-Y[i, j])

        A_eq = [np.r_[np.ones(n), 0]]
        b_eq = [1]
        bounds = [(0, None)] * n + [(0, 1)]

        res = linprog(
            c,
            A_ub=np.array(A_ub),
            b_ub=np.array(b_ub),
            A_eq=np.array(A_eq),
            b_eq=np.array(b_eq),
            bounds=bounds,
            method="highs"
        )
        scores.append(res.x[-1] if res.success else np.nan)

    group.loc[valid.index, "DEA_score"] = scores
    return group

analysis = read_csv_required(PROCESSED_DIR / "analysis_dataset.csv")
require_columns(analysis, ["cluster", "annual_electric_kWh", "연면적"], "analysis_dataset.csv")

for col in ["cluster", "annual_electric_kWh", "연면적", "상주인구", "운영시간", "이용인원"]:
    if col in analysis.columns and col != "cluster":
        analysis[col] = pd.to_numeric(analysis[col], errors="coerce")

output_cols = ["연면적"]
for optional_col in ["상주인구", "운영시간", "이용인원"]:
    if optional_col in analysis.columns and analysis[optional_col].notna().any():
        output_cols.append(optional_col)

results = []
for c in sorted(analysis["cluster"].dropna().unique()):
    g = analysis[analysis["cluster"] == c].copy()
    g = dea_input_vrs(g, input_col="annual_electric_kWh", output_cols=output_cols)
    results.append(g)

analysis_dea = pd.concat(results).reset_index(drop=True)
save_csv(analysis_dea, PROCESSED_DIR / "analysis_dea.csv")
print("DEA saved:", analysis_dea.shape)
