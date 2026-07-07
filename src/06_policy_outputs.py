import os

os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/matplotlib")

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from utils import FIG_DIR, PROCESSED_DIR, TABLE_DIR, ensure_project_dirs, read_csv_required, require_columns, safe_divide, save_csv

ensure_project_dirs()

df = read_csv_required(PROCESSED_DIR / "analysis_dea.csv")
required_cols = [
    "cluster",
    "대지위치",
    "mainUse",
    "연면적",
    "건물연식",
    "총에너지_TOE",
    "EUI_total_TOE_m2",
    "DEA_score",
]
require_columns(df, required_cols, "analysis_dea.csv")

numeric_cols = ["cluster", "연면적", "건물연식", "총에너지_TOE", "EUI_total_TOE_m2", "DEA_score"]
for col in numeric_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df.dropna(subset=["cluster", "연면적", "총에너지_TOE", "EUI_total_TOE_m2"]).copy()
df = df[(df["연면적"] > 0) & (df["총에너지_TOE"] > 0) & (df["EUI_total_TOE_m2"] >= 0)].copy()

if df.empty:
    raise ValueError("analysis_dea.csv has no valid rows for policy output generation.")

facility_col = "시설명" if "시설명" in df.columns else "대지위치"
use_col = "referenceUse" if "referenceUse" in df.columns else "mainUse"

df["cluster_min_EUI"] = df.groupby("cluster")["EUI_total_TOE_m2"].transform("min")
df["cluster_mean_EUI"] = df.groupby("cluster")["EUI_total_TOE_m2"].transform("mean")
df["cluster_median_EUI"] = df.groupby("cluster")["EUI_total_TOE_m2"].transform("median")
df["cluster_q10_EUI"] = df.groupby("cluster")["EUI_total_TOE_m2"].transform(lambda s: s.quantile(0.10))
df["cluster_q25_EUI"] = df.groupby("cluster")["EUI_total_TOE_m2"].transform(lambda s: s.quantile(0.25))
df["cluster_q75_EUI"] = df.groupby("cluster")["EUI_total_TOE_m2"].transform(lambda s: s.quantile(0.75))
df["EUI_초과량"] = (df["EUI_total_TOE_m2"] - df["cluster_q25_EUI"]).clip(lower=0)
df["EUI_초과율"] = safe_divide(df["EUI_total_TOE_m2"], df["cluster_q25_EUI"])
df["절감가능_TOE"] = (df["EUI_초과량"] * df["연면적"]).clip(lower=0)

df["DEA_percentile_in_cluster"] = df.groupby("cluster")["DEA_score"].rank(pct=True, ascending=True)
df["EUI_percentile_in_cluster"] = df.groupby("cluster")["EUI_total_TOE_m2"].rank(pct=True, ascending=True)
df["saving_percentile"] = df["절감가능_TOE"].rank(pct=True, ascending=True)
df["priority_score"] = (
    (1 - df["DEA_percentile_in_cluster"].fillna(0.5)) * 0.35
    + df["EUI_percentile_in_cluster"].fillna(0.5) * 0.35
    + df["saving_percentile"].fillna(0.5) * 0.30
)

low = df.sort_values(["priority_score", "절감가능_TOE", "EUI_total_TOE_m2"], ascending=False).copy()
low["개선순위"] = np.arange(1, len(low) + 1)
low_cols = [
    "개선순위",
    facility_col,
    "cluster",
    "연면적",
    "건물연식",
    use_col,
    "observed_months",
    "annualization_factor",
    "EUI_total_TOE_m2",
    "DEA_score",
    "EUI_초과율",
    "절감가능_TOE",
    "priority_score",
]
save_csv(low[low_cols].head(10), TABLE_DIR / "low_efficiency_top10.csv")


