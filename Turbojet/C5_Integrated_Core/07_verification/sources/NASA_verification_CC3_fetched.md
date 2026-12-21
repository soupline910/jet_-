# Verification Assessment
URL: https://www.grc.nasa.gov/www/wind/valid/tutorial/verassess.html

Verification Assessment 

## Verification Assessment

 This page discusses Verification Assessment, which focuses on the methods for Verification of CFD codes and simulation results. 

### Verification

 Verification is defined as:

> The process of determining that a model implementation accurately represents the developer's conceptual description of the model and the solution to the model. (AIAA G-077-1998)

 Verification assessment examines 1) if the computational models are the correct implementation of the conceptual models, and 2) if the resulting code can be properly used for an analysis. The strategy is to identify and quantify the errors in the model implementation and the solution. The two aspects of verification are the verification of a code and the verification of a calculation. The objective of verifying a code is error evaluation, that is, finding and removing errors in the code. The objective of verifying a calculation is error estimation, that is determining the accuracy of a calculation. Each are discussed below.

 Verification has also been described as solving the equations right. It is intended to concern itself more with mathematics rather than engineering. It is intended to look for errors in the programming and implementation of the models.

 Roache considers two aspects of verification: 1) verification of a code and 2) verification of a calculation. These two aspects are described below:

> Verification of a code involves error evaluation, which is, looking for bugs, incorrect implementations of conceptual models, errors in inputs, and other errors in the code and usage. This is typically done by the developers prior to release of the code. First, consistency checks are performed which examine basic relationships expected in the solutions (i.e. mass conservation). Then the code is used to simulate a suite of ``highly accurate'' verification cases. These cases should be analytic or numeric solution to ordinary and partial differential equations. Verification should not performed with experimental data. A grid refinement study should be conducted to bring out potential errors. All the options of the code should be examined. This becomes more complicated as the number of options available within a CFD code increase. Identifying and quantifying each type of error is important because errors can interact and cancel each other - leading to erroneous conclusions in the validation process. One potentially useful method of verification is comparing the results of two codes. However, verification is not a democratic activity and one should watch for comparing with an inaccurate code. The comparison is strengthened when the two codes use differing numerical methods. The following paragraphs discuss specific checks that can be performed as part of a code verification process.

> Verification of a calculation involves error estimation, which is determining the accuracy of a single calculation and putting an error band on the final value. The approach involves peformimg a grid convergence study and determine the observed order of convergence, error bands, and grid convergence indices (GCI).

### Verification Assessment Process

 The process for Verification Assessment of a CFD code and / or simulation can be summarized as: 

1. Examine the Computer Programming of the Code.

 One of the most basic tasks of verification assessment is the review of the computer programming or coding to check for and identify computer programming errors or "bugs". This is done by visually checking the coding and by computationally running subprograms using a test code. This is aided by complete and clear documentation, both internal and external. This step is to directly detect computer programming errors. 

2. Examine Iterative Convergence.

 Verification assessment requires that a simulation demonstrates iterative convergence. Further details can be page entitled Examining Iterative Convergence. 

3. Examine Consistency.

 One should check for consistency in the CFD solution. For example, the flow in a duct should maintain mass conservation through the duct. Further total pressure recovery in an inlet should stay constant or decrease through the duct. 

4. Examine Spatial (Grid) Convergence.

 The CFD simulation results should demonstrate spatial convergence. Further details and methods can be found on the page entitled Examining Spatial (Grid) Convergence. 

5. Examine Temporal Convergence.

 The CFD simulation results should demonstrate temporal convergence. Further details and methods can be found on the page entitled Examining Temporal Convergence. 

6. Compare CFD Results to Highly Accurate Solutions

 The veracity of a code can be examined by comparing the CFD simulation results to highly accurate solution to the models used within the CFD code. This can include analytical solutions, benchmark numerical solutions to ordinary differential equations (ODEs), and benchmark numerical solutions to partial differential equations (PDEs). 

 Responsible NASA Official/Curator: John W. Slater (john.w.slater@nasa.gov)

# Examining Spatial (Grid) Convergence
URL: https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html

Examining Spatial (Grid) Convergence 

### Introduction 

 The examination of the spatial convergence of a simulation is a straight-forward method for determining the ordered discretization error in a CFD simulation. The method involves performing the simulation on two or more successively finer grids. The term grid convergence study is equivalent to the commonly used term grid refinement study. 

 As the grid is refined (grid cells become smaller and the number of cells in the flow domain increase) and the time step is refined (reduced) the spatial and temporal discretization errors, respectively, should asymptotically approaches zero, excluding computer round-off error.

 Methods for examining the spatial and temporal convergence of CFD simulations are presented in the book by Roache. They are based on use of Richardson's extrapolation. A summary of the method is presented here.

 A general discussion of errors in CFD computations is available for background.

 We will mostly likely want to determine the error band for the engineering quantities obtained from the finest grid solution. However, if the CFD simulations are part of a design study that may require tens or hundreds of simulations, we may want to use one of the coarser grids. Thus we may also want to be able to determine the error on the coarser grid.

### Grid Considerations for a Grid Convergence Study

 The easiest approach for generating the series of grids is to generate a grid with what one would consider fine grid spacing, perhaps reaching the upper limit of one's tolerance for generating a grid or waiting for the computation on that grid to converge. Then coarser grids can be obtained by removing every other grid line in each coordinate direction. This can be continued to create additional levels of coarser grids. In generating the fine grid, one can build in the n levels of coarser grids by making sure that the number of grid points in each coordinate direction satisfies the relation

 N = 2 n m + 1

 where m is an integer. For example, if two levels of coarser grids are desired (i.e. fine, medium, and coarse grids) then the number of grid points in each coordinate direction must equal 4 m + 1. The m may be different for each coordinate direction.

 The WIND code has a grid sequencing control that will solve the solution on the coarser grid without having to change the grid input file, boundary condition settings, or the input data file. Further, the converged solution on the coarser grid then can be used directly as the initial solution on the finer grid. This option was originally used to speed up convergence of solutions; however, can be used effectively for a grid convergence study.

 It is not necessary to halve the number of grid points in each coordinate direction to obtain the coarser grid. Non-integer grid refinement or coarsening can be used. This may be desired since halfing a grid may put the solution out of the asymptotic range. Non-integer grid refinement or coarsening will require the generation of a new grid. It is important to maintain the same grid generation parameters as the original grid. One approach is to select several grid spacings as reference grid spacings. One should be the grid spacing normal to the walls. Others may be spacings at flow boundaries, at junctures in the geometry, or at zonal interfaces. Upon picking the ratio as which the grid is to be refined or coarsened, this same ratio is applied to these spacings. The number of grid points are then adjusted according to grid quality parameters, such as grid spacing ratio limits. The surface and volume grids are then generated using the same methods as the original grid. The grid refinement ratio should be a minimum of r >= 1.1 to allow the discretization error to be differentiated from other error sources (iterative convergence errors, computer round-off, etc...).

