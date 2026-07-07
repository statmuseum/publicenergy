import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from utils import RAW_DIR, PROCESSED_DIR, clean_code, clean_text, ensure_project_dirs, save_csv

ensure_project_dirs()

REFERENCE_DIR = RAW_DIR / "reference_inputs"
PUBLIC_REFERENCE_OUT = RAW_DIR / "public_buildings_reference.csv"
PUBLIC_REFERENCE_PROCESSED_OUT = PROCESSED_DIR / "public_buildings_reference_prepared.csv"
UNMATCHED_OUT = PROCESSED_DIR / "public_buildings_reference_parse_unmatched.csv"
REVIEW_OUT = PROCESSED_DIR / "public_reference_parse_needs_review.csv"
OVERRIDE_PATH = RAW_DIR / "public_buildings_reference_overrides.csv"
OVERRIDE_INVALID_OUT = PROCESSED_DIR / "public_reference_override_invalid.csv"


def find_reference_file():
    candidates = [
        p
        for p in REFERENCE_DIR.glob("*.csv")
        if "공공건축물" in unicodedata.normalize("NFC", p.name)
        and "에너지" in unicodedata.normalize("NFC", p.name)
    ]
    if not candidates:
        raise FileNotFoundError(
            "국토안전관리원 공공건축물 에너지 소비량 CSV를 data/raw/reference_inputs/에 넣어주세요."
        )
    return candidates[0]


def read_lawd():
    candidates = [
        RAW_DIR / "lawd_code.csv",
        RAW_DIR / "lawd_code .csv",
        REFERENCE_DIR / "lawd_code.csv",
    ]
    lawd_path = next((p for p in candidates if p.exists()), None)
    if lawd_path is None:
        raise FileNotFoundError("lawd_code.csv not found.")

    lawd = pd.read_csv(lawd_path, encoding="utf-8-sig", dtype=str)
    if "법정동명" not in lawd.columns:
        lawd["법정동명"] = (
            lawd["시도명"].fillna("")
            + " "
            + lawd["시군구명"].fillna("")
            + " "
            + lawd["읍면동명"].fillna("")
            + " "
            + lawd.get("리명", "").fillna("")
        )
        lawd["법정동명"] = clean_text(lawd["법정동명"])
    lawd["법정동코드"] = lawd["법정동코드"].astype(str).str.zfill(10)
    if "삭제일자" in lawd.columns:
        lawd = lawd[lawd["삭제일자"].isna()].copy()
    if "폐지여부" in lawd.columns:
        lawd = lawd[~lawd["폐지여부"].astype(str).str.contains("폐지|Y|1", na=False)].copy()
    lawd["sigunguNm"] = lawd["법정동명"].str.extract(r"^(서울특별시\s+\S+구)")
    lawd["gu"] = lawd["sigunguNm"].str.replace("서울특별시 ", "", regex=False)
    lawd["bjdongNm"] = lawd["법정동명"].str.split().str[-1]
    lawd["sigunguCd"] = lawd["법정동코드"].str[:5]
    lawd["bjdongCd"] = lawd["법정동코드"].str[5:10]
    return lawd.dropna(subset=["gu", "bjdongNm"])[["gu", "bjdongNm", "sigunguCd", "bjdongCd"]].drop_duplicates()


def find_ledger_file():
    candidates = [
        RAW_DIR / "building_register_title.csv",
        RAW_DIR / "building_register_title .csv",
        REFERENCE_DIR / "building_register_title.csv",
        REFERENCE_DIR / "서울시 건축물대장 표제부.csv",
    ]
    return next((p for p in candidates if p.exists()), None)


PARCEL_RE = re.compile(r"(?P<dong>[가-힣0-9\s]+(?:동|가|로))\s+(?:산\s*)?(?P<bun>\d+)(?:-(?P<ji>\d+))?")
BARE_PARCEL_RE = re.compile(r"(?:^|\s)(?:산\s*)?(?P<bun>\d+)(?:-(?P<ji>\d+))?(?:번지)?(?:\s|$)")
GU_RE = re.compile(r"서울특별시\s+(?P<gu>\S+구)\s*(?P<rest>.*)")
ROAD_ADDR_RE = re.compile(r"서울특별시\s+(?P<gu>\S+구)\s+(?P<road>.+(?:로|길))\s+(?P<main>\d+)(?:-(?P<sub>\d+))?")
ROAD_HINT_RE = re.compile(r"(?:로|길)\s*\d")


