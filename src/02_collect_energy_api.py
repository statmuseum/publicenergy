
import os
import time
import requests
import pandas as pd
from dotenv import load_dotenv
from utils import PROCESSED_DIR, PROJECT_ROOT, ensure_project_dirs, normalize_id_columns, read_csv_required, require_columns, save_csv

ENV_PATH = PROJECT_ROOT / "config" / ".env"
ENV_EXAMPLE_PATH = PROJECT_ROOT / "config" / ".env.example"
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)
elif ENV_EXAMPLE_PATH.exists():
    load_dotenv(ENV_EXAMPLE_PATH)
    print("Warning: config/.env not found; loaded config/.env.example. Move real secrets to config/.env for safer use.")

SERVICE_KEY = os.getenv("SERVICE_KEY", "")
BASE_URL = "https://apis.data.go.kr/1613000/BldEngyHubService"
START_YM = os.getenv("START_YM", "202301")
END_YM = os.getenv("END_YM", "202312")
NUM_ROWS = 100
SAMPLE_PER_CLUSTER = int(os.getenv("SAMPLE_PER_CLUSTER", "30"))
REQUEST_SLEEP_SEC = float(os.getenv("REQUEST_SLEEP_SEC", "0.2"))
REQUEST_TIMEOUT_SEC = float(os.getenv("REQUEST_TIMEOUT_SEC", "30"))
FAILED_COLUMNS = ["energy_type", "endpoint", "sigunguCd", "bjdongCd", "bun", "ji", "useYm", "error"]

ensure_project_dirs()

if not SERVICE_KEY:
    raise RuntimeError("SERVICE_KEY is missing. Create config/.env with SERVICE_KEY before collecting API data.")

def make_month_list(start_ym, end_ym):
    months = pd.period_range(start=start_ym, end=end_ym, freq="M")
    return [m.strftime("%Y%m") for m in months]

def request_energy(endpoint, row, ym):
    url = f"{BASE_URL}/{endpoint}"
    params = {
        "serviceKey": SERVICE_KEY,
        "sigunguCd": str(row["sigunguCd"]).zfill(5),
        "bjdongCd": str(row["bjdongCd"]).zfill(5),
        "bun": str(row["bun"]).zfill(4),
        "ji": str(row["ji"]).zfill(4),
        "useYm": ym,
        "numOfRows": NUM_ROWS,
        "pageNo": 1,
        "_type": "json"
    }
    try:
        res = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SEC)
        text = res.text.strip()
        if res.status_code != 200:
            return None, text[:300]
        if not text or text.startswith("<"):
            return None, text[:300]
        data = res.json()
    except Exception as e:
        return None, str(e)

    header = data.get("response", {}).get("header", {})
    result_code = str(header.get("resultCode", "00"))
    if result_code not in ["00", "0", "NORMAL_CODE"]:
        return None, header.get("resultMsg", str(header))

    body = data.get("response", {}).get("body", {})
    items = body.get("items", {}).get("item", [])
    if items in [None, ""]:
        items = []
    if isinstance(items, dict):
        items = [items]
    return items, None

def collect_from_parcel_list(parcel_df):
    require_columns(parcel_df, ["sigunguCd", "bjdongCd", "bun", "ji"], "clustered_buildings.csv")
    parcel_df = normalize_id_columns(parcel_df)
    months = make_month_list(START_YM, END_YM)
    all_rows = []
    failed = []
    for ym in months:
        print(f"===== {ym} 수집 시작 =====", flush=True)
        for _, row in parcel_df.iterrows():
            for endpoint, energy_type in [
                ("getBeElctyUsgInfo", "전기"),
                ("getBeGasUsgInfo", "가스")
            ]:
                items, err = request_energy(endpoint, row, ym)
                if err is not None:
                    failed.append({
                        "energy_type": energy_type,
                        "endpoint": endpoint,
                        "sigunguCd": row["sigunguCd"],
                        "bjdongCd": row["bjdongCd"],
                        "bun": row["bun"],
                        "ji": row["ji"],
                        "useYm": ym,
                        "error": err
                    })
                    continue
                for item in items:
                    item["energy_type"] = energy_type
                    all_rows.append(item)
                time.sleep(REQUEST_SLEEP_SEC)
        print(f"{ym} 완료 / 누적 {len(all_rows)}건", flush=True)
    return pd.DataFrame(all_rows), pd.DataFrame(failed, columns=FAILED_COLUMNS)

if __name__ == "__main__":
    parcel = read_csv_required(PROCESSED_DIR / "clustered_buildings.csv", dtype=str)
    require_columns(parcel, ["cluster"], "clustered_buildings.csv")
    # 테스트: 군집별 30개 표본
    parcel["cluster"] = parcel["cluster"].astype(int)
    target = (
        parcel.groupby("cluster", group_keys=False)
        [["cluster", "sigunguCd", "bjdongCd", "bun", "ji"]]
        .apply(lambda x: x.sample(min(SAMPLE_PER_CLUSTER, len(x)), random_state=42))
        .reset_index(drop=True)
    )
    df_energy, df_failed = collect_from_parcel_list(target)
    save_csv(df_energy, PROCESSED_DIR / "building_energy_raw.csv")
    save_csv(df_failed, PROCESSED_DIR / "building_energy_failed.csv")
    print(df_energy.shape, df_failed.shape)
