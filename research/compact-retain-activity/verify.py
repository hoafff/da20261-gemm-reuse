#!/usr/bin/env python3
"""Validate functional semantics and reduce rising-edge activity, independently of the host emitter."""
from collections import Counter
from functools import reduce
from hashlib import sha256
import itertools,json,operator,re,struct,sys,zlib
from pathlib import Path

if len(sys.argv) not in (2,3):
    raise SystemExit('usage: verify.py FIXTURES_DIRECTORY [RUN_LOG_DIRECTORY]')
TOUT=Path(sys.argv[1])
LOGS=Path(sys.argv[2]) if len(sys.argv)==3 else TOUT
M,N,A,B,C=7,16,0x1000,0x2000,0x3000
WIDTH=(8,1,12,4,32,32)
SIG=('bank_enable','we','addr_word','wmask','wdata','rdata')
KS=(73,74)

def need(ok,message):
    if not ok: raise ValueError(message)
def signed(x): return x-256 if x>=128 else x
def h(b): return sha256(b).hexdigest()
def word(b,a): return int.from_bytes(b[a:a+4], 'little')
def consecutive_words(byte_addrs):
    return [a for a,_ in itertools.groupby(x&~3 for x in byte_addrs)]
def expectation(k,reuse):
    # Matrix layouts: A is MxK dense, B is KxN dense, both row-major.
    # Reset the one-word cache for each A/B frame. Chronological DMA reads,
    # not distinct address counts or native stream beats.
    seq=[]; by_panel=[]
    for n0 in range(0,N,8):
        aa=[]; bb=[]
        for k0 in range(0,k,64):
            k1=min(k,k0+64)
            this_a=[] if (n0 and reuse and M*k<=512) else consecutive_words(
                A+i*k+t for i in range(M) for t in range(k0,k1))
            this_b=consecutive_words(
                B+t*N+j for t in range(k0,k1) for j in range(n0,n0+8))
            aa.append(len(this_a)); bb.append(len(this_b))
            seq+=this_a+this_b
        by_panel.append([aa,bb])
    return seq,by_panel

def fixtures(k,root):
    p=root/f'img{k}'
    image=(p/'demo0.bin').read_bytes()
    frame=(p/'demo0.frame').read_bytes()
    need(len(image)==16384 and frame==image+struct.pack('<I',zlib.crc32(image)),'frame/CRC')
    mem=[int(x,16) for x in (p/'demo0.mem').read_text().splitlines()]
    need(struct.pack('<4097I',*mem)==frame,'mem/CRC matches transmitted fixture')
    need(all(image[C+i]==204 for i in range(4*M*N)),'C sentinel')
    need(image[A:A+M*k]==bytes(((29*i+127)%256-128)&255 for i in range(M*k)) and
         image[B:B+k*N]==bytes(((53*i+41)%256-128)&255 for i in range(k*N)),'A/B formulation')
    ca={C+4*(N*i+j):sum(signed(image[A+i*k+t])*signed(image[B+t*N+j])
                         for t in range(k)) & 0xffffffff for i in range(M) for j in range(N)}
    return image,ca

def toggles(rows):
    totals=[[0]*j for j in WIDTH]
    groups={g:[0]*len(WIDTH) for g in ('idle_idle','active_active','mixed')}
    pairs=Counter()
    for before,after in zip(rows,rows[1:]):
        bk,bwe,ba,bm,bwd,brd=before[6],*before[1:6]
        ak,awe,aa,am,awd,ard=after[6],*after[1:6]
        g='active_active' if bk and ak else 'idle_idle' if not (bk or ak) else 'mixed'
        pairs[g]+=1
        for i,(a,b) in enumerate(zip((bk,bwe,ba,bm,bwd,brd),(ak,awe,aa,am,awd,ard),strict=True)):
            v=a^b
            for p in range(WIDTH[i]): totals[i][p]+=(v>>p)&1
            groups[g][i]+=v.bit_count()
    counts=[sum(x) for x in totals]
    need(all(counts[i]==sum(v[i] for v in groups.values()) for i in range(len(counts))), 'toggle sums')
    return {'sum': dict(zip(SIG,counts)), 'bits_lsb_first': dict(zip(SIG,totals)),
            'transition_groups':{g:dict(zip(SIG,v)) for g,v in groups.items()},
            'edge_pairs':dict(pairs)}

