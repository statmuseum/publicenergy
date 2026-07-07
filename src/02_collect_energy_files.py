import re
import unicodedata
from pathlib import Path

import pandas as pd

from utils import PROCESSED_DIR, RAW_DIR, clean_code, ensure_project_dirs, save_csv

ensure_project_dirs()

REFERENCE_DIR = RAW_DIR / "reference_inputs"
OUT_FILE = PROCESSED_DIR / "building_energy_raw.csv"
SUMMARY_FILE = PROCESSED_DIR / "building_energy_file_summary.csv"


def normalized_name(path):
    return unicodedata.normalize("NFC", path.name)


def energy_files():
    files = []
    for path in REFERENCE_DIR.glob("*.csv"):
        name = normalized_name(path)
        if "다운로드_목록" in name:
            continue
        if "건물에너지_전기_2026_" in name:
            files.append((path, "전기"))
        elif "건물에너지_가스_2026_" in name:
            files.append((path, "가스"))
    return sorted(files, key=lambda item: normalized_name(item[0]))


def read_energy_file(path, energy_type):
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str)
    required = ["PLOT_PSTN", "SGG_CD", "STDG_CD", "MNO", "SNO", "USE_YM", "USGQTY"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name} missing columns: {missing}")

    out = pd.DataFrame(
        {
            "useYm": df["USE_YM"],
            "platPlc": df["PLOT_PSTN"],
            "newPlatPlc": df["ROAD_NM_PLOT_PSTN"] if "ROAD_NM_PLOT_PSTN" in df.columns else pd.NA,
            "sigunguCd": clean_code(df["SGG_CD"], 5),
            "bjdongCd": clean_code(df["STDG_CD"], 5),
            "platGbCd": df["PLOT_SE_CD"] if "PLOT_SE_CD" in df.columns else pd.NA,
            "bun": clean_code(df["MNO"], 4),
            "ji": clean_code(df["SNO"], 4),
            "naRoadCd": df["NA_ROAD_CD"] if "NA_ROAD_CD" in df.columns else pd.NA,
            "naUgrndCd": df["NA_GRND_UDGD_CD"] if "NA_GRND_UDGD_CD" in df.columns else pd.NA,
            "naMainBun": df["NA_MNO"] if "NA_MNO" in df.columns else pd.NA,
            "naSubBun": df["NA_SNO"] if "NA_SNO" in df.columns else pd.NA,
            "useQty": pd.to_numeric(df["USGQTY"], errors="coerce"),
            "energy_type": energy_type,
            "source_file": normalized_name(path),
        }
    )
    return out


rows = []
summary = []
for path, energy_type in energy_files():
    df = read_energy_file(path, energy_type)
    rows.append(df)
    code_match = re.search(r"_(\d{5})_", normalized_name(path))
    summary.append(
        {
            "source_file": normalized_name(path),
            "energy_type": energy_type,
            "sigunguCd_from_name": code_match.group(1) if code_match else pd.NA,
            "rows": len(df),
            "unique_parcels": df[["sigunguCd", "bjdongCd", "bun", "ji"]].drop_duplicates().shape[0],
            "min_useYm": df["useYm"].min(),
            "max_useYm": df["useYm"].max(),
        }
    )

if not rows:
    raise FileNotFoundError("No 건물에너지_전기/가스_2026_*.csv files found in data/raw/reference_inputs.")

energy = pd.concat(rows, ignore_index=True)
save_csv(energy, OUT_FILE)
save_csv(pd.DataFrame(summary), SUMMARY_FILE)

print("energy files:", len(rows))
print("rows:", len(energy))
print("unique parcels:", energy[["sigunguCd", "bjdongCd", "bun", "ji"]].drop_duplicates().shape[0])
print("saved:", OUT_FILE)
