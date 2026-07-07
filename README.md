
# 서울시 공공기관 건축물 에너지 효율 분석 프로젝트

이 프로젝트는 서울시 소재 확정 공공건축물을 대상으로 건물 고유 특성 기반 군집분석, EUI 평가, DEA 효율점수 산정, 저효율 시설 도출, 벤치마킹 매칭 및 정책 제안표 생성을 수행한다.

## 핵심 원칙

- 건축물대장 용도만으로 공공기관 여부를 확정하지 않는다.
- `data/raw/public_buildings_reference.csv` 같은 확정 공공건축물 목록을 기준으로 분석 대상을 만든다.
- 군집분석에는 EUI를 사용하지 않는다.
- 군집은 연면적, 건물연식, 용도, 건물동수 등 건물 특성으로 구성한다.
- EUI와 DEA는 군집 생성 이후 평가 지표로 사용한다.

## 필수 입력

공공기관 확정 분석에는 다음 파일이 필요하다.

```text
data/raw/public_buildings_reference.csv
```

이 파일은 `sigunguCd,bjdongCd,bun,ji` 또는 `대지위치/주소/소재지`를 포함해야 하며, `기관`, `시설명`, `기관유형`, `용도` 컬럼을 포함하는 것을 권장한다.

기존 용도 기반 후보 분석만 재현하려면 다음처럼 명시적으로 legacy 모드로 실행한다.

```bash
REQUIRE_PUBLIC_REFERENCE=0 python src/01_build_parcel_list.py
```

## 실행 순서

1. `python src/01_build_parcel_list.py`
2. `python src/04_cluster_buildings.py`
3. `python src/02_collect_energy_api.py`
4. `python src/03_preprocess_energy.py`
5. `python src/05_dea_efficiency.py`
6. `python src/06_policy_outputs.py`

자세한 내용은 `WORKFLOW.md`를 확인한다.
