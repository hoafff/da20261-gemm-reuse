"""Stage verified Mini U source and proof-only substitutions outside the checkout."""
from pathlib import Path
import argparse
import hashlib
import sys

HERE = Path(__file__).resolve().parent


def once(src, before, after):
    if src.count(before) != 1:
        raise ValueError(f"expected exactly one source match: {before!r}")
    return src.replace(before, after)


def generate():
    source = {f.name: f.read_bytes() for f in HERE.iterdir()
              if f.suffix in {".sv", ".svh"}}
    rtl = source["rawq_u.sv"].decode()
    r = source["rawq_reduce.sv"].decode()
    serial = once(rtl, "endmodule\n", source["serial.svh"].decode()+"endmodule\n")
    order = once(rtl, "endmodule\n", source["order.svh"].decode()+"endmodule\n")
    order = once(order, "wire [7:0] q_byte;",
                 "wire [7:0] q_byte = f_abstract_byte; wire [7:0] f_bound_q;")
    order = once(order, ".qb(q_byte)", ".qb(f_bound_q)")
    pack_mut = once(rtl, "out_data<={b,partial}", "out_data<={partial,b}")
    return source | {
        "serial.sv": serial.encode(), "order.sv": order.encode(),
        "serial_mut.sv": once(serial, "sum_next = acc + (xrem[0]",
                              "sum_next = acc + (xrem[1]").encode(),
        "order_mut.sv": once(order, "out_data<={b,partial}",
                             "out_data<={partial,b}").encode(),
        "pack_mut.sv": pack_mut.encode(),
        "reduce_mut.sv": once(r, "t+32'd1+(32'd1<<sh)",
                              "t+32'd0+(32'd1<<sh)").encode(),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    where = args.out.resolve()
    if where.is_relative_to(HERE.parent.parent):
        sys.exit("choose an empty scratch destination outside the repo")
    where.mkdir()
    for name, data in sorted(generate().items()):
        (where / name).write_bytes(data)
        print(hashlib.sha256(data).hexdigest(), name)


if __name__ == "__main__":
    main()
