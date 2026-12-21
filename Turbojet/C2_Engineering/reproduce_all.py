"""Reproduce review calculations, never hardware operation. Python 3.10+."""
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
jobs=[
    ('01_load',['reproduce.py','--check']),
    ('02_cycle',['cycle.py']),
    ('03_rotor',['calculate_rotor.py']),
    ('04_combustion_fuel',['calculate.py']),
    ('05_cost_sourcing',['sum_costs.py']),
    ('06_controls_tests',['analyze.py']),
]
for folder,args in jobs:
    print(f'Checking {folder}',flush=True)
    subprocess.run([sys.executable,*args],cwd=HERE/folder,check=True)
repo=next((p for p in HERE.parents if (p/'Shared/Blender/generate_concepts.py').exists()),None)
if repo:
    subprocess.run([sys.executable,str(HERE/'integration/integrate_checks.py'),
        '--repo',str(repo),'--case',str(HERE/'02_cycle/conditional_case_A.json')],check=True)
else:
    print('C1 geometry audit SKIPPED: source repository layout missing',flush=True)
print('CALCULATIONS_AND_OFFLINE_TESTS_PASS; physical performance remains UNPROVEN')
