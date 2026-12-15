"""Run the independent boundary probe. Inputs: candidate repo root and staging dir.
Requires Icarus Verilog / vvp on PATH. Does not build full firmware or the CPU."""
from pathlib import Path
from hashlib import sha256
import sys
import subprocess as sp
import struct
import tempfile
import zlib

here = Path(__file__).resolve().parent
src = Path(sys.argv[1]).resolve()
staged = Path(sys.argv[2]).resolve()
verilog = src / 'vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v'
raw = verilog.read_bytes()
if sha256(raw).hexdigest() != '2712357fbc3d1ee3343c4bcb7d630de92ca87d869fb5d50d1d3cea967f288208':
    raise RuntimeError('unexpected macro model')
# Icarus cannot resolve a declaration after the display references.
# Move only the declaration line before the first such reference.
decl = b'reg [DATA_WIDTH-1:0]    mem [0:RAM_DEPTH-1];\n'
ref = b'  // All inputs are registers'
if raw.count(decl)!=1 or ref not in raw:
    raise RuntimeError('unexpected OpenRAM source')
fixed = raw.replace(decl,b'').replace(ref,decl + ref,1)
fe = src / 'front-end'
files = [here / 'boundary.sv', fe / 'standalone/rtl/r4_standalone.sv',
         fe / 'standalone/rtl/r4_serial_boot.sv', staged / 'r4_boot_fabric.sv',
         fe / 'rtl/sky130/r4_system_sram.sv']
data = b''.join(struct.pack('<I', (0x9e3779b9*k & 0xffffffff)^0x59af0861) for k in range(4096))
crc = zlib.crc32(data)
print('OpenRAM declaration-only relocation',sha256(fixed).hexdigest())
print('sample CRC32', f'{crc:08x}')
for fn in files:
    print(sha256(fn.read_bytes()).hexdigest(),fn.name)
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp)/'ram.v').write_bytes(fixed)
    sp.run(['iverilog','-g2012','-DR4_MACRO_SIM','-s','boundary','-o','sim',*files,'ram.v'],cwd=tmp,check=True)
    for mode in [0,1,2,3,4,5]:
        run=sp.run(['vvp','sim',f'+MODE={mode}',f'+CRC={crc:08x}'], text=True, stdout=sp.PIPE, cwd=tmp, timeout=120)
        print(run.stdout,end='',flush=True)
        if run.returncode or f'BOUNDARY_PASS mode={mode} ' not in run.stdout or 'WARNING:' in run.stdout:
            raise RuntimeError(f'invalid probe {mode}')
        if mode==1 and 'ABORT_TX_PASS' not in run.stdout:
            raise RuntimeError('missing TX recovery')
print('All six Icarus wrapper/loader/fabric/8×OpenRAM checks passed; not a CPU/GEMM run.')