def pick_benchmark(row, source):
    same = source[(source["cluster"] == row["cluster"]) & (source.index != row.name)].copy()
    same = same.dropna(subset=["EUI_total_TOE_m2", "연면적", "건물연식"])
    benchmark_floor = max(0.0001, same["EUI_total_TOE_m2"].quantile(0.10))
    same = same[same["EUI_total_TOE_m2"].ge(benchmark_floor)].copy()
    if same.empty:
        return pd.Series(dtype=object)

    dea_threshold = same["DEA_score"].quantile(0.75) if same["DEA_score"].notna().any() else np.nan
    eui_threshold = same["EUI_total_TOE_m2"].quantile(0.25)
    candidates = same[
        same["EUI_total_TOE_m2"].le(eui_threshold)
        | (same["DEA_score"].ge(dea_threshold) if pd.notna(dea_threshold) else False)
    ].copy()
    if candidates.empty:
        candidates = same.nsmallest(min(5, len(same)), "EUI_total_TOE_m2").copy()

    area_scale = max(row["연면적"], candidates["연면적"].median(), 1)
    age_scale = max(abs(row["건물연식"]), candidates["건물연식"].median(), 1)
    candidates["match_distance"] = (
        (candidates["연면적"] - row["연면적"]).abs() / area_scale
        + (candidates["건물연식"] - row["건물연식"]).abs() / age_scale
        + candidates["EUI_total_TOE_m2"].rank(pct=True, ascending=True) * 0.25
    )
    return candidates.sort_values(["match_distance", "EUI_total_TOE_m2"], ascending=True).iloc[0]


policy_base = low.head(10).copy()
matches = []
for idx, row in policy_base.iterrows():
    benchmark = pick_benchmark(row, df)
    if benchmark.empty:
        matches.append({})
    else:
        matches.append(benchmark.to_dict())

match_df = pd.DataFrame(matches, index=policy_base.index)
policy = policy_base.copy()
policy["벤치마킹_시설"] = match_df.get(facility_col)
policy["벤치마킹_EUI"] = pd.to_numeric(match_df.get("EUI_total_TOE_m2"), errors="coerce")
policy["벤치마킹_DEA점수"] = pd.to_numeric(match_df.get("DEA_score"), errors="coerce")
policy["벤치마킹_연면적"] = pd.to_numeric(match_df.get("연면적"), errors="coerce")
policy["벤치마킹_건물연식"] = pd.to_numeric(match_df.get("건물연식"), errors="coerce")
policy["match_distance"] = pd.to_numeric(match_df.get("match_distance"), errors="coerce")

fallback_eui = pd.concat([policy["cluster_q25_EUI"], policy["cluster_q10_EUI"], pd.Series(0.0001, index=policy.index)], axis=1).max(axis=1)
policy["벤치마킹_EUI"] = policy["벤치마킹_EUI"].fillna(fallback_eui)
policy["예상절감_TOE"] = ((policy["EUI_total_TOE_m2"] - policy["벤치마킹_EUI"]) * policy["연면적"]).clip(lower=0)
policy["예상절감률"] = safe_divide(policy["예상절감_TOE"], policy["총에너지_TOE"])


def recommendation(row):
    if pd.notna(row.get("DEA_score")) and row["DEA_score"] <= 0.5 and row["EUI_total_TOE_m2"] >= row["cluster_q75_EUI"]:
        return "정밀 에너지 진단, 냉난방 설비 효율 점검, 운영 스케줄 재설계 우선 검토"
    if row["EUI_total_TOE_m2"] >= row["cluster_q75_EUI"]:
        return "동일 군집 벤치마킹 시설 대비 전력 피크와 운영 시간대 비교"
    if pd.notna(row.get("DEA_score")) and row["DEA_score"] <= 0.7:
        return "설비별 전력 사용량 계측과 유지보수 이력 점검"
    return "운영 스케줄 점검 및 월별 에너지 모니터링 강화"


policy["개선권고사항"] = policy.apply(recommendation, axis=1)
policy["개선순위"] = np.arange(1, len(policy) + 1)

matching_cols = [
    "개선순위",
    facility_col,
    "cluster",
    "연면적",
    "건물연식",
    "EUI_total_TOE_m2",
    "DEA_score",
    "벤치마킹_시설",
    "벤치마킹_EUI",
    "벤치마킹_DEA점수",
    "벤치마킹_연면적",
    "벤치마킹_건물연식",
    "match_distance",
    "예상절감_TOE",
    "예상절감률",
]
save_csv(policy[matching_cols], TABLE_DIR / "benchmark_matching_table.csv")

