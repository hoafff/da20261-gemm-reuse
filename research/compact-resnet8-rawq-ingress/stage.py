"""Recreate only the pinned same-cycle ingress experiment and extracted proof RTL."""
from pathlib import Path
import argparse
import hashlib
import re

HERE = Path(__file__).resolve().parent
BASE_FILES = {
    'rawq_u.sv': '7b846df793f0d8222dc2c3e638f6083a5f1c38ddf1caca600598b460b52cdaef',
    'rawq_reduce.sv': '813287f4d27e772dcb9c7e69f3e26dfc9280c1d327b1b64af0d0391651c3b1c6',
    'tb.sv': '5696059372bc2466fda630397fe7b98b4140757af746e18256fd19406f9eee17',
}
GEN_FILES = {
    'serial-split.sv': 'e79a71d14424835e10352b43c926d2584fa5437590f6c1eb7f431fa4ae83902c',
    'proof-exact.sv': '808868f233075de545a86442bc47e10e6f63aa03c4cece53fca4a50fdce2ae89',
    'proof-mut-clip-early.sv': '8f3bffa7741c1299571aa0c21b64d54ddf5bda81ad758dad105dc8ae58e68fdf',
    'proof-mut-omit-carry.sv': 'eeb9a9e9eac949855c1f0ce96ec8d238115debf741925685604dd073701edca9',
    'proof-mut-sign-carry.sv': '5d23bd87f17d8d2c8cf5a5c8e83d30c96c22e2da68c75ba1cf0b6030c5d1dde3',
}


def check(data, name, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'source SHA-256 mismatch: {name}')
    return data


def apply_one_hunk(src, patch):
    head, target, hunk, *delta = patch.splitlines(keepends=True)
    if (head, target) != ('--- rawq_u.sv\n', '+++ serial-split.sv\n'):
        raise ValueError('unexpected labels')
    m = re.fullmatch(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n', hunk)
    if not m:
        raise ValueError('not one explicit unified diff hunk')
    i, old_count, j, new_count = map(int, m.groups())
    before, after = [], []
    for line in delta:
        if not line or line[0] not in ' -+':
            raise ValueError('unexpected diff payload')
        if line[0] != '+':
            before.append(line[1:])
        if line[0] != '-':
            after.append(line[1:])
    src_lines = src.splitlines(keepends=True)
    if i != j or i < 1 or len(before) != old_count or len(after) != new_count or \
       src_lines[i-1:i-1+old_count] != before:
        raise ValueError('patch hunk range/context mismatch')
    return ''.join(src_lines[:i-1] + after + src_lines[i-1+old_count:])


def generate(base, patch):
    data = {
        name: check((base/name).read_bytes(), name, digest)
        for name, digest in BASE_FILES.items()
    }
    orig = data['rawq_u.sv'].decode()
    patched = apply_one_hunk(orig, patch)
    data['serial-split.sv'] = patched.encode()
    # Consume the exact two RTL fragments, not rewritten models of them.
    old = orig[orig.index(' wire signed [32:0] z = '):orig.index(' wire tags_ok = ')]
    new = patched[patched.index(' wire [16:0] ingress_lo = '):patched.index(' wire tags_ok = ')]
    p = 'input logic signed [31:0] in_c,in_corr,in_m,in_shift'
    o = 'output logic neg,fit,meta,valid, output logic [17:0] vv, output logic [32:0] shift_mag'
    def block(name, code, neg, fit):
        return f"""module {name}({p},{o});
{code}assign {{neg,fit,meta,valid,vv,shift_mag}} = {{{neg},{fit},meta_ok,tuple_ok,v,s_mag}};
endmodule
"""
    def proof(candidate):
        return (block('old_ingress', old, '(z < 0)', "(z<=33'sd206542)") +
                block('new_ingress', candidate, 'ingress_neg', 'ingress_fit') +
                f"""module proof_ingress({p},output wire ok,output wire [54:0] oo,nn);
 old_ingress o(in_c,in_corr,in_m,in_shift,oo[54],oo[53],oo[52],oo[51],oo[50:33],oo[32:0]);
 new_ingress n(in_c,in_corr,in_m,in_shift,nn[54],nn[53],nn[52],nn[51],nn[50:33],nn[32:0]);
 assign ok=(oo==nn);
endmodule
""").encode()
    data['proof-exact.sv'] = proof(new)
    mutations = (
        ('omit-carry', 'ingress_lo[16] ? ingress_fit_1 : ingress_fit_0', 'ingress_fit_0'),
        ('clip-early', "16'd9934", "16'd9933"),
        ('sign-carry', "ingress_hi[16] && (!ingress_lo[16] || (ingress_hi != -17'sd1))",
         'ingress_hi[16]'),
    )
    for name, good, bad in mutations:
        if new.count(good) != 1:
            raise ValueError(f'mutation must have one exact match: {name}')
        data[f'proof-mut-{name}.sv'] = proof(new.replace(good, bad))
    for name, digest in GEN_FILES.items():
        check(data[name], name, digest)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True,
                        help='pinned public Mini U source directory')
    parser.add_argument('--out', type=Path, required=True, help='new scratch directory')
    args = parser.parse_args()
    out = args.out.resolve()
    base = args.base.resolve()
    if out.is_relative_to(HERE.parent.parent) or out.is_relative_to(base.parent.parent):
        parser.error('output must be outside both source checkouts')
    data = generate(base, (HERE/'ingress.patch').read_text())
    data['directed.sv'] = (HERE/'directed.sv').read_bytes()
    out.mkdir()
    for name, value in sorted(data.items()):
        (out/name).write_bytes(value)
        print(hashlib.sha256(value).hexdigest(), name)


if __name__ == '__main__':
    main()