def normalize_parcel_text(text):
    text = re.sub(r"\b0\.0+\s+(?=\d)", "", text)
    text = re.sub(r"([가-힣]+동)\s+(\d+)가", r"\1\2가", text)
    text = re.sub(r"([가-힣]+동)(\d+)\s+", r"\1\2가 ", text)
    text = re.sub(r"([가-힣]+동)\s+(\d+)(?=\s+\d)", r"\1\2가", text)
    text = re.sub(r"([가-힣]+)(\d+)동\b", r"\1동", text)
    return text


def parse_address(address):
    text = "" if pd.isna(address) else str(address)
    text = clean_text(pd.Series([text])).iloc[0]
    gu_match = GU_RE.search(text)
    if not gu_match:
        return pd.Series({"gu": np.nan, "bjdongNm": np.nan, "bun": np.nan, "ji": np.nan, "parse_source": "no_gu"})

    gu = gu_match.group("gu")
    rest = gu_match.group("rest")
    search_spaces = []
    search_spaces.extend(re.findall(r"\(([^)]*)\)", rest))
    search_spaces.append(rest)

    for source in search_spaces:
        source = normalize_parcel_text(source)
        parcel_match = PARCEL_RE.search(source)
        if parcel_match:
            return pd.Series(
                {
                    "gu": gu,
                    "bjdongNm": parcel_match.group("dong"),
                    "bun": parcel_match.group("bun"),
                    "ji": parcel_match.group("ji") or "0",
                    "parse_source": "parcel_text",
                }
            )

    if not ROAD_HINT_RE.search(rest):
        bare_match = BARE_PARCEL_RE.search(rest)
        if bare_match:
            return pd.Series(
                {
                    "gu": gu,
                    "bjdongNm": np.nan,
                    "bun": bare_match.group("bun"),
                    "ji": bare_match.group("ji") or "0",
                    "parse_source": "bare_parcel",
                }
            )

    return pd.Series({"gu": gu, "bjdongNm": np.nan, "bun": np.nan, "ji": np.nan, "parse_source": "no_parcel"})


def review_category(row):
    address = str(row["대지위치"])
    if row["parse_source"] == "no_gu":
        return "구/법정동 누락 또는 주소 형식 오류"
    if row["parse_source"] == "bare_parcel":
        return "구+지번은 있으나 법정동 자동추정 실패"
    if re.search(r"구\s+\d", address):
        return "법정동 누락, 구+지번만 있음"
    if re.search(r"(로|길)\s*\d", address) and not re.search(r"\([^)]*(동|가|로)\s*(산\s*)?\d", address):
        return "도로명주소만 있고 괄호 지번 없음"
    if re.search(r"(동|가|로)\s*$", address):
        return "법정동만 있고 지번 없음"
    return "시설명 기반 주소 확인 필요"


def parse_road_address(address):
    text = "" if pd.isna(address) else str(address)
    text = clean_text(pd.Series([text])).iloc[0]
    match = ROAD_ADDR_RE.search(text)
    if not match:
        return pd.Series({"road_gu": np.nan, "road_name": np.nan, "road_main": np.nan, "road_sub": np.nan})
    return pd.Series(
        {
            "road_gu": match.group("gu"),
            "road_name": clean_text(pd.Series([match.group("road")])).iloc[0],
            "road_main": match.group("main"),
            "road_sub": match.group("sub") or "0",
        }
    )