### Order of Grid Convergence

 The order of grid convergence involves the behavior of the solution error defined as the difference between the discrete solution and the exact solution,

 where C is a constant, h is some measure of grid spacing, and p is the order of convergence. A "second-order" solution would have p = 2.

 A CFD code uses a numerical algorithm that will provide a theoretical order of convergence; however, the boundary conditions, numerical models, and grid will reduce this order so that the observed order of convergence will likely be lower.

 Neglecting higher-order terms and taking the logarithm of both sides of the above equation results in: 

 The order of convergence p can be obtained from the slope of the curve of log(E) versus log(h). If such data points are available, the slope can be read from the graph or the slope can be computed from a least-squares fit of the data. The least-squares will likely be inaccurate if there are only a few data points.

 A more direct evaluation of p can be obtained from three solutions using a constant grid refinement ratio r, 

 The order of accuracy is determined by the order of the leading term of the truncation error and is represented with respect to the scale of the discretization, h. The local order of accuracy is the order for the stencil representing the discretization of the equation at one location in the grid. The global order of accuracy considers the propagation and accumulation of errors outside the stencil. This propagation causes the global order of accuracy to be, in general, one degree less than the local order of accuracy. The order of accuracy of the boundary conditions can be one order of accuracy lower than the interior order of accuracy without degrading the overall global accuracy.

### Asymptotic Range of Convergence

 Assessing the accuracy of code and caluculations requires that the grid is sufficiently refined such that the solution is in the asymptotic range of convergence. The asymptotic range of convergence is obtained when the grid spacing is such that the various grid spacings h and errors E result in the constancy of C,

 C = E / h p 

 Another check of the asymptotic range will be discussed in the section on the grid convergence index.

### Richardson Extrapolation

 Richardson extrapolation is a method for obtaining a higher-order estimate of the continuum value (value at zero grid spacing) from a series of lower-order discrete values.

 A simulation will yield a quantity f that can be expressed in a general form by the series expansion:

 f = f h=0 + g 1 h + g 2 h 2 + g 3 h 3 + ... 

 where h is the grid spacing and the functions g 1, g 2, and g 3 are independent of the grid spacing. The quantity f is considered "second-order" if g 1 = 0.0. The f h=0 is the continuum value at zero grid spacing.

 If one assumes a second-order solution and has computed f on two grids of spacing h 1 and h 2 with h 1 being the finer (smaller) spacing, then one can write two equations for the above expansion, neglect third-order and higher terms, and solve for f h=0 to estimate the continuum value,

 where the grid refinement ratio is:

 r = h 2 / h 1 

 The Richardson extrapolation can be generalized for a p-th order methods and r-value of grid ratio (which does not have to be an integer) as:

 Traditionally, Richardson extrapolation has been used with grid refinement ratios of r = 2. Thus, the above equation simplifies to:

 In theory, the above equations for the Richardson extrapolation will provide a fourth-order estimate of f h=0, if f 1 and f 2 were computed using exactly second-order methods. Otherwise, it will be a third-order estimate. In general, we will consider f h=0 to be p+1 order accurate. Richardson extrapolation can be applied for the solution at each grid point, or to solution functionals, such as pressure recovery or drag. This assumes that the solution is globally second-order in addition to locally second-order and that the solution functionals were computed using consistent second-order methods. Other cautions with using Richardson extrapolation (non-conservative, amplification of round-off error, etc...) are discussed in the book by Roache.

 For our purposes we will assume f is a solution functional (i.e. pressure recovery). The f h=0 is then as an estimate of f in the limit as the grid spacing goes to zero. One use of f h=0 is to report the value as the an improved estimate of f 1 from the CFD study; however, one has to understand the caveats mentioned above that go along with that value. 

 The other use of f h=0 is to obtain an estimate of the discretization error that bands f obtained from the CFD. This use will now be examined.

 The difference between f 1 and f h=0 is one error estimator; however, this requires consideration of the caveats attached to f h=0.

 We will focus on using f 1 and f 2 to obtain an error estimate. Examining the generalized Richardson extrapolation equation above, the second term on the right-hand side can be considered to be an an error estimator of f 1. The equation can be expressed as:

 A 1 = E 1 + O( h p+1, E 1 2) 

 where A 1 is the actual fractional error defined as:

 A 1 = ( f 1 - f h=0 ) / f h=0 

 and E 1 is the estimated fractional error for f 1 defined as:

 where the relative error is defined as:

 This quantity should not be used as an error estimator since it does not take into account r or p. This may lead to an underestimation or overestimation of the error. One could make this quantity artificially small by simply using a grid refinement ratio r close to 1.0.

 The estimated fractional error E 1 is an ordered error estimator and a good approximation of the discretization error on the fine grid if f 1 and f 2 were obtained with good accuracy (i.e. E 1 <1). The value of E 1 may be meaningless if f 1 and f h=0 are zero or very small relative to f 2 -f 1. If such is the case, then another normalizing value should be used in place of f 1.

 If a large number of CFD computations are to be performed (i.e for a DOE study), one may wish to use the coarser grid with h 2. We will then want to estimate the error on the coarser grid. The Richardson extrapolation can be expressed as:

 The estimated fractional error for f 2 is defined as:

 Richardson extrapolation is based on a Taylor series representation as indicated in Eqn. \ref{eq:series}. If there are shocks and other discontinuities present, the Richardson extrapolation is invalid in the region of the discontinuity. It is still felt that it applies to solution functionals computed from the entire flow field.

### Grid Convergence Index (GCI)

 Roache suggests a grid convergence index GCI to provide a consistent manner in reporting the results of grid convergence studies and perhaps provide an error band on the grid convergence of the solution. The GCI can be computed using two levels of grid; however, three levels are recommended in order to accurately estimate the order of convergence and to check that the solutions are within the asymptotic range of convergence.

 A consistent numerical analysis will provide a result which approaches the actual result as the grid resolution approaches zero. Thus, the discretized equations will approach the solution of the actual equations. One significant issue in numerical computations is what level of grid resolution is appropriate. This is a function of the flow conditions, type of analysis, geometry, and other variables. One is often left to start with a grid resolution and then conduct a series of grid refinements to assess the effect of grid resolution. This is known as a grid refinement study.

 One must recognize the distinction between a numerical result which approaches an asymptotic numerical value and one which approaches the true solution. It is hoped that as the grid is refined and resolution improves that the computed solution will not change much and approach an asymptotic value (i.e. the true numerical solution). There still may be error between this asymptotic value and the true physical solution to the equations.

 Roache has provided a methodology for the uniform reporting of grid refinement studies. "The basic idea is to approximately relate the results from any grid refinement test to the expected results from a grid doubling using a second-order method. The GCI is based upon a grid refinement error estimator derived from the theory of generalized Richardson Extrapolation. It is recommended for use whether or not Richardson Extrapolation is actually used to improve the accuracy, and in some cases even if the conditions for the theory do not strictly hold." The object is to provide a measure of uncertainty of the grid convergence.

 The GCI is a measure of the percentage the computed value is away from the value of the asymptotic numerical value. It indicates an error band on how far the solution is from the asymptotic value. It indicates how much the solution would change with a further refinement of the grid. A small value of GCI indicates that the computation is within the asymptotic range.

 The GCI on the fine grid is defined as:

 where F s is a factor of safety. The refinement may be spatial or in time. The factor of safety is recommended to be F s =3.0 for comparisons of two grids and F s =1.25 for comparisons over three or more grids. The higher factor of safety is recommended for reporting purposes and is quite conservative of the actual errors.

 When a design or analysis activity will involve many CFD simulations (i.e. DOE study), one may want to use the coarser grid h 2. It is then necessary to quantify the error for the coarser grid. The GCI for the coarser grid is defined as:

 It is important that each grid level yield solutions that are in the asymptotic range of convergence for the computed solution. This can be checked by observing two GCI values as computed over three grids,

