"""Independent replay: scripted obligations, byte semantics, rising-edge response pairing."""
import collections
import json
import pathlib
import sys

kind, log_name = sys.argv[1:]
assert kind in ("logical", "macro")
log = pathlib.Path(log_name).read_text().splitlines()
# Contract vectors are intentionally repeated numerically here, not read from RTL.
fixtures = [
    ("A0", 0x1000, 0xae091ac3), ("A1", 0x1004, 0x7654fedc),
    ("B0", 0x1800, 0x1020fdb7), ("B1", 0x1804, 0x09ee78c1),
    ("C0", 0x2000, 0x55aabb99), ("C1", 0x2004, 0x19d2e4f3),
    ("H", 0x0040, 0x8c7e5a1b), ("F", 0x0840, 0x211cba43),
]
cp = {}
dp = {}
driven_d = {}
phase = []

def block(prefix, count):
    phase.extend([prefix] * count)

def reset(prefix):
    block(prefix + "_RESET", 4)
    block(prefix + "_SYNC", 2)

def cpu(label, addr, data=None, mask=0):
    block(label + "_REQ", 1)
    block(label + "_RET", 1)
    cp[label + "_REQ"] = (addr, data, mask)

def dma(label, addr, panel, data=None, *, reader_b=0, physical=True, grant=True):
    op = (addr, data, panel, physical, grant)
    driven_d[label] = (int(data is not None), addr, data, reader_b)
    dp[label] = op

reset("BOOT")
for name, addr, data in fixtures:
    cpu("SEED_" + name, addr, data, 15)
cpu("MASK_F", 0x0840, 0xc1c2c3c4, 5)
reset("ARM")
block("H_OLD", 1)
cp["H_OLD"] = (0x0040, None, 0)
dma("H_OLD", 0x2000, 2, 0xd53af6b7, grant=False)
reset("H")
cpu("H_C0", 0x2000)
block("R_OLD", 1)
dma("R_OLD", 0x1800, 3, reader_b=1)
reset("R")
for s in ("R_NEW_B", "R_NEW_A", "R_NEW_DONE"):
    block(s, 1)
dma("R_NEW_B", 0x1804, 0, reader_b=1)
dma("R_NEW_A", 0x1000, 1)
block("W_OLD", 1)
dma("W_OLD", 0x2004, 1, 0x906bd42d)
reset("W")
cpu("W_C1", 0x2004)
for s in ("G_REQ", "G_ERR", "G_POST_ERR_IDLE"):
    block(s, 1)
cp["G_REQ"] = (0x0040, None, 0)
dma("G_REQ", 0x1004, 2, physical=False)
driven_d["G_ERR"] = (0, 0x1800, None, 1)
for name, addr, _ in fixtures:
    cpu("AUDIT_" + name, addr)
block("DONE", 1)
assert len(phase) == 78
cancel_expected = {
    "H_RESET": (("H_OLD", 0x0040), None),
    "R_RESET": (None, ("R_OLD", 0x1800)),
    "W_RESET": (None, ("W_OLD", 0x2004)),
}

def bits(*vals):
    return "".join(str(int(v)) for v in vals)

def num(cols, key):
    return int(cols[key], 16)

def apply_write(memory, addr, data, mask):
    for i in range(4):
        if mask & 1 << i:
            memory[addr + i] = (data >> (8 * i)) & 0xff

def value(memory, addr):
    return int.from_bytes(bytes(memory[addr+i] for i in range(4)), "little")