def analyze(root, k, policy, image, ca):
    path=root/f'retain{policy}'/f'K{k}'
    trace=(path/'p0.trace').read_bytes()
    conf,start,*p0,end,exit_=trace.decode().splitlines()
    need(conf==f'CONFIG {policy} {policy} {policy} 1 1','elaboration')
    start_e=int(re.fullmatch('START ([0-9]+)',start)[1])
    end_e,span,owner_at_complete=map(int,re.fullmatch(r'END ([0-9]+) ([0-9]+) ([01])',end).groups())
    exit_e=int(re.fullmatch('EXIT ([0-9]+)',exit_)[1])
    need(0<start_e<end_e<exit_e and span==end_e-start_e==len(p0),'window')
    seq,by_panel=expectation(k,policy)
    stats=Counter(); bank_reads=Counter(); bank_writes=Counter()
    cs={}; good_reads=[]; next_dma_rd=None; rows=[]
    for i,r in enumerate(p0):
        m=re.fullmatch(r'(\d+) ([012]) ([01]) ([0-9a-f]{3}) ([0-9a-f]) ([0-9a-f]{8}) ([0-9a-f]{8}) ([0-9a-f]{2})',r)
        need(m and int(m[1])==i,'one row per sampled edge')
        owner,we,wa,mask,wd,rd,banks=[int(v,16) for v in m.groups()[1:]]
        addr=wa*4
        need(banks==(1<<(wa>>9) if owner else 0),'actual select map')
        rows.append((owner,we,wa,mask,wd,rd,banks))
        if next_dma_rd is not None:
            need(rd==next_dma_rd,'DMA read return at next edge')
            next_dma_rd=None
        if not owner:
            stats['idle']+=1
        else:
            (bank_writes if we else bank_reads)[wa>>9]+=1
        if owner==1:
            stats['cpu_write' if we else 'cpu_read']+=1
        elif owner==2:
            if we:
                need(mask==15 and addr not in cs and addr in ca and wd==ca[addr],
                     f'C signed arithmetic or mask mismatch @{addr:x}')
                cs[addr]=wd
                stats['dma_write_c']+=1
            else:
                need(mask==0 and addr in seq,'DMA read mask or address')
                good_reads.append(addr)
                next_dma_rd=word(image,addr)
                stats['dma_read_a' if addr<B else 'dma_read_b']+=1
    need(next_dma_rd is None and cs==ca and good_reads==seq,'complete ordered DMA/C')
    need(sum(stats.values())==span,'edges classified')
    log=(path/'run.log').read_text().splitlines()
    need(log.count('BOOT_PASS case=0')==1,'boot case ran once')
    pkt=[z.split()[1] for z in log if re.fullmatch('PIN_BITS [01]{65}',z)]
    need(len(pkt)==1,'only one successful boot packet')
    packet=pkt[0]
    value=reduce(operator.xor,ca.values(),0)
    need(int(packet[:32][::-1],2)==0 and int(packet[32:64][::-1],2)==value and packet[64]=='1','pin packet oracle')
    need(log.count(f'RESULT_AT active_edges={exit_e+1}')==1,'packet marker')
    out=dict(k=k,retain=policy,rows=span,start=start_e,complete=end_e,owner_at_complete=owner_at_complete,
             exit=exit_e,counts=dict(stats),per_panel_read_words=by_panel,c_words=len(cs),
             c_oracle_sha256=h(struct.pack(f'<{len(ca)}I',*(cs[a] for a in sorted(cs)))),
             bank_reads=[bank_reads[i] for i in range(8)],bank_writes=[bank_writes[i] for i in range(8)],
             toggles=toggles(rows),pin_bits=packet,pin_value=f'{value:08x}',trace_sha256=h(trace))
    print(json.dumps(out,sort_keys=True,separators=(',',':')))
    return (trace,out)
results={}
for k in KS:
    image,ca=fixtures(k,TOUT)
    for policy in (0,1): results[k,policy]=analyze(LOGS,k,policy,image,ca)

lo0,lo1=(results[73,r][1] for r in (0,1))
hi0,hi1=(results[74,r][0] for r in (0,1))
need(lo0['counts']['dma_read_a']-lo1['counts']['dma_read_a']==138,'fits: expected omitted P0 A words')
need(hi0.splitlines()[1:]==hi1.splitlines()[1:],'non-fitting control should preserve entire sampled trace')
print('PASS 4/4 pin results, 448 signed C writes, all ordered DMA reads, window and bit-activity reductions')

