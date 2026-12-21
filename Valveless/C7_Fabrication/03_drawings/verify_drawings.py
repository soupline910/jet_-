#!/usr/bin/env python3
"""Read saved PDF/DXF/SVG and independently check nominal dimensional contracts.

This is a digital drawing QA program, never a manufacturing/hot-release test.
It deliberately derives expected pattern dimensions again from the frozen master.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import ezdxf
from ezdxf import bbox
import fitz

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
MM=72/25.4
checks=[]


def check(name,passed,actual=None,expected=None,scope='digital_geometry'):
    checks.append({'check':name,'pass':bool(passed),'actual':actual,'expected':expected,'scope':scope})


def close(a,b,tol=1e-7):
    return abs(a-b)<=tol


def color_is(c,hexcolor):
    return c is not None and all(abs(c[i]-int(hexcolor[1+i*2:3+i*2],16)/255)<.002 for i in range(3))


def read_json(path):return json.loads(path.read_text(encoding='utf-8'))


def curve_bounds(paths):
    """Bounds of actual cubic curves, rather than the control-point hull.

    PyMuPDF path['rect'] encloses control handles and can exceed a circular
    arc's painted extent. Solve derivative roots to measure the PDF vector.
    """
    points=[]
    for path in paths:
        for item in path['items']:
            if item[0]=='l':points.extend(item[1:])
            elif item[0]=='re':
                r=item[1];points.extend([r.tl,r.tr,r.bl,r.br])
            elif item[0]=='c':
                p0,p1,p2,p3=item[1:]
                ts={0.,1.}
                for j in [0,1]:
                    v0,v1,v2,v3=[p[j] for p in [p0,p1,p2,p3]]
                    aa=-v0+3*v1-3*v2+v3;bb=2*(v0-2*v1+v2);cc=v1-v0
                    if abs(aa)<1e-12:
                        roots=[] if abs(bb)<1e-12 else [-cc/bb]
                    else:
                        disc=bb*bb-4*aa*cc
                        roots=[] if disc<0 else [(-bb+math.sqrt(disc))/(2*aa),(-bb-math.sqrt(disc))/(2*aa)]
                    ts.update(q for q in roots if 0<q<1)
                for t in ts:
                    points.append(fitz.Point(*[(1-t)**3*p0[j]+3*(1-t)**2*t*p1[j]+3*(1-t)*t*t*p2[j]+t**3*p3[j] for j in [0,1]]))
    return [min(q.x for q in points)/MM,min(q.y for q in points)/MM,
            max(q.x for q in points)/MM,max(q.y for q in points)/MM]


def main():
    master_bytes=(ROOT/'01_parameters/master.json').read_bytes()
    master=json.loads(master_bytes);master_sha=hashlib.sha256(master_bytes).hexdigest()
    t=master['fabrication']['wall_nominal_mm'];K=master['fabrication']['neutral_fraction']
    a=master['fabrication']['trim_allowance_mm'];gas=master['gaspath']
    index=read_json(HERE/'sheet_index.json')
    patterns=read_json(HERE/'flat_pattern_geometry.json')
    ledger=read_json(HERE/'dimension_ledger.json')
    check('master provenance',index['master_sha256']==master_sha,index['master_sha256'],master_sha)
    check('ledger provenance',ledger['master_sha256']==master_sha)
    ids=[q['id'] for q in ledger['dimensions']]
    check('dimension identifiers unique',len(ids)==len(set(ids)),len(ids),len(set(ids)))
    for row in ledger['dimensions']:
        for ref in row['master_refs']:
            cur=master
            try:
                for field in ref.split('.'):cur=cur[field]
                ok=True
            except (KeyError,TypeError):ok=False
            check(row['id']+' source '+ref,ok)
    doc=fitz.open(HERE/'C7_Valveless_Fabrication_Review_KO.pdf')
    check('PDF page count',len(doc)==23,len(doc),23,'publishing')
    text_overflow=[];font_xrefs=set();korean_count=0
    for i,(page,row) in enumerate(zip(doc,index['sheets'])):
        text=page.get_text()
        check(f'PDF {i+1:02d} size',all(close(v/MM,e,.001) for v,e in zip([page.rect.width,page.rect.height],row['paper_mm'])),
              [page.rect.width/MM,page.rect.height/MM],row['paper_mm'],'publishing')
        check(f'PDF {i+1:02d} status text','NOT AS BUILT' in text and 'HOT RELEASE = FALSE' in text,scope='publishing')
        check(f'PDF {i+1:02d} revision',master['revision'] in text,scope='publishing')
        check(f'PDF {i+1:02d} Korean text','명목 제작 검토도' in text,scope='publishing')
        if i+1 in [5,8]:
            key='rear_transition' if i+1==5 else 'intake_transition'
            endx=master['gaspath'][key]['x1_mm']
            label='X='+str(int(endx) if int(endx)==endx else endx)+' mm 끝면 단면'
            check(f'PDF {i+1:02d} cone end-section identity',label in text and '전체 축방향 정투영 아님' in text,label,'explicit end-plane section / not complete axial projection','publishing')
        if i+1==2:
            check('PDF 02 mouth direction legend','개구 외향 법선(+X); 실제 순간 유동은 양방향' in text,scope='publishing')
            check('PDF 02 complete YZ label','P007/P008' in text and 'YZ 전체 외형' in text and '서비스 참조선 외 생략' in text,scope='publishing')
        if i+1==18:
            check('PDF 18 C5 relative source path','../C5_Integrated_Pulsejet/shared/parameters.json' in text,scope='provenance')
        korean_count+=sum(0xac00<=ord(ch)<=0xd7a3 for ch in text)
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                for span in line['spans']:
                    bb=fitz.Rect(span['bbox'])
                    if bb.x0<0 or bb.y0<0 or bb.x1>page.rect.width+.1 or bb.y1>page.rect.height+.1:
                        text_overflow.append({'sheet':i+1,'text':span['text'],'bbox_pt':list(bb)})
                    if span['text'] and any(0xac00<=ord(ch)<=0xd7a3 for ch in span['text']):
                        check(f'PDF {i+1:02d} CJK glyph font {span["font"]}','NotoSansKR' in span['font'],scope='publishing')
        for q in page.get_fonts(full=True):
            if 'NotoSansKR' in q[3]:font_xrefs.add(q[0])
        svg=ET.parse(HERE/row['svg']).getroot()
        check(f'SVG {i+1:02d} mm size',svg.attrib['width']==str(row['paper_mm'][0])+'mm' and svg.attrib['height']==str(row['paper_mm'][1])+'mm',scope='publishing')
        check(f'SVG {i+1:02d} embedded Korean font','data:font/ttf;base64,' in (HERE/row['svg']).read_text(),scope='publishing')
        check(f'PNG {i+1:02d} exists',(HERE/row['png']).stat().st_size>1000,scope='publishing')
    check('PDF no text outside page',not text_overflow,text_overflow,[],'publishing')
    check('PDF Korean text extracted',korean_count>3000,korean_count,'>3000','publishing')
    check('PDF embedded CJK font',bool(font_xrefs) and all(len(doc.extract_font(x)[3])>1000 for x in font_xrefs),sorted(font_xrefs),scope='publishing')
    # Actual saved full-assembly YZ view: envelope, front mouths and cold service.
    yz=read_json(HERE/'YZ_projection_features.json');page=doc[1]
    rear=gas['rear_transition'];rearL=rear['x1_mm']-rear['x0_mm']
    rr=max(rear['inner_diameter_x0_mm'],rear['inner_diameter_x1_mm'])/2+t*math.sqrt(1+((rear['inner_diameter_x1_mm']-rear['inner_diameter_x0_mm'])/(2*rearL))**2)
    check('YZ maximum cone envelope',close(yz['body_max_outer_radius_mm'],rr),yz['body_max_outer_radius_mm'],rr)
    sv=master['service_interface'];origin=yz['paper_origin_mm'];scale=yz['scale'];az=gas['chamber']['z_mm']
    check('YZ service full extents',yz['stub_Z_range_mm']==[sv['tip_z_mm'],sv['end_z_mm']] and yz['cap_Z_range_mm']==[sv['cap_z0_mm'],sv['cap_z1_mm']])
    check('YZ global projected bounds',all(close(v,e) for v,e in zip(sum(yz['global_projected_bounds_YZ_mm'],[]),
          [gas['chamber']['y_mm']-rr,az-rr,gas['tail']['y_mm']+gas['tail']['inner_diameter_mm']/2+t,sv['cap_z1_mm']])))
    paths=page.get_drawings()
    def saved_path_matches(expected,color,fill=False,tol=.008):
        for q in paths:
            if not color_is(q.get('fill') if fill else q.get('color'),color):continue
            got=curve_bounds([q])
            if all(close(v,e,tol) for v,e in zip(got,expected)):return True
        return False
    bcx=origin[0]+gas['chamber']['y_mm']*scale
    expected=[bcx-rr*scale,page.rect.height/MM-origin[1]-rr*scale,
              bcx+rr*scale,page.rect.height/MM-origin[1]+rr*scale]
    check('YZ saved PDF max cone outline',saved_path_matches(expected,'#15232b'),expected,scope='digital_geometry')
    for key in ['intake_straight','tail']:
        g=gas[key];cx=origin[0]+g['y_mm']*scale
        for label,rad in [('ID',g['inner_diameter_mm']/2),('OD',g['inner_diameter_mm']/2+t)]:
            expected=[cx-rad*scale,page.rect.height/MM-origin[1]-rad*scale,
                      cx+rad*scale,page.rect.height/MM-origin[1]+rad*scale]
            check('YZ saved front mouth '+key+' '+label,saved_path_matches(expected,'#15232b'),expected)
    capcx=origin[0]+sv['axis_y_mm']*scale;capr=sv['cap_diameter_mm']/2*scale
    expected=[capcx-capr,page.rect.height/MM-(origin[1]+(sv['cap_z1_mm']-az)*scale),
              capcx+capr,page.rect.height/MM-(origin[1]+(sv['cap_z0_mm']-az)*scale)]
    check('YZ saved visible physical cap',saved_path_matches(expected,'#a04a12',fill=True),expected)
    man=read_json(ROOT/'04_manufacturing/geometric_developments.json')['parts']
    manmap={'P001':'chamber','P002':'rear_cone','P004':'tail','P005':'inlet_cone','P006':'inlet'}
    gasmap={'P001':'chamber','P002':'rear_transition','P004':'tail','P005':'intake_transition','P006':'intake_straight'}
    pattern_checks=[]
    for pid,p in patterns.items():
        src=gas[gasmap[pid]];L=src['x1_mm']-src['x0_mm']
        dxf=ezdxf.readfile(HERE/'flat_patterns'/f'{pid}_flat_1to1_mm.dxf')
        check(pid+' DXF units',dxf.header['$INSUNITS']==4,dxf.header['$INSUNITS'],4)
        check(pid+' DXF audit',not dxf.audit().errors)
        check(pid+' pattern source',p['master_sha256']==master_sha)
        m=dxf.modelspace()
        net=list(m.query('*[layer=="NET_GEOMETRY"]'));trim=list(m.query('*[layer=="TRIM_ALLOWANCE"]'))
        check(pid+' named layers',all(n in dxf.layers for n in ['NET_GEOMETRY','TRIM_ALLOWANCE','DIMENSIONS','TEXT']))
        if 'inner_diameter_mm' in src:
            wrap=math.pi*(src['inner_diameter_mm']+2*K*t)
            q=p['net'];r=p['trim']
            check(pid+' independent net rectangle',close(q['x1']-q['x0'],L) and close(q['y1']-q['y0'],wrap),[q['x1']-q['x0'],q['y1']-q['y0']],[L,wrap])
            check(pid+' independent blank rectangle',close(r['x1']-r['x0'],L+2*a) and close(r['y1']-r['y0'],wrap+2*a))
            check(pid+' rectangle entity topology',len(net)==4 and len(trim)==4 and all(e.dxftype()=='LINE' for e in net+trim))
            check(pid+' manufacturing wrap',close(wrap,man[manmap[pid]]['net_rectangle_wrap_mm']))
        else:
            dr=abs(src['inner_diameter_x1_mm']-src['inner_diameter_x0_mm'])/2
            slant=math.sqrt(L*L+dr*dr)
            normal_radial=t*slant/L
            rsmall=min(src['inner_diameter_x0_mm'],src['inner_diameter_x1_mm'])/2+K*normal_radial
            rlarge=max(src['inner_diameter_x0_mm'],src['inner_diameter_x1_mm'])/2+K*normal_radial
            ri=rsmall*slant/dr;ro=rlarge*slant/dr;theta=2*math.pi*dr/slant
            q=p['net'];r=p['trim']
            check(pid+' independent sector',close(q['ri'],ri) and close(q['ro'],ro) and close(2*q['h'],theta),[q['ri'],q['ro'],2*q['h']],[ri,ro,theta])
            check(pid+' independent cone normal thickness',close(normal_radial/math.sqrt(1+(dr/L)**2),t))
            check(pid+' manufacturing sector',close(ri,man[manmap[pid]]['mid_surface_sector_inner_radius_mm']) and close(ro,man[manmap[pid]]['mid_surface_sector_outer_radius_mm']) and close(math.degrees(theta),man[manmap[pid]]['mid_surface_sector_angle_deg']))
            check(pid+' exact ARC/LINE topology',sum(e.dxftype()=='ARC' for e in net)==2 and sum(e.dxftype()=='LINE' for e in net)==2 and len(trim)==4)
            check(pid+' concentric arc offset',close(q['ro']+a,r['ro']) and close(q['ri']-a,r['ri']))
            for sign,end in [(-1,'start'),(1,'end')]:
                A=r['inner_'+end];B=r['outer_'+end]
                # Offset seam is parallel to the net radial seam and 3 mm away.
                e=(math.cos(sign*q['h']),math.sin(sign*q['h']))
                v=(B[0]-A[0],B[1]-A[1])
                check(pid+f' seam {end} parallel',abs(v[0]*e[1]-v[1]*e[0])<1e-7)
                check(pid+f' seam {end} normal offset',close(abs(A[0]*e[1]-A[1]*e[0]),a))
        actualbb=bbox.extents(trim,fast=False)
        actual=[actualbb.extmin.x,actualbb.extmin.y,actualbb.extmax.x,actualbb.extmax.y]
        # ezdxf bbox uses Bezier arc approximation with <=0.02mm deviation here.
        check(pid+' DXF readback trim bounds',all(close(v,e,.025) for v,e in zip(actual,p['bbox'])),actual,p['bbox'])
        page=doc[p['sheet_number']-1];ox,oy=p['paper_translation_mm'];bb=p['bbox']
        expected=[ox+bb[0],page.rect.height/MM-(oy+bb[3]),ox+bb[2],page.rect.height/MM-(oy+bb[1])]
        paths=page.get_drawings();orange=[q for q in paths if color_is(q.get('color'),'#a04a12')]
        actual_pdf=curve_bounds(orange)
        check(pid+' PDF 1:1 trim vectors',all(close(v,e,.035) for v,e in zip(actual_pdf,expected)),actual_pdf,expected)
        check(pid+' PDF clear drawing frame',expected[0]>8 and expected[1]>24 and expected[2]<page.rect.width/MM-8 and expected[3]<page.rect.height/MM-33,actual_pdf,'within header/footer frame')
        bars=[]
        for q in paths:
            if color_is(q.get('color'),'#15232b') and abs(q['width']/MM-.7)<.002:
                for item in q['items']:
                    if item[0]=='l':
                        v1,v2=item[1:];bars.append(math.hypot(v2.x-v1.x,v2.y-v1.y)/MM)
        check(pid+' PDF true 100mm bar',any(close(v,100,.001) for v in bars),bars,100)
    # Compare dimensions with the CAD team's separately generated feature adapter.
    cadpath=ROOT/'02_cad/drawing_features.json'
    cadchecks=[]
    if cadpath.exists():
        cad=read_json(cadpath)
        check('CAD contract master',cad.get('master_sha256')==master_sha,cad.get('master_sha256'),master_sha,'CAD_contract')
        for pid,src in cad['parts'].items():
            if pid not in {'P001','P002','P003','P004','P005','P006','P007','P008'}:continue
            if pid=='P007':ri=master['service_interface']['inner_diameter_mm']/2;ro=master['service_interface']['outer_diameter_mm']/2;length=master['service_interface']['end_z_mm']-master['service_interface']['tip_z_mm'];radii=[ri,ri];outer=[ro,ro]
            elif pid=='P008':radii=[0,0];outer=[master['service_interface']['cap_diameter_mm']/2]*2;length=master['service_interface']['cap_z1_mm']-master['service_interface']['cap_z0_mm']
            else:
                key=next(k for k,v in gas.items() if v['part_id']==pid);g=gas[key]
                length=g.get('x1_mm',0)-g.get('x0_mm',0)
                if 'inner_diameter_mm' in g:radii=[g['inner_diameter_mm']/2]*2;outer=[q+t for q in radii]
                else:
                    radii=[g['inner_diameter_x0_mm']/2,g['inner_diameter_x1_mm']/2]
                    offset=t*math.sqrt(1+((radii[1]-radii[0])/length)**2);outer=[q+offset for q in radii]
            check(pid+' CAD inner radii',all(close(v,e) for v,e in zip(src['inner_radii_mm'],radii)),src['inner_radii_mm'],radii,'CAD_contract')
            check(pid+' CAD outer radii',all(close(v,e) for v,e in zip(src['outer_radii_mm'],outer)),src['outer_radii_mm'],outer,'CAD_contract')
            if pid!='P003':check(pid+' CAD axial length',close(src['length_mm'],length),src['length_mm'],length,'CAD_contract')
    else:check('CAD contract exists',False,scope='CAD_contract')
    catalog=read_json(ROOT/'02_cad/part_catalog.json')
    bom=read_json(HERE/'bom.json')
    check('BOM exact catalog provenance',catalog['master_sha256']==master_sha and bom['master_sha256']==master_sha,scope='CAD_contract')
    check('BOM eight physical parts',len(bom['parts'])==8,len(bom['parts']),8,'CAD_contract')
    for part in bom['parts']:
        cat=catalog['parts'][part['part_id']]
        vol=cat['properties_assembled']['volume_mm3']
        expected_mass=vol*1e-9*master['fabrication']['material_density_kg_m3_at_20C']
        check(part['part_id']+' BOM exact CAD mass',close(part['nominal_mass_kg'],expected_mass,1e-11),part['nominal_mass_kg'],expected_mass,'CAD_contract')
        check(part['part_id']+' BOM mass status',part['mass_source']=='EXACT_CAD_BOOLEAN_VOLUME',scope='CAD_contract')
    check('BOM exact assembly mass',close(bom['total_nominal_mass_kg'],catalog['assembly']['nominal_mass_kg'],1e-11),bom['total_nominal_mass_kg'],catalog['assembly']['nominal_mass_kg'],'CAD_contract')
    manifest=read_json(HERE/'source_manifest.json')
    for source in manifest['files']:
        path=ROOT.parent/source['path']
        actual=hashlib.sha256(path.read_bytes()).hexdigest()
        check('source unchanged '+source['path'],actual==source['sha256'],scope='provenance')
    cross=read_json(HERE/'joint_id_cross_reference.json')['manufacturing_to_CAD']
    check('seven physical joint cross references',len(cross)==7,len(cross),7,'CAD_contract')
    # Rebuild only the lightweight scene in memory for table cell overflow checks.
    import build_drawings as gen
    gen.font_prepare();draw=gen.Drawings();draw.build(export_patterns=False)
    warnings=[{'sheet':s.number,**q} for s in draw.sheets for q in s.layout_warnings]
    check('table cell text fits',not warnings,warnings,[],'publishing')
    result={'schema':'C7_saved_drawing_qa_v1','master_sha256':master_sha,'revision':master['revision'],
            'status':'PASS' if all(q['pass'] for q in checks) else 'FAIL','check_count':len(checks),
            'failed_count':sum(not q['pass'] for q in checks),'limits':'Digital nominal drawing QA only; no fabrication, as-built, leak, structural or hot-engine approval.',
            'checks':checks}
    old=HERE/'drawing_verification.json'
    if old.exists() and read_json(old).get('status')=='FAIL':
        hist=HERE/'qa_history';hist.mkdir(exist_ok=True)
        (hist/'R1_first_vector_check_FAILED.json').write_text(old.read_text(),encoding='utf-8')
    result['verified_pdf_sha256']=hashlib.sha256((HERE/'C7_Valveless_Fabrication_Review_KO.pdf').read_bytes()).hexdigest()
    old.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    contract=[q for q in checks if q['scope']=='CAD_contract']
    (HERE/'cad_contract_check.json').write_text(json.dumps({'master_sha256':master_sha,'status':'PASS' if contract and all(q['pass'] for q in contract) else 'FAIL','checks':contract},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['status','revision','check_count','failed_count']},ensure_ascii=False))
    for q in checks:
        if not q['pass']:print(json.dumps(q,ensure_ascii=False))
    return 0 if result['status']=='PASS' else 1


if __name__=='__main__':sys.exit(main())
