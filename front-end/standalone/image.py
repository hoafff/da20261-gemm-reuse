#!/usr/bin/env python3
"""Assemble two small RV32I smoke firmwares and encode a host transfer.

All output values come from runtime CPU loads of C; no expected result is
compiled into either program. No compiler or SDK is required for this test.
"""
import argparse
import json
from pathlib import Path
import struct
import zlib

BASE_A, BASE_B, BASE_C = 0x1000, 0x2000, 0x3000


def software(m, n, k):
    # Bounded RV32I instruction emitters. x1 = register page, x2 = A page
    # and mailbox origin, x3 = B, x4 = C, x5 = scratch, x6 = result.
    words, listing = [], []
    def emit(w, s):
        listing.append(f'{4*len(words):04x}  {w:08x}  {s}')
        words.append(w)

    def lui(d, page):
        emit((page << 12) | d << 7 | 0x37, f'lui x{d},0x{page:x}')

    def itype(op, d, f, a, imm, text):
        assert -2048 <= imm <= 2047
        emit((imm & 0xfff) << 20 | a << 15 | f << 12 | d << 7 | op, text)

    def const(d, x):
        itype(0x13, d, 0, 0, x, f'addi x{d},x0,{x}')

    def lw(d, a, imm):
        itype(3, d, 2, a, imm, f'lw x{d},{imm}(x{a})')

    def sw(s, a, off):
        assert -2048 <= off <= 2047
        w = (off & 0xfe0) << 20 | s << 20 | a << 15 | 2 << 12 | (off & 31) << 7 | 0x23
        emit(w, f'sw x{s},{off}(x{a})')

    def beqz(a, target):
        off = target - 4*len(words)
        assert -4096 <= off <= 4094 and not off % 2
        imm = (off & 0x1000) << 19 | (off & 0x7e0) << 20 | (off & 30) << 7 | (off & 0x800) >> 4
        emit(imm | a << 15 | 0x63, f'beq x{a},x0,0x{target:x}')

    lui(1, 0x40001)
    for d in (2, 3, 4):
        lui(d, d - 1)
    for j, size in enumerate((m, n, k)):
        const(5, size)
        sw(5, 1, 0x20 + 4*j)
    for d in (2, 3, 4):
        sw(d, 1, 0x2c + 4*(d-2))
    const(5, 1)
    sw(5, 1, 0x18)               # START
    poll = 4*len(words)
    lw(5, 1, 0x1c)
    itype(0x13, 5, 7, 5, 2, 'andi x5,x5,2')
    beqz(5, poll)                 # host bounds waiting for EXIT
    const(5, 1)
    sw(5, 1, 0x40)               # acknowledge DONE
    const(6, 0)
    for j in range(m*n):
        lw(5, 4, 4*j)
        emit(5 << 20 | 6 << 15 | 4 << 12 | 6 << 7 | 0x33, 'xor x6,x6,x5')
    sw(6, 2, -4)                 # VALUE
    sw(0, 2, -8)                 # EXIT
    emit(0x6f, 'jal x0,0')
    assert len(words)*4 <= 0xd00
    return struct.pack('<'+'I'*len(words), *words), '\n'.join(listing)+'\n'


def frame(name, payload):
    if len(payload) != 16384:
        raise ValueError('the input must be exactly 16384 bytes')
    crc = zlib.crc32(payload)
    tx = payload + struct.pack('<I', crc)
    name.with_suffix('.frame').write_bytes(tx)
    name.with_suffix('.mem').write_text(''.join(f'{w:08x}\n' for (w,) in struct.iter_unpack('<I', tx)))
    print(f'{name.name}: CRC32={crc:08x}')


def demo(root, i, m, n, k):
    name = root / f'demo{i}'
    rom, listing = software(m, n, k)
    buf = bytearray(16384)
    buf[:len(rom)] = rom
    aa = [(29*j + 43*i + 127) % 256 - 128 for j in range(m*k)]
    bb = [(53*j + 19*i + 41) % 256 - 128 for j in range(k*n)]
    buf[BASE_A:BASE_A+m*k] = bytes(x & 255 for x in aa)
    buf[BASE_B:BASE_B+k*n] = bytes(x & 255 for x in bb)
    buf[BASE_C:BASE_C+m*n*4] = b'\xcc' * (m*n*4)
    name.with_suffix('.lst').write_text(listing)
    name.with_suffix('.bin').write_bytes(buf)
    name.with_suffix('.hex').write_text(''.join(f'{w:08x}\n' for (w,) in struct.iter_unpack('<I', buf)))
    name.with_suffix('.json').write_text(json.dumps(dict(m=m,n=n,k=k))+'\n')
    frame(name, buf)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('output', type=Path, help='output directory')
    ap.add_argument('--firmware', type=Path, help='frame a trusted 16 KiB binary instead')
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.firmware:
        frame(args.output / 'host', args.firmware.read_bytes())
    else:
        demo(args.output, 0, 2, 3, 5)
        demo(args.output, 1, 1, 1, 73)
