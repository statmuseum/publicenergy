
# 서울시 공공시설 에너지 효율 분석 프로젝트 WORKFLOW

## 0. 프로젝트 목표

본 프로젝트는 **고유가 시대 공공시설 에너지 비용 절감**을 목표로, 서울시 공공시설을 대상으로 다음 결과물을 산출한다.

1. **군집분석 결과**
   - 건물 특성 기반 유형별 그룹 정의
   - 군집 변수: 연면적, 건물연식, 용도, 건물동수, 선택적으로 상주인구
   - 중요: `EUI`는 군집 형성 변수로 사용하지 않는다.

2. **DEA 효율점수**
   - 시설별 0~1 효율 점수 산정
   - 동일 군집 내 상대 효율 비교

3. **저효율 시설 목록**
   - 개선 우선순위 도출
   - DEA 점수 하위 + EUI 상위 시설 중심

4. **정책 제안표**
   - 저효율 시설 ↔ 유사 고효율 시설 매칭
   - 예상 절감량
   - 개선 권고사항

---

## 1. 핵심 분석 논리

### 잘못된 방식

```text
연면적 + 건물연식 + 용도 + EUI → 군집 생성
```

이 방식은 EUI가 군집 형성에 직접 들어가므로, 이후 군집별 EUI 차이를 해석할 때 순환논리가 발생할 수 있다.

### 본 프로젝트의 방식

```text
건물 고유 특성만으로 군집 생성
→ 군집별 EUI 비교
→ 동일 조건 내 저효율 시설 도출
→ DEA 효율점수 산정
→ 벤치마킹 및 정책 제안
```

즉,

```text
군집 변수 = 건물 특성
평가 변수 = EUI, DEA_score, 절감가능량
```

---

## 2. 폴더 구조

```text
seoul_public_energy_codex_project/
├── WORKFLOW.md
├── README.md
├── requirements.txt
├── config/
│   └── .env.example
├── data/
│   ├── raw/
│   │   ├── building_register_title.csv
│   │   └── lawd_code.csv
│   └── processed/
├── src/
│   ├── 01_build_parcel_list.py
│   ├── 02_collect_energy_api.py
│   ├── 03_preprocess_energy.py
│   ├── 04_cluster_buildings.py
│   ├── 05_dea_efficiency.py
│   ├── 06_policy_outputs.py
│   └── utils.py
├── notebooks/
├── outputs/
│   ├── tables/
│   └── figures/
└── docs/
    └── analysis_plan.md
```

---

## 3. 입력 데이터

### 3.1 건축물대장 표제부

파일 위치:

```text
data/raw/building_register_title.csv
```

주요 컬럼:

```text
대지위치
시군구코드명
법정동코드명
주지번
부지번
연면적
주용도코드명
사용승인일자
허가일자
```

### 3.2 법정동코드

파일 위치:

```text
data/raw/lawd_code.csv
```

주요 컬럼 예시:

```text
법정동코드
법정동명
폐지여부
```

### 3.3 공공데이터포털 인증키

파일 위치:

```text
config/.env
```

내용:

```text
SERVICE_KEY=공공데이터포털_인증키
```

---

## 4. 실행 순서

## STEP 1. 건축물대장 기반 분석 대상 생성

스크립트:

```bash
python src/01_build_parcel_list.py
```

작업 내용:

1. `building_register_title.csv` 읽기
2. 서울시 건물만 필터링
3. 공공시설 후보 용도 필터링
   - 업무시설
   - 교육연구시설
   - 노유자시설
   - 문화및집회시설
   - 운동시설
   - 의료시설
   - 공공용시설
4. 연면적 3,000㎡ 이상 필터링
5. 법정동코드 매핑
6. `sigunguCd`, `bjdongCd`, `bun`, `ji` 생성
7. 지번 단위로 집계
   - 연면적: 합계
   - 건물연식: 연면적 가중 평균
   - 용도: 연면적 기준 대표 용도
   - 건물동수: 해당 지번 내 건물 수

출력:

```text
data/processed/parcel_final.csv
```

---

## STEP 2. 건물 특성 기반 군집분석

스크립트:

```bash
python src/04_cluster_buildings.py
```

군집 변수:

```text
연면적
건물연식
건물동수
mainUse 원핫 인코딩
선택: 상주인구
```

중요:

```text
EUI는 군집 변수에서 제외한다.
```

