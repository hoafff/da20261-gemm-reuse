"""Apply the pinned experimental patch and regenerate exact formal/test variants."""
from pathlib import Path
import argparse
import hashlib
import re

HERE = Path(__file__).resolve().parent
UNIT = {
    'rawq_reduce.sv': '813287f4d27e772dcb9c7e69f3e26dfc9280c1d327b1b64af0d0391651c3b1c6',
    'tb.sv': '5696059372bc2466fda630397fe7b98b4140757af746e18256fd19406f9eee17',
    'serial.svh': 'e30a7680628d988e0ebf235f988c7513d3be66960c8856ad1a3b6f1892e95a86',
    'order.svh': '354e6578cb8468079c2d1265d0b040f10266748ebdfde92dd9ddc5786e87f2df',
}
DERIVED = {
    'serial-finalized.sv': 'd0b3cb93f79f72fc425e92940b4d0efa682cba4d3ec8d9368eb5e78d9741fd41',
    'prefix.sv': '53aa72dff2ffce7e67472b55db6b0b399c0cb90a5c22c9306730a739bc2ef808',
    'order.sv': 'fd1fc4bcfd481301f3705cfadf43dcfc34559153065591cbb61ae8a8392a3ad9',
    'mut-cancel.sv': '9162ff804e28beccd5da2293e4c58c30fa9c5161e5e41444b8765d6e92ad77e5',
    'mut-capture.sv': '4b3b5ee6f7ea66002138ee8ac53e5715c119055a67039fc27ccfa9a87c5fcd84',
}
INGRESS = 'e79a71d14424835e10352b43c926d2584fa5437590f6c1eb7f431fa4ae83902c'


def check(b, name, sha):
    if hashlib.sha256(b).hexdigest() != sha:
        raise ValueError(f'SHA-256 mismatch: {name}')
    return b


def one(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f'expected one exact match: {before!r}')
    return text.replace(before, after)


def apply(src, patch):
    header, target, *rows = patch.splitlines(keepends=True)
    if header != '--- serial-split.sv\n' or target != '+++ serial-finalized.sv\n':
        raise ValueError('unexpected patch labels')
    hunks = []
    for row in rows:
        h = re.fullmatch(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n', row)
        if h:
            hunks.append((tuple(map(int, h.groups())), [], []))
        elif hunks and row[0] in (' ', '-', '+'):
            _, a, b = hunks[-1]
            if row[0] != '+':
                a.append(row[1:])
            if row[0] != '-':
                b.append(row[1:])
        else:
            raise ValueError('unexpected hunk content')
    if len(hunks) != 2:
        raise ValueError('expected exactly two hunks')
    lines = src.splitlines(keepends=True)
    out, pos = [], 0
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


def generate(ingress, unit, patch):
    base = check(ingress.read_bytes(), 'serial-split.sv', INGRESS)
    source = {f: check((unit/f).read_bytes(), f, h) for f, h in UNIT.items()}
    choice = apply(base.decode(), patch)

    prefix = one(source['serial.svh'].decode(),
                 " wire [17:0] f_rd = f_v >> f_j;\n wire [48:0] f_weight = {18'd0,f_m} << f_j;",
                 """ wire [4:0] f_iteration = f_j==18 ? 5'd17 : f_j;
 wire [17:0] f_rd = f_v >> f_iteration;
 wire [48:0] f_weight = {18'd0,f_m} << f_iteration;""")
    prefix = one(prefix, 'if(f_j==17)f_live<=0;', 'if(f_j==18)f_live<=0;')
    prefix = one(prefix, 'f_j<=17', 'f_j<=18')
    prefix = one(prefix, """  (!f_sum[49] && (f_sum>>(f_lim+1'b1))==0 &&
    result_product==f_sum[48:0] && result_shift==f_s);""",
                 """  ((f_j==18 || (!f_sum[49] && (f_sum>>(f_lim+1'b1))==0)) &&
    result_product==f_prefix[48:0] && result_shift==f_s);""")
    order = one(source['order.svh'].decode(), 'else if(SERIAL)s_wait<=18;', 'else if(SERIAL)s_wait<=19;')
    order = one(order, '(!busy || s_wait==remain)', "(!busy || s_wait==(remain+5'd1))")
    order = one(order, '(SERIAL ? s_wait<=18 : s_wait==0)', '(SERIAL ? s_wait<=19 : s_wait==0)')
    t = one(choice, 'endmodule\n', order+'endmodule\n')
    t = one(t, 'wire [7:0] q_byte;', 'wire [7:0] q_byte = f_abstract_byte; wire [7:0] f_bound_q;')
    t = one(t, '.qb(q_byte)', '.qb(f_bound_q)')
    data = {
        'serial-finalized.sv': choice.encode(),
        'prefix.sv': one(choice, 'endmodule\n', prefix+'endmodule\n').encode(),
        'order.sv': t.encode(),
        'mut-cancel.sv': one(choice, '    if (kill) begin',
                             '    if (kill && !(busy && remain==0)) begin').encode(),
        'mut-capture.sv': one(choice, 'acc<=sum_next;remain<=0;', 'remain<=0;').encode(),
    }
    for f, h in DERIVED.items():
        check(data[f], f, h)
    return data | {'serial-split.sv': base,
                   'rawq_reduce.sv': source['rawq_reduce.sv'], 'tb.sv': source['tb.sv']}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ingress', type=Path, required=True, help='pinned ingress stage output file')
    ap.add_argument('--unit', type=Path, required=True, help='pinned original Mini U source dir')
    ap.add_argument('--out', type=Path, required=True, help='new scratch directory')
    args = ap.parse_args()
    u = args.unit.resolve()
    out = args.out.resolve()
    if any(out.is_relative_to(p) for p in (HERE.parent.parent, u.parent.parent,
                                            args.ingress.resolve().parent)):
        ap.error('output must be outside the input trees')
    data = generate(args.ingress, u, (HERE/'finalize.patch').read_text())
    data['cadence.sv'] = (HERE/'cadence.sv').read_bytes()
    out.mkdir()
    for name, b in sorted(data.items()):
        (out/name).write_bytes(b)
        print(hashlib.sha256(b).hexdigest(), name)


if __name__ == '__main__':
    main()
