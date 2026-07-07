import html
import math
import os

os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/matplotlib")

import folium
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from branca.colormap import LinearColormap
from folium.plugins import MarkerCluster
from matplotlib import font_manager

from utils import OUTPUT_DIR, PROCESSED_DIR, TABLE_DIR, ensure_project_dirs, read_csv_required, require_columns, save_csv

ensure_project_dirs()
MAP_DIR = OUTPUT_DIR / "maps"
MAP_DIR.mkdir(parents=True, exist_ok=True)

SEOUL_GU_CENTROIDS = {
    "11110": ("종로구", 37.5735, 126.9788),
    "11140": ("중구", 37.5636, 126.9976),
    "11170": ("용산구", 37.5326, 126.9900),
    "11200": ("성동구", 37.5633, 127.0369),
    "11215": ("광진구", 37.5384, 127.0823),
    "11230": ("동대문구", 37.5744, 127.0396),
    "11260": ("중랑구", 37.6063, 127.0927),
    "11290": ("성북구", 37.5894, 127.0167),
    "11305": ("강북구", 37.6396, 127.0257),
    "11320": ("도봉구", 37.6688, 127.0471),
    "11350": ("노원구", 37.6542, 127.0568),
    "11380": ("은평구", 37.6027, 126.9291),
    "11410": ("서대문구", 37.5791, 126.9368),
    "11440": ("마포구", 37.5663, 126.9016),
    "11470": ("양천구", 37.5169, 126.8664),
    "11500": ("강서구", 37.5509, 126.8495),
    "11530": ("구로구", 37.4955, 126.8877),
    "11545": ("금천구", 37.4569, 126.8955),
    "11560": ("영등포구", 37.5264, 126.8962),
    "11590": ("동작구", 37.5124, 126.9393),
    "11620": ("관악구", 37.4784, 126.9516),
    "11650": ("서초구", 37.4837, 127.0324),
    "11680": ("강남구", 37.5172, 127.0473),
    "11710": ("송파구", 37.5145, 127.1059),
    "11740": ("강동구", 37.5301, 127.1238),
}


def esc(value):
    if pd.isna(value):
        return "-"
    return html.escape(str(value))


def fmt(value, digits=3):
    value = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(value):
        return "-"
    return f"{value:,.{digits}f}"


def jitter_point(lat, lon, idx):
    angle = math.radians((idx * 137.507764) % 360)
    radius = 0.0025 + (idx % 9) * 0.00055
    lat_jitter = math.sin(angle) * radius
    lon_jitter = math.cos(angle) * radius / max(math.cos(math.radians(lat)), 0.2)
    return lat + lat_jitter, lon + lon_jitter


def color_for_eui(value, q50, q75, q90):
    if pd.isna(value):
        return "#8c8c8c"
    if value >= q90:
        return "#d73027"
    if value >= q75:
        return "#fc8d59"
    if value >= q50:
        return "#fee08b"
    return "#1a9850"


def radius_for_eui(value, q50, q90):
    if pd.isna(value) or q90 <= 0:
        return 5
    scaled = max(0, min(float(value) / float(q90), 1.5))
    return 5 + scaled * 7


analysis_path = PROCESSED_DIR / "analysis_dea_geocoded.csv"
if not analysis_path.exists():
    analysis_path = PROCESSED_DIR / "analysis_dea.csv"
analysis = read_csv_required(analysis_path, dtype={"sigunguCd": str, "bjdongCd": str, "bun": str, "ji": str})
policy = read_csv_required(TABLE_DIR / "policy_recommendation_table.csv")
require_columns(
    analysis,
    ["sigunguCd", "대지위치", "시설명", "referenceUse", "연면적", "총에너지_TOE", "EUI_total_TOE_m2", "DEA_score"],
    "analysis_dea.csv",
)

