"""Directed RV32 machine images and an independent pin/architectural event oracle."""
from collections import Counter
import re
from pathlib import Path

MASK = 0xffffffff
APB = 0x40001000
BASE = 0x3000
VALUE = 0x807ff381


def require(ok, why):
    if not ok:
        raise ValueError("Compact access: " + why)


def imm(rd, rs, n):
    return ((n & 4095) << 20) | (rs << 15) | (rd << 7) | 0x13


def jump(rs):
    return (rs << 15) | 0x67


def memop(store, f3, offset=0):
    # x1 holds EA base, x2 holds store data. x10 is the monitored destination.
    fixed = (1 << 15) | (f3 << 12)
    if store:
        return fixed | ((offset & 31) << 7) | ((offset >> 5) << 25) | (2 << 20) | 0x23
    return fixed | (10 << 7) | (offset << 20) | 3


class Image:
    def __init__(self):
        self.data = bytearray(16384)
        self.pc = 0
        self.events = []
        self.count = Counter()
        self.expected_deny = set()
        self.li(3, 0xff8)
        self.li(27, 0x80)
        self.emit(0x305d9073)  # csrw mtvec,x27
        self.li(26, 0x100)
        self.emit(jump(26))
        self.pc = 0x80
        self.emit(0x341e1073)  # csrw mepc,x28
        self.emit(0x30200073)  # mret
        self.pc = 0x100

    def emit(self, ins):
        address = self.pc
        self.data[address:address+4] = ins.to_bytes(4, "little")
        self.pc += 4
        return address

    def li(self, rd, value):
        self.emit(((value + 2048) & 0xfffff000) | (rd << 7) | 0x37)
        self.emit(imm(rd, rd, value))

    def image(self):
        require(self.pc < 0xff8, "code overlaps mailbox")
        data = self.data.copy()
        data[self.pc:self.pc+4] = (0x1a023).to_bytes(4, "little")  # sw zero,0(x3)
        return "".join(f"{int.from_bytes(data[x:x+4], 'little'):08x}\n"
                       for x in range(0, len(data), 4)).encode()

    def wb(self, pc, value):
        self.events.append(f"WB {pc:08x} {value & MASK:08x}")

    def trap(self, pc, cause, value):
        self.events.append(f"TRAP {pc:08x} {cause:08x} {value & MASK:08x}")

    def access(self, base, offset, f3, store, word, *, value=VALUE, error=False, illegal=False, alias=False):
        self.li(1, base)
        if store:
            self.li(2, value)
        ea = base + offset
        bus = ea & ~3
        device = ea >> 24 == 0x40
        size = 1 << (f3 & 3)
        bad = size > 4 or ea % size
        if bad or error or illegal or alias:
            self.li(28, self.pc+12)
        ins = memop(store, f3, offset)
        pc = self.emit(ins)
        if illegal:
            self.trap(pc, 2, ins)
            self.count["illegal"] += 1
            return word
        shift = 8 * (ea % 4)
        mask = (1 << (8 * size)) - 1
        strb = ((1 << size) - 1) << (ea % 4) if store else 0
        payload = ((value & mask) << shift) if store else 0
        if not bad:
            typ = "APB" if device else "P0"
            dout = word if device and not store and not error else payload
            self.events.append(f"{typ} {pc:08x} {bus:08x} {int(store)} {strb:x} {dout:08x} {int(error)}")
            if not device:
                reply = 0 if store or error else word
                self.events.append(f"REPLY {pc:08x} {int(error)} {reply:08x}")
        if bad or error:
            self.trap(pc, 7 if store else 5, ea)
            self.count["alignment" if bad else "denied"] += 1
            return word
        if store:
            self.count["writes"] += 1
            return ((word & ~(mask << shift)) | payload) & MASK
        part = (word >> shift) & mask
        if f3 < 4 and (part & ((mask + 1) >> 1)):
            part -= mask+1
        self.wb(pc, part)
        self.count["loads"] += 1
        return word

    def target(self, pc, *, denied=None, compressed=False):
        self.li(1, pc)
        self.li(28, self.pc+12)
        self.emit(jump(1))
        if denied is not None:
            if pc != denied:
                self.data[pc:pc+2] = b"\x13\x05"  # 32-bit ADDI low half, second word forbidden
            self.expected_deny.add(denied)
            self.trap(pc, 2, MASK)
            self.count["fetch_fault"] += 1
        elif compressed:
            self.data[pc:pc+2] = b"\x02\x8e"  # c.jr x28
            self.count["compressed"] += 1
        else:
            self.data[pc:pc+4] = imm(10, 0, 42).to_bytes(4, "little")
            self.data[pc+4:pc+6] = b"\x02\x8e"
            self.wb(pc, 42)
            self.count["split"] += 1


