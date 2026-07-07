# 한국에너지공단 에너지사용 및 온실가스배출량 통계 마이크로데이터 API 검토

## 검토 자료

- `OpenAPI활용가이드(에너지사용 및 온실가스배출량 통계-마이크로데이터)_1.3.hwp`
- `KEA-NKOD-OD-322-01-코드정의서.hwp`

## 서비스 개요

| 항목 | 내용 |
|---|---|
| 서비스 ID | `GHG_LIST_04` |
| 서비스명 | 에너지사용 및 온실가스배출량-마이크로데이터 |
| 서비스 URL | `http://apis.data.go.kr/B553530/GHG_LIST_04` |
| 인증 | 공공데이터포털 서비스키 |
| 제공 형식 | XML, JSON |
| 갱신주기 | 연 1회 |

## 상세 기능

| 번호 | 상세기능명 | 엔드포인트 | 주요 활용 |
|---:|---|---|---|
| 1 | 에너지/온실가스 조사대상 업체 현황 마이크로데이터 | `GHG_LIST_04_01_20220831_VIEW01` | 조사대상 사업장 표본 확인 |
| 2 | 업종별 에너지 소비량 마이크로데이터 | `GHG_LIST_04_02_20220831_VIEW01` | 업종/지역/에너지원별 TOE 소비량 참고 |
| 3 | 업종별 CO2 배출량 현황 마이크로데이터 | `GHG_LIST_04_03_20220831_VIEW01` | CO2, CH4, N2O, GHG 배출량 참고 |
| 4 | 온실가스 배출량 환산계수 | `GHG_LIST_04_04_20220831_VIEW01` | 에너지원별 배출계수 확인 |
| 5 | 분석보고서 결과분석 통계 | `GHG_LIST_04_05_20220831_VIEW01` | 업종별/지역별/용도별/설비별 집계 참고 |

## 주요 요청 파라미터

공통:

```text
ServiceKey
pageNo
numOfRows
apiType
```

주요 검색 조건:

```text
q1 = 대상 연도
q2 = 광역 지역 코드 또는 광역지역명
q3 = 사업장 종사자 규모 코드/명
q4 = 표준산업분류 코드
q5 = 에너지원구분명
q6 = 에너지원명
```

코드정의서 기준 서울 광역지역코드:

```text
A001 / 서울 / 1 / 서울특별시
```

에너지원 구분 코드:

```text
A011 / 가스류 / C
A011 / 전력 / E
```

주요 에너지원 코드:

```text
A012 / 천연가스(LNG) / C3
A012 / 도시가스(LNG) / C4
A012 / 도시가스(LPG) / C5
A012 / 전력 / E1
```

## 응답 항목 중 유용한 필드

에너지 소비량:

```text
TRGT_YEAR
WRKPLC_FANM
WIDM_LOCL_NM
WRKPLC_WRKR_VOL_NM
KSIC_CD
KSIC_NM
ENGSRC_DVSN_NM
ENGSRC_NM
ENGY_CNSM_QNTY_NIDVAL
total_energy
avg_energy
stddev_energy
```

온실가스 배출량:

```text
TRGT_YEAR
WRKPLC_FANM
WIDM_LOCL_NM
KSIC_CD
KSIC_NM
ENGSRC_DVSN_NM
ENGSRC_NM
CO2_EMSN_QNTY_NIDVAL
CH4_EMSN_QNTY_NIDVAL
N2O_EMSN_QNTY_NIDVAL
GHG_EMSN_QNTY_NIDVAL
CO2_EMSN_QNTY_YN
CH4_EMSN_QNTY_YN
N2O_EMSN_QNTY_YN
GHG_EMSN_QNTY_YN
total_co2
total_ch4
total_n2o
total_ghg
```

환산계수:

```text
TRGT_YEAR
ENGSRC_CD
CRTR_UNIT_CD
CONV_CFCNT_TOT_PRYX_QNTY
CONV_CFCNT_NCV_QNTY
CONV_CO2_CFCNT
CONV_CH4_CFCNT
CONV_N20_CFCNT
```

## 프로젝트 활용 판단

이 API는 현재 공공건축물 분석의 주 분석 데이터인 `건물별/필지별 월별 전기·가스 사용량`을 직접 대체하기는 어렵다.

이유:

- 응답 필드에 `sigunguCd`, `bjdongCd`, `bun`, `ji` 같은 건축물대장 지번키가 없다.
- 사업장명은 `WRKPLC_FANM` 사업장가명 형태로 제공된다.
- 지역 단위는 서울특별시 등 광역지역 수준이며, 자치구/법정동/필지 단위 매칭에는 부족하다.
- 업종별 마이크로데이터 성격이 강해 공공기관 건물별 EUI 산정과 1:1 결합하기 어렵다.

권장 활용:

1. 2025년 건물별 전기/가스 사용량은 기존 건물에너지 데이터 또는 `BldEngyHubService` 계열을 우선 사용한다.
2. 한국에너지공단 마이크로데이터는 보조 분석으로 사용한다.
3. 보고서에서는 다음 목적으로 활용한다.
   - 서울 지역 업종별 에너지 소비량/온실가스 배출량 배경지표
   - 전력/도시가스 배출계수 확인
   - 공공건축물 효율 분석 결과를 탄소배출 저감 관점으로 해석하는 보조 근거

## 후속 작업

- API 승인 후 샘플 호출로 실제 `apiType=JSON` 응답 구조를 확인한다.
- `q1=2025`, `q2=서울` 또는 `q2=1`, `q5=전력/가스류`, `q6=전력/도시가스(LNG)` 조건으로 수집 가능성을 테스트한다.
- 수집 결과는 `data/processed/kea_microdata_*` 형태로 별도 저장하고, 공공건축물 분석 원자료와 직접 병합하지 않는다.
