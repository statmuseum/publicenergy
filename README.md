
# 서울시 공공시설 에너지 효율 분석 프로젝트

이 프로젝트는 서울시 공공시설을 대상으로 건물 고유 특성 기반 군집분석, EUI 평가, DEA 효율점수 산정, 저효율 시설 도출, 벤치마킹 매칭 및 정책 제안표 생성을 수행한다.

## 핵심 원칙

- 군집분석에는 EUI를 사용하지 않는다.
- 군집은 연면적, 건물연식, 용도, 건물동수 등 건물 특성으로 구성한다.
- EUI와 DEA는 군집 생성 이후 평가 지표로 사용한다.

## 실행 순서

1. `python src/01_build_parcel_list.py`
2. `python src/04_cluster_buildings.py`
3. `python src/02_collect_energy_api.py`
4. `python src/03_preprocess_energy.py`
5. `python src/05_dea_efficiency.py`
6. `python src/06_policy_outputs.py`

자세한 내용은 `WORKFLOW.md`를 확인한다.
