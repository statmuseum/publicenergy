from pathlib import Path

import pandas as pd

from utils import OUTPUT_DIR, TABLE_DIR, ensure_project_dirs, read_csv_required

ensure_project_dirs()

REPORT_DIR = OUTPUT_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def fmt_int(value):
    if pd.isna(value):
        return "-"
    return f"{int(round(float(value))):,}"


def fmt_float(value, digits=3):
    if pd.isna(value):
        return "-"
    return f"{float(value):,.{digits}f}"


def metric(summary, name):
    matched = summary.loc[summary["metric"].eq(name), "value"]
    return matched.iloc[0] if not matched.empty else pd.NA


def figure(path, caption, note):
    return [
        f"![{caption}]({path})",
        "",
        f"<p align=\"center\"><b>{caption}</b><br>{note}</p>",
        "",
    ]


def markdown_table(df, columns, rename=None, formats=None, max_rows=None):
    rename = rename or {}
    formats = formats or {}
    if max_rows:
        df = df.head(max_rows)
    rows = []
    labels = [rename.get(c, c) for c in columns]
    rows.append("| " + " | ".join(labels) + " |")
    rows.append("|" + "|".join(["---" for _ in labels]) + "|")
    for _, row in df.iterrows():
        values = []
        for col in columns:
            value = row.get(col)
            if col in formats:
                values.append(formats[col](value))
            else:
                values.append("-" if pd.isna(value) else str(value))
        rows.append("| " + " | ".join(values) + " |")
    return rows


summary = read_csv_required(TABLE_DIR / "first_report_summary.csv")
use_summary = read_csv_required(TABLE_DIR / "first_report_use_summary.csv")
policy = read_csv_required(TABLE_DIR / "policy_recommendation_table.csv")
map_points = read_csv_required(TABLE_DIR / "map_visualization_points.csv")
k_diag = read_csv_required(TABLE_DIR / "cluster_k_diagnostics.csv")
cluster_use = read_csv_required(TABLE_DIR / "cluster_use_profile.csv")

confirmed_public = metric(summary, "confirmed_public_reference_rows")
matched_ref = metric(summary, "matched_public_reference_rows")
matched_parcels = metric(summary, "matched_parcel_rows")
analysis_rows = metric(summary, "energy_analysis_rows")
hold_rows = metric(summary, "matching_hold_rows")
match_rate = metric(summary, "reference_matching_rate_pct")
energy_join_rate = metric(summary, "energy_join_rate_vs_matched_pct")
median_eui = metric(summary, "median_total_eui_toe_m2")
median_dea = metric(summary, "median_dea_score")

actual_coord_rows = int(pd.to_numeric(map_points["has_actual_coord"], errors="coerce").fillna(False).astype(bool).sum())
total_map_rows = len(map_points)

