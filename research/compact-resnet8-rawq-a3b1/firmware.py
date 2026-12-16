"""Deterministic, stack-free RV32I/Zicsr image for exactly one A3b-1 job."""
import hashlib
import json
from pathlib import Path

MASK=(1<<32)-1
G=0x40001000
R=0x40002000
A,W,C,P,Q=0x1c00,0x2800,0x2000,0x3400,0x3800
F=Path("../fixture")
H=lambda bs: hashlib.sha256(bs).hexdigest()
pin=(F/"fixture.sha256").read_bytes()
assert H(pin)=="e5b4660bd01cb009e3e1df86653edff5bec0f21dd46661c26b3e990c88bad53a"
for row in pin.decode().splitlines():
    digest,filename=row.split()
    assert filename==Path(filename).name and H((F/filename).read_bytes())==digest
def words(path):
    bs=path.read_text().splitlines()
    assert all(len(x)==8 and all(c in "0123456789abcdef" for c in x) for x in bs)
    return [int(x,16) for x in bs]
def pack(a):
    return b"".join(x.to_bytes(4,"little") for x in a)
def fold(v):
    h=0
    for x in v:
        h=(h*33+x)&MASK
    return h
seed_words=words(F/"seed.hex")
gold_words=words(F/"expected.hex")
assert len(seed_words)==len(gold_words)==4096
seed=pack(seed_words)
gold=pack(gold_words)
assert H(seed)=="402771f5b16aab3e126d507a78e8b540b1d5dffc5160ed7dc8e7e85ddf82a000"
assert H(gold)=="4db4427d68e0ba4c324478e8307d60e30e1276abbecf80f3157e9b5c0fa88e97"
Cvals=dict(zip(words(F/"c_addr.hex"),words(F/"c_word.hex"),strict=True))
Qvals=dict(zip(words(F/"q_addr.hex"),words(F/"q_word.hex"),strict=True))
assert sorted(Cvals)==list(range(C,C+1024,4)) and sorted(Qvals)==list(range(Q,Q+256,4))
assert pack([Cvals[a] for a in sorted(Cvals)])==gold[C:C+1024]
assert pack([Qvals[a] for a in sorted(Qvals)])==gold[Q:Q+256]
assert seed[C:C+1024]==pack([0x31b00f5a]*256) and seed[Q:Q+256]==pack([0x31b00f5a]*64)
hc=fold(Cvals[a] for a in sorted(Cvals))
hq=fold(b for a in sorted(Qvals) for b in Qvals[a].to_bytes(4,"little"))
assert hq==0x163a4a2f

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

label("reset")
csr(1,0,0,0x300)
csr(1,0,0,0x304)
li(27,0x80)
csr(1,0,27,0x305)
beq(0,0,"begin")

pc=0x80
label("trap_entry")
li(3,0x1000)
li(31,0x7f)
beq(0,0,"fail")

pc=0x100
label("begin")
li(1,G); li(2,R); li(3,0x1000)
csr(2,5,0,0x300)
andi(5,5,8)
equal(5,0,"mie_bit_not_clear")
csr(2,5,0,0x304)
equal(5,0,"mie_not_clear")

# No generic probe/fallback: this authorized scratch image must expose exact caps.
apb_read("rq_cap",2,0,0x52415751)
apb_read("rq_abi",2,4,0x00010000)
apb_read("rq_caps",2,8,0xf)
apb_read("idle",1,0x1c,0x28)
for idx,(name,val) in enumerate((("m",16),("n",16),("k",28),("a",A),("b",W),("c",C),("wd",8192))):
    apb_write("cfg_"+name,1,0x20+4*idx,val)
apb_write("enable",1,0x44,3)
apb_write("stage_p",2,0x0c,P)
apb_write("stage_q",2,0x10,Q)
p0_store("marker_1",-0x70,1)
apb_write("rq_start",2,0x14,0x00010001)

li(8,8192)
li(16,0x4000)
apb_read("status_poll",1,0x1c,conditional=True)
reason("status_fault")
andi(9,5,0x14)
bne(9,0,"fail")
andi(9,5,2)
bne(9,0,"status_terminal_check")
# Probe per non-DONE status sample, with no write or injected bus stall.
label("poll_probe")
p=lw(10,16,-4)
trace.append({"kind":"P0","name":"poll_probe","pc":p,"addr":0x3ffc,"write":0,"strb":0,
    "after_each_nonterminal_status_sample":True,"expected_rdata":0x31b00f5a,"runtime_count":True})