analysis = analysis.copy()
analysis["sigunguCd"] = analysis["sigunguCd"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(5)
analysis["EUI_total_TOE_m2"] = pd.to_numeric(analysis["EUI_total_TOE_m2"], errors="coerce")
analysis["DEA_score"] = pd.to_numeric(analysis["DEA_score"], errors="coerce")
analysis["총에너지_TOE"] = pd.to_numeric(analysis["총에너지_TOE"], errors="coerce")
analysis["연면적"] = pd.to_numeric(analysis["연면적"], errors="coerce")
if {"위도", "경도"}.issubset(analysis.columns):
    analysis["위도"] = pd.to_numeric(analysis["위도"], errors="coerce")
    analysis["경도"] = pd.to_numeric(analysis["경도"], errors="coerce")
    has_actual_coord = analysis["위도"].between(37.3, 37.8) & analysis["경도"].between(126.7, 127.3)
else:
    analysis["위도"] = pd.NA
    analysis["경도"] = pd.NA
    has_actual_coord = pd.Series(False, index=analysis.index)

policy_rank = policy[["저효율 시설", "개선순위", "예상 절감량(toe)"]].copy() if not policy.empty else pd.DataFrame()
if not policy_rank.empty:
    analysis = analysis.merge(policy_rank, left_on="시설명", right_on="저효율 시설", how="left")
else:
    analysis["개선순위"] = pd.NA
    analysis["예상 절감량(toe)"] = pd.NA

centroid_df = pd.DataFrame(
    [{"sigunguCd": code, "map_gu": gu, "gu_lat": lat, "gu_lon": lon} for code, (gu, lat, lon) in SEOUL_GU_CENTROIDS.items()]
)
analysis = analysis.merge(centroid_df, on="sigunguCd", how="left")
analysis = analysis.dropna(subset=["gu_lat", "gu_lon"]).copy()

analysis["gu_order"] = analysis.groupby("sigunguCd").cumcount()
jittered = analysis.apply(lambda row: jitter_point(row["gu_lat"], row["gu_lon"], int(row["gu_order"])), axis=1)
analysis["fallback_lat"] = [p[0] for p in jittered]
analysis["fallback_lon"] = [p[1] for p in jittered]
analysis["has_actual_coord"] = has_actual_coord.reindex(analysis.index).fillna(False)
analysis["map_lat"] = analysis["위도"].where(analysis["has_actual_coord"], analysis["fallback_lat"])
analysis["map_lon"] = analysis["경도"].where(analysis["has_actual_coord"], analysis["fallback_lon"])
analysis["map_position_note"] = analysis["has_actual_coord"].map(
    {
        True: "실제 좌표 기반 배치",
        False: "자치구 중심점 기반 분산 배치: 실제 건물 좌표 아님",
    }
)

q50 = analysis["EUI_total_TOE_m2"].quantile(0.50)
q75 = analysis["EUI_total_TOE_m2"].quantile(0.75)
q90 = analysis["EUI_total_TOE_m2"].quantile(0.90)
analysis["map_color"] = analysis["EUI_total_TOE_m2"].apply(lambda v: color_for_eui(v, q50, q75, q90))
analysis["map_radius"] = analysis["EUI_total_TOE_m2"].apply(lambda v: radius_for_eui(v, q50, q90))

save_cols = [
    "sigunguCd",
    "map_gu",
    "bjdongNm",
    "시설명",
    "대지위치",
    "referenceUse",
    "연면적",
    "총에너지_TOE",
    "EUI_total_TOE_m2",
    "DEA_score",
    "개선순위",
    "예상 절감량(toe)",
    "map_lat",
    "map_lon",
    "has_actual_coord",
    "geocode_source",
    "geocode_confidence",
    "map_position_note",
]
save_cols = [c for c in save_cols if c in analysis.columns]
save_csv(analysis[save_cols], TABLE_DIR / "map_visualization_points.csv")

fmap = folium.Map(location=[37.5665, 126.9780], zoom_start=11, tiles="CartoDB positron", control_scale=True)

title_html = """
<div style="position: fixed; top: 12px; left: 50px; z-index: 9999;
            background: white; padding: 12px 14px; border: 1px solid #bbb;
            border-radius: 6px; box-shadow: 0 1px 4px rgba(0,0,0,.18);
            font-size: 13px; line-height: 1.45;">
  <b>서울시 공공건축물 총에너지 EUI 지도</b><br>
  색상: 총에너지 EUI(toe/㎡), 별표: 정책 우선순위 TOP10<br>
  <span style="color:#666;">실제 좌표가 있는 시설은 실제 위치, 없는 시설은 자치구 중심점 기반 임시 배치</span>
</div>
"""
fmap.get_root().html.add_child(folium.Element(title_html))

district_layer = folium.FeatureGroup(name="자치구 요약", show=True)
facility_layer = folium.FeatureGroup(name="전체 분석 시설", show=True)
actual_layer = folium.FeatureGroup(name="실제 좌표 확보 시설", show=True)
priority_layer = folium.FeatureGroup(name="정책 우선순위 TOP10", show=True)
cluster = MarkerCluster(name="시설 클러스터").add_to(facility_layer)

district_summary = (
    analysis.groupby(["sigunguCd", "map_gu", "gu_lat", "gu_lon"], dropna=False)
    .agg(
        rows=("시설명", "size"),
        median_eui=("EUI_total_TOE_m2", "median"),
        median_dea=("DEA_score", "median"),
        total_toe=("총에너지_TOE", "sum"),
    )
    .reset_index()
)

summary_scale = district_summary["rows"].max()
for _, row in district_summary.iterrows():
    popup = (
        f"<b>{esc(row['map_gu'])}</b><br>"
        f"분석 시설: {int(row['rows'])}건<br>"
        f"총에너지 EUI 중앙값: {fmt(row['median_eui'], 5)} toe/㎡<br>"
        f"DEA 중앙값: {fmt(row['median_dea'], 3)}<br>"
        f"총에너지 합계: {fmt(row['total_toe'], 1)} toe"
    )
    folium.CircleMarker(
        location=[row["gu_lat"], row["gu_lon"]],
        radius=8 + 16 * (row["rows"] / summary_scale),
        color="#2b6cb0",
        fill=True,
        fill_color="#2b6cb0",
        fill_opacity=0.18,
        weight=2,
        popup=folium.Popup(popup, max_width=330),
        tooltip=f"{row['map_gu']} {int(row['rows'])}건",
    ).add_to(district_layer)

for _, row in analysis.iterrows():
    is_priority = pd.notna(row.get("개선순위"))
    popup = f"""
    <b>{esc(row.get('시설명'))}</b><br>
    기관: {esc(row.get('기관'))}<br>
    용도: {esc(row.get('referenceUse'))}<br>
    주소: {esc(row.get('대지위치'))}<br>
    자치구: {esc(row.get('map_gu'))}<br>
    연면적: {fmt(row.get('연면적'), 1)} ㎡<br>
    총에너지: {fmt(row.get('총에너지_TOE'), 2)} toe<br>
    총에너지 EUI: {fmt(row.get('EUI_total_TOE_m2'), 5)} toe/㎡<br>
    DEA 점수: {fmt(row.get('DEA_score'), 3)}<br>
    정책순위: {esc(int(row['개선순위'])) if is_priority else '-'}<br>
    예상 절감량: {fmt(row.get('예상 절감량(toe)'), 2)} toe<br>
    좌표출처: {esc(row.get('geocode_source'))}<br>
    <span style="color:#777;">{esc(row.get('map_position_note'))}</span>
    """
    marker = folium.CircleMarker(
        location=[row["map_lat"], row["map_lon"]],
        radius=row["map_radius"],
        color="#111111" if is_priority else row["map_color"],
        fill=True,
        fill_color=row["map_color"],
        fill_opacity=0.72,
        weight=2 if is_priority else 1,
        popup=folium.Popup(popup, max_width=420),
        tooltip=f"{row.get('시설명')} / EUI {fmt(row.get('EUI_total_TOE_m2'), 5)}",
    )
    marker.add_to(cluster)

    if bool(row.get("has_actual_coord")):
        folium.CircleMarker(
            location=[row["map_lat"], row["map_lon"]],
            radius=4,
            color="#1f78b4",
            fill=True,
            fill_color="#1f78b4",
            fill_opacity=0.85,
            weight=1,
            popup=folium.Popup(popup, max_width=420),
            tooltip=f"실제좌표 {row.get('시설명')}",
        ).add_to(actual_layer)

    if is_priority:
        folium.Marker(
            location=[row["map_lat"], row["map_lon"]],
            icon=folium.Icon(color="red", icon="star", prefix="fa"),
            popup=folium.Popup(popup, max_width=420),
            tooltip=f"#{int(row['개선순위'])} {row.get('시설명')}",
        ).add_to(priority_layer)

district_layer.add_to(fmap)
facility_layer.add_to(fmap)
actual_layer.add_to(fmap)
priority_layer.add_to(fmap)

legend = LinearColormap(
    colors=["#1a9850", "#fee08b", "#fc8d59", "#d73027"],
    vmin=float(analysis["EUI_total_TOE_m2"].min()),
    vmax=float(q90),
    caption="총에너지 EUI(toe/㎡): 초록 낮음, 빨강 높음; 90분위 이상은 빨강으로 표시",
)
legend.add_to(fmap)
folium.LayerControl(collapsed=False).add_to(fmap)

map_path = MAP_DIR / "public_energy_efficiency_map.html"
fmap.save(map_path)

available_fonts = {font.name for font in font_manager.fontManager.ttflist}
for font_name in ["AppleGothic", "NanumGothic", "Malgun Gothic"]:
    if font_name in available_fonts:
        plt.rcParams["font.family"] = font_name
        break
plt.rcParams["axes.unicode_minus"] = False

preview_path = OUTPUT_DIR / "figures" / "public_energy_efficiency_map_preview.png"
fig, ax = plt.subplots(figsize=(9, 9))
ax.scatter(
    district_summary["gu_lon"],
    district_summary["gu_lat"],
    s=120 + district_summary["rows"] * 18,
    facecolors="none",
    edgecolors="#2b6cb0",
    linewidths=1.6,
    alpha=0.55,
)
scatter = ax.scatter(
    analysis["map_lon"],
    analysis["map_lat"],
    c=analysis["EUI_total_TOE_m2"].clip(upper=q90),
    s=18 + analysis["map_radius"] * 5,
    cmap="RdYlGn_r",
    alpha=0.78,
    linewidths=0.25,
    edgecolors="#222222",
)
priority_points = analysis[pd.notna(analysis["개선순위"])].copy()
if not priority_points.empty:
    ax.scatter(
        priority_points["map_lon"],
        priority_points["map_lat"],
        marker="*",
        s=190,
        c="#d73027",
        edgecolors="#111111",
        linewidths=0.7,
        label="정책 우선순위 TOP10",
        zorder=4,
    )
    for _, row in priority_points.iterrows():
        ax.annotate(
            f"{int(row['개선순위'])}. {row['시설명'][:8]}",
            (row["map_lon"], row["map_lat"]),
            xytext=(4, 4),
            textcoords="offset points",
            fontsize=8,
            zorder=5,
        )

for _, row in district_summary.iterrows():
    ax.annotate(row["map_gu"], (row["gu_lon"], row["gu_lat"]), fontsize=8, ha="center", va="center", color="#1a365d")

colorbar = fig.colorbar(scatter, ax=ax, shrink=0.72, pad=0.02)
colorbar.set_label("총에너지 EUI(toe/㎡), 90분위 상한")
ax.set_title("서울시 공공건축물 총에너지 EUI 지도 미리보기")
ax.set_xlabel("Longitude")
ax.set_ylabel("Latitude")
ax.grid(alpha=0.18)
ax.legend(loc="lower left")
ax.text(
    0.01,
    0.01,
    f"실제 좌표 {int(analysis['has_actual_coord'].sum())}건, 나머지는 자치구 중심점 기반 임시 배치",
    transform=ax.transAxes,
    fontsize=9,
    color="#555555",
    bbox={"facecolor": "white", "edgecolor": "#bbbbbb", "alpha": 0.85},
)
fig.savefig(preview_path, bbox_inches="tight", dpi=180)
plt.close(fig)

print(f"map saved: {map_path}")
print(f"points saved: {TABLE_DIR / 'map_visualization_points.csv'}")
print(f"preview saved: {preview_path}")