최적 K 선정:

1. Elbow Method
2. Silhouette Score

출력:

```text
data/processed/clustered_buildings.csv
outputs/figures/elbow_method.png
outputs/figures/silhouette_score.png
outputs/tables/cluster_profile.csv
```

군집 해석 예시:

```text
Cluster 0: 소형·노후·업무시설 중심
Cluster 1: 중형·혼합용도
Cluster 2: 대형·상대적으로 신축
```

---

## STEP 3. 에너지 API 수집

스크립트:

```bash
python src/02_collect_energy_api.py
```

API 서비스:

```text
BASE_URL = https://apis.data.go.kr/1613000/BldEngyHubService
전기: getBeElctyUsgInfo
가스: getBeGasUsgInfo
```

요청 필수 파라미터:

```text
serviceKey
sigunguCd
bjdongCd
bun
ji
useYm
numOfRows
pageNo
_type=json
```

주의:

```text
1회 요청 numOfRows 최대 100
전체 수집 전 군집별 표본으로 테스트
```

권장 단계:

```text
1차: 군집별 30개 샘플
2차: 군집별 100개 확대
3차: 전체 수집
```

출력:

```text
data/processed/building_energy_raw.csv
data/processed/building_energy_failed.csv
```

---

## STEP 4. 에너지 전처리 및 EUI 계산

스크립트:

```bash
python src/03_preprocess_energy.py
```

처리 내용:

1. Long format 데이터 정리
2. 월별 + 건물별 + 에너지종류별 합계
3. Pivot 처리
   - 전기
   - 가스
4. TOE 변환
5. 연간 합계 생성
6. 건물 특성 데이터와 병합
7. EUI 계산

전기 TOE 변환:

```text
전기_TOE = 전기사용량_kWh × 0.000086
```

가스 TOE 변환:

```text
가스_TOE = 가스사용량 × 0.00094
```

EUI:

```text
EUI_elec_kWh_m2 = 연간전기사용량_kWh / 연면적
EUI_total_TOE_m2 = 총에너지_TOE / 연면적
```

출력:

```text
data/processed/analysis_dataset.csv
```

---

## STEP 5. DEA 효율 분석

스크립트:

```bash
python src/05_dea_efficiency.py
```

DEA 방식:

```text
입력지향 VRS DEA
동일 군집 내 상대 효율 평가
```

Input:

```text
annual_electric_kWh
```

Output:

```text
연면적
선택 가능: 상주인구, 운영시간, 이용인원
```

결과:

```text
DEA_score: 0~1
1에 가까울수록 효율적
```

출력:

```text
data/processed/analysis_dea.csv
```

---

## STEP 6. 저효율 건물 도출

스크립트:

```bash
python src/06_policy_outputs.py
```

저효율 기준:

```text
DEA_score 하위
EUI 상위
동일 군집 내 EUI 초과율 상위
절감가능_kWh 상위
```

도출 항목:

```text
시설명 또는 대지위치
군집번호
연면적
건물연식
용도
EUI
DEA_score
절감가능_kWh
개선 우선순위
```

출력:

```text
outputs/tables/low_efficiency_top10.csv
```

---

## STEP 7. 고효율 건물 매칭

동일 군집 내에서 저효율 시설과 가장 유사한 고효율 시설을 매칭한다.

매칭 기준:

```text
동일 cluster
DEA_score 상위
EUI 하위
연면적 차이 최소
건물연식 차이 최소
```

출력:

```text
outputs/tables/benchmark_matching_table.csv
```

예시:

```text
저효율 시설 A → 벤치마킹 시설 B
예상 절감량: 15,000 kWh
개선 권고: 냉난방 스케줄 조정, 조명 LED 전환, 설비 점검
```

---

## STEP 8. 절감 가능량 계산

동일 군집 내 고효율 기준 EUI 또는 최저 EUI를 활용한다.

```text
절감가능_kWh = (현재 EUI - 벤치마킹 EUI) × 연면적
```

예상 절감률:

```text
예상절감률 = 절감가능_kWh / 현재 연간전기사용량
```

---

## STEP 9. 정책 제안표 생성

정책 제안표 컬럼:

```text
개선순위
저효율 시설
군집
용도
연면적
건물연식
현재 EUI
DEA 점수
벤치마킹 시설
벤치마킹 EUI
예상 절감량
예상 절감률
개선 권고사항
```

