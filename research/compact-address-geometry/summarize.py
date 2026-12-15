import collections, hashlib, json, re
from pathlib import Path
hashsha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
ref="1074658ef56503b132f2f2fd08a37d360753b3331087deef86430d8fabbdf34b"
assert hashsha("ref/r4_core.sv")==ref
sat={}
for log in ["sat-compact64.log","sat-compat32.log"]:
 data=Path(log).read_text()
 assert data.count("no model found: SUCCESS!")==1 and data.count("model found: FAIL!")==1
 sat[log]={"sha256":hashsha(log),"all_bit_equivalence":"pass","wrong_rm_high_bit_control":"falsified"}
a={"reference_core_sha256":ref,
   "method":{"fpga":"Yosys 0.71+245 db1aa28dd + Slang + ABC9 xc7 flat no pads or clock buffers, one opaque SRAM22. A_ONLY=RETAIN_A=1", "formal":sat, "asic":"same profile Yosys ABC 9T SS, ideal 12 ns prewire OpenSTA 2.6.0, no SRAM outputs timed, not signoff"},
   "support_rtl_sha256":{n:hashsha(Path("ref")/n) for n in ['r4_a_pack.svh', 'r4_dot4.sv', 'r4_operand_sram.sv', 'rv_fifo.sv', 'sram22.sv']},
   "arms":{}}
def alias(m,name):
    q=m["cells"][name]["connections"]["Q"][0]
    return sorted(f"{k}[{x['bits'].index(q)}]" for k,x in m["netnames"].items() if q in x["bits"] and not x["hide_name"])
for v in ["ref","f","g","fg","common"]:
    p=Path(v)
    l=(p/"synth.log").read_text()
    assert "Executing ABC9." in l and "Found and reported 0 problems." in l
    m=json.loads((p/"map.json").read_text())["modules"]["r4_core"]
    c=collections.Counter(x["type"] for x in m["cells"].values())
    a["arms"][v]={"source_sha256":hashsha(p/"r4_core.sv"),"map_sha256":hashsha(p/"map.json"),"LUT":sum(c["LUT"+str(i)] for i in range(1,7)),"FF":sum(n for t,n in c.items() if t.startswith("FD")),**{t:c[t] for t in ["DSP48E1","RAM32M","MUXF7","MUXF8","CARRY4","sram22_128x32m4w8"]}}
    def src(x):return x["attributes"]["src"].split("|",1)[0]
    a["arms"][v]["DSP_rtl_source"]=dict(sorted(collections.Counter(src(x) for x in m["cells"].values() if x["type"]=="DSP48E1").items()))
    assert c["RAM32M"]==13 and c["sram22_128x32m4w8"]==1 and sum(vv for k,vv in a["arms"][v]["DSP_rtl_source"].items() if k.startswith("r4_dot4.sv"))==16
    for srcf in ["r4_a_pack.svh","r4_dot4.sv","r4_operand_sram.sv","rv_fifo.sv","sram22.sv","mapped.ys"]:
        assert hashsha(p/srcf)==hashsha(Path("ref")/srcf)
    if v!="f":
        sta=(p/"sta.log").read_text()
        assert "STA_SCREEN_FINISHED" in sta and not re.search(r"^Error:|^Warning:",sta,re.M)
        stats=json.loads((p/"cells.json").read_text())["modules"]["\\r4_core"]
        m=json.loads((p/"sky130.json").read_text())["modules"]["r4_core"]
        assert stats["num_cells_by_type"]["sram22_128x32m4w8"]==1
        assert hashsha(p/"ss.lib")=="fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42"
        rr={}
        for tag,ns,nt,x,y,sl in re.findall(r"^REPORT max (\w+) (\d+) (\d+)\n.*?^Startpoint: (\S+).*?^Endpoint: (\S+).*?^\s*(-?\d+\.\d+)\s+slack",sta,re.M|re.S):
            rr[tag]={"source_pins":int(ns),"sink_pins":int(nt),"worst_setup_slack_ns":float(sl),"launch":alias(m,x),"capture":alias(m,y)}
        assert len(rr)==8
        a["arms"][v]["asic"]={"lib_sha256":hashsha(p/"ss.lib"),"map_sha256":hashsha(p/"mapped.v"),"cell_count_without_macro":stats["num_cells"]-1,"stdcell_area_um2":stats["area"],"setup_tns_ns":float(re.search(r"^tns (-?\d+\.\d+)",sta,re.M)[1]),"paths":rr}
Path("geom-summary.json").write_text(json.dumps(a,indent=2)+"\n")
