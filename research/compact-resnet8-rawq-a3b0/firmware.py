"""Deterministic RV32I/Zicsr capsule; no compiler, assembler, or external code."""
from pathlib import Path
import json
def check(p,m="instruction constraint"):
    if not p:
        raise ValueError(m)
M=0xffffffff
R=0x40002000
G=0x40001000
SENT=0x6f4a310e
SIG={"off":0x0ff07216,"on":0x1aa38160}
mem=bytearray(16384)
pc=0
labels={}
fix=[]
schedule={"off":[],"on":[]}
intro=("off","on")
arm=intro
def label(name):
    check(name not in labels,name)
    labels[name]=pc
def w(ins):
    global pc
    check(pc%4==0 and pc<0xe00)
    p=pc
    mem[p:p+4]=(ins&M).to_bytes(4,"little")
    pc+=4
    return p
def upd(pos,ins):
    mem[pos:pos+4]=(ins&M).to_bytes(4,"little")
def au(rd,value):
    # Constant via LUI/ADDI even when upper or lower is zero.
    hi=(value+0x800)&0xfffff000
    lo=value&0xfff
    return hi|(rd<<7)|0x37,(lo<<20)|(rd<<15)|(rd<<7)|0x13
def li(rd,value):
    for ins in au(rd,value):
        w(ins)
def la(rd,target):
    fix.append(("abs",pc,rd,target))
    li(rd,0)
def bne(x,y,target):
    fix.append(("bne",pc,(x,y),target))
    w(0)
def beq(x,y,target):
    fix.append(("beq",pc,(x,y),target))
    w(0)
def equal(rd,value):
    li(11,value)
    bne(rd,11,"fail")
def csr(cmd,rd,rs,addr):
    w((addr<<20)|(rs<<15)|(cmd<<12)|(rd<<7)|0x73)
def inst(store,f3,off=0):
    check(0<=off<0x800)
    if store:
        return ((off>>5)<<25)|(2<<20)|(1<<15)|(f3<<12)|((off&31)<<7)|0x23
    return (off<<20)|(1<<15)|(f3<<12)|(10<<7)|0x03
def event(a,x):
    for a1 in a:
        schedule[a1].append(x)
def prove_access(name,addr,store=False,f3=2,value=0,old=0,error=False,badalign=False,preprobe=False,accept=False,reject=False):
    li(1,addr)
    li(10,SENT)
    if store:
        li(2,value)
    if preprobe or error:
        li(18,0)
        li(23,7 if store else 5)
        la(24,name)
        li(25,addr)
        la(26,name+"_recover")
    label(name)
    p=w(inst(store,f3))
    label(name+"_recover" if preprobe or error else name+"_next")
    nbytes=1<<(f3&3)
    stride=addr&3
    mask=((1<<nbytes)-1)<<stride if store else 0
    bus_data=(value&((1<<(nbytes*8))-1))<<(stride*8) if store else old
    def predict(fault,a):
        if not badalign:
            event(a,{"kind":"apb","name":name,"pc":p,"addr":addr&~3,"wr":int(store),"strb":mask,
                     "data":0 if (fault and not store) else bus_data,"err":int(fault),
                     "hit":int((not fault and addr>>12==R>>12) or (fault and reject)),
                     "stage":int(accept),"reject":int(reject)})
        if fault:
            event(a,{"kind":"trap","name":name,"pc":p,"cause":7 if store else 5,"mtval":addr})
        elif not store:
            width=nbytes*8
            q=(old>>(stride*8))&((1<<width)-1)
            if f3<4 and (q&(1<<(width-1))):
                q=(q-(1<<width))&M
            event(a,{"kind":"wb","name":name,"pc":p,"data":q})
            if not preprobe:
                equal(10,q)
    if preprobe:
        predict(True,("off",))
        predict(False,("on",))
    else:
        predict(error,arm)
        if error:
            equal(18,1)
            equal(10,SENT)
def emit_p0(addr,value,name):
    li(1,addr)
    li(2,value)
    p=w(inst(True,2))
    event(arm,{"kind":"p0","name":name,"pc":p,"addr":addr,"data":value})
def ret_expected():
    li(18,1)
    csr(1,0,26,0x341) # explicit per-instruction resume
    w(0x30200073)