출력:

```text
outputs/tables/policy_recommendation_table.csv
```

---

## 10. 시각화 계획

| 시각화 | 내용 | 목적 |
|---|---|---|
| 지도 시각화 | 시설 위치별 효율점수 색상 표시 | 공간적 비효율 패턴 확인 |
| 군집 분포도 | K-means 군집별 건물 분포 | 건물 유형 시각화 |
| 박스플롯 | 군집별 EUI 차이 비교 | 군집 간 효율 차이 확인 |
| 산점도 | 연면적-에너지사용량 관계 | 규모 대비 사용량 분석 |
| 히트맵 | 변수 간 상관관계 | 영향 요인 탐색 |
| 순위표 | 저효율 시설 TOP 10 | 개선 우선순위 제시 |
| 벤치마킹 매칭표 | 저효율 시설 ↔ 유사 고효율 시설 | 실행 가능한 개선안 제시 |

---

## 11. 팀원별 역할

| 팀원 | 역할 | 세부 업무 | 산출물 |
|---|---|---|---|
| 팀원 1 | 데이터 구축 | 건축물대장, 법정동코드, 에너지 API 수집 | parcel_final.csv, building_energy_raw.csv |
| 팀원 2 | 분석 모델링 | 군집분석, K 최적화, DEA 효율 분석 | clustered_buildings.csv, analysis_dea.csv |
| 팀원 3 | 정책·시각화 | 지도, 그래프, 저효율 TOP10, 정책 제안 | policy_table.csv, 보고서, 발표자료 |

---

## 12. 최종 결과물

```text
1. 군집분석 결과
   - 건물 유형별 그룹

2. DEA 효율점수
   - 시설별 0~1 효율 점수

3. 저효율 시설 목록
   - 개선 우선순위

4. 정책 제안표
   - 벤치마킹 대상
   - 예상 절감량
   - 개선 권고사항
```

---

## 13. 보고서 핵심 문장

```text
본 분석에서는 EUI를 군집 형성 변수로 사용하지 않고,
연면적, 건물연식, 용도 등 건물 고유 특성만으로 군집을 구성하였다.

이후 각 군집 내에서 EUI와 DEA 효율점수를 비교함으로써,
동일 조건의 건물 중 상대적으로 비효율적으로 운영되는 시설을 도출하였다.

이를 통해 단순히 에너지 사용량이 많은 건물이 아니라,
유사 조건 대비 에너지 효율이 낮은 시설을 개선 대상으로 선정하였다.
```

---

## 14. 진행 로그 및 오류 기록

### 2026-05-28 데이터 투입 후 점검

- 추가 파일 확인:
  - `data/raw/building_register_title .csv`
  - `data/raw/lawd_code .csv`
  - `notebooks/Untitled12.ipynb`
- 특이사항:
  - 원천 CSV 2개는 확장자 앞에 공백이 포함되어 있다.
  - 기존 스크립트는 `building_register_title.csv`, `lawd_code.csv`처럼 공백 없는 파일명을 기대하므로 경로 보완이 필요하다.
  - `building_register_title .csv`는 `cp949` 인코딩으로 읽힌다.
  - `lawd_code .csv`는 `utf-8-sig` 인코딩으로 읽힌다.
  - `lawd_code .csv`에는 `법정동명` 컬럼이 없고, `시도명`, `시군구명`, `읍면동명`, `리명` 컬럼을 조합해야 한다.
- 발생 오류:
  - 시스템 기본 `python3` 환경에서 `pandas`가 없어 데이터 점검 명령이 `ModuleNotFoundError: No module named 'pandas'`로 실패했다.
  - 해결: Codex 번들 Python(`/Users/ryujihyeon/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3`)을 사용하여 데이터 구조를 확인했다.
- 반영 예정:
  - 원천 파일명 공백 유무를 모두 허용하도록 입력 파일 탐색 로직 추가.
  - 법정동코드 파일의 두 가지 구조(`법정동명` 단일 컬럼 / 행정구역 분리 컬럼)를 모두 지원.

### 2026-05-28 STEP 1 실행 결과

- 실행 명령:
  - `/Users/ryujihyeon/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 src/01_build_parcel_list.py`
