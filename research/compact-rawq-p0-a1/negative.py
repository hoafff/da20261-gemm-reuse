"""Sensitivity of the offline oracle only; no DUT mutations or simulations."""
from pathlib import Path
import os
import subprocess
import tempfile

base = Path("run-macro.log").read_text().splitlines(keepends=True)
changes = [
    ("fresh_debt_stale_B", "R_NEW_A", "dr=09ee78c1", "dr=1020fdb7"),
    ("held_unaccepted_C_escapes", "H_OLD", "P=1010", "P=1111"),
    ("accepted_C_reverts", "W_C1_RET", "cr=906bd42d", "cr=19d2e4f3"),
    ("pre_cut_memory_decl_wrong_commit_edge", "W_MEM early", "word=19d2e4f3", "word=906bd42d"),
    ("false_logical_ack_post_reset", "W_C1_RET", "I=00000000000", "I=00000100000"),
    ("guard_response_wrong_owner", "G_ERR", "faul=00001004", "faul=00001800"),
    ("err_replacement_allowed", "G_ERR", "D=00011", "D=11011"),
]
with tempfile.TemporaryDirectory(prefix="a1-literal-mutants-", dir="tmp") as folder:
    for idx, (name, label, a, b) in enumerate(changes):
        target = [i for i,line in enumerate(base) if label in line and a in line]
        assert len(target)==1,(name,target)
        n=target[0]
        trace=base.copy()
        trace[n]=trace[n].replace(a,b,1)
        path=Path(folder)/f"{idx}.txt"
        path.write_text("".join(trace))
        r=subprocess.run(["python3","-B","check.py","macro",str(path)],capture_output=True,text=True)
        assert r.returncode==1 and "AssertionError" in r.stderr,(name,r.returncode,r.stderr)
        print(f"{name}: rejected line {n+1}")
