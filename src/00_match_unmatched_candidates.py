import re

import numpy as np
import pandas as pd

from utils import (
    RAW_DIR,
    PROCESSED_DIR,
    clean_code,
    clean_text,
    ensure_project_dirs,
    first_existing_file,
    read_csv_required,
    save_csv,
)

ensure_project_dirs()

UNMATCHED_PATH = PROCESSED_DIR / "public_reference_unmatched.csv"
CANDIDATES_OUT = PROCESSED_DIR / "public_reference_unmatched_candidates.csv"
HIGH_CONF_OUT = PROCESSED_DIR / "public_reference_high_confidence_candidates.csv"
REVIEW_TOP3_OUT = PROCESSED_DIR / "public_reference_candidate_review_top3.csv"

ROAD_ADDR_RE = re.compile(r"서울특별시\s+(?P<gu>\S+구)\s+(?P<road>.+(?:로|길))\s+(?P<main>\d+)(?:-(?P<sub>\d+))?")


def load_lawd_map():
    lawd_path = first_existing_file(
        RAW_DIR / "lawd_code.csv",
        RAW_DIR / "lawd_code .csv",
        RAW_DIR / "reference_inputs" / "lawd_code.csv",
    )
    lawd = read_csv_required(lawd_path, encoding="utf-8-sig", dtype=str)
    if "법정동명" not in lawd.columns:
        lawd["법정동명"] = (
            lawd["시도명"].fillna("").astype(str)
            + " "
            + lawd["시군구명"].fillna("").astype(str)
            + " "
            + lawd["읍면동명"].fillna("").astype(str)
        )
    lawd["법정동코드"] = lawd["법정동코드"].astype(str).str.zfill(10)
    if "폐지여부" in lawd.columns:
        lawd = lawd[~lawd["폐지여부"].astype(str).str.contains("폐지|Y|1", na=False)].copy()
    lawd["sigunguNm"] = lawd["법정동명"].str.extract(r"^(서울특별시\s+\S+구)")
    lawd["bjdongNm"] = lawd["법정동명"].str.split().str[-1]
    lawd["sigunguCd"] = lawd["법정동코드"].str[:5]
    lawd["bjdongCd"] = lawd["법정동코드"].str[5:10]
    return lawd.dropna(subset=["sigunguNm", "bjdongNm"])[
        ["sigunguNm", "bjdongNm", "sigunguCd", "bjdongCd"]
    ].drop_duplicates()


def load_ledger(unmatched):
    ledger_path = first_existing_file(
        RAW_DIR / "building_register_title.csv",
        RAW_DIR / "building_register_title .csv",
        RAW_DIR / "reference_inputs" / "building_register_title.csv",
        RAW_DIR / "reference_inputs" / "서울시 건축물대장 표제부.csv",
    )
    usecols = [
        "대지위치",
        "시군구코드명",
        "법정동코드명",
        "주지번",
        "부지번",
        "연면적",
        "주용도코드명",
        "동명",
        "사용승인일자",
        "허가일자",
        "새주소도로코드명",
        "새주소주지번",
        "새주소부지번",
    ]
    ledger = pd.read_csv(
        ledger_path,
        encoding="cp949",
        encoding_errors="ignore",
        engine="python",
        on_bad_lines="skip",
        usecols=lambda c: c in usecols,
        dtype=str,
    )
    ledger = ledger[ledger["시군구코드명"].astype(str).str.contains("서울특별시", na=False)].copy()
    ledger["연면적"] = pd.to_numeric(ledger["연면적"], errors="coerce").fillna(0)
    ledger["sigunguNm"] = clean_text(ledger["시군구코드명"])
    ledger["bjdongNm"] = clean_text(ledger["법정동코드명"])
    ledger["mainUse"] = clean_text(ledger["주용도코드명"])
    ledger["bun"] = clean_code(ledger["주지번"], 4)
    ledger["ji"] = clean_code(ledger["부지번"].fillna("0"), 4)
    ledger["road_name"] = clean_text(ledger["새주소도로코드명"]) if "새주소도로코드명" in ledger.columns else np.nan
    ledger["road_main"] = clean_code(ledger["새주소주지번"].fillna("0"), 5) if "새주소주지번" in ledger.columns else np.nan
    ledger["road_sub"] = clean_code(ledger["새주소부지번"].fillna("0"), 5) if "새주소부지번" in ledger.columns else np.nan
    lawd_map = load_lawd_map()
    ledger = ledger.merge(lawd_map, on=["sigunguNm", "bjdongNm"], how="left")
    ledger["sigunguCd"] = clean_code(ledger["sigunguCd"], 5)
    ledger["bjdongCd"] = clean_code(ledger["bjdongCd"], 5)
    ledger = ledger.dropna(subset=["sigunguCd", "bjdongCd", "bun", "ji"])

    relevant_sigungu = set(unmatched["sigunguCd"].dropna())
    relevant_dong = set(unmatched[["sigunguCd", "bjdongCd"]].dropna().apply(tuple, axis=1))
    relevant_sgg_bunji = set(unmatched[["sigunguCd", "bun", "ji"]].dropna().apply(tuple, axis=1))
    relevant_sgg_dong_bun = set(unmatched[["sigunguCd", "bjdongCd", "bun"]].dropna().apply(tuple, axis=1))

    mask = (
        ledger["sigunguCd"].isin(relevant_sigungu)
        & (
            ledger[["sigunguCd", "bjdongCd"]].apply(tuple, axis=1).isin(relevant_dong)
            | ledger[["sigunguCd", "bun", "ji"]].apply(tuple, axis=1).isin(relevant_sgg_bunji)
            | ledger[["sigunguCd", "bjdongCd", "bun"]].apply(tuple, axis=1).isin(relevant_sgg_dong_bun)
        )
    )
    return ledger.loc[mask].copy()


