
# 서울시 공공시설 에너지 효율 분석 프로젝트 WORKFLOW

## 0. 프로젝트 목표

본 프로젝트는 **고유가 시대 공공기관 건축물 에너지 비용 절감**을 목표로, 서울시 소재 확정 공공건축물을 대상으로 다음 결과물을 산출한다.

중요: 건축물대장 표제부의 `주용도코드명`만으로는 공공기관 여부를 판별할 수 없다. 따라서 공공기관 분석은 `기관`, `시설명`, `기관유형` 또는 지번코드가 포함된 확정 공공건축물 목록을 기준으로 수행한다. 용도 기반 필터링 결과는 공공기관 확정 결과가 아니라 후보 목록으로만 해석한다.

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

주의:

```text
건축물대장 표제부에는 기관명, 시설명, 소유자, 관리주체가 없어
공공기관 여부를 확정할 수 없다.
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

### 3.3 확정 공공건축물 목록

파일 위치:

```text
data/raw/public_buildings_reference.csv
```

또는 원천 보관 위치:

```text
data/raw/reference_inputs/국토안전관리원_공공건축물 에너지 소비량_20250331.csv
```

필수 매칭 컬럼 중 하나:

```text
sigunguCd
bjdongCd
bun
ji
```

또는

```text
대지위치
주소
소재지
```

권장 컬럼:

```text
기관
시설명
기관유형
용도
```

참고:

```text
제공 PDF는 국토안전관리원 공공건축물 에너지 소비량 원자료를 기준으로
서울 소재 공공건축물 739건, 회귀분석 사용 689건을 대상으로 한다.
현재 프로젝트도 같은 수준의 확정 공공건축물 목록을 입력으로 받아야 한다.
```

### 3.4 공공데이터포털 인증키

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

1. `public_buildings_reference.csv` 존재 여부 확인
   - 기본값에서는 확정 공공건축물 목록이 없으면 실행 중단
   - 기존 용도 기반 후보 분석만 재현하려면 `REQUIRE_PUBLIC_REFERENCE=0`으로 실행
2. `building_register_title.csv` 읽기
3. 서울시 건물만 필터링
4. 확정 공공건축물 목록이 있으면 지번코드 또는 주소로 매칭
5. 확정 공공건축물 목록이 없고 legacy 모드이면 공공시설 후보 용도 필터링
   - 업무시설
   - 교육연구시설
   - 노유자시설
   - 문화및집회시설
   - 운동시설
   - 의료시설
   - 공공용시설
   - 운수시설
   - 수련시설
6. 연면적 3,000㎡ 이상 필터링
7. 법정동코드 매핑
8. `sigunguCd`, `bjdongCd`, `bun`, `ji` 생성
9. 지번 단위로 집계
   - 연면적: 합계
   - 건물연식: 연면적 가중 평균
   - 용도: 연면적 기준 대표 용도
   - 건물동수: 해당 지번 내 건물 수
   - 기관, 시설명, 기관유형: 확정목록에서 보존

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

### 2026-06-16 공공기관 대상 범위 재검토

- 사용자 지적:
  - 현재 분석 대상에 공공기관이 아닌 건물이 포함된 것으로 보인다.
- PDF 참고:
  - 제공 PDF는 `서울 확정 공공건축물 739건`, 회귀분석 사용 `689건`을 대상으로 한다.
  - 원자료는 `국토안전관리원 공공건축물 에너지 소비량`으로 명시되어 있다.
  - 표에는 `기관`, `시설명`, `기관유형`, `용도`가 포함되어 있다.
- 검토 결과:
  - 현재 프로젝트의 기존 `parcel_final.csv` 6886건은 건축물대장 `주용도코드명` 기반 후보 목록이다.
  - 건축물대장 표제부 컬럼에는 `기관`, `시설명`, `소유자`, `관리주체`가 없다.
  - 따라서 기존 결과는 공공기관 확정 목록이 아니며, 민간 업무시설·의료시설·교육시설 등이 섞일 수 있다.
- 코드 반영:
  - `src/01_build_parcel_list.py` 기본 실행은 이제 `data/raw/public_buildings_reference.csv`가 없으면 중단된다.
  - 확정 공공건축물 목록은 지번코드(`sigunguCd,bjdongCd,bun,ji`) 또는 주소(`대지위치/주소/소재지`)로 건축물대장과 매칭한다.
  - `기관`, `시설명`, `기관유형`, `용도` 컬럼이 있으면 이후 분석 데이터에 보존한다.
  - 기존 용도 기반 후보 분석은 `REQUIRE_PUBLIC_REFERENCE=0`을 명시한 경우에만 실행한다.
- 발생 오류:
  - 확정 공공건축물 목록이 없는 상태에서 `python src/01_build_parcel_list.py` 실행 시 다음 오류가 발생하도록 의도적으로 변경했다.
  - `FileNotFoundError: 공공기관 분석에는 확정 공공건축물 목록이 필요합니다. data/raw/public_buildings_reference.csv 파일을 추가하세요.`
- 추가 문서:
  - `docs/public_scope_review.md`
- 현재 산출물 해석 변경:
  - 기존 `outputs/tables/policy_recommendation_table.csv` 등은 공공기관 최종 결과가 아니라 legacy 용도 기반 후보 분석 결과로만 취급한다.

### 2026-06-16 추가 참고 원자료 등록

- 사용자 제공 예정 데이터:
  - 서울시 자치구별 건물에너지 전기 CSV
  - 서울시 자치구별 건물에너지 가스 CSV
  - `건물에너지_전기_서울_시군구별_다운로드_목록.csv`
  - `건물에너지_가스_서울_시군구별_다운로드_목록.csv`
  - `국토안전관리원_공공건축물 에너지 소비량_20250331.csv`
  - `서울시 건축물대장 표제부.csv`
  - `building_register_title.csv`
  - `lawd_code.csv`
  - `서울시 문화공간 정보.csv`
  - `OBS_ASOS_DD_20260616141203.csv`
- 저장 위치:
  - `data/raw/reference_inputs/`
- 접근 이슈:
  - iCloud Drive 경로(`/Users/ryujihyeon/Library/Mobile Documents/...`)는 macOS 권한 보호로 Codex가 직접 읽거나 복사할 수 없었다.
  - 사용자가 Finder에서 CSV 파일들을 `data/raw/reference_inputs/`로 직접 옮긴 뒤 분석을 이어간다.
- 사용 원칙:
  - 공공기관 대상 확정 목록은 `국토안전관리원_공공건축물 에너지 소비량_20250331.csv`를 우선 기준으로 사용한다.
  - 자치구별 전기/가스 CSV는 API 호출 대신 오프라인 에너지 사용량 원자료로 사용할 수 있다.
  - 원천 CSV는 대용량이므로 Git에는 커밋하지 않고, 필요한 정제 결과만 `data/processed/`에 저장한다.

### 2026-06-16 추가 참고 데이터 반영 및 공공기관 기준 재분석

- 확인한 입력 위치:
  - `data/raw/reference_inputs/`
- 주요 원자료:
  - 서울시 자치구별 건물에너지 전기 CSV 25개
  - 서울시 자치구별 건물에너지 가스 CSV 25개
  - `국토안전관리원_공공건축물 에너지 소비량_20250331.csv`
  - `building_register_title.csv`
  - `lawd_code.csv`
  - `서울시 건축물대장 표제부.csv`
  - `서울시 문화공간 정보.csv`
  - `OBS_ASOS_DD_20260616141203.csv`
- 신규 스크립트:
  - `src/00_prepare_public_reference.py`
    - 국토안전관리원 공공건축물 에너지 소비량 파일에서 서울 소재 739건을 추출했다.
    - 주소에서 지번을 파싱하고 법정동코드를 붙여 `data/raw/public_buildings_reference.csv`와 `data/processed/public_buildings_reference_prepared.csv`를 생성했다.
    - 지번 파싱 성공: 648건
    - 지번 파싱 실패: 91건
  - `src/02_collect_energy_files.py`
    - 자치구별 전기/가스 CSV 50개를 API 결과와 같은 구조로 통합했다.
    - 통합 행 수: 485,430건
    - 고유 필지 수: 147,944건
    - 저장: `data/processed/building_energy_raw.csv`
- 공공기관 매칭 결과:
  - `src/01_build_parcel_list.py` 실행 결과 `parcel_final.csv` 269건 생성
  - 공공건축물 참조 기준 매칭 실패 목록은 `data/processed/public_reference_unmatched.csv`에 저장
- 에너지 사용량 기간:
  - 현재 전기/가스 원자료의 `useYm` 범위는 `202601`~`202602`이다.
  - 따라서 분석용 EUI는 2026년 1-2월 관측값을 12개월로 환산한 추정 EUI로 처리한다.
  - `src/03_preprocess_energy.py`에 `observed_months`, `annualization_factor`, `is_partial_year`, `observed_electric_kWh`를 추가했다.
- 군집 로직 수정:
  - EUI, 연간 전력량, 총에너지 사용량은 군집 변수에서 계속 제외한다.
  - 군집 변수는 `log_연면적`, `건물연식`, `log_건물동수`, 공공건축물 참조 용도(`referenceUse`)를 사용한다.
  - K 선택 시 silhouette 점수와 최소 군집 크기를 함께 확인하고 `outputs/tables/cluster_k_diagnostics.csv`를 저장한다.
  - 최종 선택 K: 7
  - 군집 분포: 118, 43, 42, 24, 17, 13, 12건
- 정책 제안표 수정:
  - `outputs/tables/policy_recommendation_table.csv`에는 `관측월수`, `연환산계수`, `현재 EUI(연환산)`을 표시한다.
  - 벤치마킹 시설은 같은 군집 내 극단 저EUI 후보를 제외하고 선정한다.
  - 결과는 확정 진단이 아니라 우선 점검 대상 선별표로 해석한다.
- 발생 오류 및 처리:
  - `src/03_preprocess_energy.py` 최초 수정 후 실행 중 `AttributeError: 'int' object has no attribute 'divide'` 발생
  - 원인: `safe_divide()`에 숫자 상수 `12`를 직접 전달했다.
  - 처리: `12 / observed_months.replace(0, pd.NA)` 방식의 Series 계산으로 수정 후 정상 실행했다.

### 2026-06-16 매칭률 개선 1차: 파싱 실패 자동 보정

- 목표:
  - 공공건축물 참조 목록 중 주소 파싱 실패 건을 우선 보정하여 건축물대장/에너지 데이터 매칭률을 높인다.
- 수정 파일:
  - `src/00_prepare_public_reference.py`
- 자동 보정한 주소 패턴:
  - 행정동 숫자 표기 보정: `자양2동`, `신정7동`, `목1동` 등을 법정동 매칭 가능한 형태로 정규화
  - `문래동 1가`, `저동2 62-1`처럼 띄어쓰기/가 표기가 흔들린 주소 보정
  - `산56-1`, `산 4-5`처럼 산 지번 표기 인식
  - `0.00 56-1`처럼 불필요한 `0.00`이 끼어든 지번 표기 제거
  - `세종로 81-3`처럼 법정동명이 `로`로 끝나는 일부 서울 법정동 인식
  - 주소의 구와 괄호 안 법정동이 불일치하더라도, 해당 법정동명이 서울에서 유일한 경우에만 법정동코드 보정
- 개선 결과:
  - 주소 파싱 성공: 648건 -> 674건
  - 주소 파싱 실패: 91건 -> 65건
  - 건축물대장 매칭 후 `parcel_final.csv`: 269건 -> 280건
  - 에너지 사용량까지 결합된 `analysis_dataset.csv`: 249건 -> 260건
- 갱신된 산출물:
  - `data/processed/public_buildings_reference_prepared.csv`
  - `data/processed/public_buildings_reference_parse_unmatched.csv`
  - `data/processed/public_reference_parse_needs_review.csv`
  - `data/processed/parcel_final.csv`
  - `data/processed/analysis_dataset.csv`
  - `data/processed/analysis_dea.csv`
  - `outputs/tables/policy_recommendation_table.csv`
- 남은 파싱 실패 65건 유형:
  - 법정동 누락, 구+지번만 있음: 54건
  - 구/법정동 누락 또는 주소 형식 오류: 4건
  - 시설명 기반 주소 확인 필요: 4건
  - 도로명주소만 있고 괄호 지번 없음: 2건
  - 법정동만 있고 지번 없음: 1건
- 추가 자료가 필요한 이유:
  - 남은 실패 건은 원주소 자체에 법정동 또는 지번이 없어서 정규식만으로는 안정적으로 복구할 수 없다.
  - 시설명/기관명으로 공식 주소를 재조회한 뒤 도로명주소-지번 변환을 해야 한다.
- 권장 출처:
  - 행정안전부 도로명주소 개발자센터: 도로명주소/시설명 주소 검색 및 지번주소 변환
    - https://business.juso.go.kr/
  - 공공데이터포털: 건축정보 및 건축물대장 표제부 계열 데이터/API 확인
    - https://www.data.go.kr/
  - 서울 열린데이터광장: 서울시 시설별 현황, 문화시설, 공공시설 보조 주소 확인
    - https://data.seoul.go.kr/
- 다음 작업:
  - `data/processed/public_reference_parse_needs_review.csv`의 65건을 대상으로 시설명+기관명 검색 기반 주소 보강
  - 보강된 주소를 `data/raw/public_buildings_reference_overrides.csv` 형태로 관리하여 원자료를 직접 수정하지 않고 재현 가능하게 반영

### 2026-06-16 매칭률 개선 2차: 로컬 건축물대장 기반 자동 보강

- 목표:
  - 사용자가 직접 검토하기 전에 로컬 원자료만으로 자동 보강 가능한 주소를 추가 확정한다.
- 수정 파일:
  - `src/00_prepare_public_reference.py`
  - `src/01_build_parcel_list.py`
- 추가 자동 보강:
  - `구+지번`만 있고 법정동이 없는 주소에 대해 건축물대장의 `시군구코드명`, `법정동코드명`, `주지번`, `부지번` 조합을 역조회했다.
  - 같은 `구+주지번+부지번` 조합의 법정동 후보가 1개일 때만 자동 확정했다.
  - 도로명주소는 건축물대장의 `새주소도로코드명`, `새주소주지번`, `새주소부지번`으로 유일 후보를 찾도록 로직을 추가했다.
  - 원주소에 구가 빠진 일부 건은 `기관명`에서 자치구명을 보조 추출했다.
- 매칭 로직 개선:
  - 공공건축물 참조 파일이 있는 경우 `src/01_build_parcel_list.py`에서 건축물대장 개별 동의 `연면적 >= 3000` 필터를 선적용하지 않도록 수정했다.
  - 이유: 공공시설은 여러 동/부속동이 같은 필지에 묶여 있고, 개별 동은 3000m2 미만이어도 필지/시설 합계는 분석 대상일 수 있다.
  - 기존 용도 기반 후보 분석(`REQUIRE_PUBLIC_REFERENCE=0`)에서는 기존 3000m2 필터를 유지한다.
- 개선 결과:
  - 공공건축물 전체: 739건
  - 지번코드 준비 완료: 687건
  - 파싱/코드 준비 실패: 52건
  - 건축물대장 매칭 후 `parcel_final.csv`: 307건
  - 에너지 사용량까지 결합된 `analysis_dataset.csv`: 271건
  - DEA 결과 `analysis_dea.csv`: 271건
  - 최종 군집 수: K=6
  - 군집 분포: 140, 58, 50, 25, 20, 14건
- 남은 직접 검토 대상:
  - `data/processed/public_reference_parse_needs_review.csv`
  - 총 52건
  - 유형별:
    - 구+지번은 있으나 법정동 자동추정 실패: 43건
    - 구/법정동 누락 또는 주소 형식 오류: 4건
    - 시설명 기반 주소 확인 필요: 3건
    - 도로명주소만 있고 괄호 지번 없음: 1건
    - 법정동만 있고 지번 없음: 1건
- 해석:
  - 남은 52건은 동일 구+지번에 여러 법정동 후보가 있거나, 원주소 자체에 지번/법정동이 부족한 경우다.
  - 이 단계부터는 자동 확정보다 수동 검토 또는 도로명주소/공공데이터 API 보강이 안전하다.

### 2026-06-16 매칭률 개선 3차: 사용자 수동 검토 파일 반영

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Library/Mobile Documents/com~apple~Numbers/Documents/public_reference_parse_needs_review 2.csv`
- 프로젝트 반영 파일:
  - `data/raw/public_buildings_reference_overrides.csv`
