# 공공기관 대상 범위 검토

## 결론

현재 프로젝트의 기존 `parcel_final.csv`, `clustered_buildings.csv`, `analysis_dea.csv`, 정책 제안표는 **공공기관 확정 분석 결과가 아니라 용도 기반 공공시설 후보 분석 결과**다.

건축물대장 표제부 원천 파일에는 `기관`, `시설명`, `소유자`, `관리주체` 같은 공공기관 판별 컬럼이 없다. 따라서 `업무시설`, `교육연구시설`, `의료시설` 같은 용도만으로 필터링하면 민간 업무시설, 민간 병원, 민간 학교·학원, 사립 시설이 함께 들어갈 수 있다.

## PDF 참고 사항

제공 PDF `TalkFile_seoul_public_building_energy_first_report_v2_potential_users.pdf`의 기준은 다음과 다르다.

- 분석대상: 서울 소재 확정 공공건축물 739건
- 회귀모형 사용 대상: EUI 결측 및 이상치 검토 후 689건
- 원자료: 국토안전관리원 공공건축물 에너지 소비량
- 주요 식별 컬럼: `기관`, `시설명`, `기관유형`, `용도`
- 보정 변수: 잠재이용인구, 잠재이용밀도, 노후도, 냉난방면적비, 층수, 자치구, 용도, 기관유형

즉, PDF는 이미 공공건축물로 확정된 원자료를 사용한다. 현재 프로젝트처럼 건축물대장 용도만으로 대상을 만든 방식과 다르다.

## 반영한 코드 원칙

`src/01_build_parcel_list.py`는 이제 기본값에서 확정 공공건축물 목록을 요구한다.

필요 파일:

```text
data/raw/public_buildings_reference.csv
```

허용 매칭 키:

```text
sigunguCd,bjdongCd,bun,ji
```

또는

```text
대지위치
주소
소재지
```

권장 메타데이터:

```text
기관
시설명
기관유형
용도
```

확정목록이 없으면 기본 실행은 중단된다.

```bash
python src/01_build_parcel_list.py
```

오류 메시지:

```text
공공기관 분석에는 확정 공공건축물 목록이 필요합니다.
data/raw/public_buildings_reference.csv 파일을 추가하세요.
```

기존 용도 기반 후보 분석만 재현하려면 명시적으로 legacy 모드를 켜야 한다.

```bash
REQUIRE_PUBLIC_REFERENCE=0 python src/01_build_parcel_list.py
```

## 다음 작업

1. 국토안전관리원 공공건축물 에너지 소비량 원자료 또는 동등한 확정 공공건축물 목록을 `data/raw/public_buildings_reference.csv`로 추가한다.
2. `기관`, `시설명`, `기관유형`, `용도`, 주소 또는 지번코드를 포함한다.
3. `src/01_build_parcel_list.py`부터 파이프라인을 다시 실행한다.
4. 기존 `outputs/tables/policy_recommendation_table.csv`는 공공기관 최종 결과가 아니므로 폐기하거나 legacy 후보 결과로만 표시한다.