def access_image(case, *, original=False):
    im = Image()
    if case in ("lanes", "apb"):
        base = APB+0x20 if case=="apb" else 0x3ffc
        word = im.access(base, 0, 2, True, 0)
        for f3 in (0, 4, 1, 5, 2):
            for lane in range(4):
                im.access(base, lane, f3, False, word)
        for f3 in range(3):
            for lane in range(4):
                word = im.access(base, lane, f3, True, word, value=0x9ae2805b+lane)
                im.access(base, 0, 2, False, word)
        if case=="apb":
            im.access(APB+0x58, 1, 1, False, 0)
            im.access(APB+0x5c, 0, 2, False, 0, error=True)
            im.access(APB+0x58, 1, 4, False, 0)
            im.access(APB+0x5c, 0, 2, False, 0)
            im.access(APB+0x54, 0, 2, True, 0, value=1)
            im.access(APB+0x58, 2, 1, False, 0)
            im.access(APB+0x5c, 0, 2, False, 0)
    elif case=="unmapped":
        for addr in (0x4000, 0x3ffffffc, 0x40000000, 0x40000ffc, 0x40001064,
                     0x40001ffc, 0x40002000, 0x40fffffc, 0x41000000, 0x80001000, 0xfffffffc):
            for store in (False, True):
                im.access(addr, 0, 2, store, 0, error=True)
    elif case=="fetch":
        for bank in range(1, 8):
            im.target(bank*2048-2)
        im.target(0x3ffe, denied=0x4000)
        for addr in (0x4000, 0x40001000, 0x80000000, 0xfffffffc):
            im.target(addr, denied=addr)
    elif case=="rvc":
        im.target(0x3ffe, compressed=True)
        im.expected_deny.add(0x4000)
        im.wb(im.emit(imm(10, 0, 57)), 57)
    elif case=="reserved":
        # Size=3 follows V2-IF-005. Additional unsupported encodings aliasing
        # valid sizes must not turn into a transfer.
        for base in (BASE, APB+0x20):
            word = im.access(base, 0, 2, True, 0)
            for store, fields in ((True, (4,5,6,3,7)), (False, (6,3,7))):
                for field in fields:
                    # Independently predict the exact baseline deviations, never waive
                    # arbitrary missing traps or additional writes.
                    alias = (field & 3) != 3
                    word = im.access(base, 0, field, store, word, value=0x55aa5a5a,
                                     illegal=alias and not original, alias=alias and original)
                    im.access(base, 0, 2, False, word)
    else:
        raise ValueError(case)
    return im