GCI 23 = r p GCI 12 

### Required Grid Resolution

 If a desired accuracy level is known and results from the grid resolution study are available, one can then estimate the grid resolution required to obtain the desired level of accuracy,

### Independent Coordinate Refinement and Mixed Order Methods

 The grid refinement ratio assumes that the refinement ratio r applies equally in all coordinate directions (i,j,k) for steady-state solutions and also time t for time-dependent solutions. If this is not the case, then the grid convergence indices can be computed for each direction independently and then added to give the overall grid convergence index,

### Effective Grid Refinement Ratio

 If one generates a finer or coarser grid and is unsure of the value of grid refinement ratio to use, one can compute an effective grid refinement ratio as:

 where N is the total number of grid points used for the grid and D is the dimension of the flow domain. This effective grid refinement ratio can also be used for unstructured grids.

### Example Grid Convergence Study

 The following example demonstrates the application of the above procedures in conducting a grid convergence study. The objective of the CFD analysis was to determine the pressure recovery for an inlet. The flow field is computed on three grids, each with twice the number of grid points in the i and j coordinate directions as the previous grid. The number of grid points in the k direction remains the same. Since the flow is axisymmetric in the k direction, we consider the finer grid to be double the next coarser grid. The table below indicates the grid information and the resulting pressure recovery computed from the solutions. Each solution was properly converged with respect to iterations. The column indicated by "spacing" is the spacing normalized by the spacing of the finest grid.

| Grid | Normalized Grid Spacing | Pressure Recovery, Pr |
| --- | --- | --- |
| 1 | 1 | 0.97050 |
| 2 | 2 | 0.96854 |
| 3 | 4 | 0.96178 |

 The figure below shows the plot of pressure recoveries with varying grid spacings. As the grid spacing reduces, the pressure recoveries approach an asymptotic zero-grid spacing value. 

 We determine the order of convergence observed from these results,

 p = ln[ ( 0.96178 - 0.96854 ) / ( 0.96854 - 0.97050 ) ] / ln(2) = 1.786170 

 The theoretical order of convergence is p=2.0. The difference is most likely due to grid stretching, grid quality, non-linearities in the solution, presence of shocks, turbulence modeling, and perhaps other factors.

 We now can apply Richardson extrapolation using the two finest grids to obtain an estimate of the value of the pressure recovery at zero grid spacing,

 Pr h=0 = 0.97050 + ( 0.97050 - 0.96854 ) / ( 2 1.786170 - 1 ) = 0.97050 + 0.00080 = 0.97130 

 This value is also plotted on the figure below.

 The grid convergence index for the fine grid solution can now be computed. A factor of safety of F S =1.25 is used since three grids were used to estimage p. The GCI for grids 1 and 2 is:

 GCI 12 = 1.25 | ( 0.97050 - 0.96854 ) / 0.97050 | / ( 2 1.786170 - 1 ) 100% = 0.103083% 

 The GCI for grids 2 and 3 is:

 GCI 23 = 1.25 | ( 0.96854 - 0.96178 ) / 0.96854 | / ( 2 1.786170 - 1 ) 100% = 0.356249% 

 We can now check that the solutions were in the asymptotic range of convergence, 

 0.356249 / ( 2 1.786170 0.103083 ) = 1.002019 

 which is approximately one and indicates that the solutions are well within the asymptotic range of convergence.

 Based on this study we could say that the pressure recovery for the supersonic ramp is estimated to be Pr = 0.97130 with an error band of 0.103% or 0.001.

### VERIFY: A Fortran program to Perform Calculations Associated with a Grid Convergence Study

 The Fortran 90 program verify.f90 was written to carry out the calculations associated with a grid convergence study involving 3 or more grids. The program is compiled on a unix system through the commands:

> f90 verify.f90 -o verify 

 It reads in an ASCII file (prD.do) through the standard input unit (5) that contains a list of pairs of grid size and value of the observed quantity f.

> verify < prD.do > prD.out 

 It assumes the values from the finest grid are listed first. The output is then written to the standard output unit (6) prD.out. The output from the of {\tt verify} for the results of Appendix A are:

> ```
> --- VERIFY: Performs verification calculations ---
> 
> Number of data sets read = 3
> 
> Grid Size Quantity
> 
> 1.000000 0.970500
> 2.000000 0.968540
> 4.000000 0.961780
> 
> Order of convergence using first three finest grid 
> and assuming constant grid refinement (Eqn. 5.10.6.1) 
> Order of Convergence, p = 1.78618479
> 
> Richardson Extrapolation: Use above order of convergence
> and first and second finest grids (Eqn. 5.4.1) 
> Estimate to zero grid value, f_exact = 0.971300304
> 
> Grid Convergence Index on fine grids. Uses p from above.
> Factor of Safety = 1.25
> 
> Grid Refinement 
> Step Ratio, r GCI(%)
> 1 2 2.000000 0.103080
> 2 3 2.000000 0.356244
> 
> Checking for asymptotic range using Eqn. 5.10.5.2.
> A ratio of 1.0 indicates asymptotic range.
> 
> Grid Range Ratio
> 12 23 0.997980
> 
> --- End of VERIFY ---
> 
> ```

### Examples of Grid Converence Studies in the Archive

 A grid convergence study is performed in the Supersonic Wedge case. 

### Examples of Grid Converence Studies in Literature

 Other examples of grid convergence studies that use the procedures outlined above can be found in the book by Roache and the paper by Steffen et al.. 

### NPARC Alliance Policy with Respect to Grid Converence Studies

 For the WIND verification and validation effort, it is suggested that the above procedures be used when conducting and reporting results from a grid convergence study.

Last Updated: Wednesday, 10-Feb-2021 09:38:58 EST 

 Responsible NASA Official/Curator: John W. Slater (john.w.slater@nasa.gov)

# Preparation of Papers for AIAA Technical Conferences
URL: https://ntrs.nasa.gov/api/citations/20140009583/downloads/20140009583.pdf
Author: lindsayo

Sameer Kulkarni 
Glenn Research Center, Cleveland, Ohio 
Timothy A. Beach 
Coyote Hollow Consulting LLC, Walton Hills, Ohio 
Gary J. Skoch 
U.S. Army Research Laboratory, Glenn Research Center, Cleveland, Ohio 

## Computational Study of the CC3 Impeller and Vaneless Diffuser Experiment

NASA/TM—2013-216566

#### September 2013

AIAA–2013–3631

NASA STI Program . . . in Profi le

Since its founding, NASA has been dedicated to the advancement of aeronautics and space science. The NASA Scientifi c and Technical Information (STI) program plays a key part in helping NASA maintain this important role. The NASA STI Program operates under the auspices of the Agency Chief Information Offi cer. It collects, organizes, provides for archiving, and disseminates NASA’s STI. The NASA STI program provides access to the NASA Aeronautics and Space Database and its public interface, the NASA Technical Reports Server, thus providing one of the largest collections of aeronautical and space science STI in the world. Results are published in both non-NASA channels and by NASA in the NASA STI Report Series, which includes the following report types:

• TECHNICAL PUBLICATION. Reports of completed research or a major signifi cant phase of research that present the results of NASA programs and include extensive data or theoretical analysis. Includes compilations of signifi cant scientifi c and technical data and information deemed to be of continuing reference value. NASA counterpart of peer-reviewed formal professional papers but has less stringent limitations on manuscript length and extent of graphic presentations. 
• TECHNICAL MEMORANDUM. Scientifi c and technical fi ndings that are preliminary or of specialized interest, e.g., quick release reports, working papers, and bibliographies that contain minimal annotation. Does not contain extensive analysis. 
• CONTRACTOR REPORT. Scientifi c and technical fi ndings by NASA-sponsored contractors and grantees. 
• CONFERENCE PUBLICATION. Collected papers from scientifi c and technical conferences, symposia, seminars, or other meetings sponsored or cosponsored by NASA. 
• SPECIAL PUBLICATION. Scientifi c, technical, or historical information from NASA programs, projects, and missions, often concerned with subjects having substantial public interest. 
• TECHNICAL TRANSLATION. English language translations of foreign scientifi c and technical material pertinent to NASA’s mission. 
• Access the NASA STI program home page at http://www.sti.nasa.gov 
• E-mail your question to help@sti.nasa.gov 
• Fax your question to the NASA STI Information Desk at 443–757–5803 
• Phone the NASA STI Information Desk at 443–757–5802 
• Write to: STI Information Desk NASA Center for AeroSpace Information 7115 Standard Drive Hanover, MD 21076–1320 

Specialized services also include creating custom thesauri, building customized databases, organizing and publishing research results. For more information about the NASA STI program, see the following:

Sameer Kulkarni 
Glenn Research Center, Cleveland, Ohio 
Timothy A. Beach 
Coyote Hollow Consulting LLC, Walton Hills, Ohio 
Gary J. Skoch 
U.S. Army Research Laboratory, Glenn Research Center, Cleveland, Ohio 

## Computational Study of the CC3 Impeller and Vaneless Diffuser Experiment

NASA/TM—2013-216566

#### September 2013

AIAA–2013–3631

National Aeronautics and Space Administration

Glenn Research Center Cleveland, Ohio 44135

Prepared for the 49th Joint Propulsion Conference and Exhibit cosponsored by AIAA, ASME, SAE, and ASEE San Jose, California, July 14–17, 2013

##### Acknowledgments

This effort is sponsored by the Rotary Wing Project of the NASA Fundamental Aeronautics Program. The authors acknowledge and thank Dr. Vikram Shyam of NASA Glenn Research Center for providing source code for the k-ω turbulence model implementation in TURBO and for helpful discussions. The authors would like to thank Dr. Gerard E. Welch of NASA Glenn Research Center and Dr. Ali Ameri of The Ohio State University for technical review of this paper and for insightful discussions. The authors also thank Mr. Edward P. Braunscheidel of NASA Glenn Research Center, and Dr. Wai-Ming To and Mr. Richard A. Mulac of the University of Toledo for numerous helpful technical discussions.

Available from

NASA Center for Aerospace Information 7115 Standard Drive Hanover, MD 21076–1320

National Technical Information Service 5301 Shawnee Road Alexandria, VA 22312

Available electronically at http://www.sti.nasa.gov

This work was sponsored by the Fundamental Aeronautics Program at the NASA Glenn Research Center.

Level of Review: This material has been technically reviewed by technical management.

### Computational Study of the CC3 Impeller and Vaneless Diffuser Experiment

Sameer Kulkarni 
National Aeronautics and Space Administration 
Glenn Research Center 
Cleveland, Ohio 44135 
Timothy A. Beach 
Coyote Hollow Consulting LLC 
Walton Hills, Ohio 44146 
Gary J. Skoch 
U.S. Army Research Laboratory 
Glenn Research Center 
Cleveland, Ohio 44135 

##### Abstract

Centrifugal compressors are compatible with the low exit corrected flows found in the high pressure compressor of turboshaft engines and may play an increasing role in turbofan engines as engine overall pressure ratios increase. Centrifugal compressor stages are difficult to model accurately with RANS CFD solvers. A computational study of the CC3 centrifugal impeller in its vaneless diffuser configuration was undertaken as part of an effort to understand potential causes of RANS CFD mis-prediction in these types of geometries. Three steady, periodic cases of the impeller and diffuser were modeled using the TURBO Parallel Version 4 code: (1) a k-ε turbulence model computation on a 6.8 million point grid using wall functions, (2) a k-ε turbulence model computation on a 14 million point grid integrating to the wall, and (3) a k-ω turbulence model computation on the 14 million point grid integrating to the wall. It was found that all three cases compared favorably to data from inlet to impeller trailing edge, but the k-ε and k-ω computations had disparate results beyond the trailing edge and into the vaneless diffuser. A large region of reversed flow was observed in the k-ε computations which extended from 70 to 100 percent span at the exit rating plane, whereas the k-ω computation had reversed flow from 95 to 100 percent span. Compared to experimental data at near-peak-efficiency, the reversed flow region in the k-ε case resulted in an under prediction in adiabatic efficiency of 8.3 points, whereas the k-ω case was 1.2 points lower in efficiency.

##### Nomenclature

CFD computational fluid dynamics CMOTT Center for Modeling of Turbulence and Transition k turbulence kinetic energy (TKE) R radius RTE radius of impeller trailing edge (215.5 mm) RANS Reynolds-averaged Navier Stokes equations y + dimensionless wall distance ε dissipation of turbulence kinetic energy ω specific turbulence dissipation

##### Introduction

Centrifugal compressors are frequently used in the high pressure compressor of turboshaft engines due to the low exit corrected flow rates in these machines. With the decreasing size of the high pressure compressor in turbofan engines as engine overall pressure increases, exit corrected flow rates may be sufficiently low such that the use of a centrifugal stage at the compressor exit may provide performance benefits over a typical axial compressor stage (Ref. 1). Thus, the ability to accurately simulate the flow within centrifugal stages is becoming increasingly important for compressor designers and researchers. However, Reynolds-averaged Navier-Stokes (RANS)-based computational fluid dynamics (CFD) results published in the literature tend to mis-predict the performance of centrifugal compressors when compared to available data (Refs. 2 to 5). In general, the computations tend to over-predict total pressure ratio, efficiency, and in the case of vaned diffuser configurations, the choking flow rate. The current research effort was undertaken in an attempt to investigate and understand the potential causes of the mis-prediction of centrifugal compressor impeller performance by RANS solvers. Figure 1 shows the impeller studied in this investigation, a centrifugal compressor known as CC3. This test compressor is a 4.54 kg/s (10 lbm/s) machine which was scaled up from a 1.658 kg/s (3.655 lbm/s) Allison Engine design. The design exit corrected flow rate of the test compressor is 1.36 kg/s (3.0 lbm/s). The complete design description and hot shape geometry of the test compressor are given by McKain and Holbrook (Ref. 6). The test compressor was used in aerodynamics studies at NASA Glenn Research Center (Refs. 7 to 9). The impeller was tested in both vaned diffuser and vaneless diffuser configurations, and detailed measurements of the flow field were obtained. The data available for this test compressor qualifies it as a good candidate for further computational studies. The CFD solver used in the current work is the TURBO Parallel Version 4 code. TURBO is a three dimensional, viscous, unsteady RANS solver for turbomachinery flows. Flux vector splitting is used in evaluating flux Jacobians on the left hand side, while Roe’s flux difference splitting is used to form a higher order TVD scheme for convective fluxes on the right hand side. The code can use multiple structured blocks with matching boundaries. Local time stepping can be employed to accelerate convergence for steady-state flows. Newton sub-iterations are applied to unsteady flows to obtain a converged solution within each time step (Ref. 10). Multiple blade rows can be modeled with sector periodic blade row meshes using a simple periodic boundary condition or with a single blade passage per blade row using phase lag boundary conditions (Refs. 11 and 12). The default turbulence model in TURBO is the NASA/CMOTT k-ε turbulence model with wall functions (Ref. 13). The code has previously been validated on various geometries (Refs. 14 and 15).