lines = [
    "# 서울시 공공건축물 에너지 효율 통계분석 보고서",
    "",
    "**문서 성격:** 2025년 전기·가스 실측 기반 공공건축물 에너지 효율 통계분석 결과 보고",
    "",
    "**작성 기준:** 확정 공공건축물 참조목록, 건축물대장 exact key 매칭 결과, 2025년 건물에너지 전기·가스 자료, VWorld 좌표 보강 결과",
    "",
    "---",
    "",
    "## 1. 보고 목적",
    "",
    "본 보고서는 서울시 소재 공공건축물을 대상으로 에너지 사용량, 건축물 특성, 군집분석 결과 및 DEA 효율점수를 종합하여 에너지 효율 관리상 우선 검토가 필요한 시설을 도출하기 위한 통계분석 결과를 정리한 문서이다.",
    "",
    "분석 결과는 특정 시설의 비효율을 확정하는 판정자료가 아니라, 현장 계량경계 확인, 면적 검증, 운영조건 점검 및 정밀진단 우선순위 설정을 위한 행정 검토자료로 활용하는 것을 목적으로 한다.",
    "",
    "## 2. 분석 범위 및 주요 지표",
    "",
    "| 구분 | 값 |",
    "|---|---:|",
    f"| 공공건축물 참조목록 | {fmt_int(confirmed_public)}건 |",
    f"| 건축물대장 exact key 매칭 참조 행 | {fmt_int(matched_ref)}건 |",
    f"| 건축물대장 exact key 매칭 필지 | {fmt_int(matched_parcels)}건 |",
    f"| 에너지 분석 최종 행 | {fmt_int(analysis_rows)}건 |",
    f"| 매칭 보류 행 | {fmt_int(hold_rows)}건 |",
    f"| 참조 행 기준 매칭률 | {fmt_float(match_rate, 2)}% |",
    f"| 매칭 필지 대비 에너지 결합률 | {fmt_float(energy_join_rate, 2)}% |",
    f"| 총에너지 EUI 중앙값 | {fmt_float(median_eui, 5)} toe/㎡ |",
    f"| DEA 점수 중앙값 | {fmt_float(median_dea, 4)} |",
    f"| 실제 좌표 확보 | {fmt_int(actual_coord_rows)} / {fmt_int(total_map_rows)}건 |",
    "",
    "## 3. 자료 구축 및 매칭 결과",
    "",
    "분석 대상은 국토안전관리원 공공건축물 에너지 소비량 자료를 기준으로 서울 소재 공공건축물을 추출한 뒤, 주소 및 지번코드를 정규화하여 건축물대장 표제부와 exact key 방식으로 매칭하였다. 불확실한 후보는 보수적으로 제외하고 매칭 보류표로 분리하였다.",
    "",
    "2025년 에너지 사용량은 자치구별 건물에너지 전기·가스 자료를 결합하였다. 전기는 `0.000086 toe/kWh`, 가스는 `m3 또는 Nm3` 기준으로 추정하여 `0.00094 toe/unit`을 적용하였다. 최종 대표 지표는 전기 단독 EUI가 아니라 `총에너지 EUI(toe/㎡)`이다.",
    "",
]

lines += figure(
    "../figures/reference_use_distribution.png",
    "그림 1. 분석 대상 용도별 분포",
    "업무시설이 가장 큰 비중을 차지하며, 문화 및 집회시설, 교육연구시설이 그 뒤를 이룬다. 용도별 표본 수 차이가 크므로 해석 시 동일 용도 또는 동일 군집 내 비교를 우선 적용하였다.",
)

lines += [
    "### 3.1 용도별 분석 현황",
    "",
]
use_summary = use_summary.sort_values("rows", ascending=False)
lines += markdown_table(
    use_summary,
    ["use_type", "rows", "median_eui", "median_dea", "total_energy_toe"],
    rename={
        "use_type": "용도",
        "rows": "분석건수",
        "median_eui": "총에너지 EUI 중앙값(toe/㎡)",
        "median_dea": "DEA 중앙값",
        "total_energy_toe": "총에너지 합계(toe)",
    },
    formats={
        "rows": fmt_int,
        "median_eui": lambda v: fmt_float(v, 5),
        "median_dea": lambda v: fmt_float(v, 4),
        "total_energy_toe": lambda v: fmt_float(v, 1),
    },
)

lines += [
    "",
    "## 4. 군집분석 결과",
    "",
    "군집분석은 에너지 사용량 또는 EUI를 군집 변수로 사용하지 않고, 건축물의 물리적 특성과 용도 정보를 중심으로 수행하였다. 이는 EUI를 군집 형성에 포함할 경우 이후 군집별 EUI 차이 해석에서 순환논리가 발생할 수 있기 때문이다.",
    "",
]

lines += figure(
    "../figures/elbow_method.png",
    "그림 2. Elbow Method 결과",
    "K 증가에 따른 inertia 감소 폭을 확인하여 군집 수 후보를 검토하였다. 급격한 감소 이후 완만해지는 지점을 참고하되, 실무 해석 가능성과 최소 군집 크기를 함께 고려하였다.",
)
lines += figure(
    "../figures/silhouette_score.png",
    "그림 3. Silhouette Score 결과",
    "군집 간 분리도와 군집 내부 응집도를 확인하였다. 본 분석에서는 silhouette score와 군집별 표본 수를 함께 검토해 최종 군집 수를 설정하였다.",
)
lines += figure(
    "../figures/cluster_distribution.png",
    "그림 4. 건축물 특성 기반 군집 분포",
    "건축물 특성 기반 차원축소 결과에서 시설들이 군집별로 구분되는 양상을 확인하였다. EUI는 군집 변수에서 제외되어 있으며, 군집 이후 평가 지표로만 사용하였다.",
)

