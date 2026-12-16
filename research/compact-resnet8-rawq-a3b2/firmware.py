"""Deterministic two-job scratch-only RV32I/Zicsr firmware emitter."""
import hashlib,json
from pathlib import Path
MASK=0xffffffff
G,R=0x40001000,0x40002000
A,W,C,SRC=0x1c00,0x2800,0x2000,0x3000
F=Path('../fixture')
H=lambda b:hashlib.sha256(b).hexdigest()
pin=(F/'fixture.sha256').read_bytes()
assert H(pin)=='0dedc1db03008e8b457f4ae8e2bd10d3f67e8c053ea37e8afd9719093415f8a1'
for row in pin.decode().splitlines():
    h,n=row.split();assert n==Path(n).name and H((F/n).read_bytes())==h
f=json.loads((F/'fixture.json').read_text())
words=lambda p:[int(x,16) for x in p.read_text().splitlines()]
pack=lambda xs:b''.join(x.to_bytes(4,'little') for x in xs)
seed=pack(words(F/'seed.hex'))
assert len(seed)==0x4000 and H(seed)==f['seed_sha']
text={}
symbols={}
fixups=[]
trace=[]
failures={}
pc=0

def label(s):
    assert s not in symbols and pc%4==0
    symbols[s]=pc
    return pc

def emit(ins):
    global pc
    assert pc not in text and 0<=pc<=0xf7c and pc%4==0
    assert 0<=ins<=MASK
    if ins:assert ins&3==3
    text[pc]=ins
    addr=pc
    pc+=4
    return addr

def imm12(i):
    assert -2048<=i<2048
    return i & 4095

def ri(op,func,d,s,i):
    return (imm12(i)<<20)|(s<<15)|(func<<12)|(d<<7)|op

def rr(op,func,d,s,t):
    return (t<<20)|(s<<15)|(func<<12)|(d<<7)|op

def li(d,v):
    v &= MASK
    hi=(v+0x800)&0xfffff000
    lo=v&4095
    lo-=4096 if lo&0x800 else 0
    if (-2048<=v<2048) or v>=MASK-2047:
        emit(ri(0x13,0,d,0,v if v<2048 else v-(1<<32)))
    else:
        emit(hi|(d<<7)|0x37)
        if lo:
            emit(ri(0x13,0,d,d,lo))

def addi(d,s,i):
    emit(ri(0x13,0,d,s,i))

def andi(d,s,i):
    emit(ri(0x13,7,d,s,i))

def shli(d,s,i):
    assert 0<=i<32
    emit(ri(0x13,1,d,s,i))

def shri(d,s,i):
    assert 0<=i<32
    emit(ri(0x13,5,d,s,i))

def add(d,s,t):
    emit(rr(0x33,0,d,s,t))

def lw(d,s,offset):
    assert offset%4==0
    return emit(ri(0x03,2,d,s,offset))

def sw(src,base,offset):
    i=imm12(offset)
    assert offset%4==0
    return emit(((i>>5)<<25)|(src<<20)|(base<<15)|(2<<12)|((i&31)<<7)|0x23)

def branch(ne,s,t,where):
    fixups.append((emit(0),bool(ne),s,t,where))

def bne(s,t,where):
    branch(True,s,t,where)

def beq(s,t,where):
    branch(False,s,t,where)

def csr(func,rd,rs,addr):
    assert 0<=addr<4096
    return emit((addr<<20)|(rs<<15)|(func<<12)|(rd<<7)|0x73)

def reason(name):
    assert name not in failures
    code=0x80+len(failures)
    failures[name]=code
    li(31,code)

def equal(src,value,name):
    reason(name)
    li(6,value)
    bne(src,6,"fail")

def apb_read(name,base,off,val=None,conditional=False):
    address=(G if base==1 else R)+off
    label(name)
    loc=lw(5,base,off)
    trace.append({"kind":"APB","name":name,"pc":loc,"addr":address,
        "write":0,"strb":0,**({"expected_rdata":val} if val is not None else {}),
        **({"repeat":True} if conditional else {})})
    if val is not None:
        equal(5,val,name+"_mismatch")

def apb_write(name,base,off,val):
    li(5,val)
    label(name)
    loc=sw(5,base,off)
    trace.append({"kind":"APB","name":name,"pc":loc,"addr":(G if base==1 else R)+off,
        "write":1,"strb":15,"wdata":val})

