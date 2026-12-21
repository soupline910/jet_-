# C8 Fuel and Injector Selection Implementation Plan

> Agentic workers: 담당별 소유 폴더만 수정하고, 공유 입력은 총괄만 변경한다. 사용자가 팀 작업과 실행을 명시했으므로 그 방식으로 진행한다.

**Goal:** 실제 계산과 1차 자료로 C7에 우선 적용할 연료·분사 방식을 선정한다.

**Architecture:** 연료 조사와 분사기 자료 조사는 병렬, 공통 조건/사전 기준은 계산 전에 동결한다. 열역학/기화 계산과 공급 동특성은 순차 실행하며 독립 담당이 원시 출력과 보존식을 다른 코드로 재검산한다.

**Tech Stack:** Python, Cantera/CoolProp(설치 성공 시), NumPy/SciPy, Matplotlib; 저장소 기존 C7 모델은 기준 참조.

**Spec:** DESIGN_SCOPE_KO.md

## Global constraints

- C1–C7/ThreeJS/다른 작업자 파일 보존, 실행 결과는 C8에만 기록.
- 실제 가격/연료 조성/압력 이력/열부하 미정에 임의 확률분포를 주지 않는다.
- 시뮬레이션 설정·물성 및 반응기구 출처/적용범위, 실패와 오차를 보존한다.
- 정확한 분사기 구멍은 목표 유량과 후압/유량계수 없이 확정하지 않는다.

## Review focus

기상/액상 발열량 혼동, 표준체적 기준 혼동, LPG 조성·기화 한계, 역류 제거·가짜 일정유량, 캡을 실제 분사기로 오인하는 문제를 검사한다.

## Tasks

- [x] 1. 기준 및 자원 동결: 00_basis와07_release, 기존 바이트/환경 확인.
- [x] 2. 01_fuels: 1차 자료 표, 연료 조성/상/저장/기화/비용 범위. 02_injectors: 후보 실제 특성·접속·구매 제약과 비교.
- [x] 3. 03_thermochemistry: phase-correct 열역학 및 기화 계산, 원시 상태/수지/solver민감도. 입력/판정 먼저.
- [x] 4. 04_feed_dynamics: 압축성 signed nozzle 유동과 맥동 후압/공급 저장량 모델, dt 민감도·정상해·보존식 검사. 원시 결과 유지.
- [x] 5. 05_selection: 제작/성능/원가를 연결한 후보 선정, 확정 불가 값/시험/구매 규격, PDF/그림.
- [x] 6. 06_independent: 주 계산 함수 재사용 없이 주요 수지/표/출처 검산, 지적 수정 후 재확인.
- [x] 7. 루트 README/보고서·재현 명령·해시·ZIP, 기존 기준 바이트 확인 후 로컬 전달.
