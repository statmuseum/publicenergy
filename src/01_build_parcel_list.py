
import os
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
    normalize_address,
    normalize_id_columns,
    optional_first_existing_file,
    read_csv_required,
    require_columns,
    save_csv,
)

BASE_YEAR = 2023
REQUIRE_PUBLIC_REFERENCE = os.getenv("REQUIRE_PUBLIC_REFERENCE", "1").strip() not in {"0", "false", "False", "NO", "no"}
ensure_project_dirs()

ledger_path = first_existing_file(
    RAW_DIR / "building_register_title.csv",
    RAW_DIR / "building_register_title .csv",
    RAW_DIR / "reference_inputs" / "building_register_title.csv",
    RAW_DIR / "reference_inputs" / "서울시 건축물대장 표제부.csv",
)
lawd_path = first_existing_file(
    RAW_DIR / "lawd_code.csv",
    RAW_DIR / "lawd_code .csv",
    RAW_DIR / "reference_inputs" / "lawd_code.csv",
)
public_reference_path = optional_first_existing_file(
    RAW_DIR / "public_buildings_reference.csv",
    RAW_DIR / "public_building_reference.csv",
    RAW_DIR / "public_energy_consumption.csv",
    RAW_DIR / "public_building_energy.csv",
)

if public_reference_path is None and REQUIRE_PUBLIC_REFERENCE:
    raise FileNotFoundError(
        "공공기관 분석에는 확정 공공건축물 목록이 필요합니다. "
        "data/raw/public_buildings_reference.csv 파일을 추가하세요. "
        "필수 매칭 컬럼은 sigunguCd,bjdongCd,bun,ji 또는 대지위치/주소 중 하나이며, "
        "권장 컬럼은 기관, 시설명, 기관유형, 용도입니다. "
        "기존 용도 기반 후보 분석만 실행하려면 REQUIRE_PUBLIC_REFERENCE=0 으로 실행하세요."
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
    "문화및집회시설", "운동시설", "의료시설", "공공용시설",
    "운수시설", "수련시설"
]

if public_reference_path is None:
    print("Warning: public reference file not found. Running legacy use-based candidate filter only.")
    public_buildings = seoul[
        seoul["주용도코드명"].astype(str).str.contains("|".join(public_keywords), na=False)
    ].copy()
    public_buildings = public_buildings[public_buildings["연면적"] >= 3000].copy()
else:
    # 확정 공공건축물 목록과 매칭할 때는 용도 필터로 먼저 자르지 않는다.
    # 개별 동은 3000m2 미만이어도 필지/시설 단위 합계가 공공건축물 기준에 해당할 수 있다.
    public_buildings = seoul.copy()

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

if public_reference_path is not None:
    public_ref = read_csv_required(public_reference_path, dtype=str, encoding="utf-8-sig")
    public_ref.columns = [c.strip() for c in public_ref.columns]
    public_ref = public_ref.rename(
        columns={
            "주소": "대지위치",
            "소재지": "대지위치",
            "건물명": "시설명",
            "시설": "시설명",
            "기관명": "기관",
            "소속기관": "기관",
            "기관구분": "기관유형",
            "용도명": "referenceUse",
            "용도": "referenceUse",
        }
    )

    ref_has_id = all(c in public_ref.columns for c in ["sigunguCd", "bjdongCd", "bun", "ji"])
    ref_has_address = "대지위치" in public_ref.columns
    if not ref_has_id and not ref_has_address:
        raise ValueError(
            "public_buildings_reference.csv must include either "
            "sigunguCd,bjdongCd,bun,ji or 대지위치/주소 for matching."
        )

    metadata_cols = [c for c in ["기관", "시설명", "기관유형", "referenceUse"] if c in public_ref.columns]
    if ref_has_id:
        public_ref = normalize_id_columns(public_ref)
        ref_match_cols = ["sigunguCd", "bjdongCd", "bun", "ji"]
        public_ref_keyed = public_ref[ref_match_cols + metadata_cols].drop_duplicates(ref_match_cols)
        parcel_base = parcel_base.merge(public_ref_keyed, on=ref_match_cols, how="inner")
        public_ref["public_reference_matched"] = public_ref[ref_match_cols].apply(tuple, axis=1).isin(
            set(parcel_base[ref_match_cols].apply(tuple, axis=1))
        )
    else:
        public_ref["address_key"] = normalize_address(public_ref["대지위치"])
        parcel_base["address_key"] = normalize_address(parcel_base["대지위치"])
        public_ref_keyed = public_ref[["address_key"] + metadata_cols].drop_duplicates("address_key")
        parcel_base = parcel_base.merge(public_ref_keyed, on="address_key", how="inner")
        public_ref["public_reference_matched"] = public_ref["address_key"].isin(set(parcel_base["address_key"]))
        parcel_base.drop(columns=["address_key"], inplace=True)

    parcel_base["public_reference_source"] = public_reference_path.name
    save_csv(
        public_ref[~public_ref["public_reference_matched"]].drop(columns=["public_reference_matched"]),
        PROCESSED_DIR / "public_reference_unmatched.csv",
    )
    if parcel_base.empty:
        raise ValueError(
            f"No building-register rows matched public reference file: {public_reference_path}. "
            "Check parcel codes/address formatting."
        )
else:
    parcel_base["기관"] = np.nan
    parcel_base["시설명"] = np.nan
    parcel_base["기관유형"] = np.nan
    parcel_base["referenceUse"] = np.nan
    parcel_base["public_reference_source"] = "legacy_use_based_candidate"

approval_year = extract_year_from_date(parcel_base["approvalDate"])
permit_year = extract_year_from_date(parcel_base["permitDate"])
parcel_base["기준연도"] = approval_year.fillna(permit_year)
parcel_base["건물연식"] = BASE_YEAR - parcel_base["기준연도"]
parcel_base.loc[(parcel_base["건물연식"] < 0) | (parcel_base["건물연식"] > 100), "건물연식"] = np.nan

parcel_work = parcel_base.dropna(subset=["sigunguCd", "bjdongCd", "bun", "ji", "연면적"]).copy()
if public_reference_path is None:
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
    def first_or_join(col):
        if col not in group.columns:
            return np.nan
        values = group[col].dropna().astype(str)
        values = values[~values.isin(["", "nan", "None", "<NA>"])]
        if values.empty:
            return np.nan
        return "; ".join(sorted(values.unique()))
    return pd.Series({
        "대지위치": group["대지위치"].dropna().iloc[0] if group["대지위치"].notna().any() else np.nan,
        "sigunguNm": group["sigunguNm"].dropna().iloc[0],
        "bjdongNm": group["bjdongNm"].dropna().iloc[0],
        "연면적": total_area,
        "건물연식": weighted_age,
        "mainUse": main_use,
        "건물동수": len(group),
        "기관": first_or_join("기관"),
        "시설명": first_or_join("시설명"),
        "기관유형": first_or_join("기관유형"),
        "referenceUse": first_or_join("referenceUse"),
        "public_reference_source": first_or_join("public_reference_source"),
    })

group_keys = ["sigunguCd", "bjdongCd", "bun", "ji"]
summary_cols = [
    "대지위치", "sigunguNm", "bjdongNm", "연면적", "건물연식", "mainUse",
    "기관", "시설명", "기관유형", "referenceUse", "public_reference_source",
]
parcel_final = parcel_work.groupby(group_keys, dropna=False)[summary_cols].apply(summarize_parcel).reset_index()
save_csv(parcel_final, PROCESSED_DIR / "parcel_final.csv")

print("parcel_final saved:", parcel_final.shape)