def p0_store(name,offset,value):
    if value:li(5,value)
    label(name)
    loc=sw(5 if value else 0,3,offset)
    trace.append({"kind":"P0","name":name,"pc":loc,"addr":0x1000+offset,
        "write":1,"strb":15,"wdata":value})

label('reset')
csr(1,0,0,0x300)
csr(1,0,0,0x304)
li(27,0x80);csr(1,0,27,0x305);beq(0,0,'begin')
pc=0x80
label('trap_entry')
li(3,0x1000);li(31,0x7f);beq(0,0,'fail')
pc=0x100
label('begin')
li(1,G);li(2,R);li(3,0x1000);li(21,0)
csr(2,5,0,0x300);andi(5,5,8);equal(5,0,'mie_bit_not_clear')
csr(2,5,0,0x304);equal(5,0,'mie_not_clear')
apb_read('rq_cap',2,0,0x52415751)
apb_read('rq_abi',2,4,0x00010000)
apb_read('rq_caps',2,8,0xf)
epochs=[]
for n,j in enumerate(f['jobs'],1):
    def nm(name):return name+'_'+str(n)
    P,Q=j['p'],j['q']
    if n==2:
        li(22,SRC);li(23,A);li(24,A+448)
        label('copy_a_lw')
        p=lw(18,22,0)
        trace.append(dict(kind='P0',name='copy_a_lw',pc=p,addr=SRC,write=0,strb=0,ordered_words=112,stride=4))
        label('copy_a_sw')
        p=sw(18,23,0)
        trace.append(dict(kind='P0',name='copy_a_sw',pc=p,addr=A,write=1,strb=15,ordered_words=112,stride=4))
        addi(22,22,4);addi(23,23,4);bne(23,24,'copy_a_lw')
        apb_read('prior_q_status_2',2,0x18,0x11140)
    apb_read(nm('idle'),1,0x1c,0x28 if n==1 else 0x32a)
    for i,(name,v) in enumerate([('m',16),('n',16),('k',28),('a',A),('b',W),('c',C),('wd',8192)]):
        apb_write(nm('cfg_'+name),1,0x20+4*i,v)
    apb_write(nm('enable'),1,0x44,3)
    apb_write(nm('stage_p'),2,0x0c,P)
    apb_write(nm('stage_q'),2,0x10,Q)
    v1,v2,v3=(3*n-2,3*n-1,3*n)
    p0_store(f'marker_{v1}',-0x70,v1)
    apb_write(nm('rq_start'),2,0x14,0x00010001)
    li(8,8192);li(16,0x4000)
    apb_read(nm('status_poll'),1,0x1c,conditional=True)
    reason(nm('status_fault'))
    andi(9,5,0x14);bne(9,0,'fail')
    andi(9,5,2);bne(9,0,nm('status_terminal_check'))
    p=label(nm('poll_probe'));lw(10,16,-4)
    trace.append(dict(kind='P0',name=nm('poll_probe'),pc=p,addr=0x3ffc,write=0,strb=0,after_each_nonterminal_status_sample=True,expected_rdata=0x31b00f5a,runtime_count=True))
    equal(10,0x31b00f5a,nm('poll_probe_mismatch'))
    reason(nm('poll_timeout'))
    addi(8,8,-1);beq(8,0,'fail');beq(0,0,nm('status_poll'))
    label(nm('status_terminal_check'));equal(5,0x322,nm('terminal_status_mismatch'))
    apb_read(nm('panels'),1,0x3c,0xff030404)
    apb_read(nm('rq_status'),2,0x18,(n<<16)|0x1140)
    apb_read(nm('p_snapshot'),2,0x1c,P)
    apb_read(nm('q_snapshot'),2,0x20,Q)
    apb_read(nm('pending_pre_ack'),1,0x40,1)
    apb_write(nm('w1c'),1,0x40,1)
    apb_read(nm('pending_post_ack'),1,0x40,0)
    apb_read(nm('ready_post_ack'),1,0x1c,0x32a)
    p0_store(f'marker_{v2}',-0x70,v2)
    li(14,0);li(16,C);li(17,C+1024)
    p=label(nm('read_c'));lw(18,16,0)
    trace.append(dict(kind='P0',name=nm('read_c'),pc=p,addr=C,write=0,strb=0,ordered_words=256,stride=4))
    shli(19,14,5);add(14,19,14);add(14,14,18)
    addi(16,16,4);bne(16,17,nm('read_c'))
    equal(14,int(j['c_hash'],16),nm('wrong_c_hash'))
    li(15,0);li(16,Q);li(17,Q+256)
    p=label(nm('read_q'));lw(18,16,0)
    trace.append(dict(kind='P0',name=nm('read_q'),pc=p,addr=Q,write=0,strb=0,ordered_words=64,stride=4))
    for lane in range(4):
        andi(20,18,255)
        shli(19,15,5);add(15,19,15);add(15,15,20)
        shli(19,21,5);add(21,19,21);add(21,21,20)
        if lane!=3:shri(18,18,8)
    addi(16,16,4);bne(16,17,nm('read_q'))
    equal(15,int(j['q_hash'],16),nm('wrong_q_hash'))
    p0_store(f'marker_{v3}',-0x70,v3)
    epochs.append(dict(epoch=n,pc_c_lw=symbols[nm('read_c')],pc_q_lw=symbols[nm('read_q')],pc_start=symbols[nm('rq_start')],pc_w1c=symbols[nm('w1c')],pc_poll=symbols[nm('status_poll')],pc_probe=symbols[nm('poll_probe')],pc_markers=[symbols[f'marker_{x}'] for x in (v1,v2,v3)],c_hash=j['c_hash'],q_hash=j['q_hash'],p=P,q=Q))
