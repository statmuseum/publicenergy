import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

import pandas as pd

from utils import PROCESSED_DIR, TABLE_DIR, ensure_project_dirs, normalize_address, read_csv_required, require_columns, save_csv

ensure_project_dirs()

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_ROOT / "config" / ".env"
GEOCODED_PATH = PROCESSED_DIR / "analysis_dea_geocoded.csv"
GEOCODE_TABLE_PATH = TABLE_DIR / "building_location_geocoded.csv"
NEEDS_GEOCODE_PATH = TABLE_DIR / "building_location_needs_geocode.csv"
GEOCODE_ERROR_PATH = TABLE_DIR / "building_location_geocode_errors.csv"


def load_env_file(path):
    values = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


ENV = {**load_env_file(ENV_PATH), **os.environ}


def env_value(*names):
    for name in names:
        value = ENV.get(name)
        if value and "여기에" not in value:
            return value
    return ""


KAKAO_REST_API_KEY = env_value("KAKAO_REST_API_KEY", "KAKAO_API_KEY")
NAVER_CLIENT_ID = env_value("NAVER_CLIENT_ID")
NAVER_CLIENT_SECRET = env_value("NAVER_CLIENT_SECRET")
VWORLD_API_KEY = env_value("VWORLD_API_KEY")
GEOCODE_SLEEP_SEC = float(env_value("GEOCODE_SLEEP_SEC") or 0.15)
GEOCODE_LIMIT = int(env_value("GEOCODE_LIMIT") or 0)
GEOCODE_ERRORS = []
DISABLED_PROVIDERS = set()


def clean_id(series, width):
    return series.astype(str).str.replace(r"\.0$", "", regex=True).str.strip().str.zfill(width)


def point_id(df):
    return (
        clean_id(df["sigunguCd"], 5)
        + "-"
        + clean_id(df["bjdongCd"], 5)
        + "-"
        + clean_id(df["bun"], 4)
        + "-"
        + clean_id(df["ji"], 4)
    )


def normalize_name(series):
    return (
        series.astype(str)
        .str.replace(r"\s+", "", regex=True)
        .str.replace(r"\(.*?\)", "", regex=True)
        .str.replace(" ", "", regex=False)
        .str.strip()
    )


def extract_gu(series):
    return series.astype(str).str.extract(r"(종로구|중구|용산구|성동구|광진구|동대문구|중랑구|성북구|강북구|도봉구|노원구|은평구|서대문구|마포구|양천구|강서구|구로구|금천구|영등포구|동작구|관악구|서초구|강남구|송파구|강동구)")[0]


def to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def valid_seoul_point(lat, lon):
    if lat is None or lon is None:
        return False
    return 37.3 <= lat <= 37.8 and 126.7 <= lon <= 127.3