def build_unique_ledger_maps(lawd_map):
    ledger_path = find_ledger_file()
    if ledger_path is None:
        empty_parcel = pd.DataFrame(columns=["gu", "bun", "ji", "sigunguCd", "bjdongCd", "bjdongNm", "ledger_candidate_count"])
        empty_road = pd.DataFrame(columns=["road_gu", "road_name", "road_main", "road_sub", "sigunguCd", "bjdongCd", "bjdongNm", "bun", "ji"])
        return empty_parcel, empty_road

    usecols = ["시군구코드명", "법정동코드명", "주지번", "부지번", "새주소도로코드명", "새주소주지번", "새주소부지번"]
    ledger = pd.read_csv(
        ledger_path,
        encoding="cp949",
        encoding_errors="ignore",
        engine="python",
        on_bad_lines="skip",
        usecols=lambda c: c in usecols,
        dtype=str,
    )
    ledger = ledger.dropna(subset=["시군구코드명", "법정동코드명", "주지번"]).copy()
    ledger = ledger[ledger["시군구코드명"].astype(str).str.contains("서울특별시", na=False)].copy()
    ledger["gu"] = ledger["시군구코드명"].astype(str).str.extract(r"서울특별시\s+(\S+구)")[0]
    ledger["bjdongNm"] = clean_text(ledger["법정동코드명"])
    ledger["bun"] = clean_code(ledger["주지번"], 4)
    ledger["ji"] = clean_code(ledger["부지번"].fillna("0"), 4)
    ledger["road_name"] = clean_text(ledger["새주소도로코드명"]) if "새주소도로코드명" in ledger.columns else np.nan
    ledger["road_main"] = clean_code(ledger["새주소주지번"].fillna("0"), 5) if "새주소주지번" in ledger.columns else np.nan
    ledger["road_sub"] = clean_code(ledger["새주소부지번"].fillna("0"), 5) if "새주소부지번" in ledger.columns else np.nan
    ledger_map = ledger.merge(lawd_map, on=["gu", "bjdongNm"], how="left")
    ledger_map = ledger_map.dropna(subset=["gu", "bun", "ji", "sigunguCd", "bjdongCd", "bjdongNm"])
    counts = (
        ledger_map[["gu", "bun", "ji", "sigunguCd", "bjdongCd", "bjdongNm"]]
        .drop_duplicates()
        .groupby(["gu", "bun", "ji"])
        .size()
        .rename("ledger_candidate_count")
        .reset_index()
    )
    unique = counts[counts["ledger_candidate_count"].eq(1)].merge(
        ledger_map[["gu", "bun", "ji", "sigunguCd", "bjdongCd", "bjdongNm"]].drop_duplicates(),
        on=["gu", "bun", "ji"],
        how="left",
    )
    road_base = ledger_map.dropna(subset=["gu", "road_name", "road_main", "road_sub"])
    road_counts = (
        road_base[["gu", "road_name", "road_main", "road_sub", "sigunguCd", "bjdongCd", "bjdongNm", "bun", "ji"]]
        .drop_duplicates()
        .groupby(["gu", "road_name", "road_main", "road_sub"])
        .size()
        .rename("ledger_candidate_count")
        .reset_index()
    )
    unique_road = road_counts[road_counts["ledger_candidate_count"].eq(1)].merge(
        road_base[["gu", "road_name", "road_main", "road_sub", "sigunguCd", "bjdongCd", "bjdongNm", "bun", "ji"]].drop_duplicates(),
        on=["gu", "road_name", "road_main", "road_sub"],
        how="left",
    ).rename(columns={"gu": "road_gu"})
    return unique, unique_road


