"""Build T1 images and paired checker from immutable T0/uop bytes; no simulation."""
from pathlib import Path as P
from hashlib import sha256
import json,struct,sys
cut=P(__file__).resolve().parent
base,src,ref,overlay,run=map(lambda s:P(s).resolve(),sys.argv[1:])
assert not sys.flags.optimize and not run.exists()
assert all(run not in (p,*p.parents) and p not in run.parents for p in (cut,base,src,ref,overlay))
S=lambda b:b-256 if b>=128 else b
h=lambda b:sha256(b).hexdigest()
def pinned(p,d):
    b=p.read_bytes(); assert h(b)==d,p; return b
def out(p,b):
    f=run/p
    f.parent.mkdir(parents=True,exist_ok=True)
    with f.open('xb') as w:w.write(b if isinstance(b,bytes) else b.encode())
def jdump(d):return json.dumps(d,indent=2,sort_keys=True)+'\n'
pinned(base/'SHA256SUMS','c0a5fb0b24e358cfbe176620861cfd4933696e79f7dcc93e880184714c01a1c6')
pins={n:s for s,n in (l.split() for l in (cut/'IM2COL_SHA256SUMS').read_text().splitlines())}
for n in ('im2col.S','im2col.ld'):
    pinned(cut/n,pins[n])
pinned(overlay/'im2col.bin',pins['im2col.bin'])
pinned(src/'A/image.hex','de0c867fc8cbed671c611b6171327cca49a36dfeddbe83a147c94694c95a9148')
pinned(src/'B/image.hex','c055b5f813088be6837e3fcbf5dd63f3e50e83ff29d864303d0d8d9c817e163e')
pinned(ref/'coffee.png','cc02f8ca188b167c775a7101b5d767d1e71792cf762c33d6fa15a4599b5a8de7')
pinned(ref/'pretrainedResnet_quant.tflite','3c002613d1b2475eb51dd78dfb85a546c8ae658dee71cf6ade43b022fe205415')
W=ref/'work'
x=pinned(W/'coffee-input.i8','2544be99d59dcaeb15f772aac8f4b9f4844cc937e785a2f1c59a41bdb7127531')
cpp=pinned(W/'coffee-cpp.i8','39de5a597077c7a19a5aadd9787e63b0a8c59c9996d13bc3b1d5e0c46f2aa31f')
w=pinned(W/'weights.ohwi','7ee025cc54d18358e9f72883ec53e81c0d9aa557797b160d0ec22b2b894dfb7b')
bias=struct.unpack('<16i',pinned(W/'bias.i32','c256e75426d68dc3d48a266c42f8da378818dd2aceb9a30adba5baf84896fd98'))
p=struct.unpack('<48i',pinned(W/'corr.i32','fc043d4349277a6a5990d54726f3ef3049acf6341261b34bd4ce3b233dc15219')+
                pinned(W/'quant.i32','bc791c390570be8e683754dad244fdb1e731e802ccdbd26fe04dade85278becd'))
assert (len(x),len(cpp),len(w))==(3072,16384,432)
weights=[list(map(S,w[27*k:27*(k+1)])) for k in range(16)]
assert p[:16]==tuple(bias[k]+128*sum(weights[k]) for k in range(16))
qfloor=lambda v,m,s:(min(255,((((max(0,v)*m+2**30)>>31)+(1<<(s-1)))>>s))-128)&255
def oracle(pad):
    a,c,q=bytearray(),bytearray(),bytearray()
    addrs=[]
    for y in (0,1):
        aa=[]
        for col in range(8,24):
            pos=[(yy*32+xx)*3+z if 0<=yy<32 and 0<=xx<32 else None
                for yy in range(y-1,y+2) for xx in range(col-1,col+2) for z in range(3)]
            aa.extend(pos+[None])
            px=[S(x[i]) if i is not None else pad for i in pos]
            a.extend([v&255 for v in px]+[0])
            for k,wk in enumerate(weights):
                C=sum(v*z for v,z in zip(px,wk,strict=True))
                z=C+p[k]
                assert z==bias[k]+sum((v+128)*zz for v,zz in zip(px,wk,strict=True))
                m,s=p[16+k],-p[32+k]
                assert 0<m<2**31 and 7<=s<=11 and 4*max(0,z)<2**31
                y8=qfloor(z,m,s)
                assert y8==(min(255,(((4*max(0,z)*m)>>32)+1+(1<<s))>>(s+1))-128)&255
                c.extend(struct.pack('<i',C));q.append(y8)
        addrs.append(aa)
    return a,c,q,addrs
a,c,q,pos=oracle(-128)
wa,wc,wq,_=oracle(0)
assert q==b''.join(cpp[(32*y+8)*16:(32*y+24)*16] for y in (0,1))
bad=sum(x!=y for x,y in zip(q,wq,strict=True))
assert bad==198 and len(a)==896 and len(c)==2048 and len(q)==512
checksum=0
for v in q:checksum=(33*checksum+v)&0xffffffff
assert checksum==0xbbf09091 and [sum(x is not None for x in p) for p in pos]==[288,432]
assert {n:h(v) for n,v in zip('ACQ',(a,c,q))}=={
    'A':'49d69a99ae4ffe09441c9707cefce3344bdec011b7f94ea94100d3cdc986fbda',
    'C':'40f2d69231a7e4ec7106abc44099ec160bd468c4bd3aa8808816d1fc4e328e9e',
    'Q':'32265625f2e4fc020cbeef66a046c3d5c7b586e6299557d0b8b0cc46fe145c09'}
