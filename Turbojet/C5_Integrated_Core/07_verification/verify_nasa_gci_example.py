#!/usr/bin/env python3
"""Independent arithmetic replay of NASA spatconv.html's three-grid example."""
import json
import math
from pathlib import Path

f1,f2,f3=.97050,.96854,.96178
r=2.0
p=math.log((f3-f2)/(f2-f1))/math.log(r)
extrapolated=f1+(f1-f2)/(r**p-1)
gci12=1.25*abs((f1-f2)/f1)/(r**p-1)
gci23=1.25*abs((f2-f3)/f2)/(r**p-1)
out={"source":"https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html#Example Grid Convergence Study","scope":"NASA example arithmetic; not C5 GCI or validation","finest_to_coarsest_quantity":[f1,f2,f3],"h":[1,2,4],"p":p,"Richardson_extrapolated":extrapolated,"GCI12_percent":gci12*100,"GCI23_percent":gci23*100,"asymptotic_ratio":gci23/(r**p*gci12),"checks":{"p_published_rounding":abs(p-1.786170)<1e-6,"GCI12_published_percent_rounding":abs(100*gci12-.103083)<1e-6,"GCI23_published_percent_rounding":abs(100*gci23-.356249)<1e-6}}
out["status"]="PASS" if all(out["checks"].values()) else "FAIL"
Path(__file__).with_name("NASA_GCI_example_replay.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(out))