def apply_manual_overrides(public, lawd_map):
    if not OVERRIDE_PATH.exists():
        save_csv(pd.DataFrame(), OVERRIDE_INVALID_OUT)
        return public

    overrides = pd.read_csv(OVERRIDE_PATH, encoding="utf-8-sig", dtype=str)
    overrides.columns = [c.strip() for c in overrides.columns]
    required_cols = ["publicBuildingId", "bjdongCd", "bun", "ji"]
    missing = [c for c in required_cols if c not in overrides.columns]
    if missing:
        raise ValueError(f"{OVERRIDE_PATH.name} missing required columns: {missing}")

    overrides = overrides.copy()
    overrides["publicBuildingId"] = clean_text(overrides["publicBuildingId"])
    overrides["override_bjdong_raw"] = clean_text(overrides["bjdongCd"])
    overrides["override_bun"] = clean_code(overrides["bun"], 4)
    overrides["override_ji"] = clean_code(overrides["ji"].fillna("0"), 4)

    if "sigunguCd" in overrides.columns:
        overrides["override_sigunguCd"] = clean_code(overrides["sigunguCd"], 5)
    else:
        overrides["override_sigunguCd"] = np.nan

    if "대지위치" in overrides.columns:
        gu_from_address = overrides["대지위치"].astype(str).str.extract(r"서울특별시\s+(\S+구)")[0]
    else:
        gu_from_address = pd.Series(np.nan, index=overrides.index)
    if "기관" in overrides.columns:
        gu_from_org = overrides["기관"].astype(str).str.extract(r"(?:서울특별시\s*)?(\S+구)")[0]
    else:
        gu_from_org = pd.Series(np.nan, index=overrides.index)
    overrides["override_gu"] = gu_from_address.fillna(gu_from_org)

    by_code = overrides["override_bjdong_raw"].str.fullmatch(r"\d{5}|\d{10}", na=False)
    overrides["override_bjdongCd"] = pd.Series(pd.NA, index=overrides.index, dtype="string")
    overrides.loc[by_code, "override_bjdongCd"] = overrides.loc[by_code, "override_bjdong_raw"].str[-5:]

    by_name = ~by_code & overrides["override_bjdong_raw"].notna()
    name_lookup = lawd_map.rename(
        columns={
            "gu": "override_gu",
            "bjdongNm": "override_bjdong_raw",
            "sigunguCd": "mapped_sigunguCd",
            "bjdongCd": "mapped_bjdongCd",
        }
    )
    name_mapped = overrides.loc[by_name].merge(
        name_lookup[["override_gu", "override_bjdong_raw", "mapped_sigunguCd", "mapped_bjdongCd"]],
        on=["override_gu", "override_bjdong_raw"],
        how="left",
    )
    name_mapped.index = overrides.loc[by_name].index
    mapped_index = name_mapped.index[name_mapped["mapped_bjdongCd"].notna()]
    overrides.loc[mapped_index, "override_sigunguCd"] = overrides.loc[mapped_index, "override_sigunguCd"].fillna(
        name_mapped.loc[mapped_index, "mapped_sigunguCd"]
    )
    overrides.loc[mapped_index, "override_bjdongCd"] = name_mapped.loc[mapped_index, "mapped_bjdongCd"]

    unique_name_map = lawd_map.groupby("bjdongNm").filter(lambda g: len(g[["sigunguCd", "bjdongCd"]].drop_duplicates()) == 1)
    unique_name_map = unique_name_map.rename(
        columns={
            "bjdongNm": "override_bjdong_raw",
            "sigunguCd": "unique_sigunguCd",
            "bjdongCd": "unique_bjdongCd",
        }
    )[["override_bjdong_raw", "unique_sigunguCd", "unique_bjdongCd"]].drop_duplicates("override_bjdong_raw")
    still_missing = overrides["override_bjdongCd"].isna() & overrides["override_bjdong_raw"].notna()
    unique_mapped = overrides.loc[still_missing].merge(unique_name_map, on="override_bjdong_raw", how="left")
    unique_mapped.index = overrides.loc[still_missing].index
    unique_index = unique_mapped.index[unique_mapped["unique_bjdongCd"].notna()]
    overrides.loc[unique_index, "override_sigunguCd"] = overrides.loc[unique_index, "override_sigunguCd"].fillna(
        unique_mapped.loc[unique_index, "unique_sigunguCd"]
    )
    overrides.loc[unique_index, "override_bjdongCd"] = unique_mapped.loc[unique_index, "unique_bjdongCd"]

    valid = overrides[
        overrides[["publicBuildingId", "override_sigunguCd", "override_bjdongCd", "override_bun", "override_ji"]]
        .notna()
        .all(axis=1)
    ].copy()
    invalid = overrides.drop(valid.index).copy()
    save_csv(invalid, OVERRIDE_INVALID_OUT)

    if valid.empty:
        return public

    public = public.copy()
    public["publicBuildingId"] = clean_text(public["건축물아이디(ID)"])
    valid = valid.drop_duplicates("publicBuildingId", keep="last")
    public = public.merge(
        valid[["publicBuildingId", "override_sigunguCd", "override_bjdongCd", "override_bun", "override_ji", "override_bjdong_raw"]],
        on="publicBuildingId",
        how="left",
    )
    override_mask = public["override_bjdongCd"].notna()
    public.loc[override_mask, "sigunguCd"] = public.loc[override_mask, "override_sigunguCd"]
    public.loc[override_mask, "bjdongCd"] = public.loc[override_mask, "override_bjdongCd"]
    public.loc[override_mask, "bjdongNm"] = public.loc[override_mask, "override_bjdong_raw"]
    public.loc[override_mask, "bun"] = public.loc[override_mask, "override_bun"]
    public.loc[override_mask, "ji"] = public.loc[override_mask, "override_ji"]
    public.loc[override_mask, "parse_source"] = public.loc[override_mask, "parse_source"] + "_manual_override"
    return public