cycles = [r.split() for r in log if r.startswith("T ")]
assert len(cycles) == len(phase), len(cycles)
memory = {}
c_pending = d_pending = f_pending = None
report = collections.Counter()
keys = {}
saved_ticks = {}
t0 = {}
turn_dma = False
for seq, (row, p) in enumerate(zip(cycles, phase), 1):
    _, index, time, tag, *tail = row
    assert int(index) == seq and int(time) == 12*seq-6 and tag == p, (seq, row, p)
    ptime = int(time)
    t0.setdefault(p, ptime)
    saved_ticks.setdefault(p, seq)
    try:
        z = dict(x.split("=") for x in tail)
        assert len(z) == 30, len(z)
        keys[p] = z
        reset_low = p.endswith("_RESET") or p.endswith("_SYNC")
        assert z["rst"] == bits(not reset_low)
        assert z["sys"] == bits(not p.endswith("_RESET"))
        lk = p in {"H_OLD", "R_OLD", "R_NEW_B", "R_NEW_A", "R_NEW_DONE", "W_OLD", "G_ERR"}
        assert z["lock"] == bits(lk)
        if p.endswith("_RESET"):
            c_abort,d_abort = cancel_expected.get(p, (None,None)) if ptime == t0[p] else (None,None)
            assert c_abort == (c_pending[:2] if c_pending else None)
            assert d_abort == (d_pending[:2] if d_pending else None)
            assert f_pending is None
            turn_dma = False
            report["cpu_aborted"] += (c_abort is not None)
            report["dma_aborted"] += (d_abort is not None)
            c_pending = d_pending = f_pending = None

        # Sample old owners first, then apply current accepted physical events.
        c_data = c_pending[2] if c_pending else 0
        d_data = d_pending[2] if d_pending else 0
        d_err = d_pending is not None and not d_pending[4]
        d_wr = d_pending is not None and d_pending[3]
        assert num(z, "cr") == c_data and num(z, "dr") == d_data
        assert num(z, "fr") == (f_pending if f_pending is not None else 0)

        c_now = cp.get(p)
        d_now=dp.get(p)
        d_grant=d_now is not None and d_now[4]
        old_c=c_pending is not None
        old_d=d_pending is not None
        f_request=p=="G_REQ"
        fetch_ready=not reset_low
        if p in ("H_OLD",):
            assert z["D"][1] == "0" # CPU wins; imminent grant is not an accept.
        if reset_low or d_err:
            assert z["D"][1] == "0"
        if d_grant:
            assert z["D"][1] == "1"
        c_wr=c_now is not None and c_now[1] is not None
        d_offered_write=d_now is not None and d_now[1] is not None
        dma_wants = d_now is not None and d_now[3]
        c_ready=not reset_low and not old_c and not (dma_wants and turn_dma)
        assert z["C"] == bits(c_now is not None,c_ready,c_wr,old_c,0)
        assert z["D"][0] == bits(d_now is not None) and z["D"][2:] == bits(d_offered_write,old_d,d_err)
        assert z["F"] == bits(f_request,fetch_ready,f_pending is not None,0)
        assert z["ff"] == bits(f_request,0)
        assert z["I"] == bits(
            d_now is not None and not d_offered_write,
            d_offered_write,0,old_d,old_d and not d_wr and not d_err,
            old_d and d_wr and not d_err,d_err,d_err and d_wr,0,0,0)
        assert num(z, "faul") == (d_pending[1] if d_err else 0)

        drv = driven_d.get(p)
        if drv is None:
            assert z["W"] == "000" and num(z,"ra") == num(z,"wa") == num(z,"wad") == 0
        else:
            wr, addr, data, ib = drv
            assert z["W"] == bits(not wr,wr,ib)
            assert num(z,"wa" if wr else "ra") == addr
            if wr:
                assert num(z, "wad") == data
        diag = d_pending if old_d else d_now
        if diag is None:
            assert z["diag"] == "000" and num(z,"dia") == 0 and num(z,"dip") == num(z,"dic") == 255
        else:
            op_write = bool(d_pending[3]) if old_d else d_offered_write
            panel = d_pending[5] if old_d else d_now[2]
            assert z["diag"] == bits(1,op_write,old_d) and num(z,"dia") == diag[1 if old_d else 0]
            assert num(z,"dip") == panel and num(z,"dic") == (255 if op_write else 0)

        if old_c:
            report["cpu_returns"] += 1
        if old_d:
            report["dma_returns"] += 1
            report["dma_errors"] += d_err
            report["dma_read_ok"] += not d_err and not d_wr
            report["dma_write_ok"] += not d_err and d_wr
        if f_pending is not None:
            report["p1_returns"] += 1

        c_pending=d_pending=f_pending=None
        c_phy=c_now is not None
        d_phy=d_grant and d_now[3]
        assert z["P"][:3] == bits(c_phy,d_phy,c_phy or d_phy)
        assert not (c_phy and d_phy)
        if c_now is not None:
            addr, data, mask = c_now
            assert num(z,"ca") == addr and num(z,"cw") == (data or 0) and num(z,"cm") == mask
            c_pending=(p,addr,0 if c_wr else value(memory,addr),c_wr)
            report["cpu_accepts"] += 1
        if d_now is not None:
            addr, data, panel, phys, accept = d_now
            assert num(z,"da") == addr and num(z,"dw") == (data or 0)
            if accept:
                d_pending=(p,addr,value(memory,addr) if phys and not d_offered_write else 0,
                           d_offered_write,phys,panel)
                report["dma_accepts"] += 1
                report["dma_physical"] += phys
                report["dma_e1_replaces"] += old_d
        else:
            assert num(z,"da") == num(z,"dw") == 0
        if f_request:
            assert num(z,"fa") == 0x0840
            f_pending = value(memory,0x0840)
            report["p1_accepts"] += 1

        if c_phy or d_phy:
            assert bool(c_phy) == (not d_phy)
            addr,data,mask=(d_now[0], d_now[1], 15 if d_offered_write else 0) if d_phy else c_now
            assert z["P"][3] == bits(data is not None) and num(z,"pi") == addr // 4
            assert num(z,"pm") == mask and num(z,"pd") == (data or 0)
            report["p0_accesses"] += 1
            turn_dma = c_phy
            if data is not None:
                # Macro writes occur at falling edge, always before the next rising
                # sample. W_MEM independently pins when, across the reset cut.
                apply_write(memory, addr, data, mask)
                report["p0_writes"] += 1
    except AssertionError as e:
        raise AssertionError(f"{seq=} {p=} {row=} {e}") from e

