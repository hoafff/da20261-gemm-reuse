#!/usr/bin/env python3
"""Offline trace/oracle reduction. No dependence on Verilator or RTL simulation internals."""
import itertools,operator,re,sys,zlib,struct,json
from collections import Counter,defaultdict
from functools import reduce
from hashlib import sha256
from pathlib import Path

SHAPES=((8,8,64),(8,32,64),(1,10,32),(7,16,73),(16,25,65),(1,1,1))
A,B,C=0x1000,0x2000,0x3000
STATES=('IDLE','CLEAR_C','LOAD_A','LOAD_B','PLAN','READ_WORDS','ISSUE','RETIRE','PACK','WAIT_LAST','DONE_PULSE','FAILED','RESERVE')
GROUPST=('LOAD_B','PLAN','READ_WORDS','ISSUE','RETIRE')
F='t state panel chunk kb rm rn kg hand pop fin re addr rsp rspaddr issue commit dma we byte data keep'.split()
T=Path(sys.argv[1])
def need(ok,what):
    if not ok: raise ValueError(what)
def h(b): return sha256(b).hexdigest()
def sx(b): return b-256 if b>=128 else b
def words(seq): return [w for w,_ in itertools.groupby(x&~3 for x in seq)]
def check(shape):
    m,n,k=shape
    p=T/f'{m}-{n}-{k}'
    raw=(p/'phase.trace').read_bytes()
    start,*middle,complete,ex=raw.decode().splitlines()
    s=int(re.fullmatch('START ([0-9]+)',start)[1])
    d,cyc=map(int,re.fullmatch('COMPLETE ([0-9]+) ([0-9]+)',complete).groups())
    exit_=int(re.fullmatch('EXIT ([0-9]+)',ex)[1])
    need(s+len(middle)==d and len(middle)==cyc and d<exit_,'window length')
    img=(p/'demo0.bin').read_bytes()
    mem=[int(x,16) for x in (p/'demo0.mem').read_text().splitlines()]
    need(len(img)==16384 and struct.pack('<4097I',*mem)==img+struct.pack('<I',zlib.crc32(img)), 'boot fixture')
    expected_c={C+4*(i*n+j):sum(sx(img[A+i*k+t])*sx(img[B+t*n+j]) for t in range(k))&0xffffffff
                 for i in range(m) for j in range(n)}
    need(img[C:C+4*m*n]==b'\xcc'*(4*m*n),'C room / sentinel')
    reads=[]; actual_c={}; groups=defaultdict(list); phases=Counter()
    for i,line in enumerate(middle):
        tokens=line.split()
        need(len(tokens)==len(F),'row shape')
        r=dict(zip(F,(int(x,16 if name in ('addr','rspaddr','byte','data','keep') else 10)
                       for name,x in zip(F,tokens,strict=True)),strict=True))
        need(r['t']==i,'edge ordering')
        state=STATES[r['state']]
        phases[state]+=1
        if state in GROUPST:
            groups[r['panel'],r['chunk'],r['kb']].append(r)
        if r['dma']:
            a=r['byte']
            if r['we']:
                need(a in expected_c and a not in actual_c and expected_c[a]==r['data'],'C arithmetic, address or duplication')
                actual_c[a]=r['data']
            else: reads.append(a)
    need(actual_c==expected_c,'complete C')
    packet=re.findall(r'^PIN_BITS ([01]{65})$',(p/'run.log').read_text(),re.M)
    need(len(packet)==1 and (p/'run.log').read_text().count('BOOT_PASS case=0')==1,'pin receipt')
    sig=reduce(operator.xor,expected_c.values(),0)
    need(packet[0][:32]=='0'*32 and packet[0][64]=='1' and int(packet[0][32:64][::-1],2)==sig,'pin signature')
    expected_reads=[]; keys=[]; a_n=b_n=0; results=[]
    for i in range(0,m,8):
        rm=min(8,m-i)
        for j in range(0,n,8):
            rn=min(8,n-j)
            panel=(i//8)*((n+7)//8)+j//8
            for k0 in range(0,k,64):
                rk=min(64,k-k0)
                aa=[] if j and rm*k<=512 else words(A+ii*k+t for ii in range(i,i+rm) for t in range(k0,k0+rk))
                bb=words(B+t*n+jj for t in range(k0,k0+rk) for jj in range(j,j+rn))
                expected_reads.extend(aa+bb)
                a_n+=len(aa); b_n+=len(bb)
                for kb in range(0,rk,4):
                    kg=min(4,rk-kb)
                    key=(panel,k0//64,kb)
                    keys.append(key)
                    rows=groups[key]
                    need(all((x['rm'],x['rn'],x['kg'])==(rm,rn,kg) for x in rows),'geometry')
                    phase_order=[a for a,_ in itertools.groupby(STATES[r['state']] for r in rows)]
                    need(phase_order==list(GROUPST),'phase order '+str(key))
                    counts=Counter(STATES[x['state']] for x in rows)
                    need(rows[-1]['t']-rows[0]['t']+1==len(rows),'no disjoint phase records')
                    b_rows=[r for r in rows if r['state']==3]
                    instr=[r for r in b_rows if r['hand']]
                    writes=[r for r in b_rows if r['pop']]
                    masks=[(1<<min(4,kg*rn-n))-1 for n in range(0,kg*rn,4)]
                    need([r['keep'] for r in instr]==masks and len(writes)==len(masks),'B input/mask count')
                    need(writes[-1] is b_rows[-1] and sum(r['fin'] for r in writes)==1 and writes[-1]['fin']==1,'B final word')
                    need(all(w['t']==u['t']+1 for u,w in zip(instr,writes,strict=True)),'FIFO nominal commit latency')
                    a_idx=sorted({(ii*rk+kb+t)//4 for ii in range(rm) for t in range(kg)})
                    base=rm*16 if k0==64 and rm*k<=512 else 0
                    req=[r for r in rows if r['re']]; rsp=[r for r in rows if r['rsp']]
                    need([r['addr'] for r in req]==[base+x for x in a_idx] and
                         [r['rspaddr'] for r in rsp]==a_idx,'physical A requests, logical response indices')
                    need(all(y['t']==x['t']+1 and x['state']==y['state']==5 for x,y in zip(req,rsp,strict=True)),
                         'A response at next edge')
                    ii=[r for r in rows if r['issue']]; cc=[r for r in rows if r['commit']]
                    need(len(ii)==len(cc)==((rm+1)//2)*((rn+1)//2),'context count')
                    need(all(y['t']==x['t']+2 and x['state']==6 and y['state'] in (6,7)
                             for x,y in zip(ii,cc,strict=True)) and cc[-1] is rows[-1],'Dot4 nominal latency')
                    need(counts['PLAN']==1 and counts['READ_WORDS']==len(req)+1 and counts['ISSUE']==len(ii)
                         and counts['RETIRE']==2,'sequential nominal phase lengths')
                    results.append(dict(key=key,rm=rm,rn=rn,kg=kg,start=rows[0]['t'],b_accept=[r['t'] for r in instr],
                        b_write=[r['t'] for r in writes],plan=[r['t'] for r in rows if r['state']==4],
                        a_req=[[r['t'],r['addr']] for r in req],a_rsp=[[r['t'],r['rspaddr']] for r in rsp],
                        issue=[r['t'] for r in ii],commit=[r['t'] for r in cc],states=dict(counts)))
    need(keys==list(groups),'complete ordered group coverage')
    need(reads==expected_reads,'complete ordered physical P0 DMA reads')
    for state in GROUPST:need(sum(x['states'][state] for x in results)==phases[state],'phase total')
    same=[(prev,nxt) for prev,nxt in zip(results,results[1:]) if prev['key'][:2]==nxt['key'][:2]]
    cap_b=cap_a=ideal_b=ideal_a=ideal_b_ready_now=boundary_b=boundary_a=0
    for prev,nxt in zip(results,results[1:]):
        if prev['key'][:2]!=nxt['key'][:2]:
            boundary_b+=nxt['states']['LOAD_B']
            boundary_a+=nxt['states']['READ_WORDS']
    for prev,nxt in same:
        b_window=sum(prev['states'][s] for s in GROUPST[1:])
        a_window=prev['states']['ISSUE']+prev['states']['RETIRE']
        b_len=nxt['states']['LOAD_B']; a_len=nxt['states']['READ_WORDS']
        # Independent optimistic, measured nominal-length windows; NOT a causal speedup.
        cap_b+=b_len; cap_a+=a_len
        ideal_b+=min(b_window,b_len)
        ideal_a+=min(a_window,a_len)
        # First word already available at first baseline LOAD_B edge? This is
        # evidence of a ready beat, not proof of future ready/credit timing.
        if nxt['b_accept'][0]==nxt['start']:ideal_b_ready_now+=1
    gaps=Counter(y-x for r in results for x,y in zip(r['b_accept'],r['b_accept'][1:]))
    first=Counter(r['b_accept'][0]-r['start'] for r in results)
    # 16x25x65 exceeds a single panel but not the 16KiB map; no cross-boundary savings.
    summary=dict(shape=shape,job_cycles=cyc,phases=dict(phases),groups=len(results),
       p0_a=a_n,p0_b=b_n,p0_c=len(actual_c),same_chunk_adjacencies=len(same),
       b_beats=sum(len(r['b_accept']) for r in results),b_first_wait_hist=dict(first),b_spacing_hist=dict(gaps),
       load_b_boundary_excluded=boundary_b,read_a_boundary_excluded=boundary_a,
       capped_same_chunk_b_cycles=cap_b,capped_same_chunk_a_cycles=cap_a,
       nominal_window_b_only_overlap=ideal_b,nominal_window_a_plus_b_overlap=ideal_a+ideal_b,
       nominal_window_extra_a_overlap=ideal_a,next_b_ready_at_baseline_load_first=ideal_b_ready_now,
       pin_value=f'{sig:08x}',boot_frame_sha256=h(struct.pack('<4097I',*mem)),trace_sha256=h(raw))
    return summary,results

all_summaries=[]; all_groups=[]
for shape in SHAPES:
    s,g=check(shape);all_summaries.append(s);all_groups.append(dict(shape=shape,groups=g))
    print(json.dumps(s,sort_keys=True,separators=(',',':')))
need(all_summaries[-1]['nominal_window_a_plus_b_overlap']==0,'negative perf control')
need(sum(x['p0_c'] for x in all_summaries)==843,'C check count')
if len(sys.argv)==3:
    Path(sys.argv[2]).write_text('\n'.join(json.dumps(x,sort_keys=True,separators=(',',':')) for x in all_groups)+'\n')
print('PASS six jobs, 843 exact signed C words, pin results and phase/P0 oracles')

