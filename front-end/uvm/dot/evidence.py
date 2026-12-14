"""Exact user-coverage gates for Verilator's SystemC::Coverage-3 format."""
import re
from itertools import product


def hits(text):
    lines = text.splitlines()
    if lines[:1] != ["# SystemC::Coverage-3"]:
        raise ValueError("coverage header")
    records = {}
    for line in lines[1:]:
        match = re.fullmatch(r"C '(.+)' ([0-9]+)", line)
        if not match:
            raise ValueError("bad coverage record")
        parts = match[1].split("\x01")
        if parts[0] or any(entry.count("\x02") != 1 for entry in parts[1:]):
            raise ValueError("bad coverage attributes")
        fields = dict(entry.split("\x02") for entry in parts[1:])
        if len(fields) != len(parts) - 1 or not fields.get("h") or not fields.get("t"):
            raise ValueError("missing or duplicate coverage field")
        name = (fields["t"], fields["h"])
        if name in records:
            raise ValueError("duplicate coverage name " + str(name))
        records[name] = int(match[2])
    return records


def ctrl_gate(text):
    actual = hits(text)
    result = {}
    for group, cross, labels, limits in [
        ("permissions", "cx_permission", ("states","offset","rw","strobes"), (7,25,2,16)),
        ("interrupts", "cx_terminal", ("event_kind","enables","clears","strb"), (2,4,4,16)),
    ]:
        prefix = "ctrl_pkg::ctrl_predictor::" + group + "." + cross + "."
        expected = {prefix + "<" + ",".join(f"{label}[{ix}]" for label, ix in zip(labels, indices))
                    + ">" for indices in product(*(range(size) for size in limits))}
        present = {name for (kind,name), count in actual.items()
                   if kind == "covergroup" and name.startswith(prefix) and count > 0}
        if present != expected:
            raise ValueError(f"{cross} differences: {sorted(present ^ expected)[:3]}")
        if cross=="cx_terminal" and any(actual["covergroup",name]!=1 for name in expected):
            raise ValueError("duplicate IRQ cross hit")
        result[cross] = len(present)
    points = ("done_clear","error_clear","cmd_hold","drain","agu","orphan","input")
    if any(actual.get(("user", "tb.cp_" + cp), 0) < 1 for cp in points):
        raise ValueError("missing or inactive controller property")
    result["properties"] = len(points)
    return result


def soc_gate(text, fault):
    actual = hits(text)
    points = ("response_error",) if fault else ("stall_read","stall_write","overlap","tail","int_taken","complete","input_hold","output_hold","contention")
    for cp in points:
        if actual.get(("user", "dot_tb.cp_" + cp), 0) < 1:
            raise ValueError("missing or inactive integrated property: " + cp)
    return {cp: actual[("user","dot_tb.cp_" + cp)] for cp in points}


def expected_failure(log, rc, marker):
    if rc!=0 or "Verilog $finish" not in log or log.count("--- UVM Report Summary ---")!=1:
        raise ValueError("abnormal simulator termination")
    if re.findall(r"^UVM_ERROR\s*:\s*(\d+)\s*$",log,re.M)!=["0"] or \
       re.findall(r"^UVM_FATAL\s*:\s*(\d+)\s*$",log,re.M)!=["1"]:
        raise ValueError("unexpected UVM summary")
    failures=[line for line in log.splitlines()
              if re.match(r"^(?:UVM_(?:FATAL|ERROR)\s+(?![\s:])|%Error|%Fatal)",line)]
    if len(failures)!=1 or not failures[0].startswith("UVM_FATAL ") or marker not in failures[0] or \
       log.count("INJECT ")!=1 or log.index("INJECT ")>log.index(failures[0]) or \
       any(key in log for key in ("CTRL_PASS ", "INTEGRATED_PASS ", "FAULT_PASS ", "UNITS_PASS ")):
        raise ValueError(f"not the expected first and only failure {marker}: {failures[:2]}")