- 반영 방식:
  - 사용자가 `bjdongCd` 컬럼에 입력한 법정동명과 `bun`, `ji` 보정값을 override로 적용했다.
  - 원자료는 직접 수정하지 않고, `src/00_prepare_public_reference.py`가 override 파일을 읽어 재현 가능하게 덮어쓴다.
  - `bjdongCd`에 법정동명이 들어온 경우 `lawd_code.csv` 기준으로 `sigunguCd`, `bjdongCd` 코드로 변환한다.
  - `ji`가 비어 있는 경우 부번 `0`으로 정규화한다.
- 검토 중 발견/처리:
  - `publicBuildingId=972`, 감사원 본관의 `bjdongCd`에 `감사원`이 입력되어 있어 법정동명으로 인식할 수 없었다.
  - 같은 주소 `서울특별시 종로구 25-23`의 감사원 제2별관이 `삼청동 25-23`으로 입력되어 있어, 본관도 `삼청동 25-23`으로 보정했다.
  - 최종 invalid override: 0건
- 개선 결과:
  - 공공건축물 전체: 739건
  - 지번코드 준비 완료: 739건
  - 파싱/코드 준비 실패: 0건
  - 건축물대장 매칭 후 `parcel_final.csv`: 326건
  - 에너지 사용량까지 결합된 `analysis_dataset.csv`: 290건
  - DEA 결과 `analysis_dea.csv`: 290건
  - 최종 군집 수: K=7
  - 군집 분포: 145, 55, 50, 24, 21, 16, 15건
- 아직 남은 이슈:
  - `data/processed/public_reference_unmatched.csv`에 162건이 남아 있다.
  - 이 162건은 주소 파싱 실패가 아니라, 준비된 지번코드가 현재 보유한 서울시 건축물대장 표제부와 exact key로 매칭되지 않는 건이다.
  - 다음 매칭률 개선은 건축물대장 보조 데이터 또는 건축물 ID/동명/연면적 기반 fuzzy matching으로 진행해야 한다.

### 2026-06-16 매칭률 개선 4차: exact key 불일치 후보 생성

- 목표:
  - `public_reference_unmatched.csv` 162건에 대해 자동으로 검토 후보를 생성한다.
  - 단, 후보가 공공건축물과 실제 동일 시설인지 확정하기 어렵기 때문에 자동 반영하지 않고 수동 승인용 표를 만든다.
- 신규 스크립트:
  - `src/00_match_unmatched_candidates.py`
- 생성 산출물:
  - `data/processed/public_reference_unmatched_candidates.csv`
    - 전체 후보 3,432행
    - 후보가 생성된 공공건축물 159건
  - `data/processed/public_reference_high_confidence_candidates.csv`
    - 보수 기준 고신뢰 후보 6건
    - 조건: 후보 점수 0.82 이상 + 면적 차이 25% 이하
  - `data/processed/public_reference_candidate_review_top3.csv`
    - 미매칭 공공건축물별 상위 3개 후보
    - `approve`, `review_note` 컬럼을 비워두어 사용자가 직접 승인/메모할 수 있게 구성
- 후보 생성 방식:
  - `road_address_unique`: 도로명주소가 건축물대장 새주소와 유일하게 맞는 경우
  - `same_sgg_bunji_other_dong`: 같은 시군구+본번+부번이지만 법정동이 다른 후보
  - `same_dong_bun_nearest_ji`: 같은 법정동+본번에서 부번이 다른 후보
  - `same_dong_area_similar`: 같은 법정동 안에서 연면적이 유사한 후보
- 자동 반영하지 않은 이유:
  - 일부 후보는 면적은 비슷하지만 용도가 다르거나, 같은 지번 번호가 다른 법정동에도 존재해 오매칭 위험이 있다.
  - 예: 공공 업무시설 후보가 건축물대장상 단독주택/공동주택/의료시설로 잡히는 경우가 있다.
  - 따라서 이 단계는 `승인 후보 생성`까지만 자동화하고, 사용자가 Top3 검토표에서 확정한 건만 override로 반영한다.
- 보조 데이터 이슈:
  - `서울시 건축물대장 표제부.csv`는 일부 행의 CSV 따옴표 구조가 깨져 chunk 읽기 중 오류가 발생했다.
  - 현재 후보 생성은 안정적으로 읽히는 `building_register_title.csv`를 기준으로 수행했다.
- 다음 작업:
  - 사용자가 `data/processed/public_reference_candidate_review_top3.csv`의 `approve` 컬럼에 승인할 후보를 표시한다.
  - 승인 행만 `data/raw/public_buildings_reference_overrides.csv`에 병합해 다시 매칭률을 올린다.

