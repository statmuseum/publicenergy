import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/matplotlib")

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib import font_manager

from utils import (
    FIG_DIR,
    OUTPUT_DIR,
    PROCESSED_DIR,
    TABLE_DIR,
    ensure_project_dirs,
    read_csv_required,
    require_columns,
    save_csv,
)

ensure_project_dirs()
REPORT_DIR = OUTPUT_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

available_fonts = {font.name for font in font_manager.fontManager.ttflist}
for font_name in ["AppleGothic", "NanumGothic", "Malgun Gothic"]:
    if font_name in available_fonts:
        plt.rcParams["font.family"] = font_name
        break
plt.rcParams["axes.unicode_minus"] = False

HOLD_REASON = (
    "공공기관 건물명과 건축물대장 주용도가 일치하지 않거나, "
    "현 보유 자료만으로 실질 주용도 및 동일 건축물 여부를 확인하기 어려워 분석 대상에서 제외"
)

ENERGY_SOURCE_GUIDE = [
    {
        "data": "2025년 건물에너지 전기 사용량",
        "source": "공공데이터포털 건축데이터 민간개방 - BldEngyHubService / getBeElctyUsgInfo",
        "url": "https://www.data.go.kr/",
        "how_to_find": "공공데이터포털에서 `BldEngyHubService`, `건물에너지 전기`, `건축물 에너지 사용량`으로 검색",
        "needed_files": "건물에너지_전기_2025_시군구코드_자치구명.csv 25개",
    },
    {
        "data": "2025년 건물에너지 가스 사용량",
        "source": "공공데이터포털 건축데이터 민간개방 - BldEngyHubService / getBeGasUsgInfo",
        "url": "https://www.data.go.kr/",
        "how_to_find": "공공데이터포털에서 `BldEngyHubService`, `건물에너지 가스`, `건축물 에너지 사용량`으로 검색",
        "needed_files": "건물에너지_가스_2025_시군구코드_자치구명.csv 25개",
    },
    {
        "data": "서울시 자치구별 파일 다운로드 경로 확인",
        "source": "서울 열린데이터광장",
        "url": "https://data.seoul.go.kr/dataList/datasetList.do",
        "how_to_find": "서울 열린데이터광장에서 `건물에너지 전기`, `건물에너지 가스`로 검색 후 2025년/자치구별 파일 확인",
        "needed_files": "다운로드 목록 CSV 또는 자치구별 원천 CSV",
    },
]


def pct(numerator, denominator):
    if denominator == 0:
        return np.nan
    return numerator / denominator * 100


def fmt_int(value):
    if pd.isna(value):
        return "-"
    return f"{int(round(value)):,}"


def fmt_float(value, digits=2):
    if pd.isna(value):
        return "-"
    return f"{value:,.{digits}f}"


def create_hold_table():
    unmatched_path = PROCESSED_DIR / "public_reference_unmatched.csv"
    if not unmatched_path.exists():
        return pd.DataFrame()

    unmatched = read_csv_required(unmatched_path, dtype=str, encoding="utf-8-sig")
    keep_cols = [
        "publicBuildingId",
        "대지위치",
        "기관",
        "시설명",
        "기관유형",
        "referenceUse",
        "public_total_area",
        "sigunguCd",
        "bjdongCd",
        "bun",
        "ji",
        "parse_source",
    ]
    keep_cols = [c for c in keep_cols if c in unmatched.columns]
    hold = unmatched[keep_cols].copy()
    if "publicBuildingId" in hold.columns:
        hold["publicBuildingId"] = hold["publicBuildingId"].astype(str).str.replace(r"\.0$", "", regex=True)
    hold.insert(0, "matching_status", "보류")
    hold["approve"] = "N"
    hold["hold_reason"] = HOLD_REASON
    save_csv(hold, TABLE_DIR / "public_reference_matching_hold.csv")
    return hold


