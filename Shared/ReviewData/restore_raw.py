#!/usr/bin/env python3
"""Verify/restore raw C5 files without overwriting a different existing file."""
import argparse,hashlib,io,json,os,tarfile
from pathlib import Path,PurePosixPath
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
class Joined(io.RawIOBase):
    def __init__(self,paths):self.paths=iter(paths);self.file=None
    def readable(self):return True
    def read(self,n=-1):
        chunks=[];remain=n
        while remain!=0:
            if self.file is None:
                p=next(self.paths,None)
                if p is None:break
                self.file=p.open('rb')
            b=self.file.read(remain)
            if b:chunks.append(b);remain=remain-len(b) if n>=0 else -1
            else:self.file.close();self.file=None
        return b''.join(chunks)
    def close(self):
        if self.file:self.file.close()
        super().close()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--engine',choices=['Turbojet','Valveless','Valved'])
    ap.add_argument('--restore',action='store_true',help='Otherwise verify already restored files')
    ap.add_argument('--dest',type=Path,default=ROOT,help='Repository root or fresh extraction directory')
    args=ap.parse_args();dest=args.dest.resolve()
    for engine in ([args.engine] if args.engine else ['Turbojet','Valveless','Valved']):
        folder=HERE/engine;m=json.loads((folder/'manifest.json').read_text());paths=[]
        for part in m['parts']:
            p=folder/part['path']
            if p.stat().st_size!=part['bytes'] or sha(p)!=part['sha256']:raise ValueError('Archive part mismatch: '+str(p))
            paths.append(p)
        if args.restore:
            seen=set()
            with Joined(paths) as stream,tarfile.open(fileobj=stream,mode='r|gz') as tar:
                for member in tar:
                    rel=PurePosixPath(member.name)
                    if not member.isfile() or rel.is_absolute() or '..' in rel.parts or member.name not in m['files'] or member.name in seen:raise ValueError('Unexpected archive entry: '+member.name)
                    seen.add(member.name);meta=m['files'][member.name];p=dest/str(rel)
                    if not p.resolve().is_relative_to(dest):raise ValueError('Destination escapes extraction root: '+str(p))
                    if member.size!=meta['bytes']:raise ValueError('Size mismatch: '+member.name)
                    source=tar.extractfile(member)
                    if p.exists():
                        if sha(p)!=meta['sha256']:raise ValueError('Refusing to overwrite different file: '+str(p))
                        source.close();continue
                    p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.restore-tmp')
                    h=hashlib.sha256()
                    with tmp.open('xb') as out:
                        for b in iter(lambda:source.read(1024*1024),b''):h.update(b);out.write(b)
                    if h.hexdigest()!=meta['sha256']:tmp.unlink();raise ValueError('Content mismatch: '+member.name)
                    os.replace(tmp,p)
            if seen!=m['files'].keys():raise ValueError('Incomplete archive')
        missing=[];changed=[]
        for name,meta in m['files'].items():
            p=dest/name
            if not p.is_file():missing.append(name)
            elif p.stat().st_size!=meta['bytes'] or sha(p)!=meta['sha256']:changed.append(name)
        print(json.dumps(dict(engine=engine,status='PASS' if not(missing or changed) else 'FAIL',files=len(m['files']),missing=missing[:10],changed=changed[:10])))
        if missing or changed:raise SystemExit(1)
if __name__=='__main__':main()