### 2026-06-16 데이터보완 보고서 추가 검토

- 참고 파일:
  - `TalkFile_2026 데이터분석대회 데이터보완.pdf`
- 확인한 핵심 내용:
  - 분석 결과는 확정적 비효율 판정이 아니라 `조건보정 비효율 우선 점검 후보군`으로 해석해야 한다.
  - 보고서 방식은 시설유형을 먼저 나눈 뒤, 각 유형 내부에서 연면적, 이용강도, 노후도, 냉난방면적비, 지상/지하층수, 계절성 변수로 조건군집을 만든다.
  - 이용강도 보정 자료는 지하철 승하차 인원, 공영주차장 주차면수, 문화공간 객석수처럼 시설유형별로 신뢰 가능한 외부자료만 우선 사용한다.
  - 체육시설 예약 정보는 실제 이용자수가 아니고 시설명 매칭도 불안정하므로 최종 점수 반영에서는 제외하는 것이 안전하다.
  - 고효율 후보 중 EUI가 지나치게 낮은 시설은 저사용, 공사중, 계량 누락일 수 있으므로 벤치마킹 시설로 자동 채택하지 않는다.
  - 현장 점검 전에는 에너지 계량 경계, 복합용도 여부, 공사/부분사용 여부, 설비 운영시간을 확인해야 한다.
- 현재 프로젝트에 이미 반영된 부분:
  - 공공기관 확정 목록 기반 분석으로 전환했다.
  - EUI는 군집 변수에서 제외하고, 군집 이후 평가 지표로만 사용한다.
  - 정책표에는 결과를 우선 점검 후보로 해석하도록 `관측월수`, `연환산계수`, `현재 EUI(연환산)`을 표시한다.
  - 벤치마킹 후보 선정 시 극단 저EUI 시설을 제외한다.
- 추가 보완이 필요한 부분:
  - `facility_type` 파생 컬럼을 만들어 `청사·공공업무시설`, `교육·연구시설`, `도서관`, `문화시설`, `병원·의료시설`, `운동장·체육시설`, `역·철도·운수시설`, `주차·차고·격납고`, `수련·복지시설`, `기타` 등으로 먼저 분류한다.
  - 군집은 전체 1회가 아니라 `facility_type` 내부 조건군집으로 확장하는 방안을 검토한다. 단, 유형별 표본 수가 너무 작으면 현재 방식처럼 전체 군집을 유지하고 유형을 보조 변수로 해석한다.
  - 이용강도 변수는 확인된 외부자료만 반영한다. 우선순위는 `지하철 승하차 인원`, `공영주차장 주차면수`, `문화공간 객석수/관람 지표`, `도서관 방문자수/좌석수`, `병원 병상수/환자수`, `체육시설 실제 이용자수` 순서로 둔다.
  - 건축물대장 또는 공공건축물 원자료에 `냉난방면적`, `지상층수`, `지하층수`, `승인연도`가 안정적으로 남아 있는지 점검하고, 있으면 군집 후보 변수로 추가한다.
  - 정책표에는 장기적으로 `시설유형`, `활동량_자료구분`, `활동량_출처`, `계량경계_확인필요`, `부분사용_확인필요`, `매칭보류사유` 컬럼을 추가한다.
- 보류 원칙:
  - 공공기관 건물명과 건축물대장 주용도가 일치하지 않거나, 현 보유 자료만으로 실질 주용도 및 동일 건축물 여부를 확인하기 어려운 경우에는 2025년 에너지 분석과 정책 제안표에서 제외하고 별도 보류표로 관리한다.
  - 체육시설 예약자료처럼 실제 이용강도를 직접 나타내지 않는 자료는 설명 변수 후보로만 기록하고 최종 효율 점수에는 바로 반영하지 않는다.

### 2026-06-16 보수적 매칭 확정 및 1차 보고서 산출

- 사용자 판단:
  - `data/processed/public_reference_candidate_review_top3.csv`의 후보는 보수적으로 승인하지 않는다.
  - 승인 후보 0건으로 보고, exact key로 안전하게 매칭되지 않은 공공건축물은 분석 대상에서 제외한다.
- 매칭보류 사유 문구:
  - `공공기관 건물명과 건축물대장 주용도가 일치하지 않거나, 현 보유 자료만으로 실질 주용도 및 동일 건축물 여부를 확인하기 어려워 분석 대상에서 제외`
- 신규 스크립트:
  - `src/07_generate_first_report.py`
- 생성 산출물:
  - `outputs/tables/public_reference_matching_hold.csv`
    - 매칭 보류 162건
    - `matching_status=보류`, `approve=N`, `hold_reason` 기록
  - `outputs/tables/first_report_summary.csv`
  - `outputs/tables/first_report_use_summary.csv`
  - `outputs/reports/first_report.md`
  - `outputs/figures/eui_dea_priority_scatter.png`
  - `outputs/figures/reference_use_distribution.png`
  - `outputs/figures/policy_saving_top10.png`
- 재실행 결과:
  - 확정 공공건축물 참조 기준 행 수: 739건
  - 건축물대장 exact key 매칭 참조 행: 577건
  - 건축물대장 exact key 매칭 필지: 326건
  - 에너지 사용량 결합 분석 행: 290건
  - 매칭 보류: 162건
  - 참조 행 기준 매칭률: 78.08%
  - 매칭 필지 대비 에너지 결합률: 88.96%
  - 군집 수: K=7
  - 군집 분포: 145, 55, 50, 24, 21, 16, 15건
- 해석 주의:
  - 현재 전기/가스 원자료는 `202601`~`202602` 2개월만 포함하므로, `현재 EUI(연환산)`과 예상 절감량은 연간 실측값이 아니라 2개월 관측값 기반 연환산 추정치다.
  - 1차 보고서는 현재 매칭된 건물만 대상으로 한 중간 산출물이며, 2025년 전체 연간 데이터와 이용강도 보정 변수가 들어오면 재산정해야 한다.

### 2026-06-17 2025년 연간 데이터 출처 정리 및 제출용 보고서 구조 개편

- 사용자 요청:
  - 2025년 전체 연간 전기/가스 데이터를 찾을 수 있도록 참조 출처를 표기한다.
  - 보고서를 공공기관 발표 또는 제출용으로 사용할 수 있게 기승전결 구조로 개편한다.
- 신규 문서:
  - `docs/2025_energy_data_sources.md`
- 2025년 데이터 확보 안내:
  - 우선 출처 1: 공공데이터포털
    - URL: `https://www.data.go.kr/`
    - 검색어: `BldEngyHubService`, `건물에너지 전기`, `건물에너지 가스`, `건축물 에너지 사용량`
    - API 엔드포인트: `getBeElctyUsgInfo`, `getBeGasUsgInfo`
  - 우선 출처 2: 서울 열린데이터광장
    - URL: `https://data.seoul.go.kr/dataList/datasetList.do`
    - 검색어: `건물에너지 전기`, `건물에너지 가스`
  - 필요 파일:
    - `건물에너지_전기_2025_시군구코드_자치구명.csv` 25개
    - `건물에너지_가스_2025_시군구코드_자치구명.csv` 25개
    - 기간은 `202501`~`202512` 12개월 전체가 포함되어야 한다.
- 보고서 구조 변경:
  - `src/07_generate_first_report.py`의 보고서 생성 로직을 발표/제출용 구성으로 수정했다.
  - 새 목차:
    1. 분석 목적
    2. 분석 목표
    3. 분석 자료와 2025년 데이터 확보 출처
    4. 분석 범위
    5. 분석 과정
    6. 분석 원칙과 한계
    7. 분석 결과 요약
    8. 결론
    9. 산출물 목록
    10. 다음 보완
  - `outputs/reports/first_report.md`에 시각화 파일을 Markdown 이미지로 삽입했다.
- 재생성 산출물:
  - `outputs/reports/first_report.md`
- 다음 코드 보완:
  - 사용자가 2025년 파일을 올리면 `src/02_collect_energy_files.py`가 2025 파일명도 자동 인식하도록 확장한다.
  - 2025년 12개월 데이터가 들어오면 `is_partial_year=False`, `annualization_factor=1` 기준으로 정책표와 보고서를 재산출한다.

### 2026-06-17 한국에너지공단 마이크로데이터 API 활용가이드 검토

- 사용자 제공 파일:
  - `OpenAPI활용가이드(에너지사용 및 온실가스배출량 통계-마이크로데이터)_1.3.hwp`
  - `KEA-NKOD-OD-322-01-코드정의서.hwp`
- 추출/검토:
  - HWP 5.x 파일이라 `textutil`로는 변환되지 않았다.
  - `olefile` 패키지를 설치해 HWP 본문 스트림을 텍스트로 추출했다.
- 신규 문서:
  - `docs/kea_microdata_api_review.md`
- API 개요:
  - 서비스 ID: `GHG_LIST_04`
  - 서비스 URL: `http://apis.data.go.kr/B553530/GHG_LIST_04`
  - 상세기능:
    1. 에너지/온실가스 조사대상 업체 현황 마이크로데이터
    2. 업종별 에너지 소비량 마이크로데이터
    3. 업종별 CO2 배출량 현황 마이크로데이터
    4. 온실가스 배출량 환산계수
    5. 분석보고서 결과분석 통계
- 주요 코드:
  - 광역지역코드 `A001`: 서울 = `1`
  - 에너지원구분코드 `A011`: 가스류 = `C`, 전력 = `E`
  - 에너지원코드 `A012`: 천연가스(LNG) = `C3`, 도시가스(LNG) = `C4`, 도시가스(LPG) = `C5`, 전력 = `E1`
- 활용 판단:
  - 응답에 `sigunguCd`, `bjdongCd`, `bun`, `ji` 같은 건축물대장 지번키가 없다.
  - 사업장명은 `WRKPLC_FANM` 사업장가명 형태로 제공된다.
  - 따라서 공공건축물별 EUI 산정용 주 데이터로 직접 대체하기는 어렵다.
  - 대신 서울/업종/에너지원별 에너지 소비량, 온실가스 배출량, 배출계수 확인용 보조 데이터로 활용한다.
- 후속 작업:
  - API 승인 후 `q1=2025`, `q2=서울` 또는 `q2=1`, `q5=전력/가스류`, `q6=전력/도시가스(LNG)` 조건으로 샘플 호출한다.
  - 수집 결과는 `data/processed/kea_microdata_*`로 별도 저장하고, 공공건축물 필지 데이터와 무리하게 직접 병합하지 않는다.