- 결과:
  - `data/processed/parcel_final.csv` 생성 완료
  - 행/열: `6886 x 11`
  - 대표 용도 분포:
    - 업무시설: 4254
    - 교육연구시설: 1840
    - 의료시설: 326
    - 문화및집회시설: 185
    - 노유자시설: 172
    - 운동시설: 106
    - 공공용시설: 3
  - 결측: 주요 분석 컬럼 기준 0건
  - 연면적 범위: 최소 3,106.89㎡, 중앙값 14,878.32㎡, 최대 2,943,690㎡
  - 건물연식 범위: 최소 0년, 중앙값 23년, 최대 97년
- 발생 경고:
  - `DataFrameGroupBy.apply operated on the grouping columns` DeprecationWarning 발생.
  - 처리: 그룹 키를 제외한 요약 컬럼에만 `apply`를 수행하도록 `src/01_build_parcel_list.py` 수정.

### 2026-05-28 STEP 2 실행 오류

- 실행 명령:
  - `/Users/ryujihyeon/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 src/04_cluster_buildings.py`
- 발생 오류:
  - `ModuleNotFoundError: No module named 'matplotlib'`
- 원인:
  - 현재 실행 Python 환경에 `requirements.txt`의 시각화/분석 패키지가 모두 설치되어 있지 않다.
- 조치 계획:
  - 프로젝트 로컬 가상환경을 만들고 `requirements.txt`를 설치한 뒤 군집분석을 재실행한다.

### 2026-05-28 분석 환경 구성

- 실행 명령:
  - `python3 -m venv .venv`
  - `.venv/bin/python -m pip install -r requirements.txt`
- 발생 오류:
  - 최초 설치 시 네트워크 제한으로 `Failed to establish a new connection` 및 `No matching distribution found for pandas` 오류 발생.
- 해결:
  - 네트워크 접근 승인을 받은 뒤 동일 명령을 재실행하여 설치 완료.
- 설치된 주요 패키지:
  - `pandas 2.3.3`
  - `numpy 2.0.2`
  - `scikit-learn 1.6.1`
  - `scipy 1.13.1`
  - `matplotlib 3.9.4`
  - `seaborn 0.13.2`
  - `folium 0.20.0`

### 2026-05-28 STEP 2 재실행 및 군집분석 결과

- 추가 발생 오류:
  - `matplotlib`이 GUI 백엔드를 만들며 `Fatal Python error: Aborted`로 종료됐다.
  - `faulthandler`로 확인한 종료 위치: `matplotlib.pyplot.figure`
  - 처리: `src/04_cluster_buildings.py`, `src/06_policy_outputs.py`에서 `matplotlib.use("Agg")`를 설정하여 파일 저장용 백엔드로 고정.
- 추가 환경 조치:
  - `numpy 2.0.2` 설치 상태에서 `scikit-learn` 내부 수치 경고가 반복되어 `numpy 1.26.4`로 낮춤.
  - 이후 군집분석 정상 실행.
- 실행 명령:
  - `.venv/bin/python src/04_cluster_buildings.py`
- 결과:
  - 최적 K: `8`
  - `data/processed/clustered_buildings.csv` 생성 완료
  - `outputs/figures/elbow_method.png` 생성 완료
  - `outputs/figures/silhouette_score.png` 생성 완료
  - `outputs/figures/cluster_distribution.png` 생성 완료
  - `outputs/tables/cluster_profile.csv` 생성 완료
  - `outputs/tables/cluster_use_profile.csv` 생성 완료
- 군집 크기:
  - Cluster 0: 4253건, 업무시설 중심
  - Cluster 1: 326건, 의료시설 중심
  - Cluster 2: 1833건, 교육연구시설 중심
  - Cluster 3: 172건, 노유자시설 중심
  - Cluster 4: 185건, 문화및집회시설 중심
  - Cluster 5: 106건, 운동시설 중심
  - Cluster 6: 8건, 초대형 교육연구시설/업무시설
  - Cluster 7: 3건, 공공용시설
- 해석 메모:
  - EUI는 군집 변수에 포함하지 않았다.
  - 군집이 주로 `mainUse`에 따라 분리되었다. 이는 용도 원핫 변수의 구분력이 크기 때문이며, 순환논리 문제는 아니다.
  - Cluster 6, 7은 표본 수가 매우 작으므로 DEA 및 정책 제안 단계에서 해석 주의가 필요하다.
  - Silhouette Score는 K=8에서 가장 높다.
  - Elbow 그래프는 K=8 이후 기울기가 완만해져 K=8 선택을 뒷받침한다.
  - PCA 기반 군집 분포도에서 Cluster 6은 초대형 시설 특성 때문에 다른 군집과 뚜렷하게 떨어져 있다.

