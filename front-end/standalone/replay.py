#!/usr/bin/env python3
"""Offline replay of measured traces. No HDL tools or ZIP files required.
A CW record is a run of C_WRITE words at addresses start + 4*i, in log order.
The original per-file SHA-256 is checked *before* scoring each expanded log.
"""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
EV=HERE/'evidence'


def require(ok,message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack(work):
    traces=(EV/'pins.txt').read_text().split('@@ ')
    require(not traces.pop(0),'unexpected header')
    seen=set()
    for trace in traces:
        header,*lines=trace.splitlines()
        folder,name,digest=header.split()
        require(folder in ('final','external','four') and
                re.fullmatch(r'(?:compact|demo[01]-case[0-9])\.log',name),'unknown trace')
        dest=work/folder/name
        require(dest not in seen,'duplicate file')
        seen.add(dest)
        expanded=[]
        for line in lines:
            if line.startswith('CW '):
                _,job,start,*words=line.split()
                require(1<=len(words)<=8 and all(re.fullmatch('[0-9a-f]{8}',w) for w in words),'CW format')
                for j,value in enumerate(words):
                    addr=int(start,16)+4*j
                    expanded.append(f'C_WRITE job={job} addr={addr:08x} data={value}')
            else:
                expanded.append(line)
        data=('\n'.join(expanded)+'\n').encode()
        require(sha(data)==digest,name+' does not reproduce original log')
        dest.write_bytes(data)
    require(len(seen)==23,'expected 23 simulation logs')
    print('Logs recovered byte-for-byte: 23/23',flush=True)


def check_metadata(meta):
    require(len(meta['mapping'])==2,'mapping pair')
    first,repeat=meta['cec']
    require(first['master_sha256']==repeat['master_sha256'],'BLIF mismatch')
    for run in (first,repeat):
        rows=run['rows']
        require(len({r['group'] for r in rows})==len(rows)==21,'groups')
        require(sum(r['outputs'] for r in rows)==18806,'endpoint count')
        for row in rows:
            require(row['proved'] and row['exit_code']==0 and 'Networks are equivalent' in row['solver']
                    and sha((row['solver']+'\n').encode())==row['log_sha256'],'solver record')
    require([(r['group'],r['outputs'],r['sha256']) for r in first['rows']]==
            [(r['group'],r['outputs'],r['sha256']) for r in repeat['rows']],'repeat CEC inputs')
    print('Recorded CEC metadata only: 21 groups, 18806 outputs, same BLIF in repeat; no solver rerun.',flush=True)


def run(script,*args):
    subprocess.run([sys.executable,'-B',str(HERE/script),*map(str,args)],check=True)


def main():
    meta=json.loads((EV/'measurements.json').read_text())
    check_metadata(meta)
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        for d in ('final','four','external'):
            run('image.py',work/d)
            for file,digest in meta['host_sha256'].items():
                require(sha((work/d/file).read_bytes())==digest,'host input '+file)
        unpack(work)
        run('verify.py',work/'final','--all-cases','--sdk')
        run('verify.py',work/'external','--all-cases','--pins-only')
        run('verify.py',work/'four')
        run('review/check_images.py',work/'final',work/'four')


if __name__=='__main__':
    main()