### 2026-06-17 강남구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617004524.csv` 등 강남구 전기에너지 CSV 15개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일에는 `202501`~`202512`와 일부 `202601`~`202602`가 함께 포함되어 있다.
- 샘플 검증 결과:
  - 전체 행: 136,138행
  - 2025년 행: 130,193행
  - 2025년 고유 필지: 11,057개
  - 2025년 12개월 완비 필지: 10,610개
  - 강남구 공공기관 필지(`parcel_final.csv` 기준): 27개
  - 2025년 전기사용량 exact key 매칭: 25개
  - 매칭률: 92.59%
  - 매칭된 25개 중 24개는 12개월, 1개는 9개월 데이터 보유
- 생성 산출물:
  - `outputs/tables/gangnam_public_2025_electric_match_check.csv`
- 판단:
  - 2025년 자치구별 전기에너지 파일은 현재 분석에 직접 효과가 있다.
  - 다른 자치구도 같은 구조로 수집하면 현재 2026년 1-2월 연환산 추정값을 2025년 실측 연간값으로 대체할 수 있다.
  - 최종 분석에는 전기뿐 아니라 2025년 가스 파일도 같은 방식으로 확보해야 한다.

### 2026-06-17 강동구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617005619.csv` 등 강동구 전기에너지 CSV 10개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
- 샘플 검증 결과:
  - 전체 행: 57,651행
  - 2025년 행: 57,651행
  - 2025년 고유 필지: 4,381개
  - 2025년 12개월 완비 필지: 4,183개
  - 강동구 공공기관 필지(`parcel_final.csv` 기준): 8개
  - 2025년 전기사용량 exact key 매칭: 7개
  - 매칭률: 87.50%
  - 매칭된 7개는 모두 12개월 데이터 보유
- 매칭 실패:
  - 강동구청: `서울특별시 강동구 천호동 540`
- 생성 산출물:
  - `outputs/tables/gangdong_public_2025_electric_match_check.csv`
- 판단:
  - 강동구 전기에너지 파일도 현재 분석에 직접 효과가 있다.
  - 전 자치구 2025년 전기 파일을 확보하면 공공기관별 실측 연간 전기 EUI로 재분석 가능하다.

### 2026-06-17 강북구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617010013.csv` 등 강북구 전기에너지 CSV 4개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 법정동코드: `10100`, `10200`, `10300`, `10400`
- 샘플 검증 결과:
  - 전체 행: 51,646행
  - 2025년 행: 51,646행
  - 2025년 고유 필지: 4,400개
  - 2025년 12개월 완비 필지: 4,207개
  - 강북구 공공기관 필지(`parcel_final.csv` 기준): 9개
  - 2025년 전기사용량 exact key 매칭: 7개
  - 매칭률: 77.78%
  - 매칭된 7개는 모두 12개월 데이터 보유
- 매칭 실패:
  - 성북교육지원청(4동): `서울특별시 강북구 수유동 127-5`
  - 강북청소년수련관: `서울특별시 강북구 수유동 535-380`
- 생성 산출물:
  - `outputs/tables/gangbuk_public_2025_electric_match_check.csv`
- 판단:
  - 강북구 4개동 전기에너지 파일도 현재 분석에 직접 효과가 있다.
  - 단, 일부 공공시설은 같은 법정동 안에서도 전기에너지 파일 exact key에 없으므로 보류/대체매칭 여부를 따로 검토해야 한다.

### 2026-06-17 강서구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617010513.csv` 등 강서구 전기에너지 CSV 14개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 법정동코드: `10100`~`11300`
- 샘플 검증 결과:
  - 전체 행: 73,970행
  - 2025년 행: 73,970행
  - 2025년 고유 필지: 5,905개
  - 2025년 12개월 완비 필지: 5,637개
  - 강서구 공공기관 필지(`parcel_final.csv` 기준): 12개
  - 2025년 전기사용량 exact key 매칭: 12개
  - 매칭률: 100.00%
  - 매칭된 12개는 모두 12개월 데이터 보유
- 생성 산출물:
  - `outputs/tables/gangseo_public_2025_electric_match_check.csv`
- 판단:
  - 강서구 전기에너지 파일은 현재 분석에 매우 효과적이다.
  - 강서구 공공기관 필지는 2025년 실측 연간 전기 EUI로 전환 가능하다.

### 2026-06-17 관악구·광진구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617010821.csv` 등 전기에너지 CSV 10개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 관악구(`11620`), 광진구(`11215`)
- 관악구 검증 결과:
  - 2025년 행: 81,867행
  - 2025년 고유 필지: 6,931개
  - 2025년 12개월 완비 필지: 6,722개
  - 관악구 공공기관 필지(`parcel_final.csv` 기준): 12개
  - 2025년 전기사용량 exact key 매칭: 11개
  - 매칭률: 91.67%
  - 매칭된 11개는 모두 12개월 데이터 보유
  - 매칭 실패: 서울대학교 `140동(국제대학원)` / `서울특별시 관악구 신림동 165-1`
  - 산출물: `outputs/tables/gwanak_public_2025_electric_match_check.csv`
- 광진구 검증 결과:
  - 2025년 행: 58,259행
  - 2025년 고유 필지: 4,972개
  - 2025년 12개월 완비 필지: 4,760개
  - 광진구 공공기관 필지(`parcel_final.csv` 기준): 7개
  - 2025년 전기사용량 exact key 매칭: 6개
  - 매칭률: 85.71%
  - 매칭된 6개 중 5개는 12개월, 1개는 11개월 데이터 보유
  - 매칭 실패: 광진정보도서관 / `서울특별시 광진구 광장동 113`
  - 산출물: `outputs/tables/gwangjin_public_2025_electric_match_check.csv`
- 해석 주의:
  - 일부 시설에서 2025년 전기 EUI가 과도하게 낮게 계산된다.
  - 예: 서울대학교 `941-1(느티나무어린이집)`, 광진구시설관리공단 `구민체육센터` 등
  - 전체 2025년 전기 재분석 시 저EUI 극단값은 계량경계, 부분사용, 공사/미사용, 필지 내 계량 누락 가능성 플래그를 추가해야 한다.

### 2026-06-17 구로구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617011111.csv` 등 구로구 전기에너지 CSV 10개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 구로구(`11530`)
- 검증 결과:
  - 2025년 행: 54,678행
  - 2025년 고유 필지: 4,637개
  - 2025년 12개월 완비 필지: 4,465개
  - 구로구 공공기관 필지(`parcel_final.csv` 기준): 17개
  - 2025년 전기사용량 exact key 매칭: 17개
  - 매칭률: 100.00%
  - 매칭된 17개는 모두 12개월 데이터 보유
  - 산출물: `outputs/tables/guro_public_2025_electric_match_check.csv`
- 해석 주의:
  - 구로구청, 구로소방서처럼 연면적이 작게 집계되어 2025년 전기 EUI가 과도하게 크게 계산되는 시설이 있다.
  - 전체 2025년 전기 재분석 시 고EUI 극단값은 연면적 집계범위, 계량경계, 공공건축물 참조면적과 건축물대장 필지면적 차이를 확인해야 한다.

### 2026-06-17 금천구·노원구·도봉구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617011337.csv` 등 전기에너지 CSV 14개
- 작업 중 오류/처리:
  - `Downloads` 폴더 전체 목록 조회는 macOS/샌드박스 권한 문제로 `PermissionError: Operation not permitted`가 발생했다.
  - 해결: 사용자 첨부 파일의 개별 절대경로를 직접 읽는 방식으로 전환했고, 14개 파일은 모두 정상 처리했다.
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 금천구(`11545`), 노원구(`11350`), 도봉구(`11320`)
- 전체 검증 결과:
  - 전체 행: 149,804행
  - 2025년 행: 149,804행
  - 자치구별 행 수: 금천구 34,179행, 노원구 77,217행, 도봉구 38,408행
- 금천구 검증 결과:
  - 2025년 고유 필지: 2,886개
  - 2025년 12개월 완비 필지: 2,791개
  - 금천구 공공기관 필지(`parcel_final.csv` 기준): 4개
  - 2025년 전기사용량 exact key 매칭: 4개
  - 매칭률: 100.00%
  - 매칭된 4개는 모두 12개월 데이터 보유
  - 산출물: `outputs/tables/geumcheon_public_2025_electric_match_check.csv`
- 노원구 검증 결과:
  - 2025년 고유 필지: 3,812개
  - 2025년 12개월 완비 필지: 3,658개
  - 노원구 공공기관 필지(`parcel_final.csv` 기준): 18개
  - 2025년 전기사용량 exact key 매칭: 14개
  - 매칭률: 77.78%
  - 매칭된 14개는 모두 12개월 데이터 보유
  - 매칭 실패:
    - 서울과학기술대학교 `프론티어관` / `서울특별시 노원구 월계동 58`
    - 서울과학기술대학교 `아름관` / `서울특별시 노원구 공릉동 189`
    - 서울과학기술대학교 `학생회관` / `서울특별시 노원구 하계동 78-1`
    - 서울특별시 노원구 `상계3.4동공공복합청사` / `서울특별시 노원구 상계동 1구역9블럭18롯트`
  - 산출물: `outputs/tables/nowon_public_2025_electric_match_check.csv`
- 도봉구 검증 결과:
  - 2025년 고유 필지: 3,233개
  - 2025년 12개월 완비 필지: 3,147개
  - 도봉구 공공기관 필지(`parcel_final.csv` 기준): 4개
  - 2025년 전기사용량 exact key 매칭: 4개
  - 매칭률: 100.00%
  - 매칭된 4개는 모두 12개월 데이터 보유
  - 산출물: `outputs/tables/dobong_public_2025_electric_match_check.csv`
- 배치 요약 산출물:
  - `outputs/tables/district_2025_electric_match_batch_20260617011337_11536_summary.csv`
- 해석 주의:
  - 노원구의 서울과학기술대학교 일부 건물은 공공건축물 참조 주소와 2025년 전기사용량 필지키가 exact key로 연결되지 않는다. 대학 캠퍼스처럼 여러 건물이 한 필지/여러 필지에 걸친 경우 계량경계와 건축물대장 필지 기준이 다를 수 있으므로 수동 검토 또는 캠퍼스 단위 집계 기준을 별도로 정해야 한다.
  - 노원구 일부 시설에서 2025년 전기 EUI가 과도하게 낮게 계산된다. 예: 서울과학기술대학교 `제2학생회관`, 서울교통공사 `후생관`. 전체 2025년 전기 재분석 시 저EUI 극단값은 부분계량, 공용부 제외, 계량 누락, 면적 과대 집계 가능성 플래그를 추가해야 한다.

