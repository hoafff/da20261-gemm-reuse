"""Strictly make a new firmware file via selected .text overlays; no execution."""
from pathlib import Path
import hashlib,json,re,struct,sys

A=Path(sys.argv[1]); W=Path(".")
def sha(b):return hashlib.sha256(b).hexdigest()
old_elf=(A/"firmware.elf").read_bytes(); old_bin=(A/"firmware.bin").read_bytes()
assert sha(old_elf)=="0c28ecd48d713c1b9ea827db5a111c03fc4ab636596f7d915cee3647c2633a39"
assert sha(old_bin)=="7559ebaba1951793a44b3deead36de9588e8a7675bb474f9598d310bbdad8528"
assert old_elf[:6]==b"\x7fELF\x01\x01" and struct.unpack_from("<H",old_elf,18)[0]==243
entry,phoff,shoff=struct.unpack_from("<III",old_elf,24)
assert entry==0
attrs=struct.unpack_from("<HHHHHH",old_elf,40)
_,_,_,step,nsec,strings=attrs
def section(i):return struct.unpack_from("<10I",old_elf,shoff+i*step)
st=section(strings);string=old_elf[st[4]:st[4]+st[5]]
sections={}
for i in range(nsec):
    s=section(i);sections[string[s[0]:].split(b"\0",1)[0].decode()]=s
_,_,flags,va,off,size,*_=sections[".text"]
assert (va,off,size)==(0,0x1000,0xa40) and flags&4
assert old_elf[off:off+size]==old_bin[:size]
assert old_bin[0xa5c:0xa78]==struct.pack("<7I",16,16,28,0x1c00,0x2800,0x2000,8192)
def symbols(p):return {m[2]:int(m[1],16) for m in (re.fullmatch(r"([0-9a-f]+) \S (\S+)",x) for x in p.read_text().splitlines()) if m}
a=symbols(A/"firmware.nm")
assert (a["im2col8"],a["cpu8"],a["quantize8"],a["consume8"],a["main.desc"],a["__bss_end"])==(0x6a2,0x6fc,0x7a4,0x9c0,0xa40,0xac8)
assert tuple(a["strip_"+m] for m in ("begin","pack","compute","post","consume","commit","end"))==(0x580,0x5dc,0x5fc,0x62e,0x64c,0x666,0x680)
b=symbols(W/"overlay.nm")
assert (b["b_submit"],b["b_trap_entry"],b["b_skip_quant"])==(0x6fc,0x79c,0x7a4)
blob=(W/"overlay.bin").read_bytes()
assert 0<len(blob)<=708 and blob[0x7a4-0x6fc:0x7a6-0x6fc]==b"\x82\x80"
assert 0x6fc+len(blob)<=0x9c0
integer=lambda pc,n: int.from_bytes(old_bin[pc:pc+n],"little")
assert integer(0x604,2)==0x4581 and integer(0x606,4)==0x00000097 and integer(0x60a,4)==0xc86080e7
assert integer(0x09c,4)==0x00000097 and integer(0x0a0,4)==0x084080e7
assert integer(0x654,4)==0x00000097 and integer(0x658,4)==0x36c080e7
assert integer(0x63c,4)==0x16c080e7 and integer(0x680,2)==0x0001
def jalr(auipc,target):
    d=target-auipc
    assert -2048<=d<2048,(auipc,target,d)
    return ((d&0xfff)<<20)|(1<<15)|(1<<7)|0x67
def le(n,size): return n.to_bytes(size,"little")
cmv=0x8002|(11<<7)|(19<<2)
call=jalr(0x606,b["b_submit"]); trap=jalr(0x09c,b["b_trap_entry"])
assert (cmv,call,trap)==(0x85ce,0x0f6080e7,0x700080e7)
updates={0x0a0:le(trap,4),0x604:le(cmv,2),0x60a:le(call,4),0x6fc:blob}
out=bytearray(old_bin);elf=bytearray(old_elf)
for pc,data in updates.items():
    assert pc+len(data)<=size
    out[pc:pc+len(data)]=data
    elf[off+pc:off+pc+len(data)]=data
getchanged=lambda x,y:{i for i,(a,b) in enumerate(zip(x,y,strict=True)) if a!=b}
changed=getchanged(old_bin,out)
assert changed <= {i for pc,data in updates.items() for i in range(pc,pc+len(data))}
assert getchanged(old_elf,elf)=={i+off for i in changed}
assert out[0x9c0:]==old_bin[0x9c0:]
assert out[0x62e:0x6fc]==old_bin[0x62e:0x6fc]
assert out[0x604+2:0x60a]==old_bin[0x604+2:0x60a]
for pc,data in updates.items():
    assert elf[off+pc:off+pc+len(data)]==out[pc:pc+len(data)]
(W/"B.bin").write_bytes(out); (W/"B.elf").write_bytes(elf)
result={"A_BIN_sha":sha(old_bin),"A_ELF_sha":sha(old_elf),"B_BIN_sha":sha(out),"B_ELF_sha":sha(elf),
        "overlay_payload_bytes":len(blob),"overlay_limit":708,"overlay_range":[0x6fc,0x6fc+len(blob)],
        "common_unchanged":[[0x62e,0x6fc],[0x9c0,len(out)]],"data_start":0xa40,
        "patched_call_sites":{"0x0a0":{"word":f"{trap:08x}","target":b["b_trap_entry"],"return_pc":0x0a4},
                              "0x604":{"halfword":f"{cmv:04x}","move":"a1,s3"},
                              "0x60a":{"word":f"{call:08x}","target":0x6fc,"return_pc":0x60e},
                              "0x7a4":{"halfword":"8082","return_pc":"0x640"}},
        "changed_byte_count":len(changed),"scope":"Static compile and byte audit; no boot, RTL or cycle result"}
(W/"fit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
