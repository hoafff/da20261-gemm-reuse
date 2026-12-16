#!/usr/bin/env python3
"""Build candidate Chelsea RAM images by changing only pinned text and 0xA5 padding."""
import hashlib, struct, sys
from pathlib import Path
if not __debug__:
    raise SystemExit("Run Python with assertions")
old_bin, new_bin, old_dir, new_dir = map(Path, sys.argv[1:])
old, new = old_bin.read_bytes(), new_bin.read_bytes()
pins = (
    "f062f1b7e1bbea072144e3d16824bb262ab62c0d6e03ba75932fa579fcbd1753",
    "76eef444e7f7cf567fd516cc2cb007e62d852dfea01fdec3c82cc387725b042a",
)
def h(data):
    return hashlib.sha256(data).hexdigest()
assert (h(old), h(new)) == pins and len(new)<len(old)<0xf80
samples = {}
input_shas = {
    "cpu": "60f7b4555751be54750acba715f8dc7db55b3ca74f2feca2699fe363bc953aa5",
    "gemm": "40558762f56e0dbf7bdbc2192a8b6d5707b551be2ea5e21f25ea822848ee015d",
}
output_shas = {
    "cpu": "96050be8526ad181c3df5931e1b703779a56105984d0f22ae51fd80ce5290c37",
    "gemm": "9fa9570179f49aad1931790a951db46ac4bcc37b4a088c227dfc73c8b331e103",
}
for arm, expected in input_shas.items():
    name = f"chelsea-{arm}.hex"
    src = (old_dir/name).read_text().splitlines()
    assert len(src)==4096 and all(len(word)==8 for word in src)
    data = struct.pack("<4096I",*(int(word,16) for word in src))
    assert h(data)==expected and data[:len(old)]==old
    assert struct.unpack_from("<I",data,0xf8c)[0]==(arm=="cpu")
    modified = new+b"\xa5"*(len(old)-len(new))+data[len(old):]
    assert len(modified)==16384 and h(modified)==output_shas[arm]
    samples[arm] = modified
cpu, gemm = samples["cpu"], samples["gemm"]
assert [i for i, (a,b) in enumerate(zip(cpu,gemm)) if a!=b]==[0xf8c]
for arm, sample in samples.items():
    with (new_dir/f"chelsea-{arm}.hex").open("x") as output:
        output.writelines(f"{v:08x}\n" for v in struct.unpack("<4096I",sample))

