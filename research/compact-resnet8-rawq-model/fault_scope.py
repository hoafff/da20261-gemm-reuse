"""Small model-only protocol witness. Not a check of future Q-sidecar RTL."""
from contextlib import redirect_stdout
from pathlib import Path
from hashlib import sha256
from io import StringIO
import runpy
assert __debug__
p=Path(__file__).resolve().with_name('model_portable_v1.py')
with redirect_stdout(StringIO()):
 g=runpy.run_path(str(p))
q=('Q',0,0,0x3800,0x1234)
x=g['Port']()
old,chosen,accepted,cpu=x.step(0,q,fatal=True)
assert old is None and chosen==accepted==q and x.halt
old,chosen,accepted,cpu=x.step(1,q)
assert old[1]==q and chosen is None and accepted is None and x.debt is None
print('Unrelated current-edge FATAL: pre-edge offer can enter debt, drains once; registered stop forbids the following offer.')
x=g['Port']()
old,chosen,accepted,cpu=x.step(0,q,ready=False,fatal=True)
assert chosen==q and accepted is None and x.held==q and x.halt
old,chosen,accepted,cpu=x.step(1,('Q',0,1,0x3804,0xffff),ready=False)
assert chosen is None and accepted is None and x.held==q
assert x.step(2,None)[2]==q and x.step(3,None)[0][1]==q
print('Held offer immutably drains even after registered stop: no claim of online rollback.')
x=g['Port']()
assert x.step(0,q)[2]==q
old,chosen,accepted,cpu=x.step(1,('P',0,0,0x3400,0),err=True)
assert old[1]==q and chosen is None and accepted is None and x.halt
print('Matched response ERROR: no E1 replacement on that edge.')