blob=(overlay/'im2col.bin').read_bytes()
assert h(blob)=='0693b2d54f8604e134ba66a7086adbd6c6edb5167b363eeb19100d889e053957' and len(blob)==84
assert blob[0x6ce-0x6a2:0x6ce-0x6a2+4]==bytes.fromhex('03c80200')
assert blob[0x6d2-0x6a2:0x6d2-0x6a2+4]==bytes.fromhex('23800501')
assert blob[0x6e6-0x6a2:0x6e6-0x6a2+4]==bytes.fromhex('23800500')
lo,hi=0x6a2,0x6fc
def mem(p):return b''.join(int(z,16).to_bytes(4,'little') for z in p.read_text().splitlines())
hist=[mem(src/tag/'image.hex') for tag in 'AB']
assert all(len(i)==16384 for i in hist)
delta=lambda p,q:[i for i,(x,y) in enumerate(zip(p,q,strict=True)) if x!=y]
diff=delta(*hist)
assert len(diff)==644 and all(n in (0xa0,0xa1,0xa2,0xa3,0x604,0x605,0x60a,0x60b,0x60c,0x60d) or 0x6fc<=n<0x9b0 for n in diff)
generated=[]
for tag,b in zip('AB',hist,strict=True):
    assert b[0xf8c]==2 and b[0x1c00:0x1dc0]==b'\xa5'*448 and b[0x2000:0x2400]==b'\xa5'*1024 and b[0x3800:0x3a00]==b'\xa5'*512
    assert b[0x3400:0x34c0]==struct.pack('<48i',*p)
    for j,wj in enumerate(weights):
        rr=bytes((w&255 for w in wj))+b'\0'
        assert b[0x2800+j:0x29c0:16]==rr and b[0x3000+j*28:0x3000+(j+1)*28]==rr
    # Clear unused remainder with 3 unexecuted c.nop (entry/return site do not move).
    ii=b[:lo]+blob+b'\x01\x00'*3+b[hi:0x1000]+x+b[0x1c00:]
    assert all(lo<=k<hi or 0x1000<=k<0x1c00 for k in delta(ii,b))
    assert all(ii[pc:pc+2]==b'\x01\x00' for pc in (0x580,0x5dc,0x5fc,0x62e,0x64c,0x666,0x680))
    assert ii[0x654:0x65c]==b[0x654:0x65c] and ii[0x9c0:0xa40]==b[0x9c0:0xa40]
    out(f'{tag}/image.hex',''.join(f'{x:08x}\n' for x, in struct.iter_unpack('<I',ii)))
    generated.append(ii)
assert delta(*generated)==diff
for n,v in zip('ACQ',(a,c,q)):out(f'oracle-{n}.hex',v.hex()+'\n')
out('oracle-position.json',jdump(pos))
out('prepare.json',jdump(dict(scope='exact T0 images plus common overlay [0x6a2,0x6fc) and authentic Coffee X only',code_bytes=len(blob),
      arm_difference_bytes=len(diff),image_sha256=dict(zip('AB',map(h,generated))),
      spatial_pad=[144,0],k_tail=[16,16],valid_source_bytes=[288,432],wrong_spatial_byte_different_Q=bad,ordered_Q_digest=f'{checksum:08x}')))
code=pinned(base/'audit.py','a9c5433a64b352eadf15c26c9434c9d43c089ff9d153f58803a7dcc5b0bc12ad').decode()
def once(a,b):
    global code
    assert code.count(a)==1,a
    code=code.replace(a,b)
once('CRC=0x29873398','CRC=0xbbf09091')
once('2603c842469ff2fabc10184d4e5a56f66d0d93069746b33ca49ee9552be9b595','40f2d69231a7e4ec7106abc44099ec160bd468c4bd3aa8808816d1fc4e328e9e')
once('72402ad474744c5bb67c87d6631169594b19f4b5103247b2a7a190e717ecbcc2','32265625f2e4fc020cbeef66a046c3d5c7b586e6299557d0b8b0cc46fe145c09')
once('    if not b:assert (begin,end,sums)==(170,30286,dict(pack=7958,compute=4640,postprocess=14550,consume=2874,tail=94))\n    else:assert {k:sums[k] for k in ("pack","consume","tail")}==dict(pack=7958,consume=2874,tail=94),sums','    assert begin==170 and all(v>0 for v in sums.values()),sums')
once('    if not b:assert h(mem)=="48cea5d35aab0caad0363639f525e847e9e901b3c0dc943467e336884a7f4ff8"\n','')
once('    if b:result.update(target=27104,target_pass=end-begin<=27104,delta=end-begin-30116)\n','')
code=code[:code.index('\nif __name__=="__main__":')]+ '\n'
out('audit_contract.py',code)
for n in ('audit.py','results.json'):
    out(n,(cut/n).read_bytes())
names=['prepare.json','oracle-position.json','A/image.hex','B/image.hex','audit_contract.py','audit.py','results.json',*[f'oracle-{x}.hex' for x in 'ACQ']]
out('STAGE_SHA256SUMS',''.join(f'{h((run/n).read_bytes())}  {n}\n' for n in sorted(names)))
print('T1: checked T0 and Coffee assets, exact common 84-byte emission, 896 A/2048 C/512 Q bytes verified')