def build_parcel_summary(ledger):
    if ledger.empty:
        return pd.DataFrame()
    grouped = ledger.groupby(["sigunguCd", "bjdongCd", "bun", "ji"], dropna=False)
    summary = grouped.agg(
        cand_address=("대지위치", "first"),
        cand_bjdongNm=("bjdongNm", "first"),
        cand_mainUse=("mainUse", "first"),
        cand_area_sum=("연면적", "sum"),
        cand_building_count=("연면적", "size"),
        cand_dong_names=("동명", "first"),
        road_name=("road_name", "first"),
        road_main=("road_main", "first"),
        road_sub=("road_sub", "first"),
        sigunguNm=("sigunguNm", "first"),
    ).reset_index()
    return summary.rename(
        columns={
            "sigunguCd": "cand_sigunguCd",
            "bjdongCd": "cand_bjdongCd",
            "bun": "cand_bun",
            "ji": "cand_ji",
        }
    )


def parse_road(address):
    text = "" if pd.isna(address) else str(address)
    text = clean_text(pd.Series([text])).iloc[0]
    m = ROAD_ADDR_RE.search(text)
    if not m:
        return None
    return {
        "road_gu": m.group("gu"),
        "road_name": clean_text(pd.Series([m.group("road")])).iloc[0],
        "road_main": clean_code(pd.Series([m.group("main")]), 5).iloc[0],
        "road_sub": clean_code(pd.Series([m.group("sub") or "0"]), 5).iloc[0],
    }


def area_diff_pct(public_area, cand_area):
    public_area = pd.to_numeric(public_area, errors="coerce")
    cand_area = pd.to_numeric(cand_area, errors="coerce")
    if pd.isna(public_area) or public_area <= 0 or pd.isna(cand_area):
        return np.nan
    return abs(cand_area - public_area) / public_area


def score_candidate(method, diff_pct, n_candidates):
    base = {
        "road_address_unique": 0.95,
        "same_sgg_bunji_other_dong": 0.86,
        "same_dong_bun_nearest_ji": 0.78,
        "same_dong_area_similar": 0.58,
    }.get(method, 0.4)
    if pd.notna(diff_pct):
        if diff_pct <= 0.10:
            base += 0.06
        elif diff_pct <= 0.25:
            base += 0.03
        elif diff_pct >= 1.0:
            base -= 0.30
        elif diff_pct >= 0.5:
            base -= 0.18
    if n_candidates > 3:
        base -= 0.08
    elif n_candidates == 1:
        base += 0.03
    return round(min(max(base, 0), 0.99), 3)


unmatched = read_csv_required(UNMATCHED_PATH, dtype=str, encoding="utf-8-sig")
for col, width in [("sigunguCd", 5), ("bjdongCd", 5), ("bun", 4), ("ji", 4)]:
    unmatched[col] = clean_code(unmatched[col], width)