la(27,"trap")
csr(1,0,27,0x305)
beq(0,0,"begin")
pc=0x80
label("trap")
csr(2,20,0,0x342)
csr(2,21,0,0x341)
csr(2,22,0,0x343)
bne(20,23,"fail")
bne(21,24,"fail")
bne(22,25,"fail")
ret_expected()
pc=0x100
label("begin")
prove_access("probe",R,old=0x52415751,preprobe=True)
bne(18,0,"off_routine")
equal(10,0x52415751)
arm=("on",)
prove_access("abi",R+4,old=0x00010000)
prove_access("caps",R+8,old=15)
prove_access("id_lbu0",R,f3=4,old=0x52415751)
prove_access("id_lh0",R,f3=1,old=0x52415751)
prove_access("id_lbu1",R+1,f3=4,old=0x52415751)
prove_access("start_unstaged",R+0x14,True,value=0x00010001,error=True)
prove_access("stage_p",R+0x0c,True,value=0x3400,accept=True)
prove_access("stage_q",R+0x10,True,value=0x3400,accept=True)
prove_access("get_p",R+0x0c,old=0x3400)
prove_access("get_q",R+0x10,old=0x3400)
prove_access("stage_flags",R+0x18,old=0x00000c00)
prove_access("snap_p",R+0x1c)
prove_access("snap_q",R+0x20)
prove_access("wrong_strobe",R+0x0d,True,f3=0,value=0x72,error=True)
prove_access("readonly_id",R,True,value=0xfedcba98,error=True)
prove_access("reserved_offset",R+0x24,error=True)
prove_access("unaligned_word",R+0x15,error=True,badalign=True)
prove_access("bad_magic",R+0x14,True,value=0x00020001,error=True)
prove_access("get_p_unchanged",R+0x0c,old=0x3400)
prove_access("old_id",G,old=0x44413236)
prove_access("old_command_noop",G+0x18,True)
prove_access("before_pending",G+0x40)
prove_access("before_code",G+0x48)
for i,value in enumerate([16,16,28,0x1c00,0x2800,0x2000,8192]):
    prove_access("cfg_"+str(i),G+0x20+4*i,True,value=value)
prove_access("enable_irq_pin",G+0x44,True,value=2)
prove_access("alias_start",R+0x14,True,value=0x00010001,error=True,reject=True)
prove_access("reject_status",G+0x1c,old=0x424)
prove_access("reject_pending",G+0x40,old=2)
prove_access("reject_code",G+0x48,old=4)
prove_access("reject_addr",G+0x4c,old=0x3400)
prove_access("reject_info",G+0x50,old=0xffff0101)
prove_access("stage_while_pending",R+0x0c,True,value=0x3500,error=True)
prove_access("p_after_reject",R+0x0c,old=0x3400)
prove_access("after_reject_snap_p",R+0x1c)
prove_access("after_reject_snap_q",R+0x20)
prove_access("ack",G+0x40,True,value=2)
prove_access("ack_readback",G+0x40)
prove_access("sticky_code",G+0x48,old=4)
prove_access("reject_clean_status",G+0x1c,old=0x42c)
emit_p0(0xffc,SIG["on"],"value")
emit_p0(0xff8,0,"exit")
label("halt_on")
beq(0,0,"halt_on")
label("off_routine")
arm=("off",)
equal(10,SENT)
prove_access("disabled_store",R,True,value=0x00010001,error=True)
prove_access("off_old_id",G,old=0x44413236)
prove_access("off_old_command_noop",G+0x18,True)
prove_access("off_old_pending",G+0x40)
emit_p0(0xffc,SIG["off"],"value")
emit_p0(0xff8,0,"exit")
label("halt_off")
beq(0,0,"halt_off")
label("fail")
emit_p0(0xff8,0xbad,"fail") # failure rows not expected as a scheduled success event
schedule["off"].pop()
beq(0,0,"fail")
for kind,pos,arg,to in fix:
    dst=labels[to]
    if kind=="abs":
        x,y=au(arg,dst);upd(pos,x);upd(pos+4,y)
    else:
        x,y=arg
        i=dst-pos
        check(-4096<=i<4096 and not i&1,(pos,dst))
        upd(pos,((i&0x1000)<<19)|((i&0x7e0)<<20)|(y<<20)|(x<<15)|
            (int(kind=="bne")<<12)|((i&0x1e)<<7)|((i&0x800)>>4)|0x63)
Path("firmware.bin").write_bytes(mem)
Path("firmware.hex").write_text("".join(f"{int.from_bytes(mem[x:x+4],'little'):08x}\n" for x in range(0,len(mem),4)))
Path("expected.json").write_text(json.dumps({"symbols":labels,"events":schedule,"used_end":pc},sort_keys=True,indent=2)+"\n")
print(f"image used 0x{pc:x}, text pinned; events off/on {len(schedule['off'])}/{len(schedule['on'])}")