Figure 1.—CC3 impeller and vaned diffuser hardware (Ref. 9).

As a precursor to the current research effort, unsteady phase-lag simulations of the CC3 impeller with the vaned diffuser configuration were generated using TURBO. The resulting speed line at the design speed is shown in Figure 2 alongside a comparison to the data. An over-prediction in choking flow rate was observed in the CFD result, and this speed line serves to illustrate a trend seen throughout the literature (Refs. 2 to 5). The CFD results shown are converged, unsteady phase-lag computations which were time-averaged over one revolution. Computed static pressures at the exit rating station were area-averaged. In these simulations, a grid of 4.3 million points with resolution deemed to be typical of turbomachinery CFD was used. A row of three support struts upstream of the impeller, as well as leakage flows, were neglected in the computation. The computation over-predicted pressure ratio by 3.3 percent at the design point inlet corrected flow rate (shown as a filled symbol) and over-predicted choking flow rate by 1.9 percent. The computation was run with ambient inlet pressure of 101,325 Pa, whereas the data was taken at approximately 86,000 Pa. The computation was performed with the measured clearances, which are minimum tip clearances. If clearances are highly non-axisymmetric in the test article, modeling the minimum tip clearance may explain part of the over-prediction in the computed performance. The questions of clearance sensitivity and Reynolds number sensitivity are left for future work. Instead, it was hypothesized that the over-prediction of performance may be due to inaccurate simulation of the unsteady, non-uniform impeller discharge flow and the subsequent impact on associated time-mean aerodynamic blockage at the diffuser throat. The scope of the research effort was narrowed to more closely examine the impeller exit flow. The focus of this paper is the CC3 impeller in its vaneless diffuser configuration. The compressor was modeled as a steady, periodic, single blade row computation in TURBO, which reduced computational expense and run-times. While the vaneless configuration obviates the impact of periodic unsteadiness, it was anticipated that lessons learned in modeling this simpler case may be useful in future work involving impellers and vaned diffuser configurations. The details of the compressor experiments are provided in the next section, followed by details of the computational effort.

Figure 2.—Computed and experimental total-to-static pressure ratios of CC3 vaned diffuser configuration at design speed.

2.5

2.7

2.9

3.1

3.3

3.5

3.7

3.9

4.1

4.3

4.5

9 9.5 10 10.5 11

R a t io

Inlet Corrected Flow (lbm/s)

Data TURBO

##### Details of the Experiment

The focus of the current work was the CC3 impeller in its vaneless diffuser configuration. A cross-section of the compressor rig is shown in Figure 3. Table 1 summarizes important design parameters. The impeller consists of 15 main blades and 15 splitter blades having 50 of backsweep from the radial direction. The design corrected speed was 21,789 rpm, and the measured minimum clearances at this speed were 0.1524 mm (0.006 in.) at the leading edge, 0.6096 mm (0.024 in.) at the midchord “knee” and 0.2032 mm (0.008 in.) at the trailing edge (Ref. 7). At this clearance schedule and in the cold shape, the impeller hub at the trailing edge sat axially forward of the diffuser hub by 0.127±0.0508 mm (0.005±0.002 in.). This step in the hub was neglected in the computations. Total pressure and total temperature exit rakes were located at eight evenly spaced circumferential locations at radius ratio R/RTE = 1.18. Each total pressure rake had four elements located at 19.2, 43.4, 68.2, and 93.1 percent of span, and each total temperature rake had three elements located at 23.1, 55.9, and 88.9 percent of span. Performance parameters were calculated using arithmetic averages of these rake elements. An inlet probe was used to acquire spanwise total pressure at a station 2.54 cm (1.0 in.) upstream of the impeller main blade leading edge (Fig. 4). Spanwise total pressure surveys were also acquired by using a constant-blockage probe immersed downstream of the impeller trailing edge at radius ratio R/RTE = 1.10. Features which were neglected in the computations include a row of three inlet struts upstream of the impeller, impeller blade fillets, and backplate leakage paths. A set of 16 equally spaced 5/16 th in. diameter pins, which held together the diffuser hub and shroud, were located in the test compressor at radius ratio R/RTE = 1.45. These structural elements were thought to be sufficiently far downstream of the exit rating station and were neglected in the computational model.

1

0.8

S p a n

0.6

0.4

0.2

0

0.96 0.97 0.98 0.99 1 1.01

Total Pressure Ratio

Figure 4.—CC3 inlet survey data measured 2.54 cm (1.0 in.) upstream of impeller leading edge.

Figure 3.—Cross-sectional drawing of the CC3 rig in the vaneless diffuser configuration (Ref. 7). A is the exit rating station, R/RTE = 1.18; B is the impeller main blade leading edge; C is the impeller splitter blade leading edge; D is the leading edge of a row of support struts; E is the impeller trailing edge.

TABLE 1.—CC3 IMPELLER DESIGN PARAMETERS

| Impeller main blade count | 15 |
| --- | --- |
| Impeller splitter blade count | 15 |
| Design corrected speed | 21,789 rpm |
| Design inlet corrected flow rate | 4.54 kg/s |
| Design exit corrected flow rate | 1.36 kg/s |
| Impeller exit tip speed | 492 m/s |
| Inlet blade height | 64 mm |
| Exit blade height | 17 mm |
| Leading edge tip radius | 105 mm |
| Trailing edge radius, RTE | 215.5 mm |
| Impeller backsweep | 50° |

##### Details of the Computations

