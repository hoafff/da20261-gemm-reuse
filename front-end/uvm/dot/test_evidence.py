"""Run with an actual passing controller .dat; corrupt only in memory."""
from pathlib import Path
import sys
from evidence import ctrl_gate

text = Path(sys.argv[1]).read_text()
if ctrl_gate(text) != {"cx_permission":5600,"cx_terminal":512,"properties":7}:
    raise RuntimeError("wrong coverage counts")
rows = text.splitlines()
def rejected(case):
    try:
        ctrl_gate(case)
    except ValueError:
        return
    raise RuntimeError("corrupted coverage passed")
rejected("junk")
rejected(rows[0])
for key in ("cx_terminal.", "cx_permission.", "tb.cp_input"):
    line = next(s for s in rows if key in s)
    rejected(text.replace(line+"\n", "", 1))
    rejected(text.replace(line, line.rsplit(" ",1)[0] + " 0", 1))
    rejected(text + line + "\n")
    rejected(text.replace(key, "invented_bin.", 1))
line=next(row for row in rows if "cx_terminal." in row)
rejected(text.replace(line,line.rsplit(" ",1)[0]+" 2",1))
print("EVIDENCE_TEST_PASS good=1 rejected=15")

from verify import strict_negative as expected_failure
log=Path(sys.argv[2]).read_text()
expected_failure(log,0,"[APB_COMPARE]")
for rc, corrupted in [(-11,log),(139,log),(0,log.split("--- UVM Report")[0]),
                      (0,log.replace("[APB_COMPARE]","[OTHER]")),
                      (0,log.replace("Verilog $finish","")),
                      (0,log.replace("INJECT ","")),
                      (0,"WARM_PASS case=1\n"+log)]:
    try:
        expected_failure(corrupted,rc,"[APB_COMPARE]")
    except ValueError:
        continue
    raise RuntimeError("false-positive negative control")
print("NEGATIVE_TEST_PASS good=1 rejected=7")
