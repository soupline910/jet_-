계측된 solver job 경과 합계는 1626.531초이다. 전체 프로세스 timer가 없는 추가 저차 실행4건은 두 묶음의 기록된 시간 구간으로만 제한했다. 그 상한을 각각 한 번씩 예약한 보수적 예산 합계는 2216.508초 /7200초이며, 계측·구간 하한 합계는 1634.124초다. 상한과 하한은 정확한 실제 총 runtime이나 확률 신뢰구간이 아니다. 묶음에 포함된 수치 구간 timer를 중복 가산하지 않았다.

무거운 job은 하나씩 실행했고 경량 저차 재계산도 예산에 포함했다. 각 비용의 measured/upper-bound 의미와 근거 receipt는 summary.json에 있다. 총합은 전체 대화 시간이나 agent 분석 시간이 아니다.

| 수학적 관 사례 | 셀 수 | 메시 경과(s) | solver 경과(s) | 표본 peak RSS(MiB) | 저장 case(MiB) |
|---|---:|---:|---:|---:|---:|
| tube_simplewave_n50 | 50 | 0.4059 | 2.3610 | 93.86 | 7.21 |
| tube_simplewave_n100 | 100 | 0.4058 | 3.1555 | 93.53 | 11.37 |
| tube_simplewave_n200 | 200 | 0.4061 | 5.1361 | 93.82 | 19.99 |

고정1m 주기 관,0.4ms,200 step에 대한 측정이다. 초기 native pilot은200step/180초 제한 안에서 끝났다. 50/100/200셀의 작은 문제는 라이브러리·기동 비용이 지배하므로 RSS/셀이나 시간/셀을 실제3D·회전·접촉FSI에 선형 외삽하지 않는다. 첫 step의 solver CPU 누적값, 출력과 마지막 상태 크기는 summary.json에 있다. 별도 기동 stopwatch는 측정하지 않았다.

실제 cgroup limit16GiB, admission 상한12GiB, CPU quota4, 초기 디스크 reserve2GiB를 사용했다. 이미 존재한 원시 archive는 free에서 다시 빼지 않았다. 각 job 시작·종료·실행 중 자원 표본과 보수적 증가량은 jobs/*.json에 있다. Process-group RSS는0.2초 표본 peak이며 순간 최대값 보장이 아니다. 총 cgroup 사용량으로 admission/감시했고 라이브러리 중복 RSS를 전체 메모리로 대체하지 않았다.

초기 메모리가 상한을 넘었을 때 프로젝트 regular file에 POSIX_FADV_DONTNEED를 요청하고 실제 cgroup 사용량을 다시 측정했다. cgroup 제한 변경이나 사용량에서 cache를 임의 차감하지 않았다. metadata_corrections.json은 초기 polling 최종시각 오류를 원문 보존 상태로 정정한다. preflight_failures.json과 실패 native 로그도 남겼다.

재시작 시험은 FAIL이다. 보관된 checkpoint를 성공한 장기 continuation으로 부르지 않는다. 새 actual3D/FSI는 새 두 수준 pilot과 적합성 검증이 필요하며, 이 campaign의 남은 wall budget만으로 실행 가능하다고 단정하지 않는다.
