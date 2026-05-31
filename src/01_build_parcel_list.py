
import pandas as pd
import numpy as np
from utils import (
    RAW_DIR,
    PROCESSED_DIR,
    clean_code,
    clean_text,
    ensure_project_dirs,
    extract_year_from_date,
    first_existing_file,
    read_csv_required,
    require_columns,
    save_csv,
)

BASE_YEAR = 2023
ensure_project_dirs()

ledger_path = first_existing_file(
    RAW_DIR / "building_register_title.csv",
    RAW_DIR / "building_register_title .csv",
)
lawd_path = first_existing_file(
    RAW_DIR / "lawd_code.csv",
    RAW_DIR / "lawd_code .csv",
)

ledger = read_csv_required(
    ledger_path,
    encoding="cp949",
    encoding_errors="ignore",
    engine="python",
    on_bad_lines="skip"
)
require_columns(
    ledger,
    ["대지위치", "시군구코드명", "법정동코드명", "주지번", "부지번", "연면적", "주용도코드명", "사용승인일자", "허가일자"],
    "building_register_title.csv",
)

lawd = read_csv_required(lawd_path, encoding="utf-8-sig")
require_columns(lawd, ["법정동코드"], "lawd_code.csv")
if "법정동명" not in lawd.columns:
    require_columns(lawd, ["시도명", "시군구명", "읍면동명"], "lawd_code.csv")
    ri_name = lawd["리명"] if "리명" in lawd.columns else ""
    lawd["법정동명"] = (
        lawd["시도명"].fillna("").astype(str)
        + " "
        + lawd["시군구명"].fillna("").astype(str)
        + " "
        + lawd["읍면동명"].fillna("").astype(str)
        + " "
        + pd.Series(ri_name, index=lawd.index).fillna("").astype(str)
    )
    lawd["법정동명"] = clean_text(lawd["법정동명"])

# 서울 필터
ledger["시군구코드명"] = ledger["시군구코드명"].astype(str)
seoul = ledger[ledger["시군구코드명"].str.contains("서울특별시", na=False)].copy()
seoul["연면적"] = pd.to_numeric(seoul["연면적"], errors="coerce")

public_keywords = [
    "업무시설", "교육연구시설", "노유자시설",
    "문화및집회시설", "운동시설", "의료시설", "공공용시설"
]

public_buildings = seoul[
    seoul["주용도코드명"].astype(str).str.contains("|".join(public_keywords), na=False)
].copy()

public_buildings = public_buildings[public_buildings["연면적"] >= 3000].copy()

# 법정동코드 매핑
lawd["법정동코드"] = lawd["법정동코드"].astype(str).str.zfill(10)
if "폐지여부" in lawd.columns:
    lawd = lawd[~lawd["폐지여부"].astype(str).str.contains("폐지|Y|1", na=False)].copy()

lawd["법정동명"] = lawd["법정동명"].astype(str).str.strip()
lawd["sigunguNm"] = lawd["법정동명"].str.extract(r"^(서울특별시\s+\S+구)")
lawd["bjdongNm"] = lawd["법정동명"].str.split().str[-1]
lawd["sigunguCd"] = lawd["법정동코드"].str[:5]
lawd["bjdongCd"] = lawd["법정동코드"].str[5:10]

lawd_map = lawd.dropna(subset=["sigunguNm", "bjdongNm"])[
    ["sigunguNm", "bjdongNm", "sigunguCd", "bjdongCd"]
].drop_duplicates()

parcel_base = public_buildings[[
    "대지위치", "시군구코드명", "법정동코드명", "주용도코드명",
    "주지번", "부지번", "연면적", "사용승인일자", "허가일자"
]].copy()

parcel_base.rename(columns={
    "시군구코드명": "sigunguNm",
    "법정동코드명": "bjdongNm",
    "주용도코드명": "mainUse",
    "주지번": "bun",
    "부지번": "ji",
    "사용승인일자": "approvalDate",
    "허가일자": "permitDate"
}, inplace=True)

parcel_base["sigunguNm"] = clean_text(parcel_base["sigunguNm"])
parcel_base["bjdongNm"] = clean_text(parcel_base["bjdongNm"])
parcel_base["mainUse"] = clean_text(parcel_base["mainUse"])

lawd_map["sigunguNm"] = clean_text(lawd_map["sigunguNm"])
lawd_map["bjdongNm"] = clean_text(lawd_map["bjdongNm"])

parcel_base = parcel_base.merge(lawd_map, on=["sigunguNm", "bjdongNm"], how="left")

parcel_base["sigunguCd"] = clean_code(parcel_base["sigunguCd"], 5)
parcel_base["bjdongCd"] = clean_code(parcel_base["bjdongCd"], 5)
parcel_base["bun"] = clean_code(parcel_base["bun"], 4)
parcel_base["ji"] = clean_code(parcel_base["ji"], 4)
parcel_base["연면적"] = pd.to_numeric(parcel_base["연면적"], errors="coerce")
parcel_base["mainUse"] = parcel_base["mainUse"].replace(["nan", "None", "", "<NA>"], np.nan).fillna("미상")

approval_year = extract_year_from_date(parcel_base["approvalDate"])
permit_year = extract_year_from_date(parcel_base["permitDate"])
parcel_base["기준연도"] = approval_year.fillna(permit_year)
parcel_base["건물연식"] = BASE_YEAR - parcel_base["기준연도"]
parcel_base.loc[(parcel_base["건물연식"] < 0) | (parcel_base["건물연식"] > 100), "건물연식"] = np.nan

parcel_work = parcel_base.dropna(subset=["sigunguCd", "bjdongCd", "bun", "ji", "연면적"]).copy()
parcel_work = parcel_work[parcel_work["연면적"] >= 3000].copy()
age_median = parcel_work["건물연식"].median()
parcel_work["건물연식"] = parcel_work["건물연식"].fillna(age_median if pd.notna(age_median) else 0)

def summarize_parcel(group):
    total_area = group["연면적"].sum()
    valid_age = group.dropna(subset=["건물연식", "연면적"])
    if len(valid_age) > 0 and valid_age["연면적"].sum() > 0:
        weighted_age = np.average(valid_age["건물연식"], weights=valid_age["연면적"])
    else:
        weighted_age = group["건물연식"].median()
    use_area = group.groupby("mainUse")["연면적"].sum()
    main_use = use_area.idxmax() if len(use_area) > 0 else "미상"
    return pd.Series({
        "대지위치": group["대지위치"].dropna().iloc[0] if group["대지위치"].notna().any() else np.nan,
        "sigunguNm": group["sigunguNm"].dropna().iloc[0],
        "bjdongNm": group["bjdongNm"].dropna().iloc[0],
        "연면적": total_area,
        "건물연식": weighted_age,
        "mainUse": main_use,
        "건물동수": len(group)
    })

group_keys = ["sigunguCd", "bjdongCd", "bun", "ji"]
summary_cols = ["대지위치", "sigunguNm", "bjdongNm", "연면적", "건물연식", "mainUse"]
parcel_final = parcel_work.groupby(group_keys, dropna=False)[summary_cols].apply(summarize_parcel).reset_index()
save_csv(parcel_final, PROCESSED_DIR / "parcel_final.csv")

print("parcel_final saved:", parcel_final.shape)
