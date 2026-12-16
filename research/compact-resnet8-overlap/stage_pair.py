#!/usr/bin/env python3
"""Verify published inputs; stage one-byte D0 top difference and a common passive TB."""
from hashlib import sha256
from pathlib import Path
import json
import sys
if not __debug__:
    raise SystemExit("Assertions required")
H=lambda b:sha256(b).hexdigest()
rc1, raw, original_tb, ram_image, out = map(Path,sys.argv[1:])
raw=raw.resolve()
profile=json.loads((raw/'profile.json').read_text())
assert profile['compact_config']==dict(A_ONLY=1,DMA_E1=1,RETAIN_A=1,SAMEGROUP_AB=1,TK=64,accumulator_bits=32)
assert profile['treatment_core_sha256']=='af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f'
assert H((raw/'r4_core.sv').read_bytes())==profile['treatment_core_sha256']
assert len(profile['inputs_sha256'])==76
for n,sha in profile['inputs_sha256'].items():
    path=(rc1/n).resolve()
    assert path.is_relative_to(rc1.resolve()) and H(path.read_bytes())==sha, n
d1=(raw/'r4_soc_history_overlap.sv').read_bytes()
assert H(d1)=='9ea6150e0cb0603c3f651208b1d39e5dfeb9b5799c8bae301b3f6d0ac9435a1d'
assert d1.count(b'.SAMEGROUP_AB(1)')==1
d0=d1.replace(b'.SAMEGROUP_AB(1)',b'.SAMEGROUP_AB(0)')
assert H(d0)=='b9d023405e385ba9fb0baf0e5315ce3e9e37f151dec103143e70ea402639be18'
assert len(d0)==len(d1) and sum(a!=b for a,b in zip(d0,d1))==1
lst=(raw/'compact-history-overlap.f').read_text()
top=str(raw/'r4_soc_history_overlap.sv')
assert lst.splitlines().count(top)==1 and lst.splitlines().count(str(raw/'r4_core.sv'))==1
map_old=(original_tb.read_bytes())
assert H(map_old)=='60c6e31ad0b8c0aff4e4e82b2742641ca5ab0b27622bf03bbacd9902e106caf6'
tb=map_old.decode().rstrip()
assert tb.endswith('endmodule')
observer=Path(__file__).with_name('monitor.svh').read_text()
output_tb=(tb[:-len('endmodule')]+observer+'endmodule\n').encode()
assert H(output_tb)=='0a58a54c32bc05f0c2081b8b100c1e793d1cb6c910a141a0c05472944b518690'
ram=ram_image.read_bytes()
assert H(ram)=='f786f4823a8bcd59145272dd1b41b4f9a1ac7bb3edfe8dd79d150e27f24c0178'
packed=b''.join(int(v,16).to_bytes(4,'little') for v in ram.splitlines())
assert len(packed)==16384 and packed[0xf8c:0xf90]==bytes(4)
assert H(packed)=='40558762f56e0dbf7bdbc2192a8b6d5707b551be2ea5e21f25ea822848ee015d'
assert H(packed[:1884])=='f062f1b7e1bbea072144e3d16824bb262ab62c0d6e03ba75932fa579fcbd1753'
out=out.resolve()
assert not out.is_relative_to(rc1.resolve())
out.mkdir()
for arm, data in [('D0',d0),('D1',d1)]:
    dest=out/arm
    dest.mkdir()
    path=dest/'r4_soc_history_overlap.sv'
    path.write_bytes(data)
    (dest/'compact.f').write_text(lst.replace(top,str(path)))
(out/'tb_observed.sv').write_bytes(output_tb)
(out/'chelsea.hex').write_bytes(ram)