### 2026-06-17 동대문구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617011915.csv` 등 동대문구 전기에너지 CSV 10개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 동대문구(`11230`)
- 검증 결과:
  - 전체 행: 85,602행
  - 2025년 행: 85,602행
  - 2025년 고유 필지: 6,098개
  - 2025년 12개월 완비 필지: 5,825개
  - 동대문구 공공기관 필지(`parcel_final.csv` 기준): 13개
  - 2025년 전기사용량 exact key 매칭: 13개
  - 매칭률: 100.00%
  - 매칭된 13개는 모두 12개월 데이터 보유
- 생성 산출물:
  - `outputs/tables/dongdaemun_public_2025_electric_match_check.csv`
  - `outputs/tables/dongdaemun_2025_electric_match_summary.csv`
- 해석 주의:
  - 동대문구 일부 시설에서 2025년 전기 EUI가 과도하게 낮게 계산된다. 예: 서울지방우정청 `동대문우체국`, 서울시립대학교 `31-생활관`, 한국과학기술원 `8호관`.
  - 전체 2025년 전기 재분석 시 저EUI 극단값은 부분계량, 공용부 제외, 계량 누락, 면적 과대 집계 가능성 플래그를 추가해야 한다.

### 2026-06-17 동작구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617012211.csv` 등 동작구 전기에너지 CSV 10개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 동작구(`11590`)
- 검증 결과:
  - 전체 행: 58,243행
  - 2025년 행: 58,243행
  - 2025년 고유 필지: 4,274개
  - 2025년 12개월 완비 필지: 4,097개
  - 동작구 공공기관 필지(`parcel_final.csv` 기준): 7개
  - 2025년 전기사용량 exact key 매칭: 7개
  - 매칭률: 100.00%
  - 매칭된 7개는 모두 12개월 데이터 보유
- 생성 산출물:
  - `outputs/tables/dongjak_public_2025_electric_match_check.csv`
  - `outputs/tables/dongjak_2025_electric_match_summary.csv`
- 해석 주의:
  - 서울특별시 `동작소방서`는 2025년 전기 EUI가 과도하게 높게 계산된다. 연면적 집계범위, 계량경계, 공공건축물 참조면적과 건축물대장 필지면적 차이를 확인해야 한다.
  - 서울특별시 동작구 `동작문화복지센터`, 한국전력공사 `한국전력공사 관악동작지사`는 2025년 전기 EUI가 과도하게 낮게 계산된다. 부분계량, 공용부 제외, 계량 누락, 면적 과대 집계 가능성 플래그를 추가해야 한다.

### 2026-06-17 마포구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617012451.csv` 등 마포구 전기에너지 CSV 26개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 마포구(`11440`)
- 검증 결과:
  - 전체 행: 95,732행
  - 2025년 행: 95,732행
  - 2025년 고유 필지: 8,161개
  - 2025년 12개월 완비 필지: 7,796개
  - 마포구 공공기관 필지(`parcel_final.csv` 기준): 12개
  - 2025년 전기사용량 exact key 매칭: 12개
  - 매칭률: 100.00%
  - 매칭된 12개는 모두 12개월 데이터 보유
- 생성 산출물:
  - `outputs/tables/mapo_public_2025_electric_match_check.csv`
  - `outputs/tables/mapo_2025_electric_match_summary.csv`
- 해석 주의:
  - 서울시설공단 `서울월드컵경기장 주경기장`은 2025년 전기 EUI가 과도하게 높게 계산된다. 현재 건축물대장 매칭 면적이 325.38㎡로 잡혀 전기사용량 대비 지나치게 작으므로, 주경기장 전체 면적/계량경계/공공건축물 참조면적과 건축물대장 필지면적 차이를 별도 확인해야 한다.
  - 서울특별시 `중부여성발전센터`는 2025년 전기 EUI가 과도하게 낮게 계산된다. 부분계량, 공용부 제외, 계량 누락, 면적 과대 집계 가능성 플래그를 추가해야 한다.

### 2026-06-17 서대문구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617012854.csv` 등 서대문구 전기에너지 CSV 21개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 서대문구(`11410`)
- 검증 결과:
  - 전체 행: 63,260행
  - 2025년 행: 63,260행
  - 2025년 고유 필지: 4,718개
  - 2025년 12개월 완비 필지: 4,513개
  - 서대문구 공공기관 필지(`parcel_final.csv` 기준): 13개
  - 2025년 전기사용량 exact key 매칭: 12개
  - 매칭률: 92.31%
  - 매칭된 12개는 모두 12개월 데이터 보유
  - 매칭 실패: 서울특별시 서대문구도시관리공단 `서대문문화체육회관` / `서울특별시 서대문구 홍은동 305-3`
- 생성 산출물:
  - `outputs/tables/seodaemun_public_2025_electric_match_check.csv`
  - `outputs/tables/seodaemun_2025_electric_match_summary.csv`
- 해석 주의:
  - 서울특별시 서대문구 `서대문구청`은 2025년 전기 EUI가 과도하게 높게 계산된다. 현재 건축물대장 매칭 면적이 198.56㎡로 잡혀 전기사용량 대비 지나치게 작으므로, 청사 전체 면적/계량경계/공공건축물 참조면적과 건축물대장 필지면적 차이를 별도 확인해야 한다.
  - `서대문문화체육회관`은 공공기관 필지키와 2025년 전기사용량 필지키가 exact key로 연결되지 않는다. 주소/필지 변환, 복수 필지, 계량 위치 차이를 후속 검토해야 한다.

### 2026-06-17 서초구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617013226.csv` 등 서초구 전기에너지 CSV 10개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 서초구(`11650`)
- 검증 결과:
  - 전체 행: 82,625행
  - 2025년 행: 82,625행
  - 2025년 고유 필지: 6,870개
  - 2025년 12개월 완비 필지: 6,585개
  - 서초구 공공기관 필지(`parcel_final.csv` 기준): 19개
  - 2025년 전기사용량 exact key 매칭: 17개
  - 매칭률: 89.47%
  - 매칭된 17개는 모두 12개월 데이터 보유
  - 매칭 실패:
    - 도로교통공단 `도로교통공단 서울지부` / `서울특별시 서초구 염곡동 300-11`
    - 한국연구재단 `서울청사(관리동)` / `서울특별시 서초구 염곡동 304`
- 생성 산출물:
  - `outputs/tables/seocho_public_2025_electric_match_check.csv`
  - `outputs/tables/seocho_2025_electric_match_summary.csv`
- 해석 주의:
  - 서울특별시교육청 `서울시교원연수원`, 서울교육대학교 `제2강의동및교수연구동`은 2025년 전기 EUI가 과도하게 낮게 계산된다. 부분계량, 공용부 제외, 계량 누락, 면적 과대 집계 가능성 플래그를 추가해야 한다.
  - 서초구 미매칭 2건은 주소/필지 변환, 복수 필지, 계량 위치 차이를 후속 검토해야 한다.

### 2026-06-17 성동구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/01.전기에너지_20260617013428.csv` 등 성동구 전기에너지 CSV 17개
- 데이터 구조:
  - `시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)` 컬럼이 있어 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 성동구(`11200`)
- 검증 결과:
  - 전체 행: 57,897행
  - 2025년 행: 57,897행
  - 2025년 고유 필지: 4,968개
  - 2025년 12개월 완비 필지: 4,683개
  - 성동구 공공기관 필지(`parcel_final.csv` 기준): 13개
  - 2025년 전기사용량 exact key 매칭: 12개
  - 매칭률: 92.31%
  - 매칭된 12개는 모두 12개월 데이터 보유
  - 매칭 실패: 서울교통공사 `서울도시철도공사본사` / `서울특별시 성동구 사근동 223-3`
- 생성 산출물:
  - `outputs/tables/seongdong_public_2025_electric_match_check.csv`
  - `outputs/tables/seongdong_2025_electric_match_summary.csv`
- 해석 주의:
  - 서울특별시 성동구 `성동문화회관`, 한국철도공사 `왕십리역사(철도역사 등 운수시설 限)`, 한국방송통신대학교 `04. 서울지역대학`은 2025년 전기 EUI가 과도하게 낮게 계산된다. 부분계량, 공용부 제외, 계량 누락, 면적 과대 집계 가능성 플래그를 추가해야 한다.
  - 성동구 미매칭 1건은 주소/필지 변환, 복수 필지, 계량 위치 차이를 후속 검토해야 한다.

### 2026-06-17 성북구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Downloads/건물에너지_전기_2025_11290_성북구.csv`
- 작업 중 오류/처리:
  - 기존 `01.전기에너지_*` 파일 기준 컬럼명(`시군구코드`, `법정동코드`, `번`, `지`, `사용년월`, `사용량(KWh)`)으로 읽었을 때 `KeyError: '시군구코드'`가 발생했다.
  - 원인: 성북구 파일은 영문 컬럼 스키마(`SGG_CD`, `STDG_CD`, `MNO`, `SNO`, `USE_YM`, `USGQTY`)로 제공되었다.
  - 해결: 영문 컬럼을 기존 필지키와 사용량 컬럼으로 매핑해 재실행했다.
- 데이터 구조:
  - `SGG_CD`, `STDG_CD`, `MNO`, `SNO`, `USE_YM`, `USGQTY` 컬럼을 사용해 현재 공공건축물 필지키와 exact key 매칭 가능하다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
  - 포함 자치구: 성북구(`11290`)
- 검증 결과:
  - 전체 행: 77,031행
  - 2025년 행: 77,031행
  - 2025년 고유 필지: 6,552개
  - 2025년 12개월 완비 필지: 6,247개
  - 성북구 공공기관 필지(`parcel_final.csv` 기준): 9개
  - 2025년 전기사용량 exact key 매칭: 7개
  - 매칭률: 77.78%
  - 매칭된 7개는 모두 12개월 데이터 보유
  - 매칭 실패:
    - 서울특별시경찰청 `서울종암경찰서` / `서울특별시 성북구 종암동 3-1`
    - 한국과학기술연구원 `기숙사연립주택(H-15) 15` / `서울특별시 성북구 하월곡동 39-1`
- 생성 산출물:
  - `outputs/tables/seongbuk_public_2025_electric_match_check.csv`
  - `outputs/tables/seongbuk_2025_electric_match_summary.csv`