public_path = find_reference_file()
public = pd.read_csv(public_path, encoding="cp949", dtype=str)
public.columns = [c.strip() for c in public.columns]
public = public[public["주소"].astype(str).str.contains("서울", na=False)].copy()

parsed = public["주소"].apply(parse_address)
road_parsed = public["주소"].apply(parse_road_address)
public = pd.concat([public.reset_index(drop=True), parsed.reset_index(drop=True), road_parsed.reset_index(drop=True)], axis=1)

missing_gu = public["gu"].isna()
if missing_gu.any():
    gu_from_org = public.loc[missing_gu, "기관명"].astype(str).str.extract(r"(?:서울특별시\s*)?(\S+구)")[0]
    public.loc[missing_gu, "gu"] = gu_from_org

lawd_map = read_lawd()
public = public.merge(lawd_map, on=["gu", "bjdongNm"], how="left")

public["bun"] = clean_code(public["bun"], 4)
public["ji"] = clean_code(public["ji"], 4)

parcel_map, road_map = build_unique_ledger_maps(lawd_map)
missing_dong_code = public["sigunguCd"].isna() & public["gu"].notna() & public["bun"].notna() & public["ji"].notna()
if missing_dong_code.any() and not parcel_map.empty:
    recovered = public.loc[missing_dong_code, ["gu", "bun", "ji"]].merge(
        parcel_map,
        on=["gu", "bun", "ji"],
        how="left",
    )
    recovered.index = public.loc[missing_dong_code].index
    recover_mask = recovered["sigunguCd"].notna()
    recover_index = recovered.index[recover_mask]
    public.loc[recover_index, "sigunguCd"] = recovered.loc[recover_index, "sigunguCd"]
    public.loc[recover_index, "bjdongCd"] = recovered.loc[recover_index, "bjdongCd"]
    public.loc[recover_index, "bjdongNm"] = recovered.loc[recover_index, "bjdongNm"]
    public.loc[recover_index, "parse_source"] = public.loc[recover_index, "parse_source"] + "_ledger_unique"

missing_road_code = public["sigunguCd"].isna() & public["road_gu"].notna() & public["road_name"].notna()
if missing_road_code.any() and not road_map.empty:
    road_lookup = public.loc[missing_road_code, ["road_gu", "road_name", "road_main", "road_sub"]].copy()
    road_lookup["road_main"] = clean_code(road_lookup["road_main"], 5)
    road_lookup["road_sub"] = clean_code(road_lookup["road_sub"], 5)
    recovered = road_lookup.merge(road_map, on=["road_gu", "road_name", "road_main", "road_sub"], how="left")
    recovered.index = public.loc[missing_road_code].index
    recover_mask = recovered["sigunguCd"].notna()
    recover_index = recovered.index[recover_mask]
    public.loc[recover_index, "gu"] = recovered.loc[recover_index, "road_gu"]
    public.loc[recover_index, "sigunguCd"] = recovered.loc[recover_index, "sigunguCd"]
    public.loc[recover_index, "bjdongCd"] = recovered.loc[recover_index, "bjdongCd"]
    public.loc[recover_index, "bjdongNm"] = recovered.loc[recover_index, "bjdongNm"]
    public.loc[recover_index, "bun"] = recovered.loc[recover_index, "bun"]
    public.loc[recover_index, "ji"] = recovered.loc[recover_index, "ji"]
    public.loc[recover_index, "parse_source"] = public.loc[recover_index, "parse_source"] + "_road_ledger_unique"