The default turbulence model in TURBO Parallel Version 4 is the NASA/CMOTT k-ε model with wall functions (Ref. 13). In addition to the default k-ε model, Wilcox’s k-ω turbulence model was used (Ref. 16). The implementation of the k-ω model does not include wall functions, and the k-ω model required a grid with sufficiently low y + so as to allow integration to the wall. Thus, two different grids were used in the current effort. A “baseline” grid with approximately 6.8 million points and y + on the order of 50 was used for k-ε computations with wall functions enabled. A “refined” grid containing approximately 14 million points was also generated, allowing integration to the wall for k-ω as well as k-ε computations, in an effort to characterize the effect of varying grid resolution on aerodynamic performance. A histogram of y + for the k-ε and k-ω computations on the refined grid is shown in Figure 5. Typically, y + was less than 3 for a majority of the walls. Values of y + approached 5 along the blunt trailing edge of the impeller and at the shroud near the trailing edge of the suction side of the impeller, but these were within the viscous sublayer region. In all computational cases, inlet turbulence intensity was set to 1 percent, and inlet turbulent eddy viscosity ratio was set to 100.0. These values correspond to an inlet turbulence length scale of approximately 0.6 percent of the impeller inlet blade height. TURBO solves the unsteady RANS equations on multiblock structured grids. All grids, boundary condition files, and block connectivity files for TURBO were generated using the Turbomachinery Gridding System (TGS) (Ref. 17). The measured tip clearances, which were minimum tip clearances, were included in the computational grid. Impeller blades and tip clearances were gridded with O-blocks, and H-blocks were used to connect the O-blocks around the impeller main and splitter blades. The block topology of the refined grid is shown in Figure 6. The computational domain consists of the axial inlet, an impeller and splitter passage, the vaneless diffuser, and the S-bend to the axial outlet. A meridional view of the computed flow path is shown in Figure 7. Steady, single passage periodic simulations were converged at design speed using local time stepping. Solid walls were modeled with no-slip boundary conditions and were assumed to be adiabatic. The specific heat coefficient ratio was assumed constant. The inlet boundary condition was specified with spanwise profiles of total pressure, total temperature, radial flow angle, and tangential flow angle. The total pressure profile, shown in Figure 4, was the measured inlet probe survey data from the CC3 experiment. The computations were referenced to an inlet pressure of 101,325 Pa, whereas the data was taken at reduced inlet pressures on the order of 85,500 Pa. Inlet total temperature was assumed constant 288.15 K, and zero inlet tangential flow angle was assumed. The profile of inlet radial flow angle was found by linear interpolation between the geometry angles of the hub and shroud at the inlet. The computations were throttled from choke, up the speed line, but were not taken to the stall boundary. The operating point was set by using a radial equilibrium exit boundary condition, specifying exit static pressure at the shroud.

Figure 5.—Histogram comparing y + of k-ε and k-ω computations on the refined grid near design point.

0

20

40

60

80

100

0.25 1.75 3.25 4.75 6.25 7.75 9.25 10.75

y+

Refined k‐epsilon Refined k‐omega

Figure 6.—Block topology of the CC3 impeller and vaneless diffuser.

Figure 7. —Meridional view of the CC3 impeller and vaneless diffuser model.

##### Results

Design speed computations of the impeller and vaneless diffuser were generated using TURBO. Three computed speed lines are compared to data in Figure 8. The three computed results are the k-ε result with wall functions on the baseline grid, and the k-ε and k-ω results integrating to the wall on the refined grid. The computations were not taken to the stall boundary or deep into choke, as comparisons to the near-peak-efficiency data point were of interest in the current effort. The computed results were area averaged in the circumferential direction at the exit rating station location, R/RTE = 1.18. The area averaging of the steady computations in the rotating frame of reference is analogous to the time-averaging done by the steady rake instrumentation, which is fixed in the stationary frame of reference while immersed in the unsteady rotor exit flow. The circumferential averaging yielded a spanwise profile of computed total pressure and total temperature. An arithmetic average of the values of total pressure and total temperature at those spanwise locations which correspond to the rake element locations was calculated, which was analogous to the experimental averaging approach. The choking flow rates of the baseline and refined k-ε computations agree to within 0.33 percent of each other. The k-ω computation choked at corrected flow 0.5 percent lower than the refined k-ε computation. This difference is attributed to a slightly larger growth in the boundary layer in the k-ω result along the pressure side of the main impeller blade. The larger boundary layer results in increased aerodynamic blockage, reducing both effective flow area and choking flow rate. The k-ω computation under-predicts choking flow rate by 1.22 percent as compared to data. Both k-ε results under-predict total pressure ratio and efficiency as compared to the data. The k-ω computations better match the data on these performance parameters. The near-peak-efficiency data point and the computed operating points at nearby inlet corrected flow rates are shown as filled symbols in Figure 8. These operating points were compared. All three sets of computations over-predicted the work done by the impeller, as shown by the total temperature curves which are approximately 0.6 percent higher than the data. Compared to the near-peak-efficiency data point, the baseline k-ε result was 7.2 points lower in efficiency and 7 percent lower in total pressure ratio. The refined k-ε result was 8.3 points lower in efficiency and 8 percent lower in total pressure ratio than the data. The k-ω result was 1.2 points lower in efficiency and 0.6 percent higher in total pressure ratio than the data. In this case, the choice of turbulence model evidently had a much greater impact on the flow field than the selected level of grid density.

Exit rating station, R/RTE=1.18 Impeller trailing edge, R/RTE=1.00

Splitter leading edge

Impeller leading edge

4.5

4.3 io t

4.1 a

R r e

3.7

P l t a

3.5 o

T

Data Baseline k‐epsilon

3.3

Refined k‐epsilon Refined k‐omega

3.1

1.66

1.64 io t a

1.62

R r e

1.58 e p m

1.56 e

T

Data Baseline k‐epsilon

l

1.54 t a o

Refined k‐epsilon Refined k‐omega

T

1.52

1.5

88

86

80

E t i c

78 a b

76 ia

| d A | 74 | Data | | Baseline | k‐epsilon | | | |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | 72 | | | | | | | |
| | | Refined | k‐epsilon | Refined | k‐omega | | | |
| | 70 | | | | | | | |
| | 7 | 7.5 | 8 | 8.5 | 9 | 9.5 | 10 10.5 | 11 11.5 12 |

Inlet Corrected Flow (lbm/s)

Figure 8.—Total pressure ratio, total temperature ratio, and adiabatic efficiency of CC3 vaneless diffuser configuration at design speed. Note: the computed speed lines were not run to stall.

A comparison of shroud static pressures at these operating points is shown in Figure 9. The data have been normalized by the plenum pressure of 85,360 Pa and the computations are referenced to inlet total pressure 101,325 Pa. The shroud static pressures of the data, the k-ω case, and both k-ε cases show very good agreement from the inlet to the impeller trailing edge. Downstream of the trailing edge, the baseline and refined k-ε computations have virtually identical shroud static pressures. The k-ε computations have reduced pressure recovery through the diffuser as compared to the data and to the k-ω computation. In the vaneless diffuser, the k-ω simulation matches the data well through the initial half of the diffuser, but

over-predicts pressure recovery towards the S-bend and beyond.

