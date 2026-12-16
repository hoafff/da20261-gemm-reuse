"""Byte-identical application of tracked standalone/review/probe.py source adapter."""
import hashlib
import pathlib
raw_path = pathlib.Path("src/openram.v")
raw = raw_path.read_bytes()
def sha(b):
    return hashlib.sha256(b).hexdigest()
assert sha(raw)=="2712357fbc3d1ee3343c4bcb7d630de92ca87d869fb5d50d1d3cea967f288208"
decl = b'reg [DATA_WIDTH-1:0]    mem [0:RAM_DEPTH-1];\n'
ref = b'  // All inputs are registers'
assert raw.count(decl)==1 and ref in raw
fixed = raw.replace(decl,b'').replace(ref,decl+ref,1)
original_at = raw.index(decl)
assert fixed.count(decl)==1 and fixed.index(decl)<fixed.index(b"mem[addr0_reg]")
removed = fixed.replace(decl,b'',1)
assert removed[:original_at]+decl+removed[original_at:]==raw
pathlib.Path("openram_icarus_decl.v").write_bytes(fixed)
print(sha(raw),sha(fixed))