equal(10,0x31b00f5a,"poll_probe_mismatch")
reason("poll_timeout")
addi(8,8,-1)
beq(8,0,"fail")
beq(0,0,"status_poll")
label("status_terminal_check")
equal(5,0x322,"unexpected_terminal_status")
apb_read("panels",1,0x3c,0xff030404)
apb_read("rq_status",2,0x18,0x00011140)
apb_read("p_snapshot",2,0x1c,P)
apb_read("q_snapshot",2,0x20,Q)
apb_read("pending_pre_ack",1,0x40,1)
apb_write("w1c",1,0x40,1)
apb_read("pending_post_ack",1,0x40,0)
apb_read("ready_post_ack",1,0x1c,0x32a)
p0_store("marker_2",-0x70,2)

# C: signed raw values are observed as their exact 32-bit residue.
li(14,0);li(16,C);li(17,C+1024)
label("read_c")
p=lw(18,16,0)
trace.append({"kind":"P0","name":"read_c","pc":p,"addr":C,"write":0,"strb":0,"ordered_words":256,"stride":4})
shli(19,14,5);add(14,19,14);add(14,14,18)
addi(16,16,4);bne(16,17,"read_c")
equal(14,hc,"wrong_c_hash")

li(15,0);li(16,Q);li(17,Q+256)
label("read_q")
p=lw(18,16,0)
trace.append({"kind":"P0","name":"read_q","pc":p,"addr":Q,"write":0,"strb":0,"ordered_words":64,"stride":4})
for lane in range(4):
    andi(20,18,255);shli(19,15,5);add(15,19,15);add(15,15,20)
    if lane!=3:shri(18,18,8)
addi(16,16,4);bne(16,17,"read_q")
equal(15,hq,"wrong_q_hash")
p0_store("marker_3",-0x70,3)
label("value")
loc=sw(15,3,-4)
trace.append({"kind":"P0","name":"value","pc":loc,"addr":0xffc,"write":1,"strb":15,"wdata":hq})
p0_store("exit",-8,0)
label("park_success")
beq(0,0,"park_success")
label("fail")
failure_pc=sw(31,3,-8)
label("park_failure")
beq(0,0,"park_failure")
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

# Validate the independently derived effective addresses against encoding fields.
for ev in trace:
    ins=text[ev["pc"]]
    store=ev["write"]
    op=ins&127
    assert op==(0x23 if store else 0x03) and (ins>>12)&7==2
    off=((ins>>25)<<5)|((ins>>7)&31) if store else ins>>20
    off=(off^2048)-2048
    base={1:G,2:R,3:0x1000,16:(0x4000 if ev["name"]=="poll_probe" else ev["addr"])}[(ins>>15)&31]
    assert base+off==ev["addr"], ev
    assert ev["kind"] in ("APB","P0")
image=bytearray(seed)
for pos,ins in text.items():
    assert (ins&3)==3 and 0<=pos<=0xf7c
    image[pos:pos+4]=ins.to_bytes(4,"little")
assert image[0xf80:]==seed[0xf80:] and image[0:4]!=seed[0:4]
assert all(image[i:i+4]==seed[i:i+4] for i in range(0,0x4000,4) if i not in text)
dig=H(image)
proof={
    "scope":"one functional A3b-1 RV32I/Zicsr program, no SDK or timing window",
    "source_sha256":{"fixture_manifest":H(pin),"fixture_seed_binary":H(seed),"fixture_final_binary":H(gold)},
    "generated_image_sha256":dig,
    "labels":symbols, "events":trace,
    "write_pc_failure":failure_pc, "fail_nonzero_by_check":failures, "unexpected_trap_exit":0x7f,
    "max_status_polls":8192, "status_poll_final_rdata":0x322,
    "expected_c_word_rolling_hash":f"{hc:08x}",
    "expected_q_byte_rolling_hash":f"{hq:08x}",
    "pc_c_lw":symbols["read_c"],"pc_q_lw":symbols["read_q"],
    "pc_markers":[symbols["marker_1"],symbols["marker_2"],symbols["marker_3"]],
    "poll_probe_pc":symbols["poll_probe"],
    "pc_start":symbols["rq_start"],"pc_w1c":symbols["w1c"],
    "pc_value":symbols["value"],"pc_exit":symbols["exit"],
    "program_text_bytes":4*len(text), "text_end_exclusive":pc,
    "marker_start_value_exit_unique_store":True,
    "initial_marker_mailbox_is_untouched_poison":True,
}
with Path("firmware.hex").open("x") as f:
    f.write("".join(f"{w:08x}\n" for w in [int.from_bytes(image[i:i+4],"little") for i in range(0,0x4000,4)]))
with Path("firmware.bin").open("xb") as f:
    f.write(image)
with Path("expected.json").open("x") as f:
    f.write(json.dumps(proof,indent=2,sort_keys=True)+"\n")
print(f"A3b-1 text ends {pc:#x}; {len(text)} instructions; C={hc:08x} Q={hq:08x}; image {dig}")