policy_table = policy.rename(
    columns={
        facility_col: "저효율 시설",
        "cluster": "군집",
        use_col: "용도",
        "observed_months": "관측월수",
        "annualization_factor": "연환산계수",
        "EUI_total_TOE_m2": "현재 EUI(총에너지 toe/㎡)",
        "DEA_score": "DEA 점수",
        "벤치마킹_시설": "벤치마킹 시설",
        "벤치마킹_EUI": "벤치마킹 EUI",
        "예상절감_TOE": "예상 절감량(toe)",
        "예상절감률": "예상 절감률",
        "개선권고사항": "개선 권고사항",
    }
)
policy_cols = [
    "개선순위",
    "저효율 시설",
    "군집",
    "용도",
    "연면적",
    "건물연식",
    "관측월수",
    "연환산계수",
    "현재 EUI(총에너지 toe/㎡)",
    "DEA 점수",
    "벤치마킹 시설",
    "벤치마킹 EUI",
    "예상 절감량(toe)",
    "예상 절감률",
    "개선 권고사항",
]
save_csv(policy_table[policy_cols], TABLE_DIR / "policy_recommendation_table.csv")

plt.figure(figsize=(8, 5))
sns.boxplot(data=df, x="cluster", y="EUI_total_TOE_m2", color="#9ecae1")
sns.stripplot(data=df, x="cluster", y="EUI_total_TOE_m2", color="#333333", alpha=0.45, size=3)
plt.title("EUI Distribution by Cluster")
plt.xlabel("Cluster")
plt.ylabel("Total energy EUI (toe/m2)")
plt.grid(axis="y", alpha=0.25)
plt.savefig(FIG_DIR / "cluster_eui_boxplot.png", bbox_inches="tight", dpi=150)
plt.close()

plt.figure(figsize=(7, 5))
sns.scatterplot(data=df, x="연면적", y="총에너지_TOE", hue="cluster", size="EUI_total_TOE_m2", palette="tab10", alpha=0.8)
plt.title("Area and Annual Total Energy Use")
plt.xlabel("Total floor area")
plt.ylabel("Annual total energy (toe)")
plt.grid(alpha=0.25)
plt.savefig(FIG_DIR / "area_energy_scatter.png", bbox_inches="tight", dpi=150)
plt.close()

heatmap_cols = ["연면적", "건물연식", "건물동수", "총에너지_TOE", "EUI_total_TOE_m2", "DEA_score"]
heatmap_cols = [c for c in heatmap_cols if c in df.columns]
if len(heatmap_cols) >= 2:
    plt.figure(figsize=(7, 5))
    heatmap_labels = {
        "연면적": "area",
        "건물연식": "building_age",
        "건물동수": "building_count",
        "총에너지_TOE": "total_energy_TOE",
        "EUI_total_TOE_m2": "total_EUI",
        "DEA_score": "DEA_score",
    }
    corr = df[heatmap_cols].apply(pd.to_numeric, errors="coerce").rename(columns=heatmap_labels).corr()
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="vlag", center=0, square=True)
    plt.title("Correlation Heatmap")
    plt.savefig(FIG_DIR / "correlation_heatmap.png", bbox_inches="tight", dpi=150)
    plt.close()

if {"위도", "경도"}.issubset(df.columns):
    try:
        import folium

        map_df = df.dropna(subset=["위도", "경도"]).copy()
        map_df["위도"] = pd.to_numeric(map_df["위도"], errors="coerce")
        map_df["경도"] = pd.to_numeric(map_df["경도"], errors="coerce")
        map_df = map_df.dropna(subset=["위도", "경도"])
        if not map_df.empty:
            fmap = folium.Map(location=[map_df["위도"].mean(), map_df["경도"].mean()], zoom_start=11)
            for _, row in map_df.iterrows():
                score = row["DEA_score"]
                color = "green" if pd.notna(score) and score >= 0.8 else "orange" if pd.notna(score) and score >= 0.5 else "red"
                folium.CircleMarker(
                    location=[row["위도"], row["경도"]],
                    radius=5,
                    color=color,
                    fill=True,
                    fill_opacity=0.75,
                    popup=f"{row[facility_col]} / EUI {row['EUI_total_TOE_m2']:.4f} / DEA {score:.2f}" if pd.notna(score) else f"{row[facility_col]}",
                ).add_to(fmap)
            fmap.save(FIG_DIR / "efficiency_map.html")
    except ImportError:
        print("folium is not installed; skipping map visualization.")

print("policy outputs saved")