def call_json(url, headers=None):
    req = Request(url, headers=headers or {})
    with urlopen(req, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def record_geocode_error(provider, address, error):
    GEOCODE_ERRORS.append(
        {
            "provider": provider,
            "address": address,
            "error_type": type(error).__name__,
            "error": str(error),
        }
    )


def geocode_kakao(address):
    provider = "kakao"
    if not KAKAO_REST_API_KEY or provider in DISABLED_PROVIDERS:
        return None
    params = urlencode({"query": address})
    url = f"https://dapi.kakao.com/v2/local/search/address.json?{params}"
    try:
        data = call_json(url, headers={"Authorization": f"KakaoAK {KAKAO_REST_API_KEY}"})
    except HTTPError as error:
        record_geocode_error(provider, address, error)
        if error.code in {401, 403}:
            DISABLED_PROVIDERS.add(provider)
        return None
    except URLError as error:
        record_geocode_error(provider, address, error)
        return None
    documents = data.get("documents", [])
    if not documents:
        return None
    doc = documents[0]
    lat = to_float(doc.get("y"))
    lon = to_float(doc.get("x"))
    if not valid_seoul_point(lat, lon):
        return None
    return {
        "위도": lat,
        "경도": lon,
        "geocode_source": "kakao_address",
        "geocode_match_address": doc.get("address_name"),
        "geocode_confidence": "api_address",
    }


def geocode_naver(address):
    provider = "naver"
    if not NAVER_CLIENT_ID or not NAVER_CLIENT_SECRET or provider in DISABLED_PROVIDERS:
        return None
    params = urlencode({"query": address})
    url = f"https://naveropenapi.apigw.ntruss.com/map-geocode/v2/geocode?{params}"
    try:
        data = call_json(
            url,
            headers={
                "X-NCP-APIGW-API-KEY-ID": NAVER_CLIENT_ID,
                "X-NCP-APIGW-API-KEY": NAVER_CLIENT_SECRET,
            },
        )
    except HTTPError as error:
        record_geocode_error(provider, address, error)
        if error.code in {401, 403}:
            DISABLED_PROVIDERS.add(provider)
        return None
    except URLError as error:
        record_geocode_error(provider, address, error)
        return None
    addresses = data.get("addresses", [])
    if not addresses:
        return None
    doc = addresses[0]
    lat = to_float(doc.get("y"))
    lon = to_float(doc.get("x"))
    if not valid_seoul_point(lat, lon):
        return None
    return {
        "위도": lat,
        "경도": lon,
        "geocode_source": "naver_geocode",
        "geocode_match_address": doc.get("roadAddress") or doc.get("jibunAddress"),
        "geocode_confidence": "api_address",
    }


def geocode_vworld(address):
    provider = "vworld"
    if not VWORLD_API_KEY or provider in DISABLED_PROVIDERS:
        return None
    params = urlencode(
        {
            "service": "address",
            "request": "getcoord",
            "version": "2.0",
            "crs": "epsg:4326",
            "address": address,
            "refine": "true",
            "simple": "false",
            "format": "json",
            "type": "parcel",
            "key": VWORLD_API_KEY,
        }
    )
    url = f"https://api.vworld.kr/req/address?{params}"
    try:
        data = call_json(url)
    except HTTPError as error:
        record_geocode_error(provider, address, error)
        if error.code in {401, 403}:
            DISABLED_PROVIDERS.add(provider)
        return None
    except URLError as error:
        record_geocode_error(provider, address, error)
        return None
    response = data.get("response", {})
    if response.get("status") != "OK":
        return None
    point = response.get("result", {}).get("point", {})
    lat = to_float(point.get("y"))
    lon = to_float(point.get("x"))
    if not valid_seoul_point(lat, lon):
        return None
    return {
        "위도": lat,
        "경도": lon,
        "geocode_source": "vworld_parcel",
        "geocode_match_address": response.get("refined", {}).get("text") or address,
        "geocode_confidence": "api_address",
    }


def geocode_address(address):
    for geocoder in [geocode_kakao, geocode_naver, geocode_vworld]:
        result = geocoder(address)
        if result:
            return result
    return None


def load_culture_points():
    path = PROJECT_ROOT / "data" / "raw" / "reference_inputs" / "서울시 문화공간 정보.csv"
    if not path.exists():
        return pd.DataFrame()
    for enc in ["cp949", "euc-kr", "utf-8-sig", "utf-8"]:
        try:
            culture = pd.read_csv(path, dtype=str, encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        return pd.DataFrame()
    required = {"문화시설명", "주소", "위도", "경도"}
    if not required.issubset(culture.columns):
        return pd.DataFrame()
    culture = culture.copy()
    culture["위도"] = pd.to_numeric(culture["위도"], errors="coerce")
    culture["경도"] = pd.to_numeric(culture["경도"], errors="coerce")
    culture = culture.dropna(subset=["위도", "경도"])
    culture = culture[culture.apply(lambda r: valid_seoul_point(r["위도"], r["경도"]), axis=1)].copy()
    culture["name_key"] = normalize_name(culture["문화시설명"])
    culture["addr_key"] = normalize_address(culture["주소"])
    if "자치구" in culture.columns:
        culture["gu_key"] = extract_gu(culture["자치구"]).fillna(culture["자치구"])
    else:
        culture["gu_key"] = extract_gu(culture["주소"])
    return culture


analysis = read_csv_required(PROCESSED_DIR / "analysis_dea.csv", dtype=str)
require_columns(analysis, ["sigunguCd", "bjdongCd", "bun", "ji", "대지위치", "시설명"], "analysis_dea.csv")
analysis = analysis.copy()
analysis["point_id"] = point_id(analysis)
analysis["name_key"] = normalize_name(analysis["시설명"])
analysis["addr_key"] = normalize_address(analysis["대지위치"])
analysis["gu_key"] = extract_gu(analysis["sigunguNm"] if "sigunguNm" in analysis.columns else analysis["대지위치"])

geocoded = analysis[["point_id", "sigunguCd", "bjdongCd", "bun", "ji", "시설명", "대지위치"]].copy()
geocoded["위도"] = pd.NA
geocoded["경도"] = pd.NA
geocoded["geocode_source"] = pd.NA
geocoded["geocode_match_address"] = pd.NA
geocoded["geocode_confidence"] = pd.NA

culture = load_culture_points()
if not culture.empty:
    addr_lookup = culture.drop_duplicates("addr_key").set_index("addr_key")
    for idx, row in analysis.iterrows():
        match = None
        if row["addr_key"] in addr_lookup.index:
            match = addr_lookup.loc[row["addr_key"]]
            source = "seoul_culture_address"
            confidence = "local_exact_address"
        else:
            name_matches = culture[(culture["name_key"] == row["name_key"]) & (culture["gu_key"] == row["gu_key"])]
            if len(name_matches) == 1:
                match = name_matches.iloc[0]
                source = "seoul_culture_name_same_gu"
                confidence = "local_exact_name_same_gu"
        if match is not None:
            target = geocoded["point_id"].eq(row["point_id"])
            geocoded.loc[target, "위도"] = match["위도"]
            geocoded.loc[target, "경도"] = match["경도"]
            geocoded.loc[target, "geocode_source"] = source
            geocoded.loc[target, "geocode_match_address"] = match.get("주소")
            geocoded.loc[target, "geocode_confidence"] = confidence

needs_api = geocoded["위도"].isna()
api_enabled = bool(KAKAO_REST_API_KEY or (NAVER_CLIENT_ID and NAVER_CLIENT_SECRET) or VWORLD_API_KEY)
api_count = 0
if api_enabled:
    for idx, row in analysis.loc[needs_api].iterrows():
        if GEOCODE_LIMIT and api_count >= GEOCODE_LIMIT:
            break
        result = geocode_address(row["대지위치"])
        api_count += 1
        if result:
            target = geocoded["point_id"].eq(row["point_id"])
            for key, value in result.items():
                geocoded.loc[target, key] = value
        time.sleep(GEOCODE_SLEEP_SEC)

analysis = analysis.drop(columns=["name_key", "addr_key", "gu_key"])
analysis_geo = analysis.merge(
    geocoded[["point_id", "위도", "경도", "geocode_source", "geocode_match_address", "geocode_confidence"]],
    on="point_id",
    how="left",
)

save_csv(analysis_geo.drop(columns=["point_id"]), GEOCODED_PATH)
save_csv(geocoded, GEOCODE_TABLE_PATH)
save_csv(geocoded[geocoded["위도"].isna()].copy(), NEEDS_GEOCODE_PATH)
save_csv(pd.DataFrame(GEOCODE_ERRORS), GEOCODE_ERROR_PATH)

matched = int(geocoded["위도"].notna().sum())
total = len(geocoded)
print(f"geocoded rows: {matched}/{total}")
print(f"api enabled: {api_enabled}, api attempted: {api_count}")
print(f"saved: {GEOCODED_PATH}")
print(f"saved: {GEOCODE_TABLE_PATH}")
print(f"saved: {NEEDS_GEOCODE_PATH}")
print(f"saved: {GEOCODE_ERROR_PATH}")
if DISABLED_PROVIDERS:
    print(f"disabled providers after auth/permission error: {', '.join(sorted(DISABLED_PROVIDERS))}")
if not api_enabled:
    print("No geocoding API key found. Add KAKAO_REST_API_KEY, NAVER_CLIENT_ID/NAVER_CLIENT_SECRET, or VWORLD_API_KEY to config/.env to geocode remaining rows.")
