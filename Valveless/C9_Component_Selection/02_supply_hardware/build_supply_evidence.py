#!/usr/bin/env python3
"""Build the C9 supply hardware evidence/BOM handoff. No network or simulation."""
from pathlib import Path
import csv, hashlib, json, re
ROOT=Path(__file__).resolve().parent
def dump(name,obj):
    (ROOT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def unwrap(obj):
    return obj.get("value",obj) if obj.get("status")=="fulfilled" else obj
def rawtext(name):
    obj=unwrap(json.loads((ROOT/"evidence/raw"/name).read_text()))
    return "\n".join(c["text"] for c in obj.get("content",[]) if c.get("type")=="text")
source_specs=[
("H01","Sievert adjustable regulators","https://sievert.se/en/products/gas-and-control-systems/pressure-regulation-devices/adjustable-pressure-regulators/","second0.json","306311 / 308315 Technical data","manufacturer","No inlet range, droop curve, lock-up or capacity conditions recovered."),
("H02","Sievert regulator instruction","https://cnu604.saas.contentserv.com/admin/ImageServer.php?ID=4aedba367660%40cnu604&download=true&downloadname=Regulator+instruction.pdf&rand=2ec1cc5dc643069a258e1862b6f9c6f9","third0.json","English: Regulators; manometer; series 3061/3063; Table 1","manufacturer_document_on_asset_server","1–4 bar continuously adjustable; Table 1 extraction is column-interleaved and is not digitized as a flow curve. Inlet limit and explicit pressure reference absent."),
("H03","GOK M50-V with manometer 01-542-16","https://gok.pl/produkt/reduktor-12-kg-h-05-4-bar-kombi-x-3-8-lh-kn-z-man/","gok_rego_pricing_confirm.json","Numer katalogowy; Opis produktu; Dane techniczne; Użytkowanie","manufacturer_country_site","Exact code, manometer, vapor use; optional EFV prose does not mean this SKU includes EFV."),
("H04","GOK M50 original manual","https://www.gok.de/media/9b/71/1e/1714740522/0157350_DRG_DE.pdf?ts=1777339637","gok_manual_full.json","TECHNICAL DATA; CONNECTIONS; Article 01 573 50 b, issue 08.2015","manufacturer","All recovered nominal pressures are bar without explicit g/abs. Minimum inlet = outlet +1.5 bar; full capacity curve and lock-up absent."),
("H05","GOK Inlet connectors EN","https://www.gok.de/media/b2/ca/ae/1721823812/Gas_Eingangsanschluesse_EN.pdf?ts=1778664629","last1.json","Inlet connectors: Combined connector Komb.A, G.5; separate POL G.7/G.9/G.10","manufacturer","Text extraction interleaves adjacent rows. W21.8x1/14 LH is clear; PA seal row appears adjacent and remains to be checked against drawing for supplied SKU."),
("H06","Daekwang pressure regulators DK305","http://www.dk-star.co.kr/02_product/product05.php","dk_full.json","LPG조정기 DK305 row: 사용압력/유량/비고","manufacturer","L/h standard/actual basis, temperature, inlet maximum and g/abs not specified."),
("H07","ToolnShop DK-305 domestic listing","https://www.toolnshop.co.kr/Shop/Shop_view/?code=19499","dk_full.json","DK-305 row; VAT exclusion; shipping note","korean_retailer","39,100 KRW excludes VAT; seller 5kg/H text has dimension error under '사용압력' and is not a capacity basis."),
("H08","RegO 597F manufacturer datasheet","https://pages.regoproducts.com/wp-content/uploads/2021/08/LPG_High_Pressure_Industrial_Commercial_Regulators_597F.pdf","rego_full.json","Ordering Information; two capacity footnotes","manufacturer","Named 20% droop capacity point is available, not a flat flow curve. Inlet maximum and lock-up absent. Generic paragraph 3–100PSIG conflicts with detailed 597FA row1–15PSIG; specific row retained."),
("H09","RegO 597FA current product","https://www.regoproducts.com/productdetails.597FA.html","rego_full.json","Specifications","manufacturer","Explicit1–15PSIG;37kg/h;1/4 F.NPT inlet; pressure range bar rounded."),
("H10","RegO 597F series current page","https://www.regoproducts.com/products/pressure-regulators-and-accessories/first-stage-regulators/597f-series.html","gok_rego_pricing_confirm.json","597F Series application","manufacturer","Explicit BARG confirms gauge convention for family; use specific 597FA PSIG row for range."),
("H11","Bürkert 6027 EU datasheet","https://www.burkert.com/en/Media/plm/DTS/DS/ds6027-standard-eu-en.pdf","burkert_full.json","p23 §8.8 DIN EN161(PO19) ordering; p7 §3.8 fuel gases; pp3–5 general technical data","manufacturer","Exact322103 is24VDC FKM stainless DN4 G3/8 female, gas0–6bar. Kv=water value; no LPG mass curve or price. Gas approvals must be stated on supplied item."),
("H12","GOK medium pressure hose0450200","https://www.gok.de/en/Medium-pressure-hose-assembly-rubber-0450200","gok_hose_full.json","Technical data; coupling nut x coupling nut:0450200 row","manufacturer","PS10bar,6.3x3.5mm,1500mm,G3/8LH nut both ends. Upper temperature not in recovered page; complete installed connection not approved."),
("H13","ToolnShop Campmaster empty LPG cylinders","https://www.toolnshop.co.kr/Shop/Shop_view/?code=82530","cylinder_connections_confirm.json","LPG(3kg)/(5kg)/(10kg) rows; 빈용기; steel; price VAT exclusion","korean_retailer","Only seller record:7.1/12/24L and6.1/9.6/11.9kg. Maker field Korea vs origin India; actual valve, vapor draw, serial certificate and vaporization curve absent."),
("H14","Korea Gas Engineering HYRM catalogue","http://catalog.koreagaseng.com/products/gas-equipments/lpg-pressure-regulator","dk_full.json","HYRM adjustable type: HYRM-10A row; non-adjustable HYRM-35 row","korean_supplier_catalogue","Domestic POL Handle LH W22.5x14T evidence. HYRM-10A cannot be equated to retail HYRM-10. Intro text15.6MPa conflicts with table1.56MPa; do not copy intro."),
("H15","Wolf exact GOK0154216 retail","https://www.wolf-online-shop.de/GOK-Gasregler-M50-V-12kg-h-0-5-4bar-Komb-A-x-G3-8LH-KN-Man::379893.html","gok_rego_pricing_confirm.json","Price; HAN0154216; product title","foreign_retailer","EUR69.90 inclGerman19%VAT excludes shipping. No Korean landed quote or live stock confirmation."),
("H16","Cavagna Compressed Gases Regulators Catalog2026","https://www.cavagnagroup.com/wp-content/uploads/2026/03/Compressed-Gases-Regulators-Catalog.pdf","cavagna_full.json","pp4–5 S5000 50H290LPGF; pp6–7 S6000 60H290LPGF","manufacturer","LPG-Propane,p1BAR25,p2BAR0–4; connections to be specified, standard5m3/hISO2503. No explicit gauge/absolute, minimum stable control, inlet minimum, droop or lockup; not fully configured order."),
("H17","Cavagna UK/Ireland LPGProductGuide","https://www.cavagnagroup.com/wp-content/uploads/2023/05/Uk-Ireland-%E2%80%93-LPG-Product-Guide.pdf","cavagna_full.json","High Pressure Regulators:9115901151/9115901053","manufacturer","Both variants start0.5bar; not a solution to lower-end pressure range."),
]
ledger=[]
for sid,title,url,raw,locator,kind,limit in source_specs:
    text=rawtext(raw)
    document_starts=list(re.finditer(r"(?m)^# [^\n]*\nURL: ([^\n]*)\n",text))
    matches=[(i,m) for i,m in enumerate(document_starts) if m.group(1)==url]
    if len(matches)!=1: raise RuntimeError(f"Source URL missing/duplicated: {sid}")
    index,match=matches[0]
    begin=match.start()
    end=document_starts[index+1].start() if index+1<len(document_starts) else len(text)
    page=text[begin:end]
    filename=f"evidence/pages/{sid}.md"
    (ROOT/filename).write_text(page.strip()+"\n",encoding="utf-8")
    ledger.append(dict(source_id=sid,title=title,url=url,locator=locator,source_type=kind,
       raw_archive=f"evidence/raw/{raw}",page_archive=filename,
       page_text_sha256=hashlib.sha256((ROOT/filename).read_bytes()).hexdigest(),
       retrieved_date_utc="2026-10-30",limitations=limit,
       artifact_type="connector-extracted text, not original PDF/image bytes"))
dump("source_ledger.json",ledger)
PSI=6894.757293168
def uncertain_pressure(low,high,unit):
    scale={"bar":100000.0,"MPa":1000000.0}[unit]
    return dict(original_range=[low,high],original_unit=unit,manufacturer_reference="not_explicit_in_recovered_text",
       calculation_reference="gauge_assumption_only",assumed_gauge_range_Pa=[low*scale,high*scale],
       absolute_conversion="p_abs = measured local atmospheric pressure + p_g")
regulators=[
dict(id="R_GOK_0154216",manufacturer="GOK",model="M50-V",order_number="01 542 16 / 0154216",
 role="broad_range_LPG_vapor_cold_bench_quote_candidate",fuel="LPG gas phase; liquid phase excluded H03",
 outlet=uncertain_pressure(.5,4,"bar"),inlet=dict(original="pd +1.5 bar to16.0bar",minimum_headroom_Pa=150000,maximum_nominal_bar=16,maximum_permissible_PS_bar=16,reference="not_explicit; gauge assumption only for conversion"),
 capacity=dict(nominal_kg_h=12,test_inlet_pressure=None,test_outlet_pressure=None,test_temperature_K=None,curve_points=[],usable_as_flat_curve=False),
 inlet_connection=dict(name="Komb.A",designation="G.5",thread="W21.8 x1/14 LH",seal="PA appears in general connector table; drawing and supplied SKU require confirmation"),
 outlet_connection=dict(name="G3/8 LH-KN",sex="male",seat="cone nozzle; exact drawing required",standard="GOK manual H.6"),
 ambient_temperature_C=[-20,50],droop_curve=None,lockup_pressure=None,includes_manometer=True,includes_EFV=False,
 approval="EU/UKCA type examination GGV, per manufacturer; Korean installation/approval not established",
 price=dict(value=69.90,currency="EUR",VAT="includes German19%",shipping_excluded=True,korean_landed_KRW=None,source="H15"),
 selection_condition="Use 0.5–4bar only under labelled gauge interpretation until reference confirmed; preserve150kPa headroom. Do not infer nominal12kg/h regulation at every outlet or cylinder pressure.",
 sources=["H03","H04","H05","H15"]),
dict(id="R_DK305",manufacturer="Daekwang (대광)",model="DK305",order_number="DK305 / retailerDK-305",
 role="lower_cost_domestic_low_pressure_cold_bench_quote_candidate",fuel="LPG/propane product per H06",
 outlet=uncertain_pressure(.01,.1,"MPa"),inlet=dict(original=None,minimum_headroom_Pa=None,maximum_nominal_bar=None,maximum_permissible_PS_bar=None),
 capacity=dict(original_value=2000,original_unit="L/h",original_parenthetical_pressure_MPa=.05,pressure_location=None,standard_or_actual_volume=None,test_temperature_K=None,mass_kg_h=None,curve_points=[],usable_as_flat_curve=False),
 inlet_connection=dict(thread="L-W22.5-14山",sex=None,seat=None,seal=None),
 outlet_connection=dict(thread="L-M16x1.5",sex=None,seat=None,seal=None),
 low_pressure_gauge_full_scale_MPa=.3,ambient_temperature_C=None,droop_curve=None,lockup_pressure=None,includes_manometer=True,
 approval="Manufacturer labels Korean Gas Safety Corporation inspected product; exact current certificate not archived",
 price=dict(value=39100,currency="KRW",VAT="excluded",VAT10pct_arithmetic=3910,with_VAT_arithmetic=43010,base_parcel_shipping_KRW=3000,with_VAT_and_base_shipping_arithmetic=46010,stock="not confirmed",source="H07"),
 selection_condition="0.3MPa gauge full scale is not adjustable outlet range. At1bar nominal maximum there is no demonstrated regulation reserve; use only qualified loaded pressure points.",
 sources=["H06","H07"]),
dict(id="R_SIEVERT_306311",manufacturer="Sievert",model="adjustable regulator with HFV",order_number="306311",EAN="7314523063118",
 role="manufacturer_verified_1_to4bar_comparison_quote_candidate",fuel="propane/LP Gas burners per manufacturer instructions",
 outlet=uncertain_pressure(1,4,"bar"),inlet=dict(original=None,minimum_headroom_Pa=None,maximum_nominal_bar=None,maximum_permissible_PS_bar=None),
 capacity=dict(original_range_kg_h=[5,12],range_mapping_to_pressure="not established",test_inlet_pressure=None,test_outlet_pressure=None,test_temperature_K=None,curve_points=[],usable_as_flat_curve=False),
 inlet_connection=dict(name="POL",thread="full designation not given on exact current SKU page",seat=None,seal=None),
 outlet_connection=dict(name='BSP3/8 LH',sex=None,seat=None,seal=None),
 material="brass",ambient_temperature_C=None,droop_curve=None,lockup_pressure=None,includes_manometer=False,gauge_option=dict(order_number="720730",thread="G1/8",source="H02"),
 includes_HFV=True,approval=None,price=dict(value=None,currency=None,korean_landed_KRW=None),
 selection_condition="POL label alone does not establish mating to Korean L-W22.5 valve. HFV is not commanded shutoff, nonreturn valve or flame arrestor.309122 is fixed2bar and excluded from adjustable shortlist.",
 sources=["H01","H02"]),
dict(id="R_REGO_597FA",manufacturer="RegO",model="597FA",order_number="597FA",
 role="explicit_gauge_pressure_and_named_droop_point_comparison_quote_candidate",fuel="propane gas; manufacturer allows liquid or vapor",
 outlet=dict(original_range=[1,15],original_unit="PSIG",manufacturer_reference="gauge_explicit",calculation_reference="gauge_confirmed",gauge_range_Pa=[PSI,15*PSI],absolute_conversion="p_abs=p_atm+p_g"),
 inlet=dict(original=None,minimum_headroom_Pa=None,maximum_nominal_bar=None,maximum_permissible_PS_bar=None),
 capacity=dict(manufacturer_nominal_kg_h=37,original_BTU_h=1750000,
   setpoint_definition=dict(set_pressure_PSIG=10,inlet_PSIG=100,flow_BTU_h=250000),
   capacity_point=dict(inlet_PSIG=30,outlet_actual_PSIG=8,setpoint_PSIG=10,flow_BTU_h=1750000,droop_fraction_of_set_gauge=.20),
   reference_temperature_K=None,heating_value_basis=None,curve_points=[],usable_as_flat_curve=False,
   note="20PSI inlet margin is capacity test condition, not a minimum operating requirement.37kg/h is manufacturer approximate metric rating, not our LHV conversion."),
 inlet_connection=dict(thread="1/4 female NPT"),outlet_connection=dict(thread="1/4 NPT",sex=None,source_note="Primary text gives NPT x NPT and1/4 size; outlet sex requires supplied drawing"),
 gauge_port="1/4 female NPT",ambient_temperature_C=None,droop_curve=None,lockup_pressure=None,
 includes_manometer=False,approval=None,price=dict(value=None,currency=None,korean_landed_KRW=None),
 selection_condition="Use exact1–15PSIG row despite family3–100PSIG summary. Inlet maximum/current installation manual and Korean pigtail remain unresolved; not released to cylinder service.",
 sources=["H08","H09","H10"]),
]
regulators.append(dict(id="R_CAVAGNA_50H290LPGF",manufacturer="Cavagna Group",model="S5000",order_number="50H290LPGF; inlet/outlet configuration still to be specified",
 role="lower_pressure_broad_range_nominal_control_quote_candidate",fuel="LPG-Propane explicitly named",
 outlet=uncertain_pressure(0,4,"bar"),inlet=dict(original="p1 BAR25; model description25-4BAR",maximum_nominal_bar=25,maximum_pressure_semantics="catalogue p1; full operation manual/pressure reference required",minimum_headroom_Pa=None),
 capacity=dict(original_value=5,original_unit="standard m3/h (ISO2503)",temperature_K=None,reference_pressure_Pa=None,test_inlet_pressure=None,test_outlet_pressure=None,mass_kg_h=None,curve_points=[],usable_as_flat_curve=False,note="Third row aligns with LPG in two-page table; use named standard only, not LHV or density conversion"),
 inlet_connection=dict(name="to be specified",sex=None,seat=None,seal=None),outlet_connection=dict(name="to be specified",sex=None,seat=None,seal=None),
 materials=dict(body="forged brass",EV_spring="Monel500",EV_seal="PTFE TFM1700",EV_filter="sintered CuNi",membrane="Neoprene"),
 ambient_temperature_C=None,droop_curve=None,lockup_pressure=None,includes_manometer=True,high_pressure_indicator="not fitted in LPG row",approval="ISO2503 compliant; gauges ISO5171 per catalogue",
 price=dict(value=None,currency=None,korean_landed_KRW=None),
 additional_same_range_model=dict(model="S6000",order_number="60H290LPGF",catalogue_p1_bar=25,catalogue_p2_bar=[0,4],standard_flow_m3_h=5,connections="to be specified"),
 selection_condition="0–4bar is nominal control span, not zero-pressure stable flow or guaranteed0.1bar regulation. Gauge remains explicit calculation assumption. GOK150kPa headroom does not transfer. Quote exact inlet/outlet variant and full capacity/droop/current price.",sources=["H16"]))
dump("regulator_candidates.json",{"schema_version":1,"scope":"quoteable bench design shortlist; no operating release","regulators":regulators})
shutoff=dict(id="V_BURKERT_322103",manufacturer="Bürkert",type="6027",article_number="322103",
 variant="PO19 DIN EN161 automatic shut-off valve for gas burners",function="2/2 direct-acting normally closed (CF A)",
 supply_voltage_VDC=24,voltage_tolerance_fraction=.1,duty_cycle="100% continuous, family data",
 orifice_mm=4,water_Kv_m3_h=.54,gas_pressure_range_bar=[0,6],pressure_reference="catalogue gas pressure range; not used as an absolute-pressure model",
 ports="G3/8 female; no LH designation; not NPT",body="stainless steel",seal="FKM/FKM",
 medium_temperature_C=[0,125],ambient_maximum_C=55,coil_size_mm=42,
 closing_time_ms_family=[50,80],opening_time_ms_family_DC=[20,30],
 timing_test_basis="family footnote:20C,6bar at valve outlet; not a verified LPG closing-under-flow test of supplied item",
 electrical_power_W=None,reverse_pressure_rating=None,flame_arrestor=False,
 approval_note="PO19 ordering row is explicit; approvals/conformities must be stated at enquiry and confirmed on supplied item. Do not transfer EN161 to every6027.",
 LPG_mass_capacity_curve=None,Kv_is_water_value_only=True,source_ids=["H11"],korean_price_KRW=None,stock_confirmed=False)
hose=dict(id="H_GOK_0450200",manufacturer="GOK",order_number="0450200 / 04 502 00",
 role="downstream_of_regulator_hose_quote_candidate",length_m=1.5,inside_diameter_mm=6.3,wall_thickness_mm=3.5,
 ports="G3/8LH coupling nut x G3/8LH coupling nut",maximum_permissible_PS_bar=10,cold_resistance_C=-30,
 maximum_temperature_C=None,construction="rubber with textile lining",approval="DVGW type test certificate per page",
 upstream_cylinder_direct_use_qualified=False,LPG_flow_curve=None,source_ids=["H12"],price_KRW=None,
 unresolved="G3/8LH nut is not directly interchangeable with322103 G3/8 female or TypeB NPT. Seat drawing, adapters, gas compatibility/current certificate and EFV selection remain.")
cylinders=[]
for mass,V,empty,height,D,price in [(3,7.1,6.1,310,255,59300),(5,12,9.6,380,310,87800),(10,24,11.9,540,310,91100)]:
 cylinders.append(dict(id=f"C_CAMPM_{mass}KG",brand="Campmaster / Shinhwa Gas",seller_model=f"LPG({mass}kg)",seller_product_code="19977",advertised_fill_class_kg=mass,advertised_water_volume_L=V,seller_weight_kg=empty,height_mm=height,diameter_mm=D,price_KRW_ex_VAT=price,price_KRW_incl_10pct_VAT_arithmetic=round(price*1.1),shipping="freight collect, final charge unknown",source_ids=["H13"],original_manufacturer_and_valve=None,vapor_draw_confirmed=False,composition=None,vaporization_curve=None,UA_W_K=None,qualification="seller-only design candidate; match actual stamped cylinder and valve before using in supply model"))
interfaces=[
dict(id="I01",from_part="actual filled cylinder valve",to_part="R_GOK_0154216 Komb.A",status="not_closed",reason="Komb.AW21.8LH vs domestic catalogueL-W22.5-14; exact valve, seat, seal and approved adapter/pigtail missing",adapter_SKU=None),
dict(id="I02",from_part="actual filled cylinder valve",to_part="R_DK305 L-W22.5-14",status="plausible_thread_family_only",reason="Domestic designation matches H14 nominal family; cylinder valve sex, profile and seat unverified",adapter_SKU=None),
dict(id="I03",from_part="actual filled cylinder valve",to_part="R_SIEVERT_306311 POL",status="not_closed",reason="POL varieties/seat not proved same as actual Korean valve",adapter_SKU=None),
dict(id="I04",from_part="regulator G3/8LH-KN male",to_part="H_GOK_0450200 G3/8LH nut",status="named_interface_candidate",reason="Same GOK cone/nut family; supplied seat drawing and torque/seal instructions required",adapter_SKU=None),
dict(id="I05",from_part="H_GOK_0450200 G3/8LH nut",to_part="V_BURKERT_322103 G3/8 female",status="not_closed",reason="LH hose union vs G female valve; connecting fitting/seat not selected",adapter_SKU=None),
dict(id="I06",from_part="R_DK305 L-M16x1.5",to_part="V_BURKERT_322103 G3/8 female",status="not_closed",reason="Different thread systems; manufacturer-approved gas hose/tail and adapter SKU required",adapter_SKU=None),
dict(id="I07",from_part="V_BURKERT_322103 G3/8 female",to_part="TypeB male1/8NPT cold meter",status="not_closed",reason="Thread standard and size differ; gas-rated interface fitting and assembled leak/flow qualification required",adapter_SKU=None),
dict(id="I08",from_part="cold meter/line",to_part="separate new hot jet and mount under a dedicated revised interface drawing; preserve existing C7 P007/P008 capped stub",status="not_closed",reason="Existing C7 P007/P008 capped cold geometry is preserved and is not converted into a hot lance; separate new pressure/thermal interface design and assembly calibration required",adapter_SKU=None)]
bom={"schema_version":1,"status":"reviewable_quote_candidates_not_purchase_or_hot_engine_release","selected_for_price_screening":"R_DK305",
     "selected_for_broad_range_pressure_envelope":"R_GOK_0154216","selected_for_lower_pressure_extension_quote":"R_CAVAGNA_50H290LPGF","alternative_regulators":[r["id"] for r in regulators],
     "shutoff_candidate":shutoff,"hose_candidate":hose,"cylinder_candidates":cylinders,"interfaces":interfaces,
     "manual_isolation":{"part":"actual certified cylinder shutoff valve","SKU":None,"price_KRW":None},
     "filter":{"SKU":None,"required":"supplier-selected LPG filter/cleanliness requirement for actual meter and shutoff"},
     "overpressure_protection":{"SKU":None,"required":"supplier-defined with regulator failure pressure/lockup and downstream pressure ratings; do not assume HFV is overpressure protection"},
     "measurement":{"mass_flow":{"model":None,"price_KRW":None,"note":"propane calibrated source/standardstate needed"},
       "pressure":{"models":None,"required":["cylinder/regulator inlet","loaded regulator outlet","meter/lance inlet","chamber synchronized absolute pressure"]}},
     "total_price_KRW":None,"budget_limit_KRW":500000,"known_price_component_totals_are_not_system_cost":True}
dump("supply_bom_candidates.json",bom)
pressure_table=[]
for out in [.5,1,2,3,4]:
 pressure_table.append(dict(regulator_id="R_GOK_0154216",outlet_nominal_bar=out,assumption="nominal gauge, manufacturer reference not explicit",outlet_assumed_gauge_Pa=out*1e5,atmosphere_assumed_Pa=101325,outlet_assumed_abs_Pa=101325+out*1e5,inlet_minimum_assumed_abs_Pa=101325+(out+1.5)*1e5,headroom_Pa=150000,source_ids=["H03","H04"]))
dump("pressure_handoff.json",{"schema_version":1,"disclaimer":"pressure reference remains labelled assumption for GOK/Cavagna; no flow/thermal claim","CavagnaS5000_nominal_assumed_gauge_Pa":[0,400000],"CavagnaS5000_headroom_Pa":None,"GOK_points":pressure_table,"RegO597FA_confirmed_gauge_Pa":[PSI,15*PSI],"DK305_assumed_gauge_Pa":[10000,100000],"Sievert306311_assumed_gauge_Pa":[100000,400000]})
with (ROOT/"regulator_candidates.csv").open("w",newline="",encoding="utf-8-sig") as f:
 w=csv.writer(f);w.writerow(["id","manufacturer","model","order_number","outlet_original_range","outlet_original_unit","pressure_reference","capacity_original","inlet_requirement","connections","sources"])
 for r in regulators:
  cap=r["capacity"]
  w.writerow([r["id"],r["manufacturer"],r["model"],r["order_number"],r["outlet"]["original_range"],r["outlet"]["original_unit"],r["outlet"]["manufacturer_reference"],json.dumps(cap,ensure_ascii=False),r["inlet"].get("original"),json.dumps([r["inlet_connection"],r["outlet_connection"]],ensure_ascii=False),",".join(r["sources"])])
# Documentary verification: source anchoring, pressure arithmetic, and reject unsupported curve/capacity transfer.
checks=[]
def ck(name,ok,detail): checks.append(dict(name=name,passed=bool(ok),detail=detail))
ck("all_sources_archived",all((ROOT/s["page_archive"]).is_file() and (ROOT/s["raw_archive"]).is_file() for s in ledger),"17 retained sources have page and raw tool-response archives")
ck("gok_exact_manometer_SKU","01-542-16" in (ROOT/"evidence/pages/H03.md").read_text(),"Primary country-site code and manometer variant")
ck("source_pages_have_body",all((ROOT/f"evidence/pages/{sid}.md").stat().st_size>3000 for sid in ["H03","H12"]),"GOK exact product and hose pages retain full body across repeated HTML headings")
ck("gok_headroom_primary","pd + 1.5 bar to 16.0 bar" in (ROOT/"evidence/pages/H04.md").read_text(),"No inferred capacity-headroom replacement")
ck("burkert_specific_PO19_SKU",all(s in (ROOT/"evidence/pages/H11.md").read_text() for s in ["322103","0…6","0.54","Ordering chart DIN EN 161 (PO19)"]),"Specific gas variant, not all6027 variants")
ck("no_flat_capacity_curve",all(not r["capacity"]["usable_as_flat_curve"] for r in regulators),"Rated capacity not a flow-vs-pressure curve")
ck("DK_no_unsupported_mass_conversion",regulators[1]["capacity"]["mass_kg_h"] is None,"L/h temperature and reference remain unknown")
ck("GOK_reference_not_claimed_gauge",regulators[0]["outlet"]["manufacturer_reference"]=="not_explicit_in_recovered_text","Assumed gauge values labelled")
ck("gok_pressure_arithmetic",all(abs(p["inlet_minimum_assumed_abs_Pa"]-p["outlet_assumed_abs_Pa"]-150000)<1e-9 for p in pressure_table),"150kPa headroom, reference-independent")
ck("no_invented_adapter_SKUs",all(i["adapter_SKU"] is None for i in interfaces),"No thread equivalence invented")
ck("system_budget_not_closed",bom["total_price_KRW"] is None,"Known prices are partial line items")
dump("verification.json",{"all_passed":all(c["passed"] for c in checks),"checks":checks,"scope":"document/source/arithmetic checks only; not product, gas system, engine or bench qualification"})
files=[]
for p in sorted(ROOT.rglob("*")):
 if p.is_file() and p.name!="artifact_manifest.json":
  files.append(dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
dump("artifact_manifest.json",{"files":files,"note":"Hashes describe local text/tool archives; original manufacturer PDF bytes were not downloaded."})
print(json.dumps({"sources":len(ledger),"regulator_candidates":len(regulators),"interfaces":len(interfaces),"verification_passed":all(c["passed"] for c in checks)},ensure_ascii=False))

