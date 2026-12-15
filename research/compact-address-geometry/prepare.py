from pathlib import Path
from shutil import copyfile
import hashlib
import sys
root=Path(sys.argv[1])
src=Path(sys.argv[2])
assert hashlib.sha256((src/"r4_core.sv").read_bytes()).hexdigest()=="1074658ef56503b132f2f2fd08a37d360753b3331087deef86430d8fabbdf34b"
support_hashes={'r4_a_pack.svh': '061e741c6a6fa2b34babebb12d111555e8eff87f31b26b63552d73c23ffaf2c2', 'r4_dot4.sv': '4fa8f92df31451d5ea2f8623827fc190d650c0e584c64b7936059db9564b1061', 'r4_operand_sram.sv': 'd4023889415e4ac6720364ca4e4d4332a6e043779e7744581d3cad45bb503b04', 'rv_fifo.sv': 'b500191d334336d86cf01f76037deee41140067eac67862cf3161023b7bb6084', 'sram22.sv': '18876c6242e5a05114428a280d34367d652b2f99cfa253578489310c614713b8'}
for n, digest in support_hashes.items():
    assert hashlib.sha256((src/n).read_bytes()).hexdigest()==digest, n
base=(src/"r4_core.sv").read_text()
fhelpers="""
    function automatic logic [9:0] a_length(input logic [3:0] rows,
                                             input logic [KB_W:0] depth);
        logic [9:0] d, lo, hi;
        d = 10'(depth);
        lo = (rows[0] ? d : 10'd0) + (rows[1] ? (d << 1) : 10'd0);
        hi = (rows[2] ? (d << 2) : 10'd0) + (rows[3] ? (d << 3) : 10'd0);
        return lo + hi;
    endfunction
"""
ghelpers="""
    wire [10:0] geom_k = 11'(rk);
    wire [10:0] row_stride[0:7];
    assign row_stride[0] = 11'd0;
    assign row_stride[1] = geom_k;
    assign row_stride[2] = geom_k << 1;
    assign row_stride[3] = row_stride[2] + geom_k;
    assign row_stride[4] = geom_k << 2;
    assign row_stride[5] = row_stride[4] + geom_k;
    assign row_stride[6] = row_stride[3] << 1;
    assign row_stride[7] = (geom_k << 3) - geom_k;
"""
gcommon="""    // High bit extends the common row offsets without changing any rm bits.
    wire [9:0] common_a_length = 10'(row_stride[rm[2:0]]) + (rm[3] ? 10'(geom_k << 3) : 10'd0);
"""
def edit(s,b,a):
    assert s.count(b)==1,b
    return s.replace(b,a)
for arm in ("ref", "f", "g", "fg", "common"):
    p=root/arm
    p.mkdir()
    for n in ("r4_a_pack.svh","r4_dot4.sv","r4_operand_sram.sv","rv_fifo.sv","sram22.sv"):
        copyfile(src/n,p/n)
    copyfile(Path(__file__).with_name("mapped.ys"),p/"mapped.ys")
    s=base
    if arm in ("f","fg"):
        s=edit(s,"    // Admission counts",fhelpers+"\n    // Admission counts")
        s=edit(s,"state==LOAD_A ? rm*rk","state==LOAD_A ? a_length(rm, rk)")
    if arm in ("g","fg","common"):
        s=edit(s,"    // Admission counts",ghelpers+(gcommon if arm=="common" else "")+"\n    // Admission counts")
        s=edit(s,"11'(i)*11'(rk)+11'(kb)+11'(t)","row_stride[i]+11'(kb)+11'(t)")
    if arm=="common":
        s=edit(s,"state==LOAD_A ? rm*rk","state==LOAD_A ? common_a_length")
    (p/"r4_core.sv").write_text(s)
miter="""module exact_math #(
    parameter bit A_ONLY=1,
    localparam int KB_W=A_ONLY ? 6 : 5
)(
    input [KB_W:0] rk,
    input [KB_W-1:0] kb,
    input [3:0] rm, rn,
    input [2:0] kg,
    input load_a,
    output f_ok, g_ok, common_ok, weak_ok
);
"""+fhelpers+ghelpers+gcommon+"""
    wire [9:0] other = (A_ONLY ? kg*rn : rk*rn);
    wire [9:0] orig_frame = load_a ? rm*rk : other;
    wire [9:0] f_frame = load_a ? a_length(rm, rk) : other;
    wire [9:0] c_frame = load_a ? common_a_length : other;
    wire [31:0] lanes_ok;
    for(genvar i=0;i<8;i++) begin : coords
        for(genvar t=0;t<4;t++) begin : k_lane
            localparam int A = 4*i+t;
            wire [10:0] original = 11'(i)*11'(rk)+11'(kb)+11'(t);
            wire [10:0] new_word = row_stride[i]+11'(kb)+11'(t);
            assign lanes_ok[A] = original==new_word;
        end
    end
    assign f_ok = orig_frame==f_frame;
    assign g_ok = &lanes_ok;
    assign common_ok = orig_frame==c_frame;
    assign weak_ok = orig_frame == (load_a ? (10'(row_stride[rm[2:0]])) : other);
endmodule
"""
(root/"miter.sv").write_text(miter)
