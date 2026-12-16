"""Apply pinned right shift patch and stage exact proof/bench sources."""
from pathlib import Path
import argparse
import hashlib
import re

HERE = Path(__file__).resolve().parent
SOURCE = {
    'serial-finalized.sv': 'd0b3cb93f79f72fc425e92940b4d0efa682cba4d3ec8d9368eb5e78d9741fd41',
    'prefix.sv': '53aa72dff2ffce7e67472b55db6b0b399c0cb90a5c22c9306730a739bc2ef808',
    'order.sv': 'fd1fc4bcfd481301f3705cfadf43dcfc34559153065591cbb61ae8a8392a3ad9',
    'cadence.sv': 'd0bfd0a9c6a53b92817a4eb257d06e63aac14e0895f3077a14e86397435ca2c6',
    'rawq_reduce.sv': '813287f4d27e772dcb9c7e69f3e26dfc9280c1d327b1b64af0d0391651c3b1c6',
    'tb.sv': '5696059372bc2466fda630397fe7b98b4140757af746e18256fd19406f9eee17',
}
DERIVED = {
    'serial-rshift.sv': 'ed5515141a587def75e54b64307ca58835fb9d7a388266d34261124f022110e7',
    'prefix.sv': '41413ac4d6726ab705d0d534b210f5dc09f1b2423b62721ff6a03fa62b3a91f5',
    'order.sv': '8a51ad813bc3d79972664dadebd33869f2356c1a0566fa052e9d01d3977b0f6f',
    'mut-bit.sv': '1a8b533ad9fb6dcca64fd2e864358dda966e00f7d85d0c1d5d88aa2d72aed1a1',
    'mut-carry.sv': 'a674141d3d36595e0774596754a99017f99cb1bd172f1ac382bdc3cc89c7c77b',
    'cadence-v2.sv': '26c7301dbc451e4ff63327cfefbadc3a135a24c2ea197b5a73783d915e1d6a63',
}


def checked(data, name, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'SHA-256 mismatch: {name}')
    return data


def one(s, before, after):
    if s.count(before) != 1:
        raise ValueError(f'expected one exact match: {before!r}')
    return s.replace(before, after)


def apply(src, patch):
    header, target, *rows = patch.splitlines(keepends=True)
    if (header, target) != ('--- serial-finalized.sv\n', '+++ serial-rshift.sv\n'):
        raise ValueError('unexpected patch labels')
    hunks = []
    for row in rows:
        m = re.fullmatch(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n', row)
        if m:
            hunks.append((tuple(map(int, m.groups())), [], []))
        elif hunks and row[0] in (' ', '-', '+'):
            _, a, b = hunks[-1]
            if row[0] != '+':
                a.append(row[1:])
            if row[0] != '-':
                b.append(row[1:])
        else:
            raise ValueError('unexpected hunk content')
    if len(hunks) != 5:
        raise ValueError('expected five hunks')
    lines = src.splitlines(keepends=True)
    pos, out = 0, []
    for (i, n, j, m), before, after in hunks:
        k = i-1
        if n != len(before) or m != len(after) or k < pos or lines[k:k+n] != before:
            raise ValueError('patch hunk context mismatch')
        out.extend(lines[pos:k])
        if j-1 != len(out):
            raise ValueError('patch target index mismatch')
        out.extend(after)
        pos = k+n
    return ''.join(out + lines[pos:])


def generate(source, patch, prefix):
    for f, h in SOURCE.items():
        checked(source[f], f, h)
    checked(prefix, 'prefix.svh', '1b539784c34f74798d364e5d429f0774e0bf2e7148b7ffc5aa0ac3a89b5d34a0')
    cand = apply(source['serial-finalized.sv'].decode(), patch)
    oldp = source['prefix.sv'].decode()
    oldo = source['order.sv'].decode()
    input_fragment = oldp[oldp.index(' // Independent full-width admission'):
                          oldp.index(' // A reference trace')]
    order_fragment = oldo[oldo.index(' // Symbolic sampled byte'):oldo.rindex('endmodule')]
    order = one(cand, 'endmodule\n', order_fragment+'endmodule\n')
    order = one(order, 'wire [7:0] q_byte;', 'wire [7:0] q_byte = f_abstract_byte; wire [7:0] f_bound_q;')
    order = one(order, '.qb(q_byte)', '.qb(f_bound_q)')
    cad = one(source['cadence.sv'].decode(), 'dut.acc!==', 'dut.prod_r!==')
    fixed = one(cad, ',dut.remain,dut.acc);', ',dut.remain,dut.prod_r);')
    data = {
        'serial-rshift.sv': cand.encode(),
        'prefix.sv': one(cand, 'endmodule\n', input_fragment+prefix.decode()+'endmodule\n').encode(),
        'order.sv': order.encode(),
        'mut-bit.sv': one(cand, '(prod_r[0] ?', '(prod_r[1] ?').encode(),
        'mut-carry.sv': one(cand, '{prod_hi,prod_r[17:1]}', "{1'b0,prod_hi[30:0],prod_r[17:1]}").encode(),
        'cadence-v2.sv': fixed.encode(),
    }
    for f, h in DERIVED.items():
        checked(data[f], f, h)
    return data | {'cadence-base.sv': source['cadence.sv']} | {
        f: source[f] for f in ('serial-finalized.sv','rawq_reduce.sv','tb.sv')
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--finalize', required=True, type=Path, help='staging directory made by published finalize')
    ap.add_argument('--out', required=True, type=Path, help='new scratch directory')
    args = ap.parse_args()
    src, out = args.finalize.resolve(), args.out.resolve()
    if any(out.is_relative_to(p) for p in (HERE.parent.parent, src)):
        ap.error('output must be outside source trees')
    data = generate({f:(src/f).read_bytes() for f in SOURCE}, (HERE/'rshift.patch').read_text(),
                    (HERE/'prefix.svh').read_bytes())
    data['host.py'] = (HERE/'host.py').read_bytes()
    out.mkdir()
    for f, b in sorted(data.items()):
        (out/f).write_bytes(b)
        print(hashlib.sha256(b).hexdigest(), f)


if __name__ == '__main__':
    main()