lines += [
    "### 4.1 군집별 주요 용도 구성",
    "",
]
cluster_use_top = cluster_use.sort_values(["cluster", "count"], ascending=[True, False]).copy()
lines += markdown_table(
    cluster_use_top,
    ["cluster", "referenceUse", "count"],
    rename={"cluster": "군집", "referenceUse": "주요 용도", "count": "건수"},
    formats={"cluster": fmt_int, "count": fmt_int},
    max_rows=12,
)

lines += [
    "",
    "## 5. 총에너지 EUI 및 효율성 분석",
    "",
    "총에너지 EUI는 전기와 가스를 TOE로 환산한 뒤 연면적으로 나누어 산정하였다. 군집별 EUI 분포와 DEA 점수를 함께 확인하여, 동일 또는 유사 조건군 안에서 상대적으로 에너지 투입이 큰 시설을 우선 검토 대상으로 선별하였다.",
    "",
]

lines += figure(
    "../figures/cluster_eui_boxplot.png",
    "그림 5. 군집별 총에너지 EUI 분포",
    "군집별 중앙값과 극단값을 동시에 확인하였다. 일부 시설은 EUI가 매우 높게 나타나며, 이는 실제 과다사용 가능성과 더불어 면적 또는 계량경계 불일치 가능성을 함께 검토해야 한다.",
)
lines += figure(
    "../figures/eui_dea_priority_scatter.png",
    "그림 6. 총에너지 EUI와 DEA 점수 산점도",
    "총에너지 EUI가 높고 DEA 점수가 낮은 시설은 우선 점검 후보로 해석된다. 반대로 EUI가 낮고 DEA 점수가 높은 시설은 상대적으로 효율적인 시설로 볼 수 있으나, 저사용·부분계량 가능성도 함께 검토해야 한다.",
)
lines += figure(
    "../figures/area_energy_scatter.png",
    "그림 7. 연면적과 연간 총에너지 사용량 관계",
    "연면적이 큰 시설일수록 총에너지 사용량이 커지는 경향이 있으나, 동일 면적대에서도 사용량 차이가 존재한다. 이는 운영시간, 설비 특성, 이용강도, 계량범위 차이의 영향을 받을 수 있다.",
)
lines += figure(
    "../figures/correlation_heatmap.png",
    "그림 8. 주요 변수 간 상관관계",
    "연면적, 건물연식, 건물동수, 총에너지 사용량, 총에너지 EUI, DEA 점수 간의 선형 관계를 확인하였다. 상관계수는 인과관계를 의미하지 않으며, 이상치와 계량경계 영향을 함께 고려해야 한다.",
)

lines += [
    "## 6. 공간분포 분석",
    "",
    "VWorld 지번주소 지오코딩을 통해 분석 대상 301건 전체에 실제 건물 좌표를 부여하였다. 지도 시각화는 총에너지 EUI를 색상으로 표시하고, 정책 우선순위 TOP10 시설은 별표로 구분하였다.",
    "",
]

lines += figure(
    "../figures/public_energy_efficiency_map_preview.png",
    "그림 9. 실제 좌표 기반 총에너지 EUI 지도",
    "전체 301건이 실제 좌표 기반으로 표시되었다. 공간분포는 특정 지역의 정책 우선순위 집중 여부와 시설 유형별 분포를 검토하는 데 활용할 수 있다.",
)

lines += [
    "※ 상세 팝업과 레이어 확인은 `outputs/maps/public_energy_efficiency_map.html` 파일을 활용한다.",
    "",
    "## 7. 정책 우선 검토 후보",
    "",
    "정책 우선순위는 동일 군집 내 EUI 분위수, DEA 점수, 예상 절감량을 종합하여 산정하였다. 아래 목록은 즉시 개선 대상으로 확정하는 것이 아니라, 계량경계·면적·운영조건을 현장 확인할 필요가 큰 후보군이다.",
    "",
]

