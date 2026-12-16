"""Generate source-derived A2+gate cuts; never modify the product checkout."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

PIN = "9796bb2eccb4771c404ca6f840f8cb461d099343"
SRC = {
    "fabric": ("front-end/rtl/soc/fabric/r4_fabric.sv",
        "c9a5a4ca69d0fe374aabe8fdecd7f23c0d0c4c65ad212f6342f9a3268ba879a6"),
    "issuer": ("front-end/rtl/gemm/dma/issuer/r4_issuer.sv",
        "43f1b1005b28a18d77808bd1077201746a6f326d1648741e2c066ecf58ebbb96"),
}

def one(s,a,b):
    assert s.count(a)==1, a
    return s.replace(a,b,1)

def header(s, added):
    return one(s,"\n);\n",",\n"+added+"\n);\n")

def fabric_a2(s):
    s = one(s, "module r4_fabric #", "module r4_fabric_a2 #")
    s = header(s, """    input logic rq_mode,
    input logic [31:0] base_p,end_p,base_q,end_q,
    input logic [2:0] d_kind""")
    s = one(s,"    wire c_locked = lock && in_footprints(c_addr, base_a, end_a, base_b, end_b, base_c, end_c);",
    """    function automatic logic rq_word(input logic [31:0] addr, lo, hi);
        return ram_word(addr) && addr >= lo && ({1'b0,addr}+33'd4)<={1'b0,hi};
    endfunction
    function automatic logic rq_footprints(input logic [31:0] addr,a0,a1,b0,b1,c0,c1,p0,p1,q0,q1,
                                          input logic enable_pq);
        return in_footprints(addr,a0,a1,b0,b1,c0,c1) ||
               (enable_pq && (in_range(addr,p0,p1) || in_range(addr,q0,q1)));
    endfunction
    wire c_locked = lock && rq_footprints(c_addr,base_a,end_a,base_b,end_b,base_c,end_c,
                                            base_p,end_p,base_q,end_q,rq_mode);""")
    s = one(s,"    wire d_permit = lock && (d_write ? in_range(d_addr, base_c, end_c) :\n                             (in_range(d_addr, base_a, end_a) || in_range(d_addr, base_b, end_b)));",
    """    wire d_permit_legacy = d_write ? in_range(d_addr,base_c,end_c) :
                                  (in_range(d_addr,base_a,end_a) || in_range(d_addr,base_b,end_b));
    logic d_permit_typed;
    always @* begin
        case(d_kind)
            3'd0: d_permit_typed = !d_write && rq_word(d_addr,base_a,end_a);
            3'd1: d_permit_typed = !d_write && rq_word(d_addr,base_b,end_b);
            3'd2: d_permit_typed =  d_write && rq_word(d_addr,base_c,end_c);
            3'd3: d_permit_typed = !d_write && rq_word(d_addr,base_p,end_p);
            3'd4: d_permit_typed =  d_write && rq_word(d_addr,base_q,end_q);
            default: d_permit_typed = 1'b0;
        endcase
    end
    wire d_permit = lock && (rq_mode ? d_permit_typed : d_permit_legacy);""")
    return one(s,
        "wire fetch_locked = lock && in_footprints(fetch_req_addr, base_a, end_a, base_b, end_b, base_c, end_c);",
        "wire fetch_locked = lock && rq_footprints(fetch_req_addr,base_a,end_a,base_b,end_b,base_c,end_c,\n                                            base_p,end_p,base_q,end_q,rq_mode);")

def issuer_a2(s):
    s = one(s, "module r4_issuer #", "module r4_issuer_a2 #")
    s = header(s, """    input logic rq_mode,
    input logic [31:0] base_p,end_p,base_q,end_q,
    input logic ax_valid,ax_overflow,ax_tag_ok,
    input logic [2:0] ax_kind,
    input logic [31:0] ax_addr,ax_data,
    input logic [7:0] ax_epoch,ax_panel,ax_seq,
    output logic ax_take,
    output logic [2:0] req_kind,ret_kind,
    output logic [7:0] req_epoch,req_panel,req_seq,ret_epoch,ret_panel,ret_seq,
    output logic [31:0] ret_addr,
    output logic ax_match,ax_ok""")
    s = one(s,"    typedef enum logic [1:0] {A_READ, B_READ, C_WRITE} kind_t;",
        "    typedef enum logic [2:0] {A_READ, B_READ, C_WRITE, P_READ, Q_WRITE} kind_t;")
    s = one(s,"        logic [7:0]  chunk;\n", "        logic [7:0]  chunk;\n        logic [7:0]  epoch,seq;\n")
    s = one(s,"    logic overflow;\n", """    logic overflow;
    logic kind_ok;
    wire candidate_write = rq_mode ? (candidate.kind==C_WRITE || candidate.kind==Q_WRITE) : want_w;
    wire record_write = record.kind==C_WRITE || (rq_mode && record.kind==Q_WRITE);
""")
    s = one(s,"        overflow    = want_w ? wa_overflow : ra_overflow;\n",
        """        overflow    = want_w ? wa_overflow : ra_overflow;
        candidate.epoch = 0;
        candidate.seq = 0;
        kind_ok = 1;
        if (rq_mode) begin
            candidate.addr = ax_addr;
            candidate.data = (ax_kind==C_WRITE || ax_kind==Q_WRITE) ? ax_data : 32'd0;
            candidate.panel = ax_panel;
            candidate.chunk = (ax_kind==A_READ || ax_kind==B_READ) ? 8'd0 : 8'hff;
            candidate.epoch = ax_epoch;
            candidate.seq = ax_seq;
            overflow = ax_overflow;
            case(ax_kind)
                A_READ: begin candidate.kind=A_READ; object_base=a;      object_end=end_a; end
                B_READ: begin candidate.kind=B_READ; object_base=b;      object_end=end_b; end
                C_WRITE:begin candidate.kind=C_WRITE;object_base=c;      object_end=end_c; end
                P_READ: begin candidate.kind=P_READ; object_base=base_p; object_end=end_p; end
                Q_WRITE:begin candidate.kind=Q_WRITE;object_base=base_q; object_end=end_q; end
                default:begin candidate.kind=A_READ; object_base=0;      object_end=0; kind_ok=0;end
            endcase
        end
""")
    s = one(s,"fault && record.kind==C_WRITE","fault && record_write")
    s = one(s,"matched_rsp && !err && record.kind==C_WRITE","matched_rsp && !err && record_write")
    s = one(s,"matched_rsp && !err && record.kind!=C_WRITE","matched_rsp && !err && !record_write")
    s = one(s,"wire examine = rst_n && !halt && !held && credit && (want_w || want_r);",
           "wire examine = rst_n && !halt && !held && credit &&\n                   (rq_mode ? (ax_valid && !dma_orphan) : (want_w || want_r));")
    s = one(s,"(want_w || candidate.chunk < 8'(chunks));",
           "(rq_mode ? (ax_tag_ok && kind_ok) : (want_w || candidate.chunk < 8'(chunks)));")
    s = one(s,"assign take_w = offer && want_w;","assign take_w = offer && candidate_write;")
    s = one(s,"assign take_r = offer && !want_w;","assign take_r = offer && !candidate_write;")
    s = one(s,"assign write = req && (held ? record.kind==C_WRITE : want_w);",
        "assign write = req && (held ? record_write : candidate_write);")
    s = one(s,"    assign dma_held = held;", """    assign ax_take = rq_mode && offer;
    assign ax_match = rq_mode && matched_rsp;
    assign ax_ok = ax_match && !err;
    assign req_kind = held ? record.kind : (offer ? candidate.kind : 3'd0);
    assign req_epoch = held ? record.epoch : (offer ? candidate.epoch : 8'd0);
    assign req_panel = held ? record.panel : (offer ? candidate.panel : 8'd0);
    assign req_seq = held ? record.seq : (offer ? candidate.seq : 8'd0);
    assign ret_kind = record.kind;
    assign ret_epoch = record.epoch;
    assign ret_panel = record.panel;
    assign ret_seq = record.seq;
    assign ret_addr = record.addr;

    assign dma_held = held;""")
    s = one(s,"dma_diag_valid && want_w","dma_diag_valid && candidate_write")
    s = one(s,"dma_diag_write = record.kind==C_WRITE;","dma_diag_write = record_write;")
    return one(s,"dma_diag_write = want_w;","dma_diag_write = candidate_write;")

def main(repo):
    for kind,(p,digest) in SRC.items():
        raw = subprocess.check_output(["git","-C",repo,"show",f"{PIN}:{p}"])
        assert sha256(raw).hexdigest()==digest
        Path("r4_"+kind+".sv").write_bytes(raw)
        a2 = {"fabric":fabric_a2,"issuer":issuer_a2}[kind](raw.decode())
        Path("r4_"+kind+"_a2.sv").write_text(a2)

if __name__=="__main__":
    main(sys.argv[1])