def pressure_image(m, n, k):
    """Exercise shared RAM from the CPU while A/B/C are owned by a legal job."""
    im = Image()
    for i in range(m*k):
        im.data[0x1000+i] = (i*17 + 123) & 255
    for i in range(k*n):
        im.data[0x2000+i] = (i*39 + 15) & 255
    for offset, value in ((0x20,m), (0x24,n), (0x28,k), (0x38,4096), (0x18,1)):
        im.access(APB+offset, 0, 2, True, 0, value=value)
    for addr in (0x1000, 0x2000, 0x3000):
        for wr in (False, True):
            im.access(addr, 0, 2, wr, 0, error=True)
    im.target(0x1000, denied=0x1000)
    if m*k<=4092:
        im.target(0x1ffe, denied=0x2000)
    else:
        im.target(0x2000, denied=0x2000)
    im.target(0x3000, denied=0x3000)
    # Fixed, counted loop of unlocked consecutive RAM reads. x4 is independent
    # of trap resume and of GEMM. Verify every request and every architectural WB.
    im.li(1, 0xf00)
    iterations = 3000 if m*n*k>90000 else 1600
    im.li(4, iterations)
    loop = im.pc
    for lane in range(8):
        im.emit(memop(False, 2, lane*4))
    im.emit(imm(4, 4, -1))
    rel = (loop-im.pc) & 0x1fff
    im.emit(((rel>>12)<<31) | (((rel>>5)&63)<<25) | (4<<15) | (1<<12) |
            (((rel>>1)&15)<<8) | (((rel>>11)&1)<<7) | 0x63)
    for _ in range(iterations):
        for lane in range(8):
            pc = loop+lane*4
            im.events.extend([f"P0 {pc:08x} {0xf00+lane*4:08x} 0 0 00000000 0",
                              f"REPLY {pc:08x} 0 00000000", f"WB {pc:08x} 00000000"])
    # Never consume C on a fixed delay alone. Fail firmware if DONE is absent.
    im.access(APB+0x40, 0, 2, False, 1)
    im.emit(0x00050063)  # beq x10,x0,0 (bounded by the harness timeout)
    im.access(APB+0x40, 0, 2, True, 0, value=1)
    def byte(addr):
        return im.data[addr] - (256 if im.data[addr] >= 128 else 0)
    for index in (0, n-1, m*n-1):
        i,j = divmod(index, n)
        val = sum(byte(0x1000+i*k+t)*byte(0x2000+t*n+j) for t in range(k))
        im.access(0x3000+4*index, 0, 2, False, val & MASK)
    return im


CASES = ("lanes", "apb", "unmapped", "fetch", "rvc", "reserved")
PRESSURE = ((9,9,65), (16,32,63), (15,32,73), (15,32,74), (14,16,85),
            (14,16,86), (13,16,102), (13,16,103), (32,32,128))
SHAPES = {"p-%d-%d-%d" % shape: shape for shape in PRESSURE}
NAMES = (*CASES, *SHAPES)


def build(name, *, original=False):
    return pressure_image(*SHAPES[name]) if name in SHAPES else access_image(name, original=original)


def review(name, raw, *, original=False):
    expected = build(name, original=original)
    events = [s for s in raw.splitlines() if s.startswith(("P0 ", "REPLY ", "TRAP ", "APB ", "WB "))]
    require(len(events) == len(expected.events), name + " event count")
    for i, (obs, ref) in enumerate(zip(events, expected.events, strict=True)):
        if obs != ref:
            raise ValueError(f"{name} event {i} expected {ref}, observed {obs}")
    endings = [s for s in raw.splitlines() if s.startswith("ACCESS_END ")]
    require(len(endings)==1 and "%Fatal" not in raw and "%Error" not in raw, name + " termination")
    summary = {k:int(v, 16 if k in ("core", "reader") else 10)
               for k,v in re.findall(r"(\w+)=(\w+)", endings[0])}
    denied = [(int(a,16),int(lock)) for a,lock in re.findall(r"^DENY (\w+) (\d)$", raw, re.M)]
    require(summary["traps"]==sum(s.startswith("TRAP ") for s in events), name + " traps")
    require(summary["deny"]==len(denied) and all(lock==int(name in SHAPES) for a,lock in denied)
            and expected.expected_deny <= {a for a,lock in denied}, name + " fetch guard")
    if name in SHAPES:
        m,n,k = SHAPES[name]
        groups = ((m+7)//8)*((n+7)//8)*((k+3)//4)
        require(summary["groups"]==groups and summary["writes"]==m*n and summary["traps"]==9
                and summary["jobs"]==1 and summary["flush"]==2 and summary["reply"]>0, name + " ownership")
        require(0<summary["gap"]<=48 and 0<summary["group"]<=33 and summary["reader"]==31
                and summary["core"]==(0x17ff if k>64 else 0x7ff), name + " schedule")
        require(all(summary[key]>0 for key in ("compete","stalls","cpu_wait","output_wait","replace"))
                and summary["stalls"]+summary["cpu_wait"]==summary["compete"], name + " arbitration")
    else:
        require(not summary["jobs"] and not summary["writes"], name + " unexpected GEMM")
    if name=="reserved" and original:
        require(expected.image()==access_image(name).image(), "original/candidate firmware")
        require(sum(line.startswith(("P0 ", "APB ")) and " 1 " in line for line in events)==8,
                "baseline store witness")
    return dict(events=len(events), **summary)
