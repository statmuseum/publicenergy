
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
FIG_DIR = OUTPUT_DIR / "figures"
TABLE_DIR = OUTPUT_DIR / "tables"


def ensure_project_dirs():
    for path in [RAW_DIR, PROCESSED_DIR, FIG_DIR, TABLE_DIR]:
        path.mkdir(parents=True, exist_ok=True)


def require_file(path):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")
    return path


def first_existing_file(*paths):
    for path in paths:
        path = Path(path)
        if path.exists():
            return path
    candidates = ", ".join(str(p) for p in paths)
    raise FileNotFoundError(f"Required file not found. Tried: {candidates}")


def optional_first_existing_file(*paths):
    for path in paths:
        path = Path(path)
        if path.exists():
            return path
    return None


def read_csv_required(path, **kwargs):
    return pd.read_csv(require_file(path), **kwargs)


def require_columns(df, columns, context):
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"{context} missing required columns: {missing}")


def save_csv(df, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def normalize_id_columns(df, id_cols=("sigunguCd", "bjdongCd", "bun", "ji")):
    widths = {"sigunguCd": 5, "bjdongCd": 5, "bun": 4, "ji": 4}
    df = df.copy()
    for col in id_cols:
        if col in df.columns:
            df[col] = clean_code(df[col], widths[col])
    return df


def safe_divide(numerator, denominator):
    denominator = pd.to_numeric(denominator, errors="coerce")
    numerator = pd.to_numeric(numerator, errors="coerce")
    return numerator.divide(denominator.replace(0, np.nan))

def clean_code(series, width):
    x = (
        series.astype(str)
        .str.replace(r"\.0$", "", regex=True)
        .str.strip()
    )
    x = x.mask(x.isin(["nan", "None", "", "<NA>"]))
    return x.str.zfill(width)

def clean_text(series):
    return (
        series.astype(str)
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
    )

def normalize_address(series):
    return (
        clean_text(series)
        .str.replace(" ", "", regex=False)
        .str.replace(r"\.0\b", "", regex=True)
    )

def extract_year_from_date(series):
    raw = (
        series.astype(str)
        .str.replace(r"\.0$", "", regex=True)
        .str.replace("-", "", regex=False)
        .str.strip()
    )
    year = raw.str.extract(r"(\d{4})")[0]
    return pd.to_numeric(year, errors="coerce")