Figure 9.—Computed and experimental static pressure ratio along the shroud surface. Vertical lines mark geometry 
features of interest. 
In Figure 10 spanwise profiles of the computed flow angles (from tangential) and total pressures are 
compared against the profiles measured by the constant-blockage probe at radius ratio R/RTE = 1.10. This 
is a location nearly midway between the impeller trailing edge and the exit rating station, where the 
shroud static pressures of the k-ω case and the k-ε cases are diverging. The uncertainty of the measured 
flow angle is not obvious, so measured flow angles are shown with both ±1° and ±3° error bars for 
reference. The comparison shows that the baseline and refined k-ε computations both yield nearly 
identical total pressure and tangential flow angle profiles. The flow angle profiles indicate that the k-ε 
computations have a region of reversed flow (i.e., negative tangential flow angle) in the top 25 percent of 
the passage. This large region of reversed flow is an aerodynamic blockage which causes higher velocities 
and thus higher flow angles in the bottom 75 percent of the passage, as compared to the data. The 
reversed flow near the shroud is evidently the cause of the large deficit in total pressure observed in the 
k-ε computations, which disagree with the measured pressure profile above 55 percent span. The data 
indicates reversed flow within the top 10 to 15 percent of span near the shroud. The flow angle profile 
from the k-ω computation agrees with the data in this regard. The k-ω computation over-predicts flow 
angle in the bottom 50 percent of span, but to less of a degree than either k-ε computation. The k-ω 
computation misses the pressure deficit seen in the survey data above 75 percent span. 
In Figure 11, a comparison of flow angles is made between the three computations at two locations; 
just downstream of the trailing edge (R/RTE = 1.01), where the shroud static pressures are in agreement, 
and at the exit rating station (R/RTE = 1.18), where there is a large difference in shroud static pressures. 
The flow angle profiles of the three computations match well near the trailing edge. At R/RTE = 1.01, the 
flow angle profiles of the k-ε cases match each other to within ±0.5°, and the k-ω case matches the k-ε 
cases within ±1.5°, with slight disagreement above 95 percent span. The k-ε cases indicate reversed flow 
beginning at 97 percent span, the k-ω case indicates reversed flow at 95 percent span. There is large 
disparity between the k-ε cases and the k-ω case at radius ratio R/RTE = 1.18. The flow angle profiles of 
the two k-ε computations, which agree to within ±1.0°, indicate that the flow has reversed in nearly 
30 percent of the span near the shroud. The k-ω case has reversed flow in only the upper 5 percent of span 
near the shroud. 

0.5

1

1.5

2

2.5

3

3.5

0 10 20 30 40 50 60 70 80 90 100

R a t io

Shroud Arc Length (%)

Data Baseline k‐epsilon Refined k‐epsilon Refined k‐omega

Figure 10.—Area-averaged computed total pressure ratio (left) and flow angle (right) compared to survey data at radius ratio R/RTE = 1.10.

0

0.1

0.2

0.3

0.4

0.5

0.6

0.7

0.8

0.9

1

2.00 3.00 4.00 5.00

S p a n

Total Pressure Ratio

Data Baseline k‐epsilon Refined k‐epsilon Refined k‐omega

‐20.00 ‐10.00 0.00 10.00 20.00 30.00 Flow Angle (deg) from Tangential

Data Baseline k‐epsilon Refined k‐epsilon Refined k‐omega

Figure 11.—Area-averaged flow angles comparing results of the k-ε and k-ω turbulence models at radius ratios R/RTE = 1.01 (left) and R/RTE = 1.18 (right).

0

0.1

0.2

0.3

0.4

0.5

0.6

0.7

0.8

0.9

1

‐10 0 10 20 30

S p a n

Tangential Flow Angle (deg)

Flow Angle Profile at R/RTE = 1.01

Baseline k‐epsilon Refined k‐epsilon Refined k‐omega

0

0.1

0.2

0.3

0.4

0.5

0.6

0.7

0.8

0.9

1

‐40 ‐20 0 20 40

S p a n

Tangential Flow Angle (deg)

Flow Angle Profile at R/RTE = 1.18

Baseline k‐epsilon Refined k‐epsilon Refined k‐omega

Figure 12. —Radial velocity contours (normalized by 287.6 m/s) at the trailing edge of the impeller, R/RTE = 1.01 (left), 
and at the exit rating station R/RTE = 1.18 (right). Impeller blade rotation is right-to-left. 
The deficit in static pressure recovery seen in the k-ε computations is attributed to the large region of 
reversed flow. This region is shown in Figure 12, which plots the computed radial velocity contours near 
the impeller trailing edge, R/RTE = 1.01, and at the exit rating station, R/RTE = 1.18. The contours near the 
trailing edge show the splitter blade in the middle of the plot, and the main blade at the left and right sides 
of the plot. At R/RTE = 1.01, the low-momentum regions near the hub that extend into mid-span are 
associated with the impeller blade wakes. The low radial velocity region at the shroud is the tip clearance 
flow. The spanwise extent of the clearance flow is slightly larger in the k-ε computations as compared to 
the k-ω computation, indicating a stronger tip clearance vortex in the k-ε computations. The flow fields of 
the two different turbulence models are qualitatively and quantitatively similar at the trailing edge. If 
performance is computed from the inlet plane to the plane defined by R/RTE = 1.01, the refined k-ε and 
k-ω computations agree to within 0.7 percent in total pressure ratio and to within 1.0 point in adiabatic 
efficiency. At the exit rating station R/RTE = 1.18, the two k-ε computations are qualitatively very 
different from the k-ω computation, and the computed performance parameters at R/RTE = 1.18 amount to 
a 8.4 percent difference in total pressure ratio and 7.0 point difference in adiabatic efficiency between the 
refined k-ε and k-ω computations. 
Figure 13 plots entropy on planes of constant radius through the last 30 percent of impeller chord to 
show loss development through the passage. In the figure, the pressure side of the main blade is on the 
right, the splitter blade is in the middle, and the suction side of the main blade is on the left. The 
computations differ at the corner formed by the pressure side of the main blade and the shroud. The 
higher magnitude of entropy in the refined k-ε case indicates larger loss due to a stronger tip clearance 
flow than in the baseline k-ε case. The spanwise extent of the high entropy region is smaller in the k-ω 
case, indicating a weaker tip clearance flow than in the k-ε cases. Qualitatively, the entropy contours 
among the three computations are similar through the trailing edge. 

ROTATION

Figure 13.—Entropy contours at constant-radius planes over the last 30 percent of impeller chord, with the splitter blade shown in the center of the passage.

Figure 14 plots radial velocity through the radial diffuser and axial velocity after the S-bend. These velocities were area-averaged in the circumferential direction for the k-ε and k-ω results on the refined grid. This shows the extent of the reversed flow through the diffuser along the shroud in each case. In both computations, the impeller exit flow is similar, but differences arise in the diffuser. Both computa tions show reversed flow at the shroud at close proximity to the impeller trailing edge. In the k-ε

Figure 14. —Area-averaged velocity contours (normalized by 287.6 m/s) showing streamwise components (radial component in the radial diffuser and axial component after the radial-to axial S-bend).

ROTATION

NASA/TM—2013-216566 12 computation, the reversed flow persists up the radius of the diffuser along the shroud surface. In the k-ω case, there is a relatively small bubble of reversed flow which weakens as radius increases through the diffuser. The separated region in the k-ε cases reattaches through the S-bend and there is no negative axial velocity at the end of the computational domain. The diffuser flow field had large sensitivity upon the choice of turbulence model. A discussion on the differences in the diffuser flow field is presented next, as well as comments and suggestions for future work.

##### Discussion

