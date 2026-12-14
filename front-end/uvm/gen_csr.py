"""Translate Compact's existing register schema to a packed SV constant table."""
import csv
from pathlib import Path


def generate(repo: Path, dest: Path):
    with (repo / 'report/vplan/compact-csr.csv').open() as f:
        rows = list(csv.DictReader(f))
    if [int(r["offset"], 0) for r in rows] != list(range(0, 100, 4)):
        raise ValueError('Compact CSR offset drift')
    lines = []
    for col, name in [('name', 'CSR_NAME'), ('access', 'CSR_ACCESS'),
                      ('reset', 'RESET'), ('field_mask', 'FIELD_MASK'),
                      ('write_mask', 'WRITE_MASK')]:
        st = col in ('name', 'access')
        kind = 'string' if st else 'bit [31:0]'
        vs = [f'"{r[col].replace("RW1C", "W1C")}"' if st else f"32'h{int(r[col],0):08x}" for r in rows]
        lines.append(f"localparam {kind} {name}[25] = '{{" + ', '.join(vs) + '};')
    (dest / 'csr_table.svh').write_text('\n'.join(lines) + '\n')
