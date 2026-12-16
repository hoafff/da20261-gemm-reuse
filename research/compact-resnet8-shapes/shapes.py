from pathlib import Path as P
import hashlib
s=P("tile.c").read_text()
assert hashlib.sha256(s.encode()).hexdigest()=="517dbada6b6d73fcea171ce7d0542f5a0b02cc87a64302514af24dc9a35f0dca"
assert s.count("i<16;")==2 and s.count("i<256;")==2 and s.count("desc={16,16,28,")==1
for m in (2,8):
 p=P(f"M{m}");p.mkdir(exist_ok=False)
 x=s.replace("i<16;",f"i<{m};").replace("i<256;",f"i<{16*m};").replace("desc={16,16,28,",f"desc={{{m},16,28,")
 (p/"tile.c").write_text(x)
