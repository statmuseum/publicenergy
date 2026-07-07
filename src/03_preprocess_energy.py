
import pandas as pd
from utils import PROCESSED_DIR, ensure_project_dirs, normalize_id_columns, read_csv_required, require_columns, safe_divide, save_csv

ELECTRIC_TOE = 0.000086
GAS_TOE = 0.00094
GAS_UNIT_ASSUMPTION = "m3_or_Nm3"

id_cols = ["sigunguCd", "bjdongCd", "bun", "ji"]
ensure_project_dirs()

parcel = read_csv_required(PROCESSED_DIR / "clustered_buildings.csv", dtype=str)
require_columns(parcel, id_cols + ["연면적", "cluster"], "clustered_buildings.csv")
parcel = normalize_id_columns(parcel)

integrated_2025_path = PROCESSED_DIR / "energy_2025_public_integrated.csv"
if integrated_2025_path.exists():
    energy_2025 = read_csv_required(integrated_2025_path, dtype=str)
    require_columns(
        energy_2025,
        id_cols + ["electric_usage_2025", "electric_months_2025", "matched_2025_electric"],
        "energy_2025_public_integrated.csv",
    )
    energy_2025 = normalize_id_columns(energy_2025)
    df_annual = energy_2025.copy()
    df_annual["observed_electric_kWh"] = pd.to_numeric(df_annual["electric_usage_2025"], errors="coerce")
    df_annual["observed_gas_useQty"] = pd.to_numeric(df_annual.get("gas_usage_2025", 0), errors="coerce").fillna(0)
    df_annual["observed_electric_TOE"] = df_annual["observed_electric_kWh"] * ELECTRIC_TOE
    df_annual["observed_gas_TOE"] = df_annual["observed_gas_useQty"] * GAS_TOE
    df_annual["observed_total_TOE"] = df_annual["observed_electric_TOE"] + df_annual["observed_gas_TOE"]
    df_annual["observed_months"] = pd.to_numeric(df_annual["electric_months_2025"], errors="coerce").fillna(0)
    df_annual["annualization_factor"] = 1.0
    df_annual["is_partial_year"] = df_annual["observed_months"].lt(12)
    df_annual["annual_electric_kWh"] = df_annual["observed_electric_kWh"]
    df_annual["annual_gas_useQty"] = df_annual["observed_gas_useQty"]
    df_annual["전기_TOE"] = df_annual["observed_electric_TOE"]
    df_annual["가스_TOE"] = df_annual["observed_gas_TOE"]
    df_annual["총에너지_TOE"] = df_annual["observed_total_TOE"]
    df_annual["gas_unit_assumption"] = GAS_UNIT_ASSUMPTION
    df_annual["gas_toe_factor"] = GAS_TOE
    if "matched_2025_gas" in df_annual.columns:
        df_annual["gas_missing_treated_as_zero"] = ~df_annual["matched_2025_gas"].astype(bool)
    else:
        df_annual["gas_missing_treated_as_zero"] = df_annual["observed_gas_useQty"].fillna(0).eq(0)
    df_annual["energy_data_source"] = df_annual.get("energy_data_source", "2025_actual_public_match_outputs")
else:
    energy = read_csv_required(PROCESSED_DIR / "building_energy_raw.csv", dtype=str)
    require_columns(energy, id_cols + ["useYm", "energy_type"], "building_energy_raw.csv")
    energy = normalize_id_columns(energy)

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
        "총에너지_TOE": "sum",
        "useYm": "nunique",
    }).reset_index()

    df_annual.rename(columns={
        "전기": "observed_electric_kWh",
        "가스": "observed_gas_useQty",
        "전기_TOE": "observed_electric_TOE",
        "가스_TOE": "observed_gas_TOE",
        "총에너지_TOE": "observed_total_TOE",
        "useYm": "observed_months",
    }, inplace=True)

    df_annual["observed_months"] = pd.to_numeric(df_annual["observed_months"], errors="coerce").fillna(0)
    df_annual["annualization_factor"] = (12 / df_annual["observed_months"].replace(0, pd.NA)).clip(lower=1, upper=12)
    df_annual["is_partial_year"] = df_annual["observed_months"].lt(12)

    for observed_col, annual_col in [
        ("observed_electric_kWh", "annual_electric_kWh"),
        ("observed_gas_useQty", "annual_gas_useQty"),
        ("observed_electric_TOE", "전기_TOE"),
        ("observed_gas_TOE", "가스_TOE"),
        ("observed_total_TOE", "총에너지_TOE"),
    ]:
        df_annual[annual_col] = pd.to_numeric(df_annual[observed_col], errors="coerce") * df_annual["annualization_factor"]
    df_annual["gas_unit_assumption"] = GAS_UNIT_ASSUMPTION
    df_annual["gas_toe_factor"] = GAS_TOE
    df_annual["gas_missing_treated_as_zero"] = df_annual["observed_gas_useQty"].fillna(0).eq(0)
    df_annual["energy_data_source"] = "monthly_raw_annualized"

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
