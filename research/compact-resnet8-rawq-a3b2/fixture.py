import hashlib,json,struct,sys
from pathlib import Path
# Use only already authorized Conv0 host products and checked prior stage.
H=lambda x:hashlib.sha256(x).hexdigest()
ref,parent=(Path(x).resolve() for x in sys.argv[1:])
def locked(path,h):
    b=path.read_bytes()
    assert H(b)==h, (path.name,H(b))
    return b
man=locked(parent/'fixture/fixture.sha256','e5b4660bd01cb009e3e1df86653edff5bec0f21dd46661c26b3e990c88bad53a')
old={n:locked(parent/'fixture'/n,h) for h,n in (line.split() for line in man.decode().splitlines()) if n.endswith('.hex')}
assert len(old)==11
pins={'chelsea-input.i8':'ce7b01a92eb7a09e15107126b3ddf70c8b6bfb50ec67cdd252c9378f5e1afb1f','weights.ohwi':'7ee025cc54d18358e9f72883ec53e81c0d9aa557797b160d0ec22b2b894dfb7b','bias.i32':'c256e75426d68dc3d48a266c42f8da378818dd2aceb9a30adba5baf84896fd98','corr.i32':'fc043d4349277a6a5990d54726f3ef3049acf6341261b34bd4ce3b233dc15219','quant.i32':'bc791c390570be8e683754dad244fdb1e731e802ccdbd26fe04dade85278becd','chelsea-cpp.i8':'6e8e88da52601334ead7aab055104d3de496d4383864a5a3c2617571b4cdd853'}
d={n:locked(ref/n,h) for n,h in pins.items()}
A,W,C,AS=0x1c00,0x2800,0x2000,0x3000
word=lambda b:int.from_bytes(b,'little')
words=lambda b:[word(b[i:i+4]) for i in range(0,len(b),4)]
hexes=lambda a:''.join(f'{x:08x}\n' for x in a)
signed=lambda x:x-256 if x>=128 else x
fold=lambda xs:__import__('functools').reduce(lambda h,x:(33*h+x)&0xffffffff,xs,0)
pixels=d['chelsea-input.i8']; weight=d['weights.ohwi']
b=bytes(weight[c*27+k] for k in range(27) for c in range(16))+bytes(16)
p0=d['corr.i32']+d['quant.i32']; orig=list(struct.unpack('<48i',p0))
bias=struct.unpack('<16i',d['bias.i32'])
assert orig[:16]==[bias[c]+128*sum(map(signed,b[c::16])) for c in range(16)]
rounder=lambda x,s:(x+(1<<(s-1)))>>s
out={n:[] for n in ['ab_addr','ab_word','c_addr','c_word','p_addr','p_word','q_addr','q_word']}
seed=bytearray(struct.pack('<I',0x31b00f5a)*4096); seed[W:W+448]=b
jobs=[]
for j,y in enumerate((15,16)):
    P,Q=0x3400+0x100*j,0x3800+0x100*j
    aa=bytearray()
    for x in range(8,24):
        for yy in range(y-1,y+2):
            i=(yy*32+x-1)*3; aa.extend(pixels[i:i+9])
        aa.append(0)
    assert len(aa)==448 and not any(aa[27::28])
    params=orig.copy()
    if j:params[0]+=2048;params[9]-=1024
    pb=struct.pack('<48i',*params); seed[P:P+192]=pb
    seed[(AS if j else A):(AS if j else A)+448]=aa
    cv=[];qv=[];q_base=[];active=[]
    for r in range(16):
        for c in range(16):
            c0=sum(signed(x)*signed(w) for x,w in zip(aa[28*r:28*(r+1)],b[c::16],strict=True))
            cv.append(c0)
            for pr, dest in ((orig,q_base),(params,qv)):
                v=max(0,c0+pr[c]);m,s=pr[16+c],-pr[32+c]
                assert 0<=v<=206542 and 0<m<2**31 and 7<=s<=11
                dest.append((min(255,rounder(rounder(v*m,31),s))-128)&255)
                if dest is qv:active.append(v)
    assert bytes(q_base)==d['chelsea-cpp.i8'][(y*32+8)*16:(y*32+24)*16]
    changed=sum(x!=z for x,z in zip(qv,q_base))
    assert (changed>0)==bool(j)
    cb=struct.pack('<256i',*cv);qb=bytes(qv)
    ab=[int(x,16) for x in old['ab_addr.hex'].splitlines()]
    assert len(ab)==336
    out['ab_addr']+=ab
    out['ab_word'] += [word(aa[x-A:x-A+4] if x<W else b[x-W:x-W+4]) for x in ab]
    for tile in range(4):
        r0,c0=(tile//2)*8,(tile%2)*8
        for r in range(r0,r0+8):
            for c in range(c0,c0+8):
                n=16*r+c
                out['c_addr'].append(C+4*n);out['c_word'].append(word(cb[n*4:n*4+4]))
            for c in (c0,c0+4):
                n=16*r+c
                out['q_addr'].append(Q+n);out['q_word'].append(word(qb[n:n+4]))
        for v in range(3):
            for c in range(c0,c0+8):
                n=4*(16*v+c)
                out['p_addr'].append(P+n);out['p_word'].append(word(pb[n:n+4]))
    jobs.append(dict(epoch=j+1,y=y,p=P,q=Q,c_hash=f'{fold(words(cb)):08x}',q_hash=f'{fold(qb):08x}',c_range=[min(cv),max(cv)],activation_max=max(active),modified_q_bytes=changed,sha={k:H(v) for k,v in [('A',aa),('B',b),('C',cb),('P',pb),('Q',qb)]}))
    if not j: cfirst,qfirst=cb,qb
    else: cfinal,qfinal=cb,qb
for n,arr in out.items():
    if n!='ab_word':
        prev=[int(x,16) for x in old[n+'.hex'].splitlines()]
        assert arr[:len(prev)]==prev,n
assert len(out['ab_addr'])==672 and len(out['c_addr'])==512 and len(out['q_addr'])==128 and len(out['p_addr'])==192
assert cfirst!=cfinal and qfirst!=qfinal
final=bytearray(seed)
final[A:A+448]=seed[AS:AS+448]
final[C:C+1024]=cfinal
final[0x3800:0x3900]=qfirst;final[0x3900:0x3a00]=qfinal
out.update(seed=words(seed),expected=words(final))
for n,x in out.items():Path(n+'.hex').write_text(hexes(x))
info=dict(jobs=jobs,source_sha=pins,seed_sha=H(seed),final_sha=H(final),combined_q_hash=f'{fold(qfirst+qfinal):08x}',distinct_C_words=sum(x!=y for x,y in zip(words(cfirst),words(cfinal))),distinct_Q_bytes=sum(x!=y for x,y in zip(qfirst,qfinal)))
Path('fixture.json').write_text(json.dumps(info,indent=2,sort_keys=True)+'\n')
print(json.dumps(info))
