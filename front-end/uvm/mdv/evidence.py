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
        if actual.get(("user", "mdv_tb.cp_" + cp), 0) < 1:
            raise ValueError("missing or inactive integrated property: " + cp)
    return {cp: actual[("user","mdv_tb.cp_" + cp)] for cp in points}


# Each deliberate fault has a unique injector, checker site and transaction.
# Verilator reports the macro's closing line; site numbers follow this source
# revision. Historical results are verified with their archived checker.
NEGATIVE_SITES = {
    "APB_COMPARE": ("masked_done", "ctrl/predictor.svh", 132,
                    r"st=3 addr=040 wr=0 strb=0 err=0/0 data=00000000/00000001"),
    "ISSUER_RESERVATION": ("false_reservation", "mdv/units.sv", 247,
                           r"wrong replacement reservation"),
    "UNIT_COMMIT": ("sum_bit", "mdv/units.sv", 97,
                    r"job=0 c=0 tag=0000/0000 sum=[0-9a-f]+/[0-9a-f]+"),
    "CORE_VALUE": ("core_value", "mdv/core.svh", 23,
                   r"job=1 C\[0\] got=7fc0ffee expected=[0-9a-f]{8}"),
    "CORE_QUOTA": ("early_quota", "mdv/core.svh", 27, r"job=1 input=1 quota=1/0"),
    "CORE_DONE_TIMING": ("lost_done", "mdv/core.svh", 7, r"job=1 expected done=1"),
    "DMA_ORDER": ("dma_order", "mdv/dma.svh", 24, r"job=1 write=0 address=00003404"),
    "SOC_READBACK": ("cpu_readback", "mdv/soc.svh", 4,
                     r"job=1 rd=7fc0ffee expected=[0-9a-f]{8}"),
    "DMA_READ_ORDER": ("swapped_region", "mdv/dma.svh", 31,
                       r"job=1 read=126 address=00001000 expected=00002000"),
    "DMA_ACK": ("premature_ack64", "mdv/dma.svh", 9,
                r"job=1 write=64 incorrect panel boundary"),
    "DMA_WRITE_DATA": ("corrupt_data64", "mdv/dma.svh", 26, r"job=1 write=64"),
    "IRQ_PENDING": ("ack_wins", "mdv/irq/timing.sv", 50, r"cycle=\d+ actual=0 expected=1"),
    "EARLY_COMPLETE": ("premature_completion", "mdv/recovery/recovery.sv", 86,
                       r"completion before final physical acceptance"),
    "WARM_STALE": ("stale_replay", "mdv/recovery/recovery.sv", 105,
                   r"epoch=1 index=0 addr=00003020 data=[0-9a-f]{8}"),
    "WARM_OWNER": ("stale_response", "mdv/recovery/recovery.sv", 91,
                   r"orphan, stale or misrouted response"),
}


def check_negative_site(log, failure, marker):
    case = NEGATIVE_SITES.get(marker[1:-1])
    if not case:
        raise ValueError(f"unregistered negative control {marker}")
    injector, filename, line, detail = case
    # Accept absolute and relative Verilator paths but require the exact
    # project suffix. Do not accept the same report ID at another location.
    site = re.escape(f"uvm/{filename}({line})")
    expected = rf"UVM_FATAL (?:.*/)?{site} @ \d+: \S+ {re.escape(marker)} {detail}"
    if (re.findall(r"^INJECT (.*)$", log, re.M) != [injector] or
            re.fullmatch(expected, failure) is None):
        raise ValueError(f"wrong injector, assertion site or transaction for {marker}")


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
       any(key in log for key in ("CTRL_PASS ", "INTEGRATED_PASS ", "FAULT_PASS ", "UNITS_PASS ",
                                     "WARM_PASS ", "SHARD_PASS ", "IRQ_EDGE_PASS ")):
        raise ValueError(f"not the expected first and only failure {marker}: {failures[:2]}")
    check_negative_site(log, failures[0], marker)