def create_summary_tables(parcel, analysis, policy, hold):
    prepared_path = PROCESSED_DIR / "public_buildings_reference_prepared.csv"
    if prepared_path.exists():
        total_public = len(read_csv_required(prepared_path, usecols=["publicBuildingId"], encoding="utf-8-sig"))
    else:
        total_public = len(parcel) + len(hold)
    matched_reference_rows = max(total_public - len(hold), 0)
    summary = pd.DataFrame(
        [
            {"metric": "confirmed_public_reference_rows", "value": total_public},
            {"metric": "matched_public_reference_rows", "value": matched_reference_rows},
            {"metric": "matched_parcel_rows", "value": len(parcel)},
            {"metric": "energy_analysis_rows", "value": len(analysis)},
            {"metric": "matching_hold_rows", "value": len(hold)},
            {"metric": "reference_matching_rate_pct", "value": pct(matched_reference_rows, total_public)},
            {"metric": "energy_join_rate_vs_matched_pct", "value": pct(len(analysis), len(parcel))},
            {"metric": "policy_priority_rows", "value": len(policy)},
            {
                "metric": "partial_year_rows",
                "value": int(pd.to_numeric(analysis.get("is_partial_year", pd.Series(dtype=bool)), errors="coerce").fillna(False).sum()),
            },
            {
                "metric": "median_total_eui_toe_m2",
                "value": pd.to_numeric(analysis["EUI_total_TOE_m2"], errors="coerce").median(),
            },
            {
                "metric": "median_dea_score",
                "value": pd.to_numeric(analysis["DEA_score"], errors="coerce").median(),
            },
        ]
    )
    save_csv(summary, TABLE_DIR / "first_report_summary.csv")

    use_col = "referenceUse" if "referenceUse" in analysis.columns else "mainUse"
    use_summary = (
        analysis.groupby(use_col, dropna=False)
        .agg(
            rows=("EUI_total_TOE_m2", "size"),
            median_eui=("EUI_total_TOE_m2", "median"),
            median_dea=("DEA_score", "median"),
            total_energy_toe=("총에너지_TOE", "sum"),
        )
        .reset_index()
        .rename(columns={use_col: "use_type"})
        .sort_values("rows", ascending=False)
    )
    save_csv(use_summary, TABLE_DIR / "first_report_use_summary.csv")
    return summary, use_summary


def create_figures(analysis, policy, use_summary):
    plot_df = analysis.copy()
    plot_df["EUI_total_TOE_m2"] = pd.to_numeric(plot_df["EUI_total_TOE_m2"], errors="coerce")
    plot_df["DEA_score"] = pd.to_numeric(plot_df["DEA_score"], errors="coerce")
    plot_df["연면적"] = pd.to_numeric(plot_df["연면적"], errors="coerce")
    plot_df["Area (m2)"] = plot_df["연면적"]
    plot_df["cluster"] = pd.to_numeric(plot_df["cluster"], errors="coerce")

    plt.figure(figsize=(8, 5))
    sns.scatterplot(
        data=plot_df,
        x="EUI_total_TOE_m2",
        y="DEA_score",
        hue="cluster",
        size="Area (m2)",
        sizes=(30, 300),
        palette="tab10",
        alpha=0.78,
    )
    plt.title("EUI and DEA Score by Cluster")
    plt.xlabel("2025 total energy EUI (toe/m2)")
    plt.ylabel("DEA score")
    plt.grid(alpha=0.25)
    plt.savefig(FIG_DIR / "eui_dea_priority_scatter.png", bbox_inches="tight", dpi=150)
    plt.close()

    top_use = use_summary.head(10).copy()
    plt.figure(figsize=(8, 5))
    sns.barplot(data=top_use, x="rows", y="use_type", color="#4c78a8")
    plt.title("Analysis Rows by Reference Use")
    plt.xlabel("Rows")
    plt.ylabel("Reference use")
    plt.grid(axis="x", alpha=0.25)
    plt.savefig(FIG_DIR / "reference_use_distribution.png", bbox_inches="tight", dpi=150)
    plt.close()

    if not policy.empty:
        pol = policy.copy()
        pol["예상 절감량(toe)"] = pd.to_numeric(pol["예상 절감량(toe)"], errors="coerce")
        pol["label"] = pol["저효율 시설"].astype(str).str.slice(0, 22)
        pol = pol.sort_values("예상 절감량(toe)", ascending=True).tail(10)
        plt.figure(figsize=(8, 5.5))
        sns.barplot(data=pol, x="예상 절감량(toe)", y="label", color="#f58518")
        plt.title("Top Policy Candidates by Estimated Saving")
        plt.xlabel("Estimated saving (toe)")
        plt.ylabel("Facility")
        plt.grid(axis="x", alpha=0.25)
        plt.savefig(FIG_DIR / "policy_saving_top10.png", bbox_inches="tight", dpi=150)
        plt.close()


