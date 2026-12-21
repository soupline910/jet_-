# CONNECTOR-EXTRACTED TEXT — NOT ORIGINAL PDF BINARY

URL: https://www.combustion-engines.eu/pdf-124448-55208?filename=Temperature%20estimating.pdf

Tool: Parallel web_fetch, full_content=true. Extraction may contain OCR/layout errors; graphic curves and dimensions must not be inferred from text alone.

_Article citation info:_ TRZECIAK, A.M., GIERAS, M. Temperature estimating method for exhaust gases in valveless pulsejet engine. _Combustion Engines_ . 2020, **182** (3), 3-9. https://doi.org/10.19206/CE-2020-301

Received 20 April 2020; Received in revised form 22 May 2020; Accepted 23 June 2020 3

Available online 30 September 2020

This is an open access article under the CC BY license (http://creativecommons.org/licenses/BY/4.0/)

_Adrian Marek TRZECIAK_

### **CE-2020-301**

_Marian GIERAS_

### **Temperature estimating method for exhaust gases in valveless pulsejet engine**

_The article describes the problem of measuring the temperature in a pulse combustion chamber. The object of the study is a valveless pulsejet. The problem is analysed on the example of exhaust gases temperature measurement. The measurement in these conditions requires the use of a sensor resistant to large changes in gas velocity and temperature and at the same time with adequatly low inertia. This excludes the use of fast and precise yet thin, resistant wire sensors or ultrafast thin film thermocouples. Finally, a temperature measurement system based on sheated thermocouples was chosen. During each test the thermocouple has its own temperature which is different from the medium temperature. In order to properly determine the measured temperature of flowing media it is necessary to take the sensor time characteristics into account. In this article the iteration method is proposed to solve this problem._

Key words: _pulsating combustion, pulsejet, temperature measurement, periodic flow, combustion chamber_ **1\. Introduction**

Combustion driven oscillations were first observed in 1777. When small flame was moving inside a vertical tube in a certain location the sound was generated (so called singing tube) [10].

In the vast majority of combustion chambers currently used in the gas turbines in industry or aviation, in which combustion is carried out under constant pressure, oscilla- tions caused by combustion are unfavorable. Numerous experiments have been carried out in order to find the way to prevent this, because it can lead to significant damage to the combustion chamber or the entire device in which the chamber operates.

There is also a group of pulsating combustion chambers in which combustion occurs periodically in isochoric man- ner. In those devices pressure pulsations are desirable. High pressure fluctuations in this case intensify combustion pro- cess and in consequence combustion efficiency is higher than in isobaric devices. The oldest representant of this group is a pulsejet engine.

First pulsejet engine was patented in 1907 by Russian en- gineer Karavodin [10]. Later, it was widely used by Germans during the Second World War to propel V-1 “buzz bomb”. After the war various tests were conducted on pulsejet en- gines. Unfortunately, the engines’ disadvantages such as high noise, vibration, low propulsive efficiency and narrow throt- tle ability made pulsejet engines useless for manned aircraft. In consequence pulse combustion research fell into decline.

Despite the complex nature of the pulsating combustion process, which is a result of not fully explained chemical and gasdynamic phenomena interaction, it has remained in the sphere of researcher’s interest. In fact, it has been noted for some time now that the interest in pulsed combustion chambers has increased. The advantages of pulsating com- bustion are widely appreciated as the pulsating combustion chambers are implemented in impingement drying, gas boilers or used for propelling the Unmanned Aerial Vehi- cles (UAV). According to [4] they can be even used to produce fuels from sewage sludge.

Although their construction is simple, pulsating com- bustion chambers are considered to be extremely demanding as research objects. Tests conducted by authors of this article proved that even a minor change of geometrical configura-

tion can lead to significant changes in engine behaviour. Moreover, the change in combustion chamber dimension during its work due to thermal expansion as well as high vibration have to be taken into account during the tests.

One of the most important measurements in the pulsed combustion research program is the temperature measure- ment in characteristic sections. Determining the tempera- ture and fuel flow values allows one to estimate combustion efficiency, especially when an exhaust gas analyser is addi- tionally used. To measure the temperature in pulsations conditions of the combustion process with a frequency exceeding 100 Hz in the tested engine and temperature values exceeding 1000 K, it is necessary to create an appro- priate and credible measuring system. An additional diffi- culty is caused by the explosive, unstable combustion pro- cess, during which a medium flow with high speed and temperature variations is generated. This requires the use of a sensor that, apart from the adequate mechanical strength, should be characterized by an appropriate response to rapid changes in the measured parameter.

Despite the difficulties with the selection of sensors that meet the required criteria, the temperature tests of exhaust gases temperature (EGT) in the outlet cross-section of the valveless pulsejet engine were carried out. Average as well as instantaneous values were tested.

Research was conducted on specially designed test bench placed in Institute of Heat Engineering of Faculty of Power and Aeronautical Engineering of Warsaw University of Technology. During the work, a measuring station con- taining all the modules needed for effective temperature measurement was designed and built. The sensor was veri- fied in terms of its ability to record temperature changes during the engine's operating cycle and then the adequate measurements were made. Test results were analyzed using an application built in the LabView environment as well as by using Matlab software and Excel applications.

**2\. Description of test stand**

The view of the test stand is presented in Fig. 1. The main element of the stand is a valveless pulsejet engine, which was placed on a frame made of aluminum profiles, thanks to which any configuration of its setting was possi- ble, allowing optimal spacing of the sensors.

_Temperature estimating method for exhaust gases in valveless pulsejet engine_

4 COMBUSTION ENGINES, 2020, 182(3)

Fig. 1. The view of the test stand

The engine was attached to the stand at one point only. This was the center of the front wall of the combustion chamber and the point from which the thrust was simulta- neously received. The other two supporting elements al- lowed the engine to move along them during its expansion as a result of the high temperature.

The engine test bench, apart from the standard elements allowing startup and running of the engine, was equipped with ultrafast Kistler pressure transducer assigned for com- bustion chamber actual pressure measurement. To avoid thermal damage to the sensor, it was equipped with a water cooling system and a temperature control system.

The tested pulsejet engine was fueled by propane gas. Fuel flow measurement was provided by rotameter with 4% accuracy. To increase the accuracy of rotameter readings depending on fuel pressure, two fuel pressure gauges were installed in the system – one at the inlet and one at the out- let of the meter. Additionally, to verify fuel flow readings a precise scale was used to weight the gas container before and after the engine run. To control gas fuel flow as pre- cisely as possible propane bottles were equipped with a heating and temperature monitoring system. The thrust measurement was carried out by means of a tensometric beam connected to the measuring card using the necessary transducer.

To avoid thrust readings distortions a special force transformation system was designed to allow movement of sensor together with the engine horizontal axis when it was increasing its volume due to high temperature.

Fig. 2. Measurement system block diagram

To measure mean temperature in the outlet and inlet sta- tions K-type thermocouples were used. A dynamic tem- perature measurement layout will be described further in this article.

Data acquisition was carried out using a PXI – 1082 computer with a 6363 data acquisition card. The acquisi- tion, archiving and initial analysis of test data took place in the LabView environment. The block diagram of the entire measuring system is shown in Fig. 2.

**3\. EGT in outlet station measurement**

**3\.1. Selection of measuring method**

Temperature measurement in exhaust station of pulsejet engine is one of the pivotal elements of the pulse combus- tion research program. It not only provides information about combustion quality but it also becomes a significant value when verifying numerical simulations.

Despite the importance of this parameter, authors of this publication found it impossible to come across any work which would refer to the analyzed problem in the field of pulsating combustion research in a satisfactory manner. In works [8, 9], some trials are undertaken but they are only rough measurements of mean EGT without any detailed comments. Authors of [8] also emphasize difficulties dur- ing the tests of pulsejet engine.

Some advanced works [5, 6] were conducted by internal combustion engines researchers. In [5] authors pointed out that measurement of crank-angle resolved EGT is a chal- lenging task because modern optical non-intrusive meas- urement methods requires substantial engine modifications and are consequently in few engine research laboratories. Authors provide precise EGT measurements but also con- cluded that this is only estimation and further work is need- ed. Similar work and conclusions were developed in [6]. But in this case there is no crank-angle resolved EGT esti- mation. It was concluded that further work is necessary to determine the method which ought to allow examination of high frequency cyclic fluctuations.

Other group of researchers was focused on thin film ul- trafast thermocouples [1–3]. This kind of sensors seems to be the most promising because the time constant is of the order of ns. Moreover, the sensors are able to withstand temperatures up to 790°C [1]. Unfortunately, their applica- tion in harsh environment requires placing them on some surface [3]. This in turn causes increase in the time of reac- tion because the sensor is measuring the surface tempera- ture, so in consequence the real time constant is dependent of thermal inertia of surface’s material.

After taking into account different hardware solutions, a dynamic temperature measurement system based on sheathed thermocouples was chosen. Thermocouples are widely used in all kinds of combustion engines because their small sizes and reasonable time-constant allow for measurement during engine run. Additionally, in the appli- cation considered, the sensor could be destroyed easily. With thermocouples, it was possible to keep the cost of frequent sensor replacement at acceptable levels.

The K-type thermocouple used met the criteria for measuring the temperature in the engine outlet station. Its measuring range is from –100°C to 1000°C for long-term

_Temperature estimating method for exhaust gases in valveless pulsejet engine_

COMBUSTION ENGINES, 2020, 182(3) 5

measurements, while with temporary use the measuring range is from –200°C to 1300°C. The thermocouple is suit- able for measuring temperature in an inert, reducing, oxi- dizing and vacuum atmosphere. For accuracy class 1 in the range from –40°C to 375°C, the temperature deviation is equal to 1.5°C, and in the range from 375°C to 1000°C the deviation is 0.4% [14].

The measuring junction of a thermocouple should be grounded to the metal protective sheath. This results in a short time constant. The protective cover is required to provide protection against mechanical damage to the junc- tion.

Proper selection of material of the outer metal cover provides protection against adverse environmental effects. It also affects the time constant. Inconel 600 (75% Ni, 16% Cr, 8% Fe) has been deemed the most suitable. It has the following properties [14]:

– good overall corrosion resistance, – very good oxidation stability, – the maximum operating temperature in the air of 1150°C,

– not recommended for an atmosphere above 750°C containing sodium.

The diameter of the protective cover influences the thermoelement time constant: the larger the protective cov- er diameter, the longer time constant. The construction of the dynamic temperature measuring thermocouple used in this research had the smallest protective cover diameter available at the manufacturer that is 0.5 mm, which ensures the time constant of about 8 ms.

The thermocouples were placed on a special trolley that enabled them to move with the engine (Fig. 3). Thanks to this, during each test the temperature measurement was carried out in the same position relative to the engine outlet section.

Fig. 3. The view of the system of thermocouples

Due to weak stiffness the actual temperature sensor was routed inside metal pipe of a small diameter to protect

it against bending when engine was running. Only the measuring junction was outside the pipe. The mean temper- ature sensor was routed outside the metal pipe and mechan- ically connected to it (Fig. 3).

The method of introducing an additional temperature sensor was used to compensate the temperature in the cold junction of the actual thermocouple. It consisted of a PT 100 sensor with an accurate transducer. The solution diagram is shown in Fig. 4. View of the cold end compen- sation system of the instantaneous thermocouple is shown in Fig. 5. To ensure greater stability of the cold junction temperature, the reference thermocouples together with the resistance sensor were placed in a thick-walled metal tube filled with foamed polystyrene (Fig. 5). The connection of the reference system with the measuring thermocouple was ensured by means of MT-type "socket-plug" terminals (Fig. 5). Due to its small dimensions, the entire compensation system occupied relatively little space on the test stand.

Fig. 4. Schematic diagram of actual temperature measurement system

Fig. 5. Construction of actual temperature measurement system

Due to the fact that the thermocouple characteristics are non-linear, the temperature of the cold junction should be converted to Seebeck voltage (E2) in accordance with PN-EN 60584-1. The potential difference between cold and hot junction ΔE should be summed with Seebeck voltage E2. The obtained result – the electromotive force E1 should

Cold junction

MT plugs

PT 100 sensor pin

Cold junction ther- mocouples

PT 100 sensor

Cold junction ther- mocouples

Metal tube

Foamed polystyrene

Trolley

Protective tube

Mean temperature sensor

Actual

temperature

sensor

Fulcrum

Metal pipe

_Temperature estimating method for exhaust gases in valveless pulsejet engine_

6 COMBUSTION ENGINES, 2020, 182(3)

be converted into the tested temperature, using the tables contained in PN-EN 60584-1.

E1 = E2 + ∆E (1)

Voltage ΔE measurement was carried out in a way to meet the law of Intermediate Metals requirements. For this purpose, voltmeter connectors were plugged in MT socket. This place was located away from heat sources, and the signal was transmitted to the measuring card through a shielded cable with a BNC connector at the end. The role of voltmeter was taken by NI 6363 DAQ. The signal from the mean temperature thermocouple was amplified, con- verted and averaged by a measuring transducer with elec- tronic cold junction compensation.

**3\.2. Verification of dynamic temperature measurement system** During tests the signal from the thermocouple was sam- pled with frequency of 3500 Hz and then logged. To verify the proposed method, a spectral analysis of the recorded signal was carried out (Fig. 6).

Fig. 6. Spectral analysis of signal from actual temperature thermocouple

Analyzing the spectrum image in detail (Fig. 6) a num- ber of observations about the tested signal can be noted, inter alia it can be deduced that:

– the spectral line for a value of about 55 Hz is caused by the influence of electrical network interference,

– the spectral line for a value of approx. 230 Hz is caused by the operation of the spark plug during en- gine tests,

– for frequencies above 350 Hz, the spectrum is rela- tively flat,

– the band around 112 Hz is the frequency of the en- gine – this coincides with the frequencies deter- mined by other methods.

Engine operating frequency was determined in two in- dependent ways:

– based on spectral analysis of signal of combustion chamber actual pressure,

– based on spectral analysis of sound emitted by the engine.

The results of the evaluation of the engine operating frequency for selected tests are shown in Fig. 7.

Fig. 7. The value of the engine operating frequency in function of the test number

In Figure 7 it can be seen that the highest concentration of results is in the range of 100–120 Hz. The average en- gine operating frequency based on pressure waveforms was found to be 108.7 Hz with a standard deviation of about 7.4 Hz, while for sound analysis it was 108.6 Hz with a standard deviation of about 5.0 Hz. The differences be- tween the methods are insignificant.

It can be assumed that the main harmonic of the signal generated by the thermocouple was determined by the fre- quency of engine operation. This was confirmed by spectral analysis of the pressure signal in the combustion chamber and the sound emitted by the engine. For analyzed test the engine operational frequency was equal to 112 Hz. So, it can be deduced that the thermocouple was responding for temperature step function during engine single period. This could lead to conclusion that by using chosen thermocouple it was possible to measure exhaust gases dynamic tempera- ture. A more detailed description of this process will be outlined in chapter 3.3.

**3\.3. Determination of the dynamic temperature in the exhaust section** The temperature measurement in the exhaust section of the pulsejet engine was not balanced. Due to the fact that the sensor was not in the thermal equilibrium with flowing medium it was necessary to take the thermometric lag of the sensor into account. During each test the thermocouple had its own temperature which was different from the me- dium temperature [12].

According to [12] thermocouple time constant was the time for the sensor to reach 0.632 part of the medium tem- perature excess over the sensor temperature. It was deter- mined by its manufacturer that a time constant for the type K thermocouple in question is approx. 8 ms.

The thermocouple response to the violent temperature change provided by the manufacturer is shown in Fig. 8.

_Temperature estimating method for exhaust gases in valveless pulsejet engine_

COMBUSTION ENGINES, 2020, 182(3) 7

Fig. 8. Sensor response to temperature step function

It can be deduced from the chart shown in Fig. 8 that about 50 ms were needed to equalize the sensor temperature with the medium temperature. In addition, thermocouple time constant was equal to 8 ms, i.e. it was only slightly smaller than a single engine operating period, which is equal to 9 ms. It should be noted that temperature reading obtained from a thermocouple will be different from real temperature of the medium being tested. According to [13] inflow of fresh air to the combustion chamber lasts approx- imately 40% of the single cycle time. Due to the fact that the exhaust pipe in this engine was significantly longer than inlet pipes, the inflow of fresh air in the outlet section was even shorter so in consequence the outflow was longer than 60% of cycle time. Such behavior was a consequence of hot gases mass inertia which was outflowing from the exhaust pipe even after the negative pressure was reached in the combustion chamber [13]. After averaging the pressure and temperature waveforms, it was assumed that for the ana- lyzed test, the gases flow out through the outlet cross- section about 75% of the entire cycle time. However, the inflow of fresh air took about 25% of the time of the single cycle. This hypothesis is also consistent with exhaust gases speed record presented in publication [9]. With such out- flow to inflow ratios, it was impossible to approximate the temperature course with a sine wave. Since the temperature change in the engine was periodic, it should be remembered that the temperature of the sensor had smaller amplitude and was shifted in phase compared to real temperature course. From [12] it follows that for sine input function sensor amplitude is equal to:

Ta = Tga 1+ω ² τ ² (2)

Phase shift is equal to:

φ = arc tg(ωτ) (3)

where Ta – is the pulsation temperature amplitude, Tga – mean temperature of media ω – frequency of pulsation, τ – sensor time constant, φ – phase shift between real tempera- ture course and sensor temperature.

An exemplary temperature measurement in the outlet section was carried out for the following conditions:

– an ambient temperature of 20°C,

– fuel mass flow rate 4.5 g/s. After using a bandpass filter with an 80-160 Hz trans- mission bandwidth, the dynamic temperature course from the sensor was obtained (Fig. 9). The temperature course of the sensor presented in Figure 9 is not equal to the actual engine outlet temperature. Since the analyzed waveform is not a sine wave, the relationship between the medium tem- perature and the sensor temperature proposed in publication [12] does not give the expected result. This will be detailed further in the text.

Fig. 9. The actual temperature sensor signal course

Since the estimation of the temperature course in the outlet section of the pulse jet engine by analytical method did not give satisfactory results, simulations of thermocou- ple behavior in given operating conditions were carried out. For the purpose of the simulation it was assumed that: – engine operational frequency is equal to 112 Hz, – the outflow from outlet station takes 75% of total time of single cycle time,

– the inflow through outlet station takes 25% of total time of single cycle time,

– the temperature of incoming air is equal to an ambient temperature of 20°C,

– the exhaust gases temperature – iterated variable.

During the subsequent iterations for given operational conditions the exhaust gases temperature was changed to reach the closest match between simulated and registered signal. To make simulation as close to reality as possible the behavior of mean temperature sensor was iterated in parallel. The resultant simulated course for dynamic tem- perature sensor is presented in Fig. 10.

In Figure 10 first simulated point corresponds to tem- perature which sensor reached after the outflow in first engine period. The second point corresponds to the end of inflow. From the simulated course it can be deduced that after about 35 ms the sensor was thermally stabilized.

Due to unstable work of the engine directly after the start up, only sections when the thermocouple was thermal- ly stabilized were chosen for comparison. The comparison of simulated and real sensor behavior is presented in Fig. 11.

The presented comparison shows that the amplitudes of the real wave are slightly smaller than the simulated ones. This may be due to the fact that the air that was drawn in by the engine had a slightly higher temperature during its op- eration as a result of heating the environment with hot ex-

_Temperature estimating method for exhaust gases in valveless pulsejet engine_

8 COMBUSTION ENGINES, 2020, 182(3)

haust fumes. Secondly, the real waveform has a very irregu- lar shape and is strongly distorted.

Fig. 10. Simulated signal course from instantaneous temperature sensor

Fig. 11. Comparison of simulated and real instantaneous temperature sensor behavior

From Fig. 11 it could be also deduced that times of rise and decay are similar, what might be treated as further confirmation of assumed outflow to inflow relation, as well as confirms that the time constant taken to the simulation is appropriate.

Despite of number measures taken to improve the quali- ty of signal from the sensor, the signal distortions were still present. This was mainly caused by the fact that the ther- mocouple measures temperature at one point and local flow fluctuations produces the random noise. What is more, in the outlet station of the engine a flame could be observed which resulted in further distortions of sensor readings due to ionization of air in the vicinity of the sensor. It is not possible to completely remove distortions from the ana- lyzed waveform. Especially, the random noise mentioned above. However, the presented accuracy should be suffi- cient to estimate the maximum exhaust gas temperature. In the discussed case, it was around 625°C which gives an amplitude of A = 605°C. When assuming a sinusoidal course of temperature changes, according to publication [12], the sensor amplitude calculated on the base of equa- tion (2) should be around 450°C. This value is far from reality and confirms the statement that formula (2) is inade- quate for the case considered. The course of the iterated

real, simulated and thermocouple measured signal curves are shown in Fig. 12.

Fig. 12. Comparison of simulated and real sensor behavior with estimated real temperature course

In Figure 12 between real temperature course and ther- mocouple signals a phase shift calculated accordingly to equation 3 was applied. According to calculations, the tem- perature of the sensor reaches its maximum after 3.3 ms from reaching the maximum temperature in the outlet sta- tion, which is about 1/3 of the engine's single cycle time. As can be easily noticed in Fig. 12, the temperature of the sensor increases when the inflow of fresh air through the outlet station begins and decreases when the outflow of hot gases continues. This arrangement of the waveforms may suggest that the formula used to calculate the phase shift is inadequate or there are some errors in the initial assump- tions of the simulation.

Firstly, the real temperature changes can be more vio- lent than assumed. This could be due to the fact that hot gases leave the exhaust pipe in isothermal portions that flow through the outlet section for some time. In simulation it was assumed that it is one point with infinitely short duration. It can be similar in the inflow cycle. A portion of air with a constant temperature higher than assumed in the simulation can be sucked in. This may be due to heating the ambient air in the vicinity of outlet station by hot fumes what was described earlier in the text.

In the next drawing (Fig. 13) the simulation results with real waveform of mean temperature sensor are compared.

Fig. 13. Comparison of simulated and real average temperature sensor

behavior

_Temperature estimating method for exhaust gases in valveless pulsejet engine_

COMBUSTION ENGINES, 2020, 182(3) 9

The simulated thermocouple waveform shown in Fig. 13 has a significantly greater amplitude than the real course. This can further confirm the fact that the temperature of the air sucked through the outlet is higher than the ambient temperature. However, both waveforms are consistent in terms of pattern and frequency. Both waveforms also oscil- late around the same 474°C value. The simulated and rec- orded waveform for thermocouple with a 8 ms time con- stant also oscillates around this value. This may indicate that, despite the simplifications adopted, it was possible to correctly estimate the true temperature changes in the outlet section of the pulsejet engine.

**4\. Summary**

Temperature measurement in the outlet station of a pulsejet engine is a complicated task. This undertaking is hampered by such properties of the tested object as the explosive nature of the combustion process causing large fluctuations in flow velocity, vibrations of the structure and acoustic effects, as well as the lack of generally available sensors that would allow direct measurement of tempera- ture oscillations in the outlet section of the tested engine.

A significant difference in the duration of the outflow phase and the inflow of air through the outlet station results in the inability to use known and proven relationships to

determine the real temperature of the medium being tested. This is due to the fact that the course of temperature chang- es cannot be approximated by a sine wave. In addition, it is not possible to describe the actual temperature as a continu- ous function of time. It also translates into the inability to analytically determine the RMS or average value of the analyzed waveform.

The aim of the presented works was to determine EGT in the outlet section of a pulsejet. Its maximum value and frequency of change is particularly useful for further analy- sis. The method to achieve this goal should be simple and quick so that EGT can be estimated after each specific test, without causing significant breaks in work. Therefore, it was decided to develop an iterative EGT method. The method is rough, and the results should be treated as pre- liminary.

Iterating of the maximum temperature values in the out- let section proved to be the effective approach to the prob- lem. Thanks to this, it was possible to determine the ap- proximate value of exhaust gases temperature. Due to ap- plied simplifications however, this result is also subject to uncertainty. Despite this, at the current level of work, the obtained accuracy seems to be sufficient.

**Bibliography**

[1] ARJAVALINGAM, G., HAYNES, R.D., HYER, G.N. et al. High‐temperature thin‐film Pt-Ir thermocouple with fast time response. _Review of Scientific Instruments_ . 1987, **58** (5), 875- 877. https://doi.org/10.1063/1.1139649

[2] BORDATCHEV, E., CHANDRA, S., HEICHAL, Y. A fast- response thin film thermocouple to measure rapid surface temperature changes. _Experimental Thermal and Fluid Science._ 2005, **30** (2), 153-159.

https://doi.org/10.1016/j.expthermflusci.2005.05.004

[3] CHEN, L., FRALICK, G., GREER, L. et al. Design and operation of a fast, thin-film thermocouple probe on a turbine engine. 50 th AIAA/ASME/SAE/ASEE Joint Propulsion Con- ference, _NASA Center for AeroSpace Information (CASI). Conference Proceedings._ 2014\.

https://doi.org/10.2514/6.2014-3923

[4] DE JONG, W., KUDRA, T., MENG, X. A state-of-the-art review of pulse combustion: Principles, modeling, applica- tions and R&D issues. _Renewable and Sustainable Energy Reviews._ . 2016, **55** , 73-114.

https://doi.org/10.1016/j.rser.2015.10.110

[5] FLECK, B., GAYNOR, J., HUNG, P. et al. Fast response exhaust gas temperature measurement in IC engines. _SAE Transactions._ _Journal of Passenger Cars: Electronic and Electrical Systems._ 2006, **115** (7), 598-609.

[6] FLECK, R., KEE, R.J., MCENTEE, P.T. et al. Measurement of exhaust gas temperatures in a high performance two-stroke

engine. _SAE Transactions._ _Journal of Engines_ . 1998, **107** (3). 2413-2423.

[7] HROMASOVA, M., LINDA, M. Analysis of rapid tempera- ture changes. _Agronomy Research._ 2016, **14** (3), 768-778.

[8] LING, Y., MIN, L., WEN, C. Experimental analysis of com- bustion performance in pulse jet engine. _Energy Procedia._ 2016, **100** , 248-252.

[9] POBEZHIMOW, V.N. Flight efficiency of a pulsejet. _Russian Aeronautics._ 2010, **53** (1), 77-80.

https://doi.org/10.3103/S1068799810010137

[10] Pulsating Combustion. International Symposium. Monterey 1991. Print _. Combustion Science and Technology_ . 1993, **1** (6).

[11] THOMA, K. Dynamic temperature measurements on a ther- mally activated self-healing ionomer. _Journal of Intelligent Material Systems and Structures_ . 2014, **25** (1), 25-30.

https://doi.org/10.1177/1045389X12444487

[12] WIŚNIEWSKI, S. Pomiary temperatury w badaniach silników i urządzeń cieplnych. _Wydawnictwo Naukowo- Tech-niczne_ Warszawa 1983.

[13] WÓJCICKI, S. Silniki pulsacyjne, strumieniowe, rakietowe. _Wydawnictwo Ministerstwa Obrony Narodowej._ Warszawa 1962.

[14] https://www.czaki.pl/content-dir/uploads/czaki- czujniki\_termoparowe.pdf; accessed 02.2020.

Adrian Trzeciak, MEng.. – Faculty of Power and Aeronautical Engineering, Warsaw University of Technology. e-mail: _adrian.trzeciak.dokt@pw.edu.pl_

Prof. Marian Gieras, DSc., DEng. – Faculty of Power and Aeronautical Engineering, Warsaw University of Technology. e-mail: _marian.gieras@pw.edu.pl_
