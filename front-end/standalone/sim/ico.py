"""Icarus adapter for temporary copies only. No edits to release sources."""
from pathlib import Path
import sys
o = Path(sys.argv[1]).resolve()
fe = Path(__file__).resolve().parents[2]
o.mkdir(parents=True,exist_ok=True)
mem = (fe.parent/'vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v').read_text()
decl = 'reg [DATA_WIDTH-1:0]    mem [0:RAM_DEPTH-1];'
assert mem.count(decl)==1
(o/'openram.v').write_text(mem.replace(decl,'').replace('// All inputs are registers',decl+'\n// All inputs are registers',1))
core = (fe/'rtl/compact/r4_core.sv').read_text()
assert core.count('    state_t state;')==1
(o/'core.sv').write_text(core.replace('    state_t state;', '    logic [3:0] state;'))
rf = (fe/'rtl/mcu/core/register_file.v').read_text()
a = rf.index('    integer i;')
b = rf.index('    // =====', a)
assert 'initial begin' in rf[a:b] and 'always' not in rf[a:b]
(o/'regfile.v').write_text(rf[:a] + '    // No initialization of GPR payloads.\n'+rf[b:])
listing = (fe/'rtl/compact.f').read_text().replace('rtl/compact/r4_core.sv',str(o/'core.sv')).replace(
    'rtl/mcu/core/register_file.v',str(o/'regfile.v'))
(o/'temp.f').write_text(listing)
