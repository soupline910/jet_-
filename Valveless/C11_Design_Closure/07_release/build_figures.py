#!/usr/bin/env python3
"""Plot already computed conditional results; does not run a solver."""
from pathlib import Path
import csv
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
with (ROOT/'02_nozzle_envelope/results/capacity_envelope.csv').open() as f:
    rows=list(csv.DictReader(f))
sonic=json.loads((ROOT/'02_nozzle_envelope/results/sonic_states.json').read_text())
out=ROOT/'07_release/figures';out.mkdir(exist_ok=True)
fig,ax=plt.subplots(1,2,figsize=(11,4.5),layout='constrained')
for sku,color in [('B-28-SS','#3377aa'),('B-39-SS','#cc7722'),('B-55-SS','#448844')]:
    for temp,style in [(293.15,'-'),(573.15,'--')]:
        rr=[r for r in rows if r['SKU']==sku and float(r['T0_K_assumed'])==temp and float(r['pb_Pa_abs_assumed'])==100000]
        ax[0].plot([float(r['p0_bar_gauge_assumed']) for r in rr],
                   [float(r['mdot_g_s_model']) for r in rr],style+'o',color=color,
                   label=f'{sku}, {temp-273.15:.0f} C',markersize=3)
ax[0].set(xlabel='Local p0 - patm [bar]; not regulator setting',ylabel='Model flow capacity [g/s]',title='Specified pb = 1 bar abs; air-derived CdA')
ax[0].legend(fontsize=8);ax[0].grid(alpha=.2)
for temp,color in [(293.15,'#3377aa'),(573.15,'#cc7722')]:
    rr=[r for r in sonic if r['reservoir']['T_K']==temp]
    ax[1].plot([(r['reservoir']['p_Pa_abs']-101325)/1e5 for r in rr],
               [r['critical']['p_Pa_abs']/1e5 for r in rr],'-o',color=color,label=f'{temp-273.15:.0f} C',markersize=3)
ax[1].set(xlabel='Local p0 - patm [bar]; patm = 1.01325 bar',ylabel='Ideal critical backpressure [bar abs]',title='Choked only below this ideal boundary')
ax[1].legend();ax[1].grid(alpha=.2)
fig.suptitle('Conditional restriction model: engine demand and actual backpressure remain unknown',fontsize=11)
fig.savefig(out/'conditional_capacity.png',dpi=180)
fig.savefig(out/'conditional_capacity.pdf')
plt.close(fig)
print(out/'conditional_capacity.png')