### 2026-05-28 STEP 3 준비 상태

- 확인 사항:
  - `config/.env`가 없고 `config/.env.example`만 존재한다.
  - `notebooks/Untitled12.ipynb` 안에는 공공데이터포털 인증키가 코드에 직접 입력되어 있다.
- 보안 메모:
  - 인증키는 노트북 코드에 직접 남기는 대신 `config/.env`의 `SERVICE_KEY`로 관리하는 것이 안전하다.
  - 분석 스크립트는 `.env`에서 인증키를 읽도록 유지한다.
- 다음 작업:
  - `config/.env`에 `SERVICE_KEY`, `START_YM`, `END_YM`, `SAMPLE_PER_CLUSTER`를 설정한 뒤 에너지 API 수집을 진행한다.
  - 권장 시작값: `SAMPLE_PER_CLUSTER=2` 또는 `5`로 군집별 소표본 API 테스트 후 확대.

### 2026-05-28 노트북 점검 메모

- `notebooks/Untitled12.ipynb`는 Colab 경로(`/content/drive/...`) 기반 탐색 노트북이다.
- 노트북의 분석 방향은 현재 `src` 파이프라인과 동일하다.
  - 건축물대장 필터링
  - 법정동코드 매핑
  - 지번 단위 집계
  - 건물 특성 기반 군집분석
- 노트북 내 주의점:
  - `SERVICE_KEY`가 코드 셀에 직접 노출되어 있다. 이후에는 `.env` 사용을 권장한다.
  - `parcel_base`를 생성하는 셀이 보이지 않아, 노트북만 순차 실행하면 `NameError: name 'parcel_base' is not defined`가 발생할 가능성이 있다.
  - 현재 유지보수 기준은 노트북보다 `src` 스크립트로 둔다.
- 코드 반영:
  - `requirements.txt`의 `numpy`를 `numpy<2`로 고정했다.

### 2026-05-28 SERVICE_KEY 재확인

- 사용자 요청:
  - 에너지 API 수집을 위한 `SERVICE_KEY`를 넣었다고 전달.
- 확인 결과:
  - `config/.env` 파일은 없음.
  - 실제 키는 `config/.env.example`에 입력된 상태로 확인됨.
- 보안 메모:
  - `.env.example`은 공유 가능한 예시 파일 용도이므로 실제 인증키는 `config/.env`에 두는 것이 안전하다.
  - 키 값은 로그와 출력에 노출하지 않는다.
- 코드 반영:
  - `src/02_collect_energy_api.py`가 `config/.env`를 우선 읽고, 없으면 `config/.env.example`을 fallback으로 읽도록 수정.

### 2026-05-28 STEP 3 에너지 API 소표본 수집

- 실행 1:
  - `SAMPLE_PER_CLUSTER=2 .venv/bin/python src/02_collect_energy_api.py`
- 결과:
  - `data/processed/building_energy_raw.csv`: 308행, 15열
  - `data/processed/building_energy_failed.csv`: 실패 0건
  - 전기 164건, 가스 144건
- 발생 경고:
  - `urllib3`의 `NotOpenSSLWarning`: 현재 Python SSL 모듈이 LibreSSL 기반이라는 경고. API 수집은 성공했다.
  - `DataFrameGroupBy.apply` FutureWarning: 군집별 표본 추출 코드에서 발생.
  - 실패 파일이 0행 0열로 저장되어 점검 시 `pandas.errors.EmptyDataError: No columns to parse from file` 발생.
- 처리:
  - `src/02_collect_energy_api.py`에 실패 파일 기본 컬럼을 지정해, 실패 0건이어도 헤더가 저장되도록 수정.
  - 월별 수집 로그에 `flush=True` 적용.
  - `REQUEST_TIMEOUT_SEC` 환경변수를 추가해 느린 요청을 제어할 수 있게 수정.

### 2026-05-28 STEP 3 표본 확대 수집

- 실행 2:
  - `SAMPLE_PER_CLUSTER=5 REQUEST_TIMEOUT_SEC=10 .venv/bin/python src/02_collect_energy_api.py`
