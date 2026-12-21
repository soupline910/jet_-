# 이전 A 닫힌 경계 대리의 D 재계산 보존

이 폴더는 A가 밸브식 닫힌 경계에서 시트 뒤19.25 mm pocket을 생략한 상태의 완료된 D 재계산을 보존한다. 당시 shared는 변경되지 않았으나 실제 경계 체적이 다르므로 수정 전후 닫힌 결과를 같은 경계로 비교하지 않는다. 새 A가 pocket을 복원한 뒤 현재 results/report를 재계산한다. 이 폴더의 A trace 경로는 당시 canonical 경로이고, trace SHA 및 producer code SHA가 이전 상태를 식별한다. 이전 A 원시 trace/code의 보관 위치는 A의 failed/prior run 장부를 확인한다.

보고서 보존본은 [report_KO.md.snapshot](report_KO.md.snapshot)이다. 링크 문맥과 바이트를 보존하기 위한 스냅샷이므로 현재 보고서처럼 사용하지 않는다.

A 원시값과 producer code는 [이전 A 실행](../../../02_system/historicalR1_closed_chamberfront/)에 보존했다. 현재 결과는 상위 results와 현재 보고서를 본다.