full=int(f['combined_q_hash'],16)
equal(21,full,'wrong_combined_q_hash')
p=label('value');sw(21,3,-4)
trace.append(dict(kind='P0',name='value',pc=p,addr=0xffc,write=1,strb=15,wdata=full))
p0_store('exit',-8,0)
label('park_success');beq(0,0,'park_success')
label('fail');failure_pc=sw(31,3,-8)
label('park_failure');beq(0,0,'park_failure')
assert pc<=0xf80
# Resolve each B-immediate and independently invert its encoded bits.
for pos,ne,s,t,dst in fixups:
    i=symbols[dst]-pos
    assert text[pos]==0 and -4096<=i<=4094 and i%2==0
    b=i&8191
    ins=(((b>>12)&1)<<31)|(((b>>5)&63)<<25)|(t<<20)|(s<<15)|(ne<<12)|(((b>>1)&15)<<8)|(((b>>11)&1)<<7)|0x63
    rr=((ins>>31)&1)<<12|((ins>>7)&1)<<11|((ins>>25)&63)<<5|((ins>>8)&15)<<1
    assert pos+((rr^4096)-4096)==symbols[dst]
    text[pos]=ins

image=bytearray(seed)
for pos,ins in text.items():
    assert ins&3==3 and 0<=pos<=0xf7c
    image[pos:pos+4]=ins.to_bytes(4,'little')
for ev in trace:
    ins=text[ev['pc']]
    assert ins&127==(0x23 if ev['write'] else 3) and (ins>>12)&7==2,ev
    if ev['kind']=='APB':
        base=G if (ins>>15)&31==1 else R
        off=((ins>>25)<<5)|((ins>>7)&31) if ev['write'] else ins>>20
        assert base+off==ev['addr'],ev
assert image[0xf80:]==seed[0xf80:]
proof=dict(scope='functional two-job A3b-2; no timed window',fixture_manifest=H(pin),generated_image_sha256=H(image),labels=symbols,events=trace,epochs=epochs,pc_markers=[symbols[f'marker_{j}'] for j in range(1,7)],pc_copy_lw=symbols['copy_a_lw'],pc_copy_sw=symbols['copy_a_sw'],pc_value=symbols['value'],pc_exit=symbols['exit'],write_pc_failure=failure_pc,fail_nonzero_by_check=failures,combined_q_hash=f['combined_q_hash'],text_end_exclusive=pc,max_status_polls=8192)
Path('firmware.bin').write_bytes(image)
Path('firmware.hex').write_text(''.join(f'{int.from_bytes(image[i:i+4],"little"):08x}\n' for i in range(0,len(image),4)))
Path('expected.json').write_text(json.dumps(proof,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:proof[k] for k in ('generated_image_sha256','epochs','pc_copy_lw','pc_copy_sw','pc_value','pc_exit','text_end_exclusive')}))
