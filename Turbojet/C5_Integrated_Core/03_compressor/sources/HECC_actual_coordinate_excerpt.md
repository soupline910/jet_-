# Actual published HECC Design-Intent geometry text excerpts

Source H2: NASA/CR-2014-218114/REV1, AppendixC pp213–283. Units inches; R*theta uses radians (H3 Sec4.1/6.1). These are source text excerpts, not C5 geometry. No file here is a validated CAD reconstruction. The multi-column PDF extraction and loops require comparison against original pages or archive files before use.

Appendix C.—Hot Coordinates This appendix contains all hot coordinates which define the flowpath, impeller blades, diffuser vanes and EGVs. These coordinates are used to create CFD grids. The coordinates are given in a cylindrical coordinate system, with x coordinate line being the axis of rotation. The origin of the coordinate system (x=0) is set to the leading edge of the main blade of the impeller.

C.1 Flowpath

The flowpath is defined by the curves of the hub and the shroud parts of the flow passage from the inlet to the outlet after EGV. They are expressed in x and r coordinates and begins and ends where the CFD domain begins and ends.


```text
TABLE C.1.—FLOW PATH—HUB 
X R X R X R 
-5.000000 2.480000 -2.720937 1.674509 -0.869580 1.500169 
-4.925503 2.444484 -2.666281 1.662600 -0.819300 1.502472 
-4.851822 2.409945 -2.611931 1.651132 -0.768956 1.505166 
-4.778956 2.376383 -2.557875 1.640102 -0.718538 1.508255 
-4.706878 2.343769 -2.504103 1.629502 -0.668035 1.511741 
-4.635567 2.312075 -2.450602 1.619330 -0.617437 1.515627 
-4.565003 2.281276 -2.397363 1.609579 -0.566734 1.519916 
-4.495174 2.251348 -2.344373 1.600247 -0.515916 1.524612 
-4.426060 2.222263 -2.291623 1.591329 -0.464972 1.529719 
-4.357646 2.193999 -2.239100 1.582820 -0.413893 1.535239 
-4.289915 2.166529 -2.186796 1.574718 -0.362667 1.541179 
-4.222852 2.139832 -2.134697 1.567018 -0.311284 1.547542 
-4.156442 2.113885 -2.082795 1.559719 -0.259734 1.554333 
```

```text
TABLE C.3.—IMPELLER MAIN BLADE—SECTION 1 
X R*θ R X R*θ R 
5.265840 8.369107 8.491524 5.051690 5.245493 6.148939 
5.265822 8.370171 8.490389 5.026255 5.084717 6.019389 
5.265763 8.372602 8.486653 4.998027 4.924038 5.887640 
5.265629 8.373900 8.479191 4.966726 4.763845 5.753951 
5.265376 8.369505 8.465862 4.932078 4.604534 5.618613 
5.264959 8.355918 8.445458 4.893832 4.446549 5.481969 
5.264369 8.333369 8.419147 4.851705 4.290340 5.344379 
5.263578 8.301677 8.387251 4.805416 4.136284 5.206068 
5.262564 8.260922 8.350018 4.754643 3.984716 5.067264 
5.261296 8.211501 8.307906 4.699144 3.836026 4.928287 
5.259747 8.153574 8.261160 4.638699 3.690599 4.789522 
5.257883 8.087281 8.210032 4.573173 3.548758 4.651432 
5.255694 8.012794 8.154794 4.502501 3.410786 4.514495 
```