- 결과:
  - `data/processed/building_energy_raw.csv`: 719행, 15열
  - `data/processed/building_energy_failed.csv`: 0행, 8열
  - 전기 392건, 가스 327건
  - 기간: 202301-202312, 12개월
  - 에너지 사용량이 확인된 지번: 32개
- 해석 메모:
  - 현재 결과는 전체 6886개 시설 중 군집별 표본 수집 결과이다.
  - 정책표와 DEA 결과는 “소표본 분석 결과”로 해석해야 하며, 최종 분석에는 표본 확대 또는 전체 수집이 필요하다.

### 2026-05-28 STEP 4 EUI 계산

- 실행 명령:
  - `.venv/bin/python src/03_preprocess_energy.py`
- 결과:
  - `data/processed/analysis_dataset.csv` 생성 완료
  - 행/열: `32 x 19`
  - EUI 계산 컬럼:
    - `EUI_elec_kWh_m2`
    - `EUI_total_TOE_m2`
- 전기 EUI 요약:
  - 평균: 약 41.72 kWh/㎡
  - 중앙값: 약 37.80 kWh/㎡
  - 최대: 약 162.54 kWh/㎡
- 주의:
  - 일부 시설은 전기 사용량이 0으로 집계되고 가스만 확인되었다.
  - DEA 입력은 전기 사용량이므로, 전기 사용량 0인 시설은 DEA 점수 산정에서 제외된다.

### 2026-05-28 STEP 5 DEA 분석

- 실행 명령:
  - `.venv/bin/python src/05_dea_efficiency.py`
- 결과:
  - `data/processed/analysis_dea.csv` 생성 완료
  - 행/열: `32 x 20`
- 군집별 DEA 산정 가능 현황:
  - Cluster 0: 5건 중 5건 산정
  - Cluster 1: 5건 중 5건 산정
  - Cluster 2: 4건 중 3건 산정
  - Cluster 3: 3건 중 3건 산정
  - Cluster 4: 5건 중 5건 산정
  - Cluster 5: 5건 중 5건 산정
  - Cluster 6: 3건 중 3건 산정
  - Cluster 7: 2건 중 0건 산정
- 해석 주의:
  - DEA는 동일 군집 내 상대 평가이므로 군집별 표본 수가 작으면 점수가 쉽게 1로 산정될 수 있다.
  - Cluster 7은 표본 수 부족으로 DEA 해석에서 제외 또는 추가 수집이 필요하다.

### 2026-05-28 STEP 6-9 정책 산출물 생성

- 실행 명령:
  - `.venv/bin/python src/06_policy_outputs.py`
- 결과:
  - `outputs/tables/low_efficiency_top10.csv` 생성 완료
  - `outputs/tables/benchmark_matching_table.csv` 생성 완료
  - `outputs/tables/policy_recommendation_table.csv` 생성 완료
  - `outputs/figures/cluster_eui_boxplot.png` 생성 완료
  - `outputs/figures/area_energy_scatter.png` 생성 완료
  - `outputs/figures/correlation_heatmap.png` 생성 완료
- 발생 경고:
  - 최초 실행 시 `correlation_heatmap.png` 저장 과정에서 한글 폰트 글리프 누락 경고 발생.
- 처리:
  - 히트맵 표시용 변수명을 영문 라벨로 변환하여 경고 없이 재생성.
- 저효율 우선순위 TOP 5:
  - 1위: 서울특별시 강남구 역삼동 814-6, 문화및집회시설, 현재 EUI 108.05, DEA 0.402
  - 2위: 서울특별시 서초구 반포동 736-9, 의료시설, 현재 EUI 162.54, DEA 0.374
  - 3위: 서울특별시 중구 장충동2가 200-102, 운동시설, 현재 EUI 85.60, DEA 0.038
  - 4위: 서울특별시 서초구 방배동 489-4, 업무시설, 현재 EUI 64.09, DEA 0.092
  - 5위: 서울특별시 서초구 서초동 1631-1, 교육연구시설, 현재 EUI 40.00, DEA 0.751
- 정책 해석 메모:
  - 소표본 기준 가장 우선 검토 대상은 `DEA_score`가 낮고 동일 군집 내 EUI가 높은 시설이다.
  - 예상 절감량은 동일 군집 내 벤치마킹 시설의 EUI와 비교한 값이다.
  - 전체 시설 대상 최종 정책 제안 전에는 API 수집 표본 확대가 필요하다.