- 해석 주의:
  - 서울특별시 `성북소방서`는 2025년 전기 EUI가 과도하게 높게 계산된다. 현재 매칭 면적이 26.58㎡로 잡혀 전기사용량 대비 지나치게 작으므로, 청사 전체 면적/계량경계/공공건축물 참조면적과 건축물대장 필지면적 차이를 별도 확인해야 한다.
  - 서울특별시교육청교육시설관리본부 `교육시설관리본부`, 서울특별시 성북구 `성북정보도서관`, 한국예술종합학교 `한국예술종합학교 극장동`은 2025년 전기 EUI가 과도하게 낮게 계산된다. 부분계량, 공용부 제외, 계량 누락, 면적 과대 집계 가능성 플래그를 추가해야 한다.

### 2026-06-17 송파구·양천구·영등포구·용산구·은평구 2025년 에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_전기_2025_11710_송파구.csv`
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_전기_2025_11470_양천구.csv`
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_가스_2025_11560_영등포구.csv`
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_전기_2025_11170_용산구.csv`
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_전기_2025_11380_은평구.csv`
- 데이터 구조:
  - 5개 파일 모두 영문 컬럼 스키마(`SGG_CD`, `STDG_CD`, `MNO`, `SNO`, `USE_YM`, `USGQTY`)로 제공되었다.
  - 송파구, 양천구, 용산구, 은평구는 전기 자료이고, 영등포구는 가스 자료이다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
- 송파구 전기 검증 결과:
  - 2025년 행: 71,369행
  - 2025년 고유 필지: 6,073개
  - 2025년 12개월 완비 필지: 5,828개
  - 송파구 공공기관 필지(`parcel_final.csv` 기준): 17개
  - 2025년 전기사용량 exact key 매칭: 16개
  - 매칭률: 94.12%
  - 매칭 실패: 국민연금공단 `잠실사옥` / `서울특별시 송파구 신천동 7-1`
  - 산출물: `outputs/tables/songpa_public_2025_electric_match_check.csv`
- 양천구 전기 검증 결과:
  - 2025년 행: 45,482행
  - 2025년 고유 필지: 3,839개
  - 2025년 12개월 완비 필지: 3,738개
  - 양천구 공공기관 필지(`parcel_final.csv` 기준): 11개
  - 2025년 전기사용량 exact key 매칭: 10개
  - 매칭률: 90.91%
  - 매칭 실패: 서울특별시경찰청 `4기동단` / `서울특별시 양천구 신월동 331-111`
  - 산출물: `outputs/tables/yangcheon_public_2025_electric_match_check.csv`
- 영등포구 가스 검증 결과:
  - 2025년 행: 57,096행
  - 2025년 고유 필지: 4,932개
  - 2025년 12개월 완비 필지: 4,496개
  - 영등포구 공공기관 필지(`parcel_final.csv` 기준): 18개
  - 2025년 가스사용량 exact key 매칭: 16개
  - 매칭률: 88.89%
  - 매칭된 16개 중 15개는 12개월 데이터 보유
  - 매칭 실패:
    - 서울특별시 영등포구 `영등포문화원` / `서울특별시 영등포구 영등포동 582-3`
    - 병무청 `서울지방병무청 본관` / `서울특별시 영등포구 신길동 159-1`
  - 산출물: `outputs/tables/yeongdeungpo_public_2025_gas_match_check.csv`
- 용산구 전기 검증 결과:
  - 2025년 행: 68,592행
  - 2025년 고유 필지: 5,934개
  - 2025년 12개월 완비 필지: 5,488개
  - 용산구 공공기관 필지(`parcel_final.csv` 기준): 13개
  - 2025년 전기사용량 exact key 매칭: 13개
  - 매칭률: 100.00%
  - 매칭된 13개는 모두 12개월 데이터 보유
  - 산출물: `outputs/tables/yongsan_public_2025_electric_match_check.csv`
- 은평구 전기 검증 결과:
  - 2025년 행: 65,822행
  - 2025년 고유 필지: 5,579개
  - 2025년 12개월 완비 필지: 5,352개
  - 은평구 공공기관 필지(`parcel_final.csv` 기준): 9개
  - 2025년 전기사용량 exact key 매칭: 9개
  - 매칭률: 100.00%
  - 매칭된 9개 중 8개는 12개월 데이터 보유
  - 산출물: `outputs/tables/eunpyeong_public_2025_electric_match_check.csv`
- 배치 요약 산출물:
  - `outputs/tables/district_2025_energy_match_batch_songpa_yangcheon_yeongdeungpo_yongsan_eunpyeong_summary.csv`
- 해석 주의:
  - 영등포구는 가스 자료이므로 전기 EUI 분석에는 직접 합산하지 않고, 향후 전기/가스 통합 에너지 분석 또는 가스 별도 지표에서 사용해야 한다.
  - 송파구 `실내테니스경기장`, 한국체육대학교 `실내수영장`, `서울올림픽미술관`, `송파소방서`, 양천구 한국방송통신대학교 `05. 남부학습센터`는 전기 EUI가 과도하게 낮게 계산되어 부분계량, 계량 누락, 면적 과대 집계 가능성을 확인해야 한다.
  - 용산구 `서울용산우체국`, 은평구 `디지털미디어시티역`은 전기 EUI가 과도하게 높게 계산되어 면적/계량경계 불일치 가능성을 확인해야 한다.
  - 은평구 `수색역(신)`, `서울기관차승무사무소`, `수색차량사업소종합관리동`, `시립은평병원(청사)`, `서울특별시 서북병원`은 전기 EUI가 과도하게 낮게 계산되어 품질 플래그를 유지해야 한다.

