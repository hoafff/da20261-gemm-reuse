#!/usr/bin/env python3
"""Independent arithmetic, pin score and mapped ROM audit for the two fixed images."""
from collections import Counter
from functools import reduce
from hashlib import sha256
import json
from operator import xor
from pathlib import Path
import struct
import sys
import zlib

IMAGES = (
    ("0241ca233c595e6a077d8d8d7165f7b853aef345b8a419b915b9b8e72edf98b9", 2, 3, 5),
    ("c6710417ff2d48f663ca1484bd4b4596f96116de8b2b889b0848fa76444060e8", 1, 1, 73),
)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def image(root, demo):
    digest, m, n, k = IMAGES[demo]
    name = root / f"demo{demo}"
    buf = name.with_suffix(".bin").read_bytes()
    require(len(buf) == 16384 and sha256(buf).hexdigest() == digest, "unapproved payload")
    crc = zlib.crc32(buf)
    frame = buf + struct.pack("<I", crc)
    require(name.with_suffix(".frame").read_bytes() == frame, "invalid frame")
    for ext, data in ((".hex", buf), (".mem", frame)):
        words = name.with_suffix(ext).read_text().splitlines()
        require(words == [f"{w:08x}" for w, in struct.iter_unpack("<I", data)], ext)
    # Recompute from raw signed bytes, not the firmware's assembly or its expected value.
    a = struct.unpack_from(f"{m*k}b", buf, 0x1000)
    b = struct.unpack_from(f"{k*n}b", buf, 0x2000)
    c = [sum(a[i*k+p] * b[p*n+j] for p in range(k)) for i in range(m) for j in range(n)]
    value = reduce(xor, c) & 0xffffffff
    packet = (1 << 64) | (value << 32)
    print(f"demo={demo} CRC={crc:08x} signed_C={c} expected_packet={packet:017x}")
    return buf, packet


def check_rom(root, demo, buf):
    # Checks target the observed synth_gowin -family gw2a representation. A
    # different cell/packing convention requires review, not an automatic pass.
    module = json.loads((root / f"mapped{demo}.json").read_text())["modules"]["kiwi_host"]
    cells = list(module["cells"].values())
    types = Counter(c["type"] for c in cells)
    require(types["SP"] == 8 and types["GND"] == types["VCC"] == 1, "unexpected mapping")
    zero = next(c["connections"]["G"] for c in cells if c["type"] == "GND")
    one = next(c["connections"]["V"] for c in cells if c["type"] == "VCC")
    ref = next(c["connections"]["O"] for c in cells if c["type"] == "IBUF"
               and c["connections"]["I"] == module["ports"]["ref_clk"]["bits"])
    addr = zero*2 + module["netnames"]["count"]["bits"][5:17]
    word = module["netnames"]["word"]["bits"]
    rebuilt = [0]*4096
    lanes = set()
    for cell in (c for c in cells if c["type"] == "SP"):
        p, q = cell["parameters"], cell["connections"]
        require(q["WRE"] == q["RESET"] == zero and q["CE"] == q["OCE"] == one,
                "unexpected SP write/reset or enable")
        require(q["CLK"] == ref and q["AD"] == addr and q["BLKSEL"] == zero*3, "SP addressing")
        require(int(p["BIT_WIDTH"], 2) == 4 and int(p["BLK_SEL"], 2) == 0
                and p["READ_MODE"] == "0", "unexpected SP configuration")
        offset = word.index(q["DO"][0])
        require(offset%4 == 0 and q["DO"][:4] == word[offset:offset+4], "SP lane order")
        lanes.add(offset)
        for page in range(64):
            block = p[f"INIT_RAM_{page:02X}"]
            require(len(block) == 256, "SP initial data width")
            val = int(block, 2)
            for idx in range(64):
                rebuilt[64*page+idx] |= ((val >> (4*idx)) & 15) << offset
    require(len(lanes) == 8 and struct.pack("<4096I", *rebuilt) == buf, "corrupt mapped ROM")
    print(f"GW2A demo={demo} mapped_ROM=16384/16384 bytes WRE=GND " +
          " ".join(f"{k}={v}" for k, v in sorted(types.items())))


def score(root, demo, packet, test, four=False):
    name = f"four{demo}.log" if four else f"d{demo}-c{test}.log"
    # test 6 forces a missing valid at bit 51, terminating before raw bit 51
    # can be observed on the next rising edge. Raw return bits precede faults.
    expected = (1, 2, 3, 5, 5, 5, 6, 7, 2, 1, 2, 4, 4, 2)[test]
    tx = {1: 0, 10: 0, 11: 256}.get(test, 131104)
    ready = {1: 4094, 10: 0}.get(test, 2)
    run = 0 if test in (1, 2, 10, 11, 12, 13) else 270369
    first = run + (146, 273)[demo] if run else 0
    rx = (51 if test == 6 else 65) if run else 0
    raw = packet & ((1 << rx) - 1)
    elapsed = {8: 370369, 13: 270369}.get(test, first+rx if run else tx)
    line = (f"HOST demo={demo} case={test} status={expected} tx={tx} ready={ready} "
            f"run={run} first={first} rx={rx} packet={raw:017x} elapsed={elapsed}")
    log = (root / name).read_text().splitlines()
    require([s for s in log if s.startswith("HOST ")] == [line], f"{name} expected {line}")
    require(any("$finish" in s for s in log) and not any(
        tag in s for s in log for tag in ("FATAL", "%Error", "Error:", "WARNING:")), name)
    print(("iverilog" if four else "verilator"), line)


def main(root):
    print((root / "versions.txt").read_text().strip())
    for demo in (0, 1):
        buf, packet = image(root, demo)
        check_rom(root, demo, buf)
        score(root, demo, packet, 0, four=True)
        for test in range(14 if demo else 1):
            score(root, demo, packet, test)
    print("PASS: 2 nominal x 2 simulators; 12 wire faults + 1 interrupted reload; 2 ROM mappings.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
