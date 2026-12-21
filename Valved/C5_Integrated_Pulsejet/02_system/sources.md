# A 근거와 적용 범위

열람일 2026-10-22. 원문/검색 발췌는 `source_evidence/`에 보존한다.
논문 수치에서 손실계수나 작동 주파수를 이 엔진으로 보정하지 않았다.

| ID | 출처·정확한 위치 | 확인한 내용 | 여기서 적용하는 조건·제한 |
|---|---|---|---|
| A-S01 | Harold Levine, Julian Schwinger (1948), *On the Radiation of Sound from an Unflanged Circular Pipe*, Physical Review 73, 383. [DOI](https://doi.org/10.1103/PhysRev.73.383), APS 초록 마지막 문장 | 저주파 무플랜지 관의 끝 보정 0.6133 반지름, 축대칭 평면파 전파 | 개별 원형 입구의 저주파·선형 근사. 가까운 두 입구 사이의 상호 방사 임피던스·외부 제트·평균류 없음 |
| A-S02 | M. Atig, J.-P. Dalmont, J. Gilbert (2004), *Termination impedance of open-ended cylindrical tubes at high sound pressure level*, C. R. Mecanique 332, 299–304. [DOI](https://doi.org/10.1016/j.crme.2004.02.008), [원문 PDF](https://comptes-rendus.academie-sciences.fr/mecanique/item/10.1016/j.crme.2004.02.008.pdf), §2 Eq.(1), p.300–301; §3 실험 조건 | `Zr/Zc=(ka)²/4+ikδ`, δ=.6133a(무플랜지); 무한 플랜지는 `(ka)²/2`, δ=.8216a. 실수부는 방사손실, 허수부는 관성. 진폭이 커지면 끝 박리/와류 비선형 손실 발생 | 그 논문의 반지름 8mm 냉간관·약380Hz 실험을 본 형상의 실측으로 쓰지 않음. 현재 R은 100Hz에서 동결한 **주파수 국소 저항 proxy**이며 전 주파수 인과 방사 모델이 아님. .8216r만 바꾸는 행은 끝 관성만의 민감도이고 완전한 플랜지 경계라고 부르지 않음 |
| A-S03 | F. Nicoud, T. Poinsot (2005), *Thermoacoustic instabilities: Should the Rayleigh criterion be extended to include entropy changes?*, Combustion and Flame 142(1–2), 153–159. [DOI](https://doi.org/10.1016/j.combustflame.2005.02.013), [저자 원고 HAL](https://hal.science/hal-00908285/file/chu-CandF-final.pdf), 초록·§1·§2 및 §3 개요 | 고전 음향에너지는 p/u 변동을 사용하며 Rayleigh 항은 에너지 방정식의 여러 항 중 하나. 엔트로피까지 포함하는 변동에너지가 반응 화염에 필요 | 이 보고서는 일정 평균상태·이상기체·정지 가스의 음향에너지와 외부 강제 열 소스만 다룸. 화염 안정·반응유동 에너지·자립 연소를 Rayleigh 부호만으로 판정하지 않음 |
| A-S04 | D. Durox et al. (2008), *Rayleigh criterion and acoustic energy balance in unconfined self-sustained oscillating flames*, [DOI](https://doi.org/10.1016/j.combustflame.2008.07.016), Introduction의 국소·적분 음향에너지 수지 검색 발췌. 수정 게재 [DOI](https://doi.org/10.1016/j.combustflame.2008.10.015) 메타데이터 | 양의 상관만이 아니라 표면 음향 flux와 소산을 넘어야 음향에너지 증가 | 수정문의 전체 수식은 확보하지 못했으므로 이 논문의 특정 실험/에너지계수를 검증 근거로 사용하지 않는다. 본 β=(γ−1)/(γp₀)는 보고서의 선형 방정식에서 직접 유도하고 이산 장부로 검사 |
| A-S05 | 저장소 `Shared/Blender/generate_concepts.py`, `valveless()`/`valved()`, `tube()`/`u_bend()`; 엔진별 원본 README | 챔버·관의 외경/내경, 테이퍼 벽두께, U 중심선, 상징 카세트 및 단절/단차 | 원본은 절개 교육 형상. 그 유체 단절을 연결한 baseline_proxy는 물리 원본의 작동성 증거가 아님. 입력 파일에 원본과 재구성을 구분 |

이산식은 유한체적의 선형 연속/운동량 방정식에서 직접 구성했다. `C=V/(ρc²)`,
`M=∫ρ/A ds`, 입사행렬 B의 내부 flux가 상쇄되므로
`C ṗ=BQ+h`, `M Q̇=−Bᵀp−RQ`에서
`Ė=pᵀh−QᵀRQ`가 성립한다. 이를 특정 논문의 실험으로 검증됐다고 주장하지 않는다.

접근 기록: Firecrawl 검색은 첫 실제 요청에서 계정 크레딧 부족으로 실행되지 않았다.
다른 매개변수로 재시도하지 않았고 Exa 연결의 검색/가져오기로 위 발췌를 확인했다.
NASA 직접 접근은 공통 네트워크 제한으로 사용하지 않았다. APS는 초록을 확인했고,
원문 구독 전체 열람으로 표시하지 않았다. Exa의 Atig PDF 가져오기는 서두 일부만,
동일 PDF 검색 발췌는 §2 Eq.(1)과 실험 조건까지 제공했다.