### 2026-06-17 영등포구·종로구·중구·중랑구 2025년 전기에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_전기_2025_11560_영등포구.csv`
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_전기_2025_11110_종로구.csv`
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_전기_2025_11140_중구.csv`
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_전기_2025_11260_중랑구.csv`
- 데이터 구조:
  - 4개 파일 모두 영문 컬럼 스키마(`SGG_CD`, `STDG_CD`, `MNO`, `SNO`, `USE_YM`, `USGQTY`)로 제공되었다.
  - 제공 파일은 `202501`~`202512` 12개월만 포함한다.
- 영등포구 전기 검증 결과:
  - 2025년 행: 88,216행
  - 2025년 고유 필지: 7,485개
  - 2025년 12개월 완비 필지: 7,212개
  - 영등포구 공공기관 필지(`parcel_final.csv` 기준): 18개
  - 2025년 전기사용량 exact key 매칭: 17개
  - 매칭률: 94.44%
  - 매칭된 17개 중 16개는 12개월 데이터 보유
  - 매칭 실패: 서울지방국세청 `구로세무서청사` / `서울특별시 영등포구 문래동1가 23-1`
  - 산출물: `outputs/tables/yeongdeungpo_public_2025_electric_match_check.csv`
- 종로구 전기 검증 결과:
  - 2025년 행: 105,419행
  - 2025년 고유 필지: 8,992개
  - 2025년 12개월 완비 필지: 8,542개
  - 종로구 공공기관 필지(`parcel_final.csv` 기준): 22개
  - 2025년 전기사용량 exact key 매칭: 20개
  - 매칭률: 90.91%
  - 매칭된 20개 중 19개는 12개월 데이터 보유
  - 매칭 실패:
    - 한국문화예술위원회 `아르코예술극장` / `서울특별시 종로구 동숭동 1-111`
    - 한국방송통신대학교 `02. 나눔관` / `서울특별시 종로구 동숭동 169-9`
  - 산출물: `outputs/tables/jongno_public_2025_electric_match_check.csv`
- 중구 전기 검증 결과:
  - 2025년 행: 87,883행
  - 2025년 고유 필지: 7,513개
  - 2025년 12개월 완비 필지: 7,109개
  - 중구 공공기관 필지(`parcel_final.csv` 기준): 24개
  - 2025년 전기사용량 exact key 매칭: 22개
  - 매칭률: 91.67%
  - 매칭된 22개 중 20개는 12개월 데이터 보유
  - 매칭 실패:
    - 서울특별시 `시의회사무처 본관` / `서울특별시 중구 태평로1가 60-1`
    - 문화체육관광부 `명동예술극장` / `서울특별시 중구 명동1가 54`
  - 산출물: `outputs/tables/jung_public_2025_electric_match_check.csv`
- 중랑구 전기 검증 결과:
  - 2025년 행: 60,072행
  - 2025년 고유 필지: 5,083개
  - 2025년 12개월 완비 필지: 4,921개
  - 중랑구 공공기관 필지(`parcel_final.csv` 기준): 8개
  - 2025년 전기사용량 exact key 매칭: 7개
  - 매칭률: 87.50%
  - 매칭 실패: 서울특별시 `중랑청소년수련관(본관)` / `서울특별시 중랑구 면목동 378-5`
  - 산출물: `outputs/tables/jungnang_public_2025_electric_match_check.csv`
- 배치 요약 산출물:
  - `outputs/tables/district_2025_electric_match_batch_yeongdeungpo_jongno_jung_jungnang_summary.csv`
- 해석 주의:
  - 영등포구 `영등포역`, 한국방송통신대학교 `06. 남부학습센터(구관)`, 종로구 서울대학교병원 `장례식장 37`, `서울대학교병원 임상의학연구동`, 서울대학교 `35(의생명동물자원연구동)`, 한국방송통신대학교 `03. 디지털미디어센터`, 중구 `한국관광공사`, `그래뱅 박물관(구 서울특별시청 을지로별관)`, `한국전력공사 서울본부`, `서울역사`는 전기 EUI가 과도하게 낮게 계산되어 부분계량, 계량 누락, 면적 과대 집계 가능성을 확인해야 한다.

### 2026-06-17 서울 25개구 2025년 전기에너지 매칭 산출물 완료 확인

- `outputs/tables/*_public_2025_electric_match_check.csv` 파일 기준으로 서울 25개 자치구 전기 매칭 산출물이 모두 생성되었는지 확인했다.
- 기대 자치구 수: 25개
- 존재하는 전기 매칭 산출물: 25개
- 누락 자치구: 없음
- 다음 단계:
  - 구별 산출물을 하나의 2025년 전기 통합 테이블로 결합한다.
  - 고EUI/저EUI 품질 플래그를 표준화한다.
  - 2026년 1~2월 연환산 기반 분석을 2025년 실측 전기 사용량 기반 분석으로 교체한다.
  - 영등포구 가스 자료 등 가스 파일은 전기 분석과 분리하여 추후 전기+가스 통합 에너지 지표 설계 시 활용한다.

### 2026-06-17 서울 24개구 2025년 가스에너지 샘플 매칭 검증

- 사용자 제공 파일:
  - `/Users/ryujihyeon/Desktop/TalkFile_2025 전기 가스에너지/건물에너지_가스_2025_11110_종로구.csv` 등 24개구 가스 CSV
  - 영등포구 가스 파일은 앞서 처리했으므로 이번 배치에서는 제외했다.
- 작업 중 오류/처리:
  - `Desktop/TalkFile_2025 전기 가스에너지` 폴더 전체 목록 조회는 macOS/샌드박스 권한 문제로 `PermissionError: Operation not permitted`가 발생했다.
  - 해결: 사용자 첨부 파일의 개별 절대경로를 직접 읽는 방식으로 전환했고, 24개 파일은 모두 정상 처리했다.
  - 검산 중 시스템 `python3`에는 `pandas`가 없어 `ModuleNotFoundError: No module named 'pandas'`가 발생했다. 이후 Codex 번들 Python으로 재실행하여 정상 검산했다.
- 데이터 구조:
  - 24개 파일 모두 영문 컬럼 스키마(`SGG_CD`, `STDG_CD`, `MNO`, `SNO`, `USE_YM`, `USGQTY`)로 처리했다.
  - 제공 파일은 `202501`~`202512` 12개월 자료이다.
  - 가스 사용량 단위는 원천자료의 `USGQTY`를 그대로 사용했다. 전기 EUI와 직접 동일 단위로 비교하지 않고, 추후 환산계수 적용 또는 별도 가스 지표로 처리해야 한다.
- 배치 검증 결과:
  - 처리 자치구: 24개
  - 공공기관 필지(`parcel_final.csv` 기준): 308개
  - 2025년 가스사용량 exact key 매칭: 248개
  - 단순 합산 매칭률: 80.52%
  - 매칭된 건 중 12개월 데이터 보유: 230개
- 낮은 매칭률 구:
  - 광진구: 7개 중 3개 매칭, 42.86%
  - 성동구: 13개 중 6개 매칭, 46.15%
  - 양천구: 11개 중 6개 매칭, 54.55%
  - 관악구: 12개 중 8개 매칭, 66.67%
  - 성북구: 9개 중 6개 매칭, 66.67%
  - 강북구: 9개 중 6개 매칭, 66.67%
  - 동작구: 7개 중 5개 매칭, 71.43%
  - 노원구: 18개 중 13개 매칭, 72.22%
- 높은 매칭률 구:
  - 동대문구, 도봉구, 마포구, 금천구는 100.00% 매칭
  - 강남구 96.30%, 송파구 94.12%, 서대문구 92.31%
- 생성 산출물:
  - 구별 산출물: `outputs/tables/*_public_2025_gas_match_check.csv`
  - 배치 요약: `outputs/tables/district_2025_gas_match_batch_24districts_excluding_yeongdeungpo_summary.csv`
- 전체 가스 산출물 완료 확인:
  - 앞서 생성한 `outputs/tables/yeongdeungpo_public_2025_gas_match_check.csv`까지 포함하면 서울 25개 자치구 가스 매칭 산출물이 모두 존재한다.
  - 기대 자치구 수: 25개
  - 존재하는 가스 매칭 산출물: 25개
  - 누락 자치구: 없음
- 해석 주의:
  - 가스 미매칭은 반드시 오류를 의미하지 않는다. 공공기관이 전기식 냉난방, 지역난방, 중앙열원, 다른 필지의 계량기, 또는 가스 미사용 건물일 수 있다.
  - 가스 자료는 전기처럼 모든 공공기관 건물에 보편적으로 존재하지 않을 수 있으므로, 정책표에서는 `가스 미매칭`, `월수 부족`, `가스 미사용 가능`, `계량경계 불일치 가능`을 분리해 표시해야 한다.
  - 전기+가스 통합 지표를 만들 때는 `USGQTY` 원단위를 그대로 합산하지 말고, kWh 환산 또는 TOE/배출량 환산계수 적용 후 통합해야 한다.

### 2026-06-17 2025년 실측 전기/가스 기반 재분석

- 목적:
  - 기존 2026년 1-2월 자료 기반 연환산 추정치를 2025년 1-12월 실측 전기 사용량으로 대체했다.
  - 가스 자료는 25개구 매칭 산출물로 통합하되, 원단위가 전기와 다르므로 정책 우선순위는 전기 EUI 중심으로 유지했다.
- 코드 변경:
  - `src/08_integrate_2025_energy_outputs.py` 추가
    - `outputs/tables/*_public_2025_electric_match_check.csv` 25개구 전기 산출물과 `*_public_2025_gas_match_check.csv` 25개구 가스 산출물을 통합한다.
    - 산출물: `data/processed/energy_2025_public_integrated.csv`
    - 요약 산출물: `outputs/tables/energy_2025_public_integrated_summary.csv`
  - `src/03_preprocess_energy.py` 수정
    - `data/processed/energy_2025_public_integrated.csv`가 있으면 이 파일을 우선 사용한다.
    - 2025년 실측 전기 사용량은 `annual_electric_kWh`로 사용하고, `annualization_factor=1.0`으로 둔다.
    - 기존 월별 원자료 기반 연환산 로직은 통합파일이 없을 때의 fallback으로 유지한다.
  - `src/06_policy_outputs.py` 수정
    - 정책표 컬럼명을 `현재 EUI(연환산)`에서 `현재 EUI(2025 실측)`으로 변경했다.
  - `src/07_generate_first_report.py` 수정
    - 보고서 문구를 2025년 실측 전기자료 기반 분석으로 갱신했다.
- 작업 중 오류/처리:
  - 첫 통합 실행에서 초기 산출물 일부가 `annual_electric_kWh_2025`, `months` 컬럼명을 사용해 `missing 2025 electric usage/month columns` 오류가 발생했다.
  - 해결: 통합 스크립트가 초기 산출물 컬럼명과 후기 산출물 컬럼명을 모두 인식하도록 보강했다.
  - 번들 Python에는 `matplotlib`이 없어 군집/시각화 스크립트 실행 시 `ModuleNotFoundError: No module named 'matplotlib'`가 발생했다.
  - 해결: 프로젝트 `.venv/bin/python`으로 파이프라인을 재실행했다.
- 2025년 통합 에너지 요약:
  - 통합 필지 행: 326개
  - 2025년 전기 매칭 필지: 301개
  - 2025년 전기 12개월 완비 필지: 294개
  - 2025년 가스 매칭 필지: 264개
  - 2025년 가스 12개월 완비 필지: 245개
  - 전기 월수 부족 또는 전기 미매칭 포함 부분연도/미완비 후보: 32개
- 재분석 실행:
  - `.venv/bin/python src/04_cluster_buildings.py`
  - `.venv/bin/python src/03_preprocess_energy.py`
  - `.venv/bin/python src/05_dea_efficiency.py`
  - `.venv/bin/python src/06_policy_outputs.py`
  - `.venv/bin/python src/07_generate_first_report.py`
- 재분석 결과:
  - 군집 수: 7
  - 군집 분포: 145, 55, 50, 24, 21, 16, 15
  - 분석 행: 301개
  - DEA 분석 행: 301개
  - 매칭 필지 대비 에너지 결합률: 92.33%
  - 분석 행 기준 부분연도 행: 7개
  - 전기 EUI 중앙값: 43.09 kWh/㎡
  - DEA 점수 중앙값: 0.0052
- 갱신 산출물:
  - `data/processed/energy_2025_public_integrated.csv`
  - `data/processed/analysis_dataset.csv`
  - `data/processed/analysis_dea.csv`
  - `outputs/tables/policy_recommendation_table.csv`
  - `outputs/tables/benchmark_matching_table.csv`
  - `outputs/tables/first_report_summary.csv`
  - `outputs/reports/first_report.md`
  - `outputs/figures/eui_dea_priority_scatter.png`
  - `outputs/figures/policy_saving_top10.png`
- 해석 주의:
  - 정책 우선순위 상위에 `서울월드컵경기장 주경기장`, `디지털미디어시티역`, `구로구청`처럼 면적 또는 계량경계 불일치가 이미 의심되는 시설이 포함된다.
  - 다음 단계에서는 고EUI/저EUI 품질 플래그를 정책표에 직접 반영하고, 면적/계량경계 불일치 의심 시설을 별도 검토 또는 후보 제외 처리해야 한다.

### 2026-06-17 전기+가스 TOE 기반 총에너지 EUI 전환

- 변경 목적:
  - 전기 단독 EUI(`kWh/㎡`)가 아니라 전기와 가스를 같은 에너지 단위로 환산한 총에너지 EUI를 대표 효율지표로 사용한다.
  - 가스 사용량은 원천 API 정의서 확인 전까지 `m3` 또는 `Nm3` 기준으로 추정하고, 도시가스 환산계수 `0.00094 toe/unit`을 적용한다.
  - 전기는 `0.000086 toe/kWh`를 적용한다.
- 코드 변경:
  - `src/03_preprocess_energy.py`
    - `gas_unit_assumption = m3_or_Nm3`
    - `gas_toe_factor = 0.00094`
    - `gas_missing_treated_as_zero` 컬럼 추가
    - `EUI_total_TOE_m2 = 총에너지_TOE / 연면적`을 대표 EUI로 유지한다.
  - `src/05_dea_efficiency.py`
    - DEA 입력 에너지를 `annual_electric_kWh`에서 `총에너지_TOE`로 변경했다.
  - `src/06_policy_outputs.py`
    - 정책 우선순위, 군집 내 EUI 분위수, 벤치마킹 EUI, 예상 절감량을 `EUI_total_TOE_m2`와 `예상절감_TOE` 기준으로 변경했다.
    - 정책표 컬럼명을 `현재 EUI(총에너지 toe/㎡)`, `예상 절감량(toe)`로 변경했다.
    - 군집별 EUI 박스플롯, 연면적-에너지 산점도, 상관 히트맵도 총에너지 TOE 기준으로 갱신했다.
  - `src/07_generate_first_report.py`
    - 보고서 본문, 용도별 요약, 정책 후보표, 시각화 축 라벨을 총에너지 EUI 기준으로 갱신했다.
- 재실행:
  - `.venv/bin/python src/03_preprocess_energy.py`
  - `.venv/bin/python src/05_dea_efficiency.py`
  - `.venv/bin/python src/06_policy_outputs.py`
  - `.venv/bin/python src/07_generate_first_report.py`
- 재분석 결과:
  - 분석 행: 301개
  - DEA 분석 행: 301개
  - 총에너지 EUI 중앙값: 0.02326 toe/㎡
  - DEA 점수 중앙값: 0.00854
  - 정책표: `outputs/tables/policy_recommendation_table.csv`
  - 보고서: `outputs/reports/first_report.md`
- 해석 주의:
  - 가스 단위는 현재 `m3 또는 Nm3` 추정이므로, 최종 제출 전 원천 API 정의서에서 `USGQTY` 단위를 확인해야 한다.
  - 가스 미매칭은 가스 미사용, 전기식 냉난방, 지역난방, 중앙열원, 다른 필지 계량 등 여러 가능성이 있으므로 현재는 0으로 처리하되 품질 플래그를 확인해야 한다.
  - 총에너지 EUI 전환 후 `노원청소년센터`, `서울월드컵경기장 주경기장`, `서대문구청`처럼 매우 큰 EUI가 나타나는 시설은 실제 비효율 확정이 아니라 면적/계량경계/가스 사용량 단위 검증 우선 후보로 해석한다.

### 2026-07-07 총에너지 EUI 지도 시각화

- 목적:
  - 총에너지 EUI와 정책 우선순위 결과를 지도 위에서 검토할 수 있도록 시각화한다.
- 신규 스크립트:
  - `src/09_create_efficiency_map.py`
- 좌표 처리:
  - 현재 `analysis_dea.csv`에는 시설별 위도/경도 컬럼이 없다.
  - 따라서 서울 25개 자치구 중심점을 기준으로 시설 점을 자치구 안에서 분산 배치했다.
  - 이 위치는 실제 건물 좌표가 아니며, 검토/발표용 개략 위치 시각화로만 사용한다.
- 시각화 내용:
  - HTML 지도:
    - `outputs/maps/public_energy_efficiency_map.html`
    - 전체 분석 시설 301건
    - 자치구 요약 레이어
    - 정책 우선순위 TOP10 별표 레이어
    - 팝업 항목: 시설명, 기관, 용도, 주소, 자치구, 연면적, 총에너지 TOE, 총에너지 EUI, DEA 점수, 정책순위, 예상 절감량
  - 지도용 포인트 테이블:
    - `outputs/tables/map_visualization_points.csv`
    - `map_lat`, `map_lon`, `map_position_note` 포함
  - 정적 미리보기:
    - `outputs/figures/public_energy_efficiency_map_preview.png`
- 실행:
  - `.venv/bin/python src/09_create_efficiency_map.py`
- 실행 중 경고:
  - `urllib3` LibreSSL 경고가 발생했으나 지도 생성에는 영향이 없었다.
  - matplotlib font cache 경고가 발생했으나 PNG 생성에는 영향이 없었다.
- 다음 보완:
  - 실제 건물 좌표가 필요하면 도로명주소/지번주소 지오코딩 API로 `위도`, `경도` 컬럼을 추가한 뒤 같은 스크립트에서 실제 좌표를 우선 사용하도록 확장한다.
  - 정확한 위치가 확보되기 전까지 지도에는 반드시 `자치구 중심점 기반 분산 배치` 주의 문구를 유지한다.

### 2026-07-07 실제 건물 좌표 지오코딩 준비

- 목적:
  - 지도 시각화를 자치구 중심점 기반 임시 배치에서 실제 건물 위치 기반 배치로 전환한다.
- 신규 스크립트:
  - `src/10_geocode_building_locations.py`
- 처리 방식:
  - 우선 로컬 `서울시 문화공간 정보.csv`의 `위도`, `경도`를 보수적으로 매칭한다.
  - 문화공간 좌표는 주소 exact match 또는 같은 자치구 내 시설명 exact match일 때만 사용한다.
  - 이름만 같은 다른 자치구 시설이 잘못 붙지 않도록 같은 자치구 조건을 추가했다.
  - 이후 `KAKAO_REST_API_KEY`, `NAVER_CLIENT_ID/NAVER_CLIENT_SECRET`, `VWORLD_API_KEY` 중 사용 가능한 키가 있으면 남은 주소를 API로 지오코딩한다.
- 현재 실행 결과:
  - 로컬 좌표 매칭: 26건 / 301건
  - `KAKAO_REST_API_KEY`를 설정한 뒤 재실행했으나 Kakao 주소 API에서 `HTTP Error 403: Forbidden`이 발생했다.
  - 403 발생 후 Kakao provider를 비활성 처리하고, 로컬 좌표 26건만 유지했다.
  - 이후 `VWORLD_API_KEY`를 `config/.env`에 추가하고 재실행했다.
  - VWorld 지번주소 지오코딩으로 남은 275건을 보강하여 최종 301건 / 301건 실제 좌표를 확보했다.
  - 실제 좌표 미확보: 0건
- 산출물:
  - `data/processed/analysis_dea_geocoded.csv`
  - `outputs/tables/building_location_geocoded.csv`
  - `outputs/tables/building_location_needs_geocode.csv`
  - `outputs/tables/building_location_geocode_errors.csv`
  - `outputs/tables/map_visualization_points.csv`
  - `outputs/maps/public_energy_efficiency_map.html`
- 지도 스크립트 변경:
  - `src/09_create_efficiency_map.py`가 `analysis_dea_geocoded.csv`를 우선 사용한다.
  - 실제 좌표가 있는 시설은 실제 위치에 표시하고, 좌표가 없는 시설은 기존처럼 자치구 중심점 기반 분산 배치로 표시한다.
  - `has_actual_coord`, `geocode_source`, `geocode_confidence`, `map_position_note`를 지도용 포인트 테이블에 포함한다.
- 최종 지도 상태:
  - `outputs/tables/map_visualization_points.csv`의 `has_actual_coord=True`: 301건
  - 좌표 범위: 위도 37.4484~37.6648, 경도 126.7944~127.1581
  - `outputs/maps/public_energy_efficiency_map.html`은 전체 시설을 실제 건물 위치 기반으로 표시한다.
  - `outputs/figures/public_energy_efficiency_map_preview.png`도 실제 좌표 기반으로 갱신했다.
- 다음 작업:
  - Kakao Developers의 403 원인은 별도 확인 대상으로 남긴다. 현재 분석 지도는 VWorld 좌표를 기준으로 사용한다.
  - 향후 주소/매칭 데이터가 바뀌면 `.venv/bin/python src/10_geocode_building_locations.py`와 `.venv/bin/python src/09_create_efficiency_map.py`를 재실행한다.

### 2026-07-07 공문서형 통계분석 보고서 재작성

- 목적:
  - 기존 1차 보고서보다 산출 figure를 많이 포함하고, 공공기관 제출 또는 내부 검토에 적합한 문체로 통계분석 보고서를 재작성한다.
- 신규 스크립트:
  - `src/11_generate_statistical_report.py`
- 생성 산출물:
  - `outputs/reports/statistical_analysis_report_official.md`
- 보고서 구성:
  - 보고 목적
  - 분석 범위 및 주요 지표
  - 자료 구축 및 매칭 결과
  - 군집분석 결과
  - 총에너지 EUI 및 효율성 분석
  - 공간분포 분석
  - 정책 우선 검토 후보
  - 종합 검토 의견
  - 향후 조치사항
  - 첨부 및 산출물
- 포함 시각화:
  - `reference_use_distribution.png`
  - `elbow_method.png`
  - `silhouette_score.png`
  - `cluster_distribution.png`
  - `cluster_eui_boxplot.png`
  - `eui_dea_priority_scatter.png`
  - `area_energy_scatter.png`
  - `correlation_heatmap.png`
  - `public_energy_efficiency_map_preview.png`
  - `policy_saving_top10.png`
- 포함 표:
  - 주요 지표 요약
  - 용도별 분석 현황
  - 군집별 주요 용도 구성
  - 정책 우선순위 TOP10
- 실행:
  - `.venv/bin/python src/11_generate_statistical_report.py`
- 결과:
  - 보고서 길이: 160행
  - 총 10개 figure를 본문에 삽입했다.
  - `pandoc`, `python-docx`가 현재 환경에 없어 Word 문서 변환은 수행하지 않았다.

### 2026-07-07 Word 보고서 변환 환경 구성 및 DOCX 생성

- 목적:
  - 공문서형 통계분석 보고서 Markdown 산출물을 Word 문서로 변환하여 제출/검토용 파일로 활용한다.
- 설치/확인:
  - Homebrew로 `pandoc 3.10` 설치를 완료했다.
  - 프로젝트 `.venv`에 `python-docx 1.2.0` 설치를 완료했다.
- 신규 스크립트:
  - `src/12_convert_report_to_docx.py`
- 입력:
  - `outputs/reports/statistical_analysis_report_official.md`
- 생성 산출물:
  - `outputs/reports/statistical_analysis_report_official.docx`
- 처리 내용:
  - `pandoc`으로 Markdown 본문과 figure 이미지를 DOCX로 변환한다.
  - `python-docx`로 한글 글꼴, 여백, 제목/본문 스타일, 표 머리행, 그림 최대폭, 문서 footer를 정리한다.
  - 정책 우선순위 TOP10 표는 Word 지면에서 과도하게 줄바꿈되지 않도록 반복 권고 문구를 `정밀진단 등 우선 검토`로 압축하고 열 너비를 보정했다.
- 검증:
  - Documents 렌더러로 DOCX를 PNG/PDF로 렌더링했다.
  - 렌더링 산출물:
    - `outputs/reports/statistical_analysis_report_official_render/page-*.png`
    - `outputs/reports/statistical_analysis_report_official_render/statistical_analysis_report_official.pdf`
  - 대표 페이지 확인 결과 제목부, 주요 figure, 정책 우선순위 표가 페이지 밖으로 밀리거나 겹치지 않았다.
- 실행:
  - `.venv/bin/python src/12_convert_report_to_docx.py`
  - `/Users/ryujihyeon/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 /Users/ryujihyeon/.codex/plugins/cache/openai-primary-runtime/documents/26.630.12135/skills/documents/render_docx.py outputs/reports/statistical_analysis_report_official.docx --output_dir outputs/reports/statistical_analysis_report_official_render --emit_pdf`
- 실행 중 오류 및 조치:
  - 오류: `KeyError: "no style with name 'Table Grid'"`
    - 원인: pandoc 생성 DOCX의 Word 표 스타일명이 환경별로 다르게 존재할 수 있음.
    - 조치: `Table Grid`, `TableGrid`, `Grid Table 1 Light` 중 존재하는 스타일만 적용하고, 없으면 직접 표 서식만 적용하도록 수정했다.
  - 문제: `--number-sections` 사용 시 원문 장 번호와 자동 번호가 중복되어 `1.1 1. 보고 목적`처럼 표시됨.
    - 조치: Word 변환 스크립트에서 자동 목차/자동 장 번호 옵션을 제거했다.
  - 문제: 정책 우선순위 TOP10 표의 `개선 권고사항` 열이 좁아져 단어 단위로 세로 줄바꿈됨.
    - 조치: Word 변환 단계에서 권고 문구를 압축하고 열 너비 및 글자 크기를 조정했다.
