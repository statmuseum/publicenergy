from pathlib import Path

import numpy as np
import pandas as pd

from utils import PROCESSED_DIR, TABLE_DIR, ensure_project_dirs, normalize_id_columns, save_csv


ID_COLS = ["sigunguCd", "bjdongCd", "bun", "ji"]


def first_col(df, candidates):
    for col in candidates:
        if col in df.columns:
            return col
    return None


def read_match_outputs(pattern, energy_type):
    rows = []
    for path in sorted(TABLE_DIR.glob(pattern)):
        df = pd.read_csv(path, dtype=str, encoding="utf-8-sig")
        df = normalize_id_columns(df)

        usage_col = first_col(
            df,
            [
                f"{energy_type}_usage_2025",
                f"{energy_type}_kwh_2025",
                f"{energy_type}_useQty_2025",
                "electric_kwh_2025",
                "electric_usage_2025",
                "annual_electric_kWh_2025",
                "gas_usage_2025",
                "annual_gas_useQty_2025",
            ],
        )
        months_col = first_col(df, [f"{energy_type}_months_2025", "electric_months_2025", "gas_months_2025", "months"])
        matched_col = first_col(df, [f"matched_2025_{energy_type}", "matched_2025_electric", "matched_2025_gas"])
        full_col = first_col(
            df,
            [
                f"has_full_12_months_2025_{energy_type}",
                "has_full_12_months_2025",
                "has_full_12_months_2025_electric",
                "has_full_12_months_2025_gas",
            ],
        )
        note_col = first_col(df, ["energy_data_quality_note", "electric_data_quality_note", "gas_data_quality_note"])

        if usage_col is None or months_col is None:
            raise ValueError(f"{path} missing 2025 {energy_type} usage/month columns")

        part = df[ID_COLS].copy()
        part[f"{energy_type}_usage_2025"] = pd.to_numeric(df[usage_col], errors="coerce")
        part[f"{energy_type}_months_2025"] = pd.to_numeric(df[months_col], errors="coerce")
        if matched_col:
            part[f"matched_2025_{energy_type}"] = df[matched_col].astype(str).str.lower().isin(["true", "1", "y", "yes"])
        else:
            part[f"matched_2025_{energy_type}"] = part[f"{energy_type}_usage_2025"].notna()
        if full_col:
            part[f"has_full_12_months_2025_{energy_type}"] = df[full_col].astype(str).str.lower().isin(["true", "1", "y", "yes"])
        else:
            part[f"has_full_12_months_2025_{energy_type}"] = part[f"{energy_type}_months_2025"].eq(12)
        if "sample_lot_address" not in df.columns and "address" in df.columns:
            df["sample_lot_address"] = df["address"]
        if "sample_road_address" not in df.columns:
            df["sample_road_address"] = ""

        if note_col:
            part[f"{energy_type}_quality_note"] = df[note_col].fillna("")
        else:
            part[f"{energy_type}_quality_note"] = ""
        part[f"{energy_type}_source_file"] = path.name
        rows.append(part)

    if not rows:
        raise FileNotFoundError(f"No files matched {pattern}")

    combined = pd.concat(rows, ignore_index=True)
    # Some public references can share a parcel. Collapse to one parcel-level energy record.
    agg = {
        f"{energy_type}_usage_2025": "max",
        f"{energy_type}_months_2025": "max",
        f"matched_2025_{energy_type}": "max",
        f"has_full_12_months_2025_{energy_type}": "max",
        f"{energy_type}_quality_note": lambda s: "; ".join(sorted({x for x in s.dropna().astype(str) if x})),
        f"{energy_type}_source_file": lambda s: "; ".join(sorted(set(s.dropna().astype(str)))),
    }
    return combined.groupby(ID_COLS, as_index=False).agg(agg)


def main():
    ensure_project_dirs()

    electric = read_match_outputs("*_public_2025_electric_match_check.csv", "electric")
    gas = read_match_outputs("*_public_2025_gas_match_check.csv", "gas")

    integrated = electric.merge(gas, on=ID_COLS, how="outer")

    for energy_type in ["electric", "gas"]:
        for col in [f"{energy_type}_usage_2025", f"{energy_type}_months_2025"]:
            integrated[col] = pd.to_numeric(integrated[col], errors="coerce")
        integrated[f"matched_2025_{energy_type}"] = integrated[f"matched_2025_{energy_type}"].fillna(False).astype(bool)
        integrated[f"has_full_12_months_2025_{energy_type}"] = (
            integrated[f"has_full_12_months_2025_{energy_type}"].fillna(False).astype(bool)
        )
        integrated[f"{energy_type}_quality_note"] = integrated[f"{energy_type}_quality_note"].fillna("")
        integrated[f"{energy_type}_source_file"] = integrated[f"{energy_type}_source_file"].fillna("")

    integrated["observed_months_2025"] = integrated["electric_months_2025"]
    integrated["annualization_factor"] = 1.0
    integrated["is_partial_year"] = integrated["electric_months_2025"].fillna(0).lt(12)
    integrated["energy_data_source"] = "2025_actual_public_match_outputs"
    integrated["energy_quality_note"] = np.select(
        [
            ~integrated["matched_2025_electric"],
            integrated["matched_2025_electric"] & integrated["electric_months_2025"].fillna(0).lt(12),
            ~integrated["matched_2025_gas"],
            integrated["matched_2025_gas"] & integrated["gas_months_2025"].fillna(0).lt(12),
        ],
        [
            "2025 전기자료 미매칭",
            "2025 전기자료 월수 부족",
            "2025 가스자료 미매칭 또는 가스 미사용 가능",
            "2025 가스자료 월수 부족",
        ],
        default="",
    )

    save_csv(integrated, PROCESSED_DIR / "energy_2025_public_integrated.csv")

    summary = pd.DataFrame(
        [
            {"metric": "integrated_parcel_rows", "value": len(integrated)},
            {"metric": "electric_matched_rows", "value": int(integrated["matched_2025_electric"].sum())},
            {"metric": "electric_full12_rows", "value": int(integrated["has_full_12_months_2025_electric"].sum())},
            {"metric": "gas_matched_rows", "value": int(integrated["matched_2025_gas"].sum())},
            {"metric": "gas_full12_rows", "value": int(integrated["has_full_12_months_2025_gas"].sum())},
            {"metric": "electric_partial_rows", "value": int(integrated["is_partial_year"].sum())},
        ]
    )
    save_csv(summary, TABLE_DIR / "energy_2025_public_integrated_summary.csv")
    print("integrated 2025 energy saved:", integrated.shape)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
