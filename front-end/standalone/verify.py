#!/usr/bin/env python3
"""Recompute expected C from host bytes; decode external samples independently.

--pins-only is valid on the top compiled without any observe.svh paths.
"""
import argparse
import functools
import hashlib
import operator
from pathlib import Path
import re
import struct
import zipfile
import zlib

MASK = (1 << 32) - 1
SDK_HASH = '2c88d18ff54a5c53dd76ecab5f0130f0281bdb02bab8d1a3c19fb2361ed816ba'
C_HASH = '0ca9a71ce2a7fa16fdb505be3b0c08ef26d16117cf206550e7ef18eb3efaf10e'
SDK_NAME = 'compact/blocks/compact-soc/firmware/da20261-build-pfty7d75/ram.hex'


def must(cond, label):
    if not cond:
        raise ValueError(label)


def signed(n, bits):
    return ((n + (1 << (bits-1))) % (1 << bits)) - (1 << (bits-1))


def multiply(m, n, k, a, b):
    return [sum(signed(a[r*k+t],8) * signed(b[t*n+c],8) for t in range(k))
            for r in range(m) for c in range(n)]


def from_log(s, pattern):
    hits = re.findall(pattern, s, re.M)
    must(len(hits) == 1, f'{pattern}: {len(hits)} records')
    return hits[0]


def packet(s):
    bits = from_log(s, r'^PIN_BITS ([01]{65})$')
    must(s.count('PIN_BITS') == 1, 'duplicate/incomplete packet')
    word = lambda b: sum(int(x) << j for j,x in enumerate(b))
    return word(bits[:32]), word(bits[32:64]), int(bits[64])


def base_check(s, case):
    must(not re.search(r'(?i)fatal|error|assertion fail|warning|\bfailed\b',s), 'checker/simulator error')
    if case in (1,2,3,4,6):
        must(from_log(s, r'^BOOT_REJECT case=(\d+) timeout=(\d+)$') == (str(case),str(int(case==6))),
             'unexpected reject')
        must(not re.search('BOOT_PASS|PIN_BITS|FIRST_FETCH|C_WRITE|MILESTONE|RESULT_AT', s), 'executed rejected frame')
        return False
    must('BOOT_REJECT' not in s and int(from_log(s, r'^BOOT_PASS case=(\d+)$'))==case,'unexpected success')
    return True


def observe(s, first, expected, jobs, irq, reads):
    must(from_log(s, r'^FIRST_FETCH addr=00000000 data=(\w+) writes=4096 reads=4096$')==first, 'reset PC/image')
    q = tuple(map(int,from_log(s, r'^MILESTONE starts=(\d+) dones=(\d+) C=(\d+) irq=(\d+) dma_reads=(\d+)$')))
    must(q==(jobs,jobs,len(expected),irq,reads), 'unexpected GEMM accounting')
    items = re.findall(r'^C_WRITE job=(\d+) addr=([a-f0-9]{8}) data=([a-f0-9]{8})$',s,re.M)
    must(len(items)==len(expected)==s.count('C_WRITE'),'C count')
    values = {(int(job),int(addr,16)):int(value,16) for job,addr,value in items}
    must(values==expected, 'incorrect C address or data')
    return items


def check_demo(d, i, case, pins_only=False):
    s=(d/f'demo{i}-case{case}.log').read_text()
    if not base_check(s,case):
        print(f'REJECT_OK test={case}')
        return
    raw=(d/f'demo{i}.bin').read_bytes()
    frame=(d/f'demo{i}.frame').read_bytes()
    tx=(d/f'demo{i}.mem').read_text().split()
    must(len(raw)==16384 and frame==raw+struct.pack('<I',zlib.crc32(raw)), 'host CRC')
    must(frame == b''.join(struct.pack('<I',int(x,16)) for x in tx), 'transfer mismatch')
    m,n,k=((2,3,5),(1,1,73))[i]
    c=multiply(m,n,k,raw[0x1000:0x1000+m*k],raw[0x2000:0x2000+k*n])
    fold=functools.reduce(operator.xor,c)&MASK
    must(packet(s)==(0,fold,1), 'unexpected external result')
    cycles=int(from_log(s,r'^RESULT_AT active_edges=(\d+)$'))
    if not pins_only:
        observe(s,tx[0],{(1,0x3000+4*j):v&MASK for j,v in enumerate(c)},1,0,(7,38)[i])
    print(f'PIN_OK demo={i} test={case} cycles={cycles} C={c} XOR={signed(fold,32)} (0x{fold:08x})')


def archived(s):
    must(base_check(s,0) and packet(s)==(0,0,0),'SDK EXIT')
    must(int(from_log(s,r'^RESULT_AT active_edges=(\d+)$'))==18524350,'SDK duration')
    dims=[(6,32,80),(7,32,73),(7,32,74),(6,8,80),(6,32,88),(28,24,72),(29,16,85),(32,32,128)]
    exp={}
    for seed,(m,n,k) in enumerate(dims):
        a=[29*t+17*(t//4)+seed for t in range(m*k)]
        b=[53*t+11*(t//8)+seed+3 for t in range(k*n)]
        cells=multiply(m,n,k,a,b)
        for mode in (1,2):
            exp.update({(2*seed+mode,0x3000+4*j):v&MASK for j,v in enumerate(cells)})
    samples=observe(s,'00001117',exp,16,8,35966)
    digest=hashlib.sha256(''.join(f'CW {job} {a} {v}\n' for job,a,v in samples).encode()).hexdigest()
    must(digest==C_HASH,'ordered C digest')
    print(f'SDK_OK EXIT=0 VALUE_absent jobs=16 reads=35966 C={len(exp)} IRQ=8 trace={digest}')


def sdk_frame(d, path):
    raw=zipfile.ZipFile(path).read(SDK_NAME)
    must(hashlib.sha256(raw).hexdigest()==SDK_HASH,'unexpected SDK fixture')
    payload=b''.join(struct.pack('<I',int(x,16)) for x in raw.split())
    must(len(payload)==16384,'SDK size')
    (d/'compact.mem').write_bytes(raw+f'{zlib.crc32(payload):08x}\n'.encode())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('logs',type=Path)
    parser.add_argument('--pins-only',action='store_true')
    parser.add_argument('--sdk-image',type=Path)
    parser.add_argument('--sdk',action='store_true')
    parser.add_argument('--all-cases',action='store_true')
    args=parser.parse_args()
    if args.sdk_image:
        sdk_frame(args.logs,args.sdk_image)
    else:
        for d,n in [(0,0),(1,0)]+([(0,1),(0,2),(0,3),(0,4),(1,5),(0,6),(0,7),(1,9)] if args.all_cases else []):
            check_demo(args.logs,d,n,args.pins_only)
        if args.sdk:
            archived((args.logs/'compact.log').read_text())
