#!/usr/bin/env python3
"""Build the only preregistered history-bit variant from exact original C."""
from pathlib import Path
import hashlib,re,sys,difflib
OLD_SHA='295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897'
old,out=map(Path,sys.argv[1:3])
raw=old.read_bytes()
assert hashlib.sha256(raw).hexdigest()==OLD_SHA
a=raw.decode()
b=a
def edit(s,t):
    global b
    assert b.count(s)==1, s
    b=b.replace(s,t)
edit('    logic a_started; // one explicit scheduler bit; no new operand payload\n'
     '    wire ab_group = AB_OVERLAP && state==LOAD_B;',
     '    logic ab_group_q; // one explicit scheduler bit; no new operand payload\n'
     '    wire ab_group = AB_OVERLAP && state==LOAD_B;\n'
     '    wire a_started = ab_group && ab_group_q;\n'
     '    always_ff @(posedge clk or negedge rst_n) begin\n'
     '        if(!rst_n) ab_group_q<=0;\n'
     '        else ab_group_q<=ab_group;\n'
     '    end')
edit("            slab_valid<=0; a_started<=0; slab_tag<='0;", "            slab_valid<=0; slab_tag<='0;")
edit('c_owned<=0; slab_valid<=0; a_started<=0; response_valid<=0;', 'c_owned<=0; slab_valid<=0; response_valid<=0;')
edit('            if(!ab_group || ab_join) a_started<=0;\n','')
edit('                a_started<=1;\n','')
assert len(re.findall(r'a_started\s*<=',a))==4 and not re.findall(r'a_started\s*<=',b)
assert a.count('slab_valid<=')==b.count('slab_valid<=')==5
with out.open('x') as f:f.write(b)
print(''.join(difflib.unified_diff(a.splitlines(keepends=True),b.splitlines(keepends=True),fromfile='C/r4_core.sv',tofile='D/r4_core.sv')),end='')