A better understanding of the cause of the disparate diffuser flow fields between the k-ε and k-ω computations is of interest for future work. The flow fields indicate that the k-ω computation has greater turbulent mixing in the diffuser, which causes the shroud separation to weaken and mix out in a manner that is not occurring in the k-ε computations. Figure 15 shows a band of high turbulence kinetic energy (TKE) in the diffuser of the k-ε case which is not evident in the k-ω case. This region is attributed to the shear layer at approximately 70 percent span due to the interface of the separated flow and core flow in the k-ε case. Generally, it was observed in the k-ω computation that the levels of both production and dissipation of TKE were higher than the k-ε computations near the shroud within the impeller passage, but these terms were lower than the k-ε computations through the diffuser. It may be of interest in future work to generate a simulation using a standard k-ε model, which sets constant Cμ = 0.09 in the turbulent eddy viscosity equation rather than a computed value as in the CMOTT k-ε model. As shown in Figure 16, the computed Cμ in the refined CMOTT k-ε result yields values lower than 0.09 in the shear layer region at 70 percent span in the diffuser at the exit rating station. A standard k-ε model would increase Cμ in this region, resulting in increased turbulent eddy viscosity and turbulent mixing, which may mix out or weaken the separation observed in the current k-ε cases.

Figure 15.—Turbulence kinetic energy at constant-radius planes from R/RTE = 0.9 to R/RTE = 1.18. The splitter blade is shown in the center of the passage.

The current results suggest that the flow developing through the radial diffuser may largely depend on the selection of turbulence model. In a vaned diffuser configuration, a strong separation entering the diffuser impacts the aerodynamic blockage, which affects the pressure rise and flow capacity in the diffuser. The impact of different turbulence models on this separation, and thus on the stage performance, should be analyzed in future work. The vaned diffuser computation poses a more complicated problem, as the blockage will also be dependent upon the unsteadiness due to the impeller/vane interaction in a vaned diffuser configuration.

##### Conclusion

A computational study of the CC3 impeller in its vaneless diffuser configuration was undertaken. TURBO CFD simulations were generated on: (1) a baseline grid using the default CMOTT k-ε turbulence model, (2) a refined grid using the default CMOTT k-ε turbulence model, and (3) a refined grid using Wilcox’s k-ω turbulence model. The results indicated that all three computational cases matched the data well from the inlet, through the impeller, and up to the trailing edge. The area-averaged flow angle profiles of the baseline and refined k-ε cases matched to within ±0.5° just downstream of the impeller trailing edge (R/RTE = 1.01). At this radius ratio, the flow angle profile of the k-ω case matched both k-ε cases to within ±1.5°, and the refined k-ε and k-ω computations agreed to within 0.7 percent in total pressure ratio and to within 1.0 point in adiabatic efficiency. Beyond the trailing edge and into the diffuser, the k-ω computation continued to match the data, but the k-ε computations yielded pressure and efficiency deficits as compared to data due to a large reversed flow region extending from the shroud surface of the vaneless diffuser. At the experimental exit rating station (R/RTE = 1.18), the baseline k-ε computation is 7.2 points lower in efficiency and 7 percent lower in total pressure ratio than the data. The refined k-ε computation is 8.3 points lower in efficiency and 8 percent lower in total pressure ratio than the data. The k-ω computation is 1.2 points lower in efficiency and 0.6 percent higher in total pressure ratio than the data. It was shown that the potential impact of the choice of turbulence model may be quite large on the diffuser flow field.

##### References

1. Welch, G.E., Hathaway, M.D., Skoch, G.J., Snyder, C.A., “Rotary-wing relevant compressor aero 
research and technology development activities at Glenn Research Center,” NASA TM-217280, 
2012. 
2. Chen, J.P., Webster, R.S., Hathaway, M.D., Herrick, G.P., and Skoch, G.J., “Numerical Simulation of 
Stall and Stall Control in Axial and Radial Compressors,” AIAA Paper No. AIAA-2006-418, 2006. 
3. Lurie, E.A., Van Slooten, P.R., Medic, G., Mulugeta, M.M., Holley, B.M., Feng, J., Sharma, O., and 
Ni, R., “Design of a High Efficiency Compact Centrifugal Compressor for Rotorcraft Applications,” 
American Helicopter Society 67 th Forum, 2011. 
4. Smythe, C.J., “Forced Response Predictions in Modern Centrifugal Compressor Design,” M.S. 
Thesis, Department of Aeronautics and Astronautics, Massachusetts Institute of Technology, 2005. 

Figure 16. —Cμ of the refined grid k-ε computation at radius ratio R/RTE = 1.18 (exit rating station).

5. Tarr, D.L., “Scaling of Impeller Response to Impeller-Diffuser Interactions in Centrifugal 
Compressors,” M.S. Thesis, Department of Aeronautics and Astronautics, Massachusetts Institute of 
Technology, 2008. 
6. McKain, T.F., and Holbrook, G.J., “Coordinates for a High Performance 4:1 Pressure Ratio 
Centrifugal Compressor,” NASA CR-204134, 1997. 
7. Skoch, G.J., Prahst, P.S., Wernet, M.P., Wood, J.R., and Strazisar, A.J., “Laser Anemometer 
Measurements of the Flow Field in a 4:1 Pressure Ratio Centrifugal Impeller,” ASME Turbo Expo, 
Paper No. 97-GT-342, 1997. 
8. Wernet, M.P., Bright, M.M., and Skoch, G.J., “An Investigation of Surge in a High-Speed Centrifugal 
Compressor Using Digital PIV,” J. Turbomachinery, Vol. 123, Apr. 2001, pp. 418-218. 
9. Larosiliere, L.M., Skoch, G.J., and Prahst, P.S., “Aerodynamic Synthesis of a Centrifugal Impeller 
Using Computational Fluid Dynamics and Measurement,” J. Propulsion and Power, Volume 15, 
Number 5, 1999, pp. 623-632. 
10. Chen, J.P., and Whitfield, D.L., “ Navier-Stokes Calculations for the Unsteady Flowfield of 
Turbomachinery,” AIAA Paper No. AIAA-93-0676, 1993. 
11. Chen, J.P., and Barter, J., “Comparison of Time-Accurate Calculations for the Unsteady Interaction in 
Turbomachinery Stages,” AIAA Paper No. AIAA-98-3293, 1998. 
12. Chen, J.P., and Briley, W.R., “A Parallel Flow Solver for Unsteady Multiple Blade Row 
Turbomachinery Simulations,” ASME Turbo Expo, Paper No. 2001-GT-0348, 2001. 
13. Zhu, J., and Shih, T.H., “CMOTT Turbulence Module for NPARC,” NASA CR-204143, 1997. 
14. Turner, M. G., “Multistage Turbine Simulations with Vortex-Blade Interaction,” Journal of 
Turbomachinery, Vol. 118, Oct. 1996, pp. 643–653. 
15. Van Zante, D.E., To, W., and Chen, J.P., “Blade Row Interaction Effects on the Performance of a 
Moderately Loaded NASA Transonic Compressor Stage,” ASME Paper GT-2002-30575, 2002. 
16. Shyam, V., Ameri, A., and Chen, J.P., “Validation of Heat Transfer and Film Cooling Capabilities of 
the 3-D RANS Code TURBO,” NASA TM-216738, 2010. 
17. Beach, T.A., “Centrifugal Compressor Analysis using the TURBO Flow Solver,” NASA CR to be 
published, 2013. 



Error fetching https://ntrs.nasa.gov/api/citations/20230008978/downloads/20230008978.pdf: CRAWL_LIVECRAWL_TIMEOUT
