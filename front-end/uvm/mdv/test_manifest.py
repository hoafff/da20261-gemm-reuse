"""Regression: immutable manifest checks on a real three-seed units run."""
from copy import deepcopy
import subprocess
from unittest.mock import patch
from pathlib import Path
import sys
from verify import ROOT, metadata, check_stage, fixtures, check_revision, check_inputs


def reject(callback,*args):
    try:
        callback(*args)
    except RuntimeError:
        return
    raise RuntimeError("accepted tampered manifest")


out=Path(sys.argv[1]).resolve()
data=metadata(out)
record=next(row for row in data["commands"] if row["name"]=="units-73")
check_stage(out,data,record,"units")
missing=deepcopy(record)
del missing["fixtures"]
reject(check_stage,out,data,missing,"units")
extra=deepcopy(record)
extra["fixtures"]["bogus.txt"]="0"*64
reject(check_stage,out,data,extra,"units")
wrong=deepcopy(record)
wrong["fixtures"]["units-73.txt"]="f"*64
reject(check_stage,out,data,wrong,"units")
for index,value in ((2,"+verilator+seed+17"),(3,"+verilator+coverage+file+other.dat"),
                    (4,"+PLAN="+str(out/"units.txt"))):
    bad=deepcopy(record)
    bad["argv"][index]=value
    reject(check_stage,out,data,bad,"units")
duplicate=deepcopy(record)
duplicate["argv"].append("+verilator+seed+73")
reject(check_stage,out,data,duplicate,"units")
reject(fixtures,out,{},{"firmware.elf","image.hex","oracle.txt"})
print("MANIFEST_TEST_PASS good=1 rejected=8")

# Work entirely read-only. Use the real current commit, its parent when
# available, and an unrelated-history response for the ancestry regression.
git=["git","--no-replace-objects","--no-lazy-fetch"]
head=subprocess.check_output([*git,"rev-parse","HEAD"],cwd=ROOT,text=True).strip()
tree=subprocess.check_output([*git,"rev-parse","HEAD^{tree}"],cwd=ROOT,text=True).strip()
check_revision(head)
check_inputs(data)
for oid in ("HEAD",head[:12],"A"*len(head),"0"*len(head),tree,None):
    reject(check_revision,oid)
bad_inputs=deepcopy(data)
bad_inputs["inputs"]["front-end/uvm/mdv/units.sv"]="0"*64
reject(check_inputs,bad_inputs)
parent=subprocess.run([*git,"rev-parse","--verify","--quiet","HEAD^"],
                      cwd=ROOT,capture_output=True,text=True)
if parent.returncode==0:
    check_revision(parent.stdout.strip())
other="1"*len(head)
for rc in (1,128):
    with patch("verify.subprocess.check_output",return_value=head), patch("verify.subprocess.run",side_effect=[
            subprocess.CompletedProcess([],0,stdout="commit"),
            subprocess.CompletedProcess([],rc)]) as calls:
        reject(check_revision,other)
        if calls.call_args.args[0]!=[*git,"merge-base","--is-ancestor",other,head]:
            raise RuntimeError("unexpected ancestry check")
print("REVISION_TEST_PASS current=1 ancestor=%d bad_id=6 bad_input=1 unresolved_lineage=2" %
      (parent.returncode==0))
