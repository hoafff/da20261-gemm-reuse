"""Construct explicit arbitrary-current-state and reset cuts from locked source."""
from pathlib import Path
import re

def one(s, old, new):
    assert s.count(old)==1, old
    return s.replace(old,new,1)

def port(s,d):
    return one(s,"\n);\n",",\n"+d+"\n);\n")

F = "turn_dma p0_valid p0_dma p0_read c_guard d_guard fetch_rsp_valid fetch_rsp_error".split()
def cut(src,kind,name,ax):
    orig = "r4_"+kind+("_a2" if ax else "")
    src = one(src,"module "+orig+" #","module "+name+" #")
    start="always_ff @(posedge clk or negedge rst_n) begin"
    before,after=src.split(start)
    if kind=="fabric":
        before=port(before,"    input logic [7:0] cut_q,\n    input logic [31:0] p0_q,p1_q,\n    output logic [7:0] cut_d,\n    output logic [63:0] cut_mem")
        before=one(before,"    logic [31:0] p0_q, p1_q;\n","")
        before+= "\n    assign {"+",".join(F)+"} = cut_q;\n"
        before,n = re.subn(r"    r4_system_sram u_sysram \(\n.*?\n    \);", """    assign cut_mem = {clk,ce0,wr,word_index,mask,wd,ce1,fetch_req_addr[13:2]};""",before,flags=re.S)
        assert n==1, n
        for i,f in enumerate(F):
            after,n=re.subn(r"\b"+f+r"\s*<=",f"cut_d[{7-i}] =",after)
            assert n==(3 if f in ('p0_valid','c_guard','d_guard') else 2),(f,n)
        defaults="    cut_d=cut_q;"
        anchor="end"
    else:
        before=port(before,"    input logic [83:0] cut_q,\n    output logic [83:0] cut_d"+(",\n    output logic [16:0] cut_added_d" if ax else ""))
        before=one(before,"    record_t record,candidate;\n","    record_t record,candidate,record_d;\n")
        before+="\n    assign {held,debt} = cut_q[83:82];\n"
        if ax:
            before+="    assign record = {1'b0,cut_q[81:0],16'b0};\n"
            before+="    assign cut_d[81:0] = record_d[97:16];\n"
            before+="    assign cut_added_d = {record_d[98],record_d[15:0]};\n"
        else:
            before+="    assign record = cut_q[81:0];\n    assign cut_d[81:0] = record_d;\n"
        for f,target in (("held","cut_d[83]"),("debt","cut_d[82]"),("record","record_d")):
            after,n=re.subn(r"\b"+f+r"\s*<=",target+" =",after)
            assert n==2,(f,n)
        defaults="    cut_d[83:82]=cut_q[83:82]; record_d=record;"
    return before+"    always_comb begin\n    "+defaults+after

def io(src):
    header=src.split(")(\n",1)[1].split("\n);",1)[0]
    result={}
    for raw in header.split(","):
        raw=raw.strip()
        match=re.match(r"^(input|output) logic\s*(\[\d+:\d+\])?\s*(\w+)$",raw)
        if match:
            direction,width,name=match.groups()
            width=width or ""
        else:
            assert re.fullmatch(r"\w+",raw),raw
            name=raw
        assert name not in result,name
        result[name]=(direction,width)
    return result

def make_miter(kind,base,ax):
    a,b=io(base),io(ax)
    extra=set(b)-set(a)
    assert all(a[x]==b[x] for x in a)
    params="parameter E1=0"
    inp=[]
    core=[]
    ors=[]
    checks=[]
    aw=[]
    bw=[]
    for name,(direction,width) in a.items():
        if direction=="input":
            inp.append(f"input {width} {name}")
            aw.append(f".{name}({name})")
            bw.append(f".{name}({name})")
        else:
            core.append(f"wire {width} a_{name},b_{name};")
            aw.append(f".{name}(a_{name})")
            bw.append(f".{name}(b_{name})")
            checks.append(f"(a_{name}==b_{name})")
    for name in sorted(extra):
        direction,width=b[name]
        if direction=="input":
            if name=="rq_mode":
                bw.append(".rq_mode(1'b0)")
            else:
                inp.append(f"input {width} {name}")
                bw.append(f".{name}({name})")
        else:
            core.append(f"wire {width} b_{name};")
            bw.append(f".{name}(b_{name})")
            if name=="cut_added_d":
               checks.append("(b_cut_added_d==17'b0)")
    control=".E1(E1),.TK(E1?64:32)" if kind=="issuer" else ".DMA_E1(E1)"
    core.append(f"{kind}_old_cut #({control}) x("+",".join(aw)+");")
    core.append(f"{kind}_a2_cut #({control}) y("+",".join(bw)+");")
    core.append("assign equivalent = "+" && ".join(checks)+";")
    field={"issuer":"cut_d","fabric":"cut_mem"}[kind]
    negative=f"(a_{field}==(b_{field} ^ 1))"
    assert f"(a_{field}==b_{field})" in checks
    core.append("assign sensitivity = "+" && ".join([x if x!=f"(a_{field}==b_{field})" else negative for x in checks])+";")
    return (f"module {kind}_miter #({params})(\n"+",\n".join(inp+["output equivalent,sensitivity"])+
           "\n);\n"+"\n".join(core)+"\nendmodule\n")

for k in ("fabric","issuer"):
    old=cut(Path(f"r4_{k}.sv").read_text(),k,f"{k}_old_cut",False)
    ax=cut(Path(f"r4_{k}_a2.sv").read_text(),k,f"{k}_a2_cut",True)
    Path(f"{k}_cut.sv").write_text(old+ax+make_miter(k,old,ax))