unmatched["public_total_area"] = pd.to_numeric(unmatched["public_total_area"], errors="coerce")
ledger = load_ledger(unmatched)
parcel_summary = build_parcel_summary(ledger)

candidate_frames = []

for _, row in unmatched.iterrows():
    public_id = row["publicBuildingId"]
    ref = row[["publicBuildingId", "대지위치", "기관", "시설명", "referenceUse", "public_total_area"]].to_dict()
    methods = []

    road = parse_road(row["대지위치"])
    if road:
        summary = parcel_summary[
            parcel_summary["sigunguNm"].str.endswith(road["road_gu"], na=False)
            & parcel_summary["road_name"].eq(road["road_name"])
            & parcel_summary["road_main"].eq(road["road_main"])
            & parcel_summary["road_sub"].eq(road["road_sub"])
        ]
        if len(summary) == 1:
            methods.append(("road_address_unique", summary.copy()))

    summary = parcel_summary[
        parcel_summary["cand_sigunguCd"].eq(row["sigunguCd"])
        & parcel_summary["cand_bun"].eq(row["bun"])
        & parcel_summary["cand_ji"].eq(row["ji"])
        & ~parcel_summary["cand_bjdongCd"].eq(row["bjdongCd"])
    ]
    if not summary.empty:
        methods.append(("same_sgg_bunji_other_dong", summary.copy()))

    summary = parcel_summary[
        parcel_summary["cand_sigunguCd"].eq(row["sigunguCd"])
        & parcel_summary["cand_bjdongCd"].eq(row["bjdongCd"])
        & parcel_summary["cand_bun"].eq(row["bun"])
    ]
    if not summary.empty:
        summary = summary[~summary["cand_ji"].eq(row["ji"])]
        if not summary.empty:
            methods.append(("same_dong_bun_nearest_ji", summary.copy()))

    summary = parcel_summary[
        parcel_summary["cand_sigunguCd"].eq(row["sigunguCd"])
        & parcel_summary["cand_bjdongCd"].eq(row["bjdongCd"])
    ]
    if not summary.empty and pd.notna(row["public_total_area"]):
        summary = summary.copy()
        summary["area_diff_pct"] = summary["cand_area_sum"].apply(lambda x: area_diff_pct(row["public_total_area"], x))
        summary = summary.sort_values("area_diff_pct").head(3)
        summary = summary[summary["area_diff_pct"].le(0.15)]
        if not summary.empty:
            methods.append(("same_dong_area_similar", summary.copy()))

    for method, summary in methods:
        summary = summary.copy()
        summary["publicBuildingId"] = public_id
        for key, value in ref.items():
            summary[f"public_{key}" if key != "publicBuildingId" else key] = value
        summary["candidate_method"] = method
        summary["candidate_count_for_method"] = len(summary)
        summary["area_diff_pct"] = summary["cand_area_sum"].apply(lambda x: area_diff_pct(row["public_total_area"], x))
        summary["confidence"] = summary.apply(
            lambda x: score_candidate(method, x["area_diff_pct"], len(summary)),
            axis=1,
        )
        candidate_frames.append(summary)

if candidate_frames:
    candidates = pd.concat(candidate_frames, ignore_index=True)
    candidates = candidates.sort_values(["publicBuildingId", "confidence", "area_diff_pct"], ascending=[True, False, True])
else:
    candidates = pd.DataFrame()

save_csv(candidates, CANDIDATES_OUT)

if candidates.empty:
    high_conf = candidates
    review_top3 = candidates
else:
    ranked = candidates.sort_values(["publicBuildingId", "confidence", "area_diff_pct"], ascending=[True, False, True]).copy()
    best = ranked.groupby("publicBuildingId").head(1)
    high_conf = best[best["confidence"].ge(0.82) & best["area_diff_pct"].le(0.25)].copy()
    review_top3 = ranked.groupby("publicBuildingId").head(3).copy()
    review_top3.insert(0, "approve", "")
    review_top3.insert(1, "review_note", "")
save_csv(high_conf, HIGH_CONF_OUT)
save_csv(review_top3, REVIEW_TOP3_OUT)

print("unmatched:", len(unmatched))
print("candidate rows:", len(candidates))
print("candidate public buildings:", candidates["publicBuildingId"].nunique() if not candidates.empty else 0)
print("high-confidence public buildings:", high_conf["publicBuildingId"].nunique() if not high_conf.empty else 0)
print("saved:", CANDIDATES_OUT)