def create_report(summary, use_summary, policy, hold):
    metrics = summary.set_index("metric")["value"]
    policy_top = policy.head(5).copy()
    use_top = use_summary.head(8).copy()

    source_rows = [
        "| 데이터 | 우선 출처 | 확보 방법 | 필요 파일 |",
        "|---|---|---|---|",
    ]
    for row in ENERGY_SOURCE_GUIDE:
        source_rows.append(
            f"| {row['data']} | [{row['source']}]({row['url']}) | {row['how_to_find']} | {row['needed_files']} |"
        )

    lines = [
        "# 서울시 공공건축물 에너지 효율 분석 1차 보고서",
        "",
        "## 1. 분석 목적",
        "",
        "본 분석은 서울시 소재 공공건축물의 에너지 사용 현황을 동일 조건의 시설끼리 비교하여, 제한된 예산과 인력으로 우선 점검할 대상을 선별하기 위해 수행했다. 단순 사용량 순위가 아니라 건물 규모, 노후도, 용도 등 물리적 조건을 고려한 상대 효율 관점에서 비효율 후보를 도출하는 것이 목적이다.",
        "",
        "## 2. 분석 목표",
        "",
        "1. 확정 공공건축물 목록을 기준으로 분석 대상을 구성한다.",
        "2. EUI를 군집 변수에서 제외하고, 건물 특성 기반 군집을 만든다.",
        "3. 군집 이후 EUI와 DEA 효율점수로 우선 점검 후보를 도출한다.",
        "4. 매칭이 불확실한 건물은 보수적으로 제외하고 별도 보류표로 관리한다.",
        "5. 2025년 전체 연간 전기/가스 실측 자료를 활용해 기존 연환산 추정값을 대체한다.",
        "",
        "## 3. 분석 자료와 2025년 데이터 확보 출처",
        "",
        *source_rows,
        "",
        "현재 분석에는 2025년 1-12월 자치구별 건물에너지 전기/가스 자료를 적용했다. 가스 사용량은 m3 또는 Nm3 기준으로 추정하고 0.00094 toe/unit 환산계수를 적용했으며, 전기는 0.000086 toe/kWh로 환산했다. 이에 따라 정책 우선순위 산정의 대표 EUI는 전기 단독 EUI가 아니라 총에너지 EUI(toe/m2)를 사용했다.",
        "",
        "```text",
        "data/raw/reference_inputs/건물에너지_전기_2025_11110_종로구.csv",
        "data/raw/reference_inputs/건물에너지_가스_2025_11110_종로구.csv",
        "...",
        "data/raw/reference_inputs/건물에너지_전기_2025_11740_강동구.csv",
        "data/raw/reference_inputs/건물에너지_가스_2025_11740_강동구.csv",
        "```",
        "",
        "## 4. 분석 범위",
        "",
        f"- 확정 공공건축물 참조 기준 행 수: {fmt_int(metrics.get('confirmed_public_reference_rows'))}건",
        f"- 건축물대장 exact key 매칭 참조 행: {fmt_int(metrics.get('matched_public_reference_rows'))}건",
        f"- 건축물대장 exact key 매칭 필지: {fmt_int(metrics.get('matched_parcel_rows'))}건",
        f"- 에너지 사용량 결합 분석 행: {fmt_int(metrics.get('energy_analysis_rows'))}건",
        f"- 매칭 보류: {fmt_int(metrics.get('matching_hold_rows'))}건",
        f"- 참조 행 기준 매칭률: {fmt_float(metrics.get('reference_matching_rate_pct'))}%",
        f"- 매칭 필지 대비 에너지 결합률: {fmt_float(metrics.get('energy_join_rate_vs_matched_pct'))}%",
        "",
        "매칭 후보 검토표의 후보는 보수적으로 승인하지 않았다. 보류 건은 별도 표로 관리하고, 이번 1차 분석은 현재 확실히 매칭된 건만 대상으로 수행했다.",
        "",
        "## 5. 분석 과정",
        "",
        "1. 국토안전관리원 공공건축물 에너지 소비량 원자료에서 서울 소재 공공건축물 참조 목록을 구성했다.",
        "2. 주소와 지번코드를 정규화하고, 건축물대장 표제부와 exact key로 매칭했다.",
        "3. 후보 매칭표는 승인하지 않고, 불확실한 162건은 보류표로 분리했다.",
        "4. 자치구별 건물에너지 전기/가스 파일을 월별 long format으로 통합했다.",
        "5. 전기 사용량, 가스 사용량, TOE, EUI를 산출하고 건물 특성 데이터와 결합했다.",
        "6. EUI를 제외한 건물 특성으로 K-means 군집을 만들고, 동일 군집 안에서 DEA 효율점수와 EUI를 비교했다.",
        "7. 저효율 후보와 벤치마킹 후보를 매칭해 정책 제안표를 생성했다.",
        "",
        "## 6. 분석 원칙과 한계",
        "",
        "- EUI는 군집 형성 변수로 사용하지 않고, 군집 이후 평가 지표로만 사용했다.",
        "- 현재 전기/가스 원자료는 2025년 1-12월 실측값을 사용한다. 다만 일부 시설은 12개월 미만이거나 계량경계/면적 불일치 가능성이 있어 품질 플래그를 함께 확인해야 한다.",
        "- 가스 사용량 단위는 m3 또는 Nm3로 추정해 TOE로 환산했다. 최종 제출 전에는 원천 API 정의서에서 가스 단위를 확인해야 한다.",
        "- 결과는 확정적인 비효율 판정이 아니라 현장 점검 우선순위 후보로 해석한다.",
        "- 매칭 보류 사유: " + HOLD_REASON,
        "",
        "## 7. 분석 결과 요약",
        "",
        f"- 총에너지 EUI 중앙값: {fmt_float(metrics.get('median_total_eui_toe_m2'), 5)} toe/m2",
        f"- DEA 점수 중앙값: {fmt_float(metrics.get('median_dea_score'), 3)}",
        f"- 정책 우선순위 표 행 수: {fmt_int(metrics.get('policy_priority_rows'))}건",
        "",
        "### 7.1 용도별 분석 현황",
        "",
        "| 용도 | 분석건수 | 총에너지 EUI 중앙값(toe/m2) | DEA 중앙값 |",
        "|---|---:|---:|---:|",
    ]
    for _, row in use_top.iterrows():
        lines.append(
            f"| {row['use_type']} | {fmt_int(row['rows'])} | {fmt_float(row['median_eui'], 5)} | {fmt_float(row['median_dea'], 3)} |"
        )

    lines += [
        "",
        "![용도별 분석건수](../figures/reference_use_distribution.png)",
        "",
        "### 7.2 군집 및 효율 분포",
        "",
        "![군집 분포](../figures/cluster_distribution.png)",
        "",
        "![군집별 EUI 분포](../figures/cluster_eui_boxplot.png)",
        "",
        "![EUI와 DEA 점수](../figures/eui_dea_priority_scatter.png)",
        "",
        "### 7.3 정책 우선 점검 후보 TOP 5",
        "",
        "| 순위 | 시설 | 용도 | 군집 | 현재 EUI(toe/m2) | DEA | 예상 절감량(toe) |",
        "|---:|---|---|---:|---:|---:|---:|",
    ]
    for _, row in policy_top.iterrows():
        lines.append(
            "| {rank} | {facility} | {use} | {cluster} | {eui} | {dea} | {saving} |".format(
                rank=fmt_int(row.get("개선순위")),
                facility=str(row.get("저효율 시설", "")),
                use=str(row.get("용도", "")),
                cluster=fmt_int(row.get("군집")),
                eui=fmt_float(row.get("현재 EUI(총에너지 toe/㎡)"), 5),
                dea=fmt_float(row.get("DEA 점수"), 3),
                saving=fmt_float(row.get("예상 절감량(toe)"), 2),
            )
        )

    lines += [
        "",
        "![정책 후보 예상절감량 TOP10](../figures/policy_saving_top10.png)",
        "",
        "## 8. 결론",
        "",
        "이번 1차 분석은 공공건축물 확정 목록을 기준으로 민간 건축물이 섞일 가능성을 줄이고, exact key로 안전하게 매칭된 건물만을 사용해 우선 점검 후보를 도출했다. 분석 결과는 일부 시설을 곧바로 비효율로 확정하는 목록이 아니라, 현장 계량 경계와 운영 상태를 먼저 확인해야 할 후보군이다.",
        "",
        "정책적으로는 총에너지 EUI가 높고 DEA 점수가 낮은 시설을 우선 점검하되, 최종 판단 전에는 실제 운영시간, 복합용도 여부, 공사 또는 부분사용 여부, 계량기 범위와 건축물대장 면적 일치 여부를 확인해야 한다. 특히 월드컵경기장, 일부 역사, 일부 청사처럼 면적 또는 계량경계 불일치가 의심되는 시설은 정책 후보로 해석하기 전에 원자료 검증이 필요하다.",
        "",
        "## 9. 산출물 목록",
        "",
        "- 군집 분포: `outputs/figures/cluster_distribution.png`",
        "- 군집별 EUI 박스플롯: `outputs/figures/cluster_eui_boxplot.png`",
        "- 연면적-전력사용량 산점도: `outputs/figures/area_energy_scatter.png`",
        "- EUI-DEA 우선순위 산점도: `outputs/figures/eui_dea_priority_scatter.png`",
        "- 용도별 분석건수: `outputs/figures/reference_use_distribution.png`",
        "- 정책 후보 예상절감량 TOP10: `outputs/figures/policy_saving_top10.png`",
        "- 매칭 보류표: `outputs/tables/public_reference_matching_hold.csv`",
        "- 정책 제안표: `outputs/tables/policy_recommendation_table.csv`",
        "",
        "## 10. 다음 보완",
        "",
        "- 2025년 전기/가스 실측값 기반 결과에서 고EUI/저EUI 품질 플래그를 검토하고, 면적 또는 계량경계 불일치 의심 시설을 보정한다.",
        "- 매칭 보류 건은 동일 건축물 여부와 주용도를 확인할 수 있는 경우에만 재반영한다.",
        "- 시설유형, 이용강도, 냉난방면적, 층수 변수를 추가해 2차 조건군집을 검토한다.",
    ]

    report_path = REPORT_DIR / "first_report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"report saved: {report_path}")


parcel = read_csv_required(PROCESSED_DIR / "parcel_final.csv", encoding="utf-8-sig")
analysis = read_csv_required(PROCESSED_DIR / "analysis_dea.csv", encoding="utf-8-sig")
policy = read_csv_required(TABLE_DIR / "policy_recommendation_table.csv", encoding="utf-8-sig")

require_columns(parcel, ["sigunguCd", "bjdongCd", "bun", "ji"], "parcel_final.csv")
require_columns(analysis, ["EUI_total_TOE_m2", "DEA_score", "총에너지_TOE"], "analysis_dea.csv")
require_columns(policy, ["개선순위", "저효율 시설", "예상 절감량(toe)"], "policy_recommendation_table.csv")

hold = create_hold_table()
summary, use_summary = create_summary_tables(parcel, analysis, policy, hold)
create_figures(analysis, policy, use_summary)
create_report(summary, use_summary, policy, hold)

print(f"matched parcels: {len(parcel)}")
print(f"analysis rows: {len(analysis)}")
print(f"hold rows: {len(hold)}")