lines += figure(
    "../figures/policy_saving_top10.png",
    "그림 10. 정책 후보별 예상 절감량 TOP10",
    "동일 군집의 벤치마킹 EUI와 비교한 예상 절감량이다. 절감량이 큰 시설은 사용량 자체가 크거나 EUI가 높게 산정된 시설이므로, 정책 판단 전 원자료 검증이 필요하다.",
)

lines += [
    "### 7.1 정책 우선순위 TOP10",
    "",
]
lines += markdown_table(
    policy,
    ["개선순위", "저효율 시설", "용도", "군집", "현재 EUI(총에너지 toe/㎡)", "DEA 점수", "예상 절감량(toe)", "개선 권고사항"],
    formats={
        "개선순위": fmt_int,
        "군집": fmt_int,
        "현재 EUI(총에너지 toe/㎡)": lambda v: fmt_float(v, 5),
        "DEA 점수": lambda v: fmt_float(v, 4),
        "예상 절감량(toe)": lambda v: fmt_float(v, 2),
    },
    max_rows=10,
)

lines += [
    "",
    "## 8. 종합 검토 의견",
    "",
    "첫째, 본 분석은 공공건축물 확정 목록을 기준으로 하여 민간 건축물이 분석 대상에 혼입될 가능성을 줄였고, exact key 매칭이 확인된 시설만을 본 분석에 반영하였다. 매칭 불확실성이 남은 시설은 정책표에서 제외하고 보류표로 관리하였다.",
    "",
    "둘째, EUI는 군집 변수에서 제외하고 평가 지표로만 사용하였다. 따라서 군집은 건축물 특성과 용도에 따른 비교군으로 해석할 수 있으며, 군집 이후 EUI와 DEA 점수로 상대효율을 평가하였다.",
    "",
    "셋째, 총에너지 EUI 기준으로 정책 후보를 도출하면서 가스 사용량 영향이 반영되었다. 다만 가스 사용량 단위는 m3 또는 Nm3로 추정하여 TOE 환산한 값이므로, 최종 제출 전 원천 정의서 확인이 필요하다.",
    "",
    "넷째, 일부 상위 후보는 면적 또는 계량경계 불일치 가능성이 크다. 특히 대형 경기장, 역사, 복합청사, 병원시설 등은 건축물대장상 연면적과 실제 계량범위가 다를 수 있으므로 현장 확인 전까지 확정적 비효율 시설로 표현하지 않는다.",
    "",
    "## 9. 향후 조치사항",
    "",
    "1. 정책 우선순위 TOP10 시설에 대해 계량기 범위, 공용부 포함 여부, 복합용도 여부, 실제 운영시간을 확인한다.",
    "2. 면적 또는 계량경계 불일치 의심 시설은 공공건축물 원자료 면적과 건축물대장 면적을 재대조한다.",
    "3. 이용강도 변수(상주인구, 방문객, 좌석수, 병상수, 승하차 인원 등)를 확보하여 시설유형별 보정모형을 추가 검토한다.",
    "4. 가스 사용량 단위와 환산계수를 원천 API 정의서로 재확인한다.",
    "5. 지도 기반 결과는 정책 협의 시 위치 확인과 현장 점검 동선 수립에 활용한다.",
    "",
    "## 10. 첨부 및 산출물",
    "",
    "- 분석 데이터: `data/processed/analysis_dea.csv`",
    "- 좌표 보강 분석 데이터: `data/processed/analysis_dea_geocoded.csv`",
    "- 정책 제안표: `outputs/tables/policy_recommendation_table.csv`",
    "- 매칭 보류표: `outputs/tables/public_reference_matching_hold.csv`",
    "- 실제 좌표 기반 지도: `outputs/maps/public_energy_efficiency_map.html`",
    "- 본 보고서 사용 그림: `outputs/figures/*.png`",
    "",
]

report_path = REPORT_DIR / "statistical_analysis_report_official.md"
report_path.write_text("\n".join(lines), encoding="utf-8")
print(f"report saved: {report_path}")
