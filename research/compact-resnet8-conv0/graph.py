# Local FlatBuffer parser and integer TFLite arithmetic from earlier checked host reference, adapted to R8 op0.
import hashlib, math, struct
from pathlib import Path
import numpy as n
buf=Path('pretrainedResnet_quant.tflite').read_bytes()
assert hashlib.sha256(buf).hexdigest()=='3c002613d1b2475eb51dd78dfb85a546c8ae658dee71cf6ade43b022fe205415'
def val(p,fmt='I'):return struct.unpack_from('<'+fmt,buf,p)[0]
def field(o,i):
    v=o-val(o,'i')
    return o+val(v+4+2*i,'H') if v+4+2*i<v+val(v,'H') and val(v+4+2*i,'H') else 0
def scalar(o,i,fmt='I',default=0):
    p=field(o,i)
    return val(p,fmt) if p else default
def ptr(p):return p+val(p) if p else 0
def vec(o,i,fmt='i'):
    p=ptr(field(o,i))
    if not p:return ()
    if fmt=='T':return tuple(ptr(p+4+4*j) for j in range(val(p)))
    return struct.unpack_from('<'+str(val(p))+fmt,buf,p+4)
def blob(o,i):
    p=ptr(field(o,i))
    return buf[p+4:p+4+val(p)] if p else b''
assert buf[4:8]==b'TFL3'
root=val(0)
assert scalar(root,0)==3
sg,=vec(root,2,'T')
buffers=vec(root,4,'T')
tensors=vec(sg,0,'T')
graph_input,=vec(sg,1)
ops=vec(sg,3,'T')
opcodes=vec(root,1,'T')
assert len(ops)==16
def ten(i):
    t=tensors[i];q=ptr(field(t,4))
    return dict(id=i,shape=vec(t,0),dtype=scalar(t,1,'B'), data=blob(buffers[scalar(t,2)],0),
                z=vec(q,3,'q'),s=vec(q,2,'f'),axis=scalar(q,6,'i'))
def inspect_op(i):
    p=ops[i]
    c=opcodes[scalar(p,0)]
    code=scalar(c,3,'i',scalar(c,0,'b'))
    assert code in (3,4)
    x,w,b=map(ten,vec(p,1))
    o,=map(ten,vec(p,2))
    z=ptr(field(p,4))
    dw=code==4
    padding=scalar(z,0,'B')
    sw=scalar(z,1,'i');sh=scalar(z,2,'i')
    dm=scalar(z,3,'i') if dw else 1
    act=scalar(z,4 if dw else 3,'B')
    dwid=scalar(z,5 if dw else 4,'i',1)
    dhei=scalar(z,6 if dw else 5,'i',1)
    oc=o['shape'][3]
    assert (x['dtype'],w['dtype'],b['dtype'],o['dtype'])==(9,9,2,9)
    assert (x['shape'][0],o['shape'][0])==(1,1)
    assert len(x['z'])==len(x['s'])==len(o['z'])==len(o['s'])==1
    assert len(w['s'])==len(w['z'])==len(b['s'])==len(b['z'])==16==oc
    assert set(w['z'])==set(b['z'])=={0} and w['axis']==(3 if dw else 0) and b['axis']==0
    assert b['shape']==(oc,) and len(w['data'])==math.prod(w['shape']) and len(b['data'])==4*oc
    assert all(k>0 and math.isfinite(k) for t in (x,w,b,o) for k in t['s'])
    assert all(abs(bias-x['s'][0]*weight)<=2e-7*(x['s'][0]*weight) for weight,bias in zip(w['s'],b['s'],strict=True))
    assert padding in (0,1) and act in (0,1,3) and sh>0 and sw>0 and dm>0
    if dw:assert w['shape'][0]==1 and w['shape'][-1]==oc==x['shape'][-1]*dm
    else:assert w['shape'][0]==oc and w['shape'][-1]==x['shape'][-1]
    return dict(index=i,enum=code,padding=padding,activation=act,sh=sh,sw=sw,dh=dhei,dw=dwid,dm=dm,x=x,w=w,b=b,o=o)
def mm(q):
    qf,sh=math.frexp(q)
    m=int(math.floor(qf*2**31+0.5))
    if m==2**31:m//=2;sh+=1
    if sh<-31:m=sh=0
    assert 0<=m<=2**31-1 and -31<=sh<=0
    return m,sh
def req(a,l):
    x,w,o=l['x'],l['w'],l['o']
    lower=o['z'][0] if l['activation'] else -128
    upper=127 if l['activation']!=3 else min(127,math.floor(float(n.float32(n.float32(6)/n.float32(o['s'][0])))+0.5)+o['z'][0])
    assert n.all((a>=-2**31)&(a<2**31))
    m,s=zip(*(mm(x['s'][0]*ws/o['s'][0]) for ws in w['s']),strict=True)
    q=n.asarray(m,dtype=n.int64)
    sh=-n.asarray(s,dtype=n.int64)
    prod=a*q
    adj=n.where(prod<0,1-2**30,2**30)+prod
    h=n.where(adj<0,-((-adj)//2**31),adj//2**31)
    mask=(n.int64(1)<<sh)-1
    r=(h>>sh)+((h&mask)>((mask>>1)+(h<0)))
    return n.clip(r+o['z'][0],lower,upper).astype('i1'),m,s
def pads(size,output,f,s,d,p):
    eff=(f-1)*d+1
    if p==1:
        assert output==(size-eff+s)//s
        return (0,0)
    assert output==(size+s-1)//s
    t=max(0,(output-1)*s+eff-size)
    return t//2,t-t//2
def numerical_layer(inp,l):
    a,w,b,o=l['x'],l['w'],l['b'],l['o']
    fi=n.frombuffer(w['data'],dtype='i1').reshape(w['shape']).astype('i8')
    hh,ww=o['shape'][1:3]; fh,fw=w['shape'][1:3]
    hy=pads(a['shape'][1],hh,fh,l['sh'],l['dh'],l['padding'])
    hx=pads(a['shape'][2],ww,fw,l['sw'],l['dw'],l['padding'])
    xp=n.pad(inp.reshape(a['shape'][1:]).astype('i8')-a['z'][0],(hy,hx,(0,0)))
    yc=n.arange(hh)[:,None]*l['sh']+n.arange(fh)[None,:]*l['dh']
    xc=n.arange(ww)[:,None]*l['sw']+n.arange(fw)[None,:]*l['dw']
    win=xp[yc[:,None,:,None],xc[None,:,None,:],:]
    if l['enum']==4:
        acc=n.einsum('yxijc,ijc->yxc',n.repeat(win,l['dm'],axis=-1),fi[0],dtype='i8')
    else:
        acc=win.reshape(hh*ww,-1)@fi.reshape(o['shape'][3],-1).T
        acc=acc.reshape(o['shape'][1:])
    acc+=n.frombuffer(b['data'],dtype='<i4')
    return req(acc,l)
