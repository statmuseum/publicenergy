
import pandas as pd
from utils import PROCESSED_DIR, ensure_project_dirs, normalize_id_columns, read_csv_required, require_columns, safe_divide, save_csv

ELECTRIC_TOE = 0.000086
GAS_TOE = 0.00094

id_cols = ["sigunguCd", "bjdongCd", "bun", "ji"]
ensure_project_dirs()

energy = read_csv_required(PROCESSED_DIR / "building_energy_raw.csv", dtype=str)
parcel = read_csv_required(PROCESSED_DIR / "clustered_buildings.csv", dtype=str)
require_columns(energy, id_cols + ["useYm", "energy_type"], "building_energy_raw.csv")
require_columns(parcel, id_cols + ["연면적", "cluster"], "clustered_buildings.csv")
energy = normalize_id_columns(energy)
parcel = normalize_id_columns(parcel)

qty_candidates = ["useQty", "사용량", "elctyUsgQty", "gasUsgQty"]
qty_col = next((c for c in qty_candidates if c in energy.columns), None)
if qty_col is None:
    raise ValueError(f"building_energy_raw.csv missing usage quantity column. Expected one of: {qty_candidates}")

energy["useQty"] = pd.to_numeric(energy[qty_col], errors="coerce").fillna(0)
energy["energy_type"] = energy["energy_type"].astype(str).str.strip()

df_month = energy.groupby(id_cols + ["useYm", "energy_type"], dropna=False)["useQty"].sum().reset_index()

df_month = df_month.pivot_table(
    index=id_cols + ["useYm"],
    columns="energy_type",
    values="useQty",
    aggfunc="sum"
).reset_index().fillna(0)

if "전기" not in df_month.columns:
    df_month["전기"] = 0
if "가스" not in df_month.columns:
    df_month["가스"] = 0

df_month["전기_TOE"] = df_month["전기"] * ELECTRIC_TOE
df_month["가스_TOE"] = df_month["가스"] * GAS_TOE
df_month["총에너지_TOE"] = df_month["전기_TOE"] + df_month["가스_TOE"]

df_annual = df_month.groupby(id_cols, dropna=False).agg({
    "전기": "sum",
    "가스": "sum",
    "전기_TOE": "sum",
    "가스_TOE": "sum",
    "총에너지_TOE": "sum"
}).reset_index()

df_annual.rename(columns={
    "전기": "annual_electric_kWh",
    "가스": "annual_gas_useQty"
}, inplace=True)

analysis = parcel.merge(df_annual, on=id_cols, how="left")
analysis["연면적"] = pd.to_numeric(analysis["연면적"], errors="coerce")
analysis["annual_electric_kWh"] = pd.to_numeric(analysis["annual_electric_kWh"], errors="coerce")
analysis["총에너지_TOE"] = pd.to_numeric(analysis["총에너지_TOE"], errors="coerce")

analysis = analysis.dropna(subset=["annual_electric_kWh", "연면적"]).copy()
analysis = analysis[analysis["연면적"] > 0].copy()
analysis["EUI_elec_kWh_m2"] = safe_divide(analysis["annual_electric_kWh"], analysis["연면적"])
analysis["EUI_total_TOE_m2"] = safe_divide(analysis["총에너지_TOE"], analysis["연면적"])

save_csv(analysis, PROCESSED_DIR / "analysis_dataset.csv")
print("analysis saved:", analysis.shape)