unique_dong_map = lawd_map.groupby("bjdongNm").filter(lambda g: len(g[["sigunguCd", "bjdongCd"]].drop_duplicates()) == 1)
unique_dong_map = unique_dong_map[["bjdongNm", "sigunguCd", "bjdongCd", "gu"]].drop_duplicates("bjdongNm")
missing_code = public["sigunguCd"].isna() & public["bjdongNm"].notna()
if missing_code.any():
    recovered = public.loc[missing_code, ["bjdongNm"]].merge(unique_dong_map, on="bjdongNm", how="left")
    recovered.index = public.loc[missing_code].index
    recover_mask = recovered["sigunguCd"].notna()
    recover_index = recovered.index[recover_mask]
    public.loc[recover_index, "sigunguCd"] = recovered.loc[recover_index, "sigunguCd"]
    public.loc[recover_index, "bjdongCd"] = recovered.loc[recover_index, "bjdongCd"]
    public.loc[recover_index, "gu"] = recovered.loc[recover_index, "gu"]
    public.loc[recover_index, "parse_source"] = public.loc[recover_index, "parse_source"] + "_unique_dong"

public = apply_manual_overrides(public, lawd_map)

public["sigunguCd"] = clean_code(public["sigunguCd"], 5)
public["bjdongCd"] = clean_code(public["bjdongCd"], 5)
public["bun"] = clean_code(public["bun"], 4)
public["ji"] = clean_code(public["ji"], 4)

prepared = pd.DataFrame(
    {
        "publicBuildingId": public["건축물아이디(ID)"],
        "sigunguCd": public["sigunguCd"],
        "bjdongCd": public["bjdongCd"],
        "bun": public["bun"],
        "ji": public["ji"],
        "대지위치": public["주소"],
        "기관": public["기관명"],
        "시설명": public["건축물 명"],
        "기관유형": public["기관유형"],
        "referenceUse": public["용도"],
        "public_total_area": pd.to_numeric(public["연면적"], errors="coerce"),
        "public_hvac_area": pd.to_numeric(public["냉난방면적"], errors="coerce"),
        "public_ground_floors": pd.to_numeric(public["지상"], errors="coerce"),
        "public_basement_floors": pd.to_numeric(public["지하"], errors="coerce"),
        "public_approval_year": public["사용승인연도"],
        "public_eui_3yr_primary": pd.to_numeric(public["연간 단위면적당 1차 에너지 소비량 3개년 평균"], errors="coerce"),
        "public_eui_3yr_primary_median": pd.to_numeric(public["연간 단위면적당 1차 에너지 소비량 3개년 평균 중간값"], errors="coerce"),
        "public_eui_electric_kWh_m2": pd.to_numeric(public["전기 (kWh 나누기 제곱미터)"], errors="coerce"),
        "public_eui_gas_kWh_m2": pd.to_numeric(public["가스 (kWh 나누기 제곱미터)"], errors="coerce"),
        "parse_source": public["parse_source"],
    }
)

matched_mask = prepared[["sigunguCd", "bjdongCd", "bun", "ji"]].notna().all(axis=1)
save_csv(prepared, PUBLIC_REFERENCE_PROCESSED_OUT)
save_csv(prepared[matched_mask].copy(), PUBLIC_REFERENCE_OUT)
save_csv(prepared[~matched_mask].copy(), UNMATCHED_OUT)

review = prepared[~matched_mask].copy()
if not review.empty:
    review["보정필요유형"] = review.apply(review_category, axis=1)
    review["권장출처"] = (
        "도로명주소 개발자센터 주소검색 API / "
        "공공데이터포털 건축물대장 표제부 API / "
        "서울 열린데이터광장 시설별 현황 데이터"
    )
save_csv(review, REVIEW_OUT)

print("source:", public_path.name)
print("seoul public buildings:", len(prepared))
print("parcel-code prepared:", int(matched_mask.sum()))
print("parse unmatched:", int((~matched_mask).sum()))
print("saved:", PUBLIC_REFERENCE_OUT)