assert c_pending is d_pending is f_pending is None
assert dict(report) == {
    "cpu_accepts":21, "cpu_aborted":1, "cpu_returns":20,
    "dma_aborted":2, "dma_accepts":5, "dma_physical":4, "dma_e1_replaces":1,
    "dma_returns":3, "dma_errors":1, "dma_read_ok":2, "dma_write_ok":0,
    "p0_accesses":25, "p0_writes":10, "p1_accepts":1, "p1_returns":1
}, report
assert {f"{a:04x}": f"{value(memory,a):08x}" for _,a,_ in fixtures} == {
    "1000":"ae091ac3", "1004":"7654fedc", "1800":"1020fdb7", "1804":"09ee78c1",
    "2000":"55aabb99", "2004":"906bd42d", "0040":"8c7e5a1b", "0840":"21c2bac4"
}
assert len(memory)==32
marks = [x for x in log if x.startswith(("CUT ", "FLUSH ", "RAW_RESET_B ", "W_MEM ", "COMPLETE "))]
wanted = []

def append_cut(c, pre, diag, d, da=0, dw=0):
    t = saved_ticks[c+"_OLD"]
    tm = t0[c+"_OLD"]
    wanted.append(f"CUT {c} {t} {tm+2} {pre} diag={diag:08x} d={d} da={da:08x} dw={dw:08x}")
    wanted.append(f"FLUSH {c} {t} {tm+3} 000000000")

append_cut("H", "101010", 0x2000, "111", 0x2000, 0xd53af6b7)
append_cut("R", "010111", 0x1800, "010")
wanted.append(f"RAW_RESET_B {saved_ticks['R_OLD']} {t0['R_OLD']+10} rst=0 rv=0 crv=0 raw=1020fdb7 dr=00000000 cr=00000000")
append_cut("W", "010111", 0x2004, "010")
early_word = "19d2e4f3" if kind == "macro" else "906bd42d"
wanted.append(f"W_MEM early {saved_ticks['W_OLD']} {t0['W_OLD']+3} rst=0 word={early_word}")
wanted.append(f"W_MEM late {saved_ticks['W_OLD']} {t0['W_OLD']+7} rst=0 word=906bd42d")
wanted.append(f"COMPLETE {saved_ticks['DONE']} {t0['DONE']+1}")
assert marks == wanted, (marks, wanted)
assert saved_ticks["R_NEW_B"] == saved_ticks["R_SYNC"]+2
assert saved_ticks["R_NEW_A"] == saved_ticks["R_NEW_B"]+1
assert saved_ticks["R_NEW_DONE"] == saved_ticks["R_NEW_A"]+1
assert keys["R_NEW_A"]["dr"]=="09ee78c1" and keys["R_NEW_DONE"]["dr"]=="ae091ac3"
assert keys["G_ERR"]["cr"]=="8c7e5a1b" and keys["G_ERR"]["fr"]=="21c2bac4"
print(json.dumps({"view":kind,"rising_samples":len(cycles),"counts":report,"landmarks":marks,
                  "checked_words":8,"sampled_working_set_bytes":len(memory),"status":"PASS"},indent=2))
