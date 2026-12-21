#!/usr/bin/env python3
"""Package immutable raw C5 results into ordinary-Git-size gzip parts."""
import gzip,hashlib,io,json,re,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
SETS={'Turbojet':'C5_Integrated_Core','Valveless':'C5_Integrated_Pulsejet','Valved':'C5_Integrated_Pulsejet'}
TIME=re.compile(r'^(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$',re.I)
PART=32*1024*1024

class Parts(io.RawIOBase):
    def __init__(self,folder):
        self.folder=folder;self.rows=[];self.file=None;self.size=0;self.digest=None
    def writable(self):return True
    def new(self):
        if self.file:self.finish()
        self.path=self.folder/f'raw.tar.gz.part{len(self.rows)+1:03d}'
        self.file=self.path.open('wb');self.size=0;self.digest=hashlib.sha256()
    def finish(self):
        self.file.close();self.rows.append(dict(path=self.path.name,bytes=self.size,sha256=self.digest.hexdigest()));self.file=None
    def write(self,data):
        data=memoryview(data);n=len(data)
        while data:
            if self.file is None:self.new()
            take=min(len(data),PART-self.size);piece=data[:take];self.file.write(piece);self.digest.update(piece);self.size+=take;data=data[take:]
            if self.size==PART:self.finish()
        return n

def main():
    ignore=['# Immutable C5 raw results are published as hash-checked split archives.','# Restore with: python Shared/ReviewData/restore_raw.py --restore']
    index={}
    for engine,sub in SETS.items():
        base=ROOT/engine/sub;expected={}
        for line in (base/'SHA256SUMS').read_text().splitlines():
            h,p=line.split('  ',1);expected[p]=h
        chosen={};timeparents=set()
        for rel,h in expected.items():
            p=base/rel;parts=Path(rel).parts
            times=[]
            if 'cfd' in parts:
                ci=parts.index('cfd')
                times=[i for i in range(ci+1,len(parts)-1) if TIME.fullmatch(parts[i])]
            if p.suffix=='.npz' or p.name.endswith('.log') or p.name.startswith('log.') or times:
                chosen[str(p.relative_to(ROOT))]={'sha256':h,'bytes':p.stat().st_size}
                for i in times:timeparents.add(str((base/Path(*parts[:i])).relative_to(ROOT)))
        ignore.extend([f'/{engine}/{sub}/**/*.npz',f'/{engine}/{sub}/**/log.*'])
        ignore.extend('/'+x+'/[0-9]*/' for x in sorted(timeparents))
        folder=HERE/engine;folder.mkdir(exist_ok=True)
        if (folder/'manifest.json').exists():raise RuntimeError('Archive already exists: '+str(folder))
        out=Parts(folder)
        with gzip.GzipFile(fileobj=out,mode='wb',compresslevel=6,mtime=0,filename='') as gz:
            with tarfile.open(fileobj=gz,mode='w|',format=tarfile.PAX_FORMAT) as tar:
                for i,(name,meta) in enumerate(sorted(chosen.items())):
                    p=ROOT/name;info=tarfile.TarInfo(name);info.size=meta['bytes'];info.mode=0o644;info.mtime=0
                    with p.open('rb') as f:tar.addfile(info,f)
                    if i%2500==0:print(engine,'archived',i,'/',len(chosen),flush=True)
        if out.file:out.finish()
        manifest=dict(engine=engine,package_root=str(base.relative_to(ROOT)),format='concatenated gzip parts containing regular-file tar',
            part_max_bytes=PART,parts=out.rows,files=chosen,original_C5_manifest_sha256=hashlib.sha256((base/'SHA256SUMS').read_bytes()).hexdigest(),
            original_files_modified=False,restore_command=f'python Shared/ReviewData/restore_raw.py --restore --engine {engine}')
        (folder/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
        index[engine]=dict(files=len(chosen),uncompressed_bytes=sum(v['bytes'] for v in chosen.values()),archive_bytes=sum(v['bytes'] for v in out.rows),parts=len(out.rows))
        print(engine,index[engine],flush=True)
    (HERE/'index.json').write_text(json.dumps(index,indent=2)+'\n')
    gi=ROOT/'.gitignore';text=gi.read_text();marker='# C5 RAW ARCHIVE PUBLICATION'
    if marker in text:raise RuntimeError('Publication ignore block already exists')
    gi.write_text(text+'\n'+marker+'\n'+'\n'.join(ignore)+'\n')

if __name__=='__main__':main()
