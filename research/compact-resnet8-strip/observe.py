from pathlib import Path
from hashlib import sha256
import sys
assert __debug__
src,dst=map(Path,sys.argv[1:])
old=src.read_bytes()
assert sha256(old).hexdigest()=='0a58a54c32bc05f0c2081b8b100c1e793d1cb6c910a141a0c05472944b518690'
assert old.count(b'job_num>0')==1
new=old.replace(b'job_num>0',b'job_num>=4')
assert sha256(new).hexdigest()=='549c3b8b4cd78b18b1a002223143bb2fab60655021233250de2f2aa359890171'
with dst.open('xb') as f:f.write(new)
