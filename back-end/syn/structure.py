"""Elaborate coarse-grain RTLIL and check each intended macro boundary in Yosys."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
PROFILES = {"base":(0,0,0), "reload":(1,0,1), "retain":(1,1,1)}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--profile",choices=PROFILES,default="base")
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    flags=" ".join(f"-G {key}={val}" for key,val in zip(("A_ONLY","RETAIN_A","DMA_E1"),PROFILES[args.profile]))
    # Source paths in the filelist are relative to front-end. Run via local 'rtl' link in the output.
    (out/"rtl").symlink_to(ROOT/"front-end/rtl",target_is_directory=True)
    script=f"""read_slang --keep-hierarchy --top r4_soc {flags} -f rtl/soc.f
hierarchy -check -top r4_soc
proc
opt
memory_dff
memory_share
memory_collect
opt
check -assert
stat
write_json structure.json
"""
    (out/"run.ys").write_text(script)
    eda=ROOT/"tools/eda"
    subprocess.run([eda,"yosys","-Q","-q","-l","yosys.log","run.ys"],cwd=out,check=True)
    mods=json.loads((out/"structure.json").read_text())["modules"]
    top=mods["r4_soc"]["cells"]
    catalog=json.loads((ROOT/"back-end/macros/manifest.json").read_text())
    contracts={entry["instance"]:entry for entry in catalog["candidates"] if "pins" in entry}
    memories={}
    macro_ports={}
    for parent,instance,width,depth,reads in (("core","u_operand",32,128,1),("fabric","u_sysram",32,4096,2)):
        path=f"r4_soc.{parent}.{instance}"
        contract=contracts[path]
        cell=mods[top[parent]["type"]]["cells"][instance]
        wrapper=mods[cell["type"]]
        ports={pin:{"width":len(port["bits"]),"direction":port["direction"]} for pin,port in wrapper["ports"].items()}
        outputs=set(contract["output_pins"])
        declared={pin:{"width":bits,"direction":"output" if pin in outputs else "input"}
                  for pin,bits in contract["pins"].items()}
        if cell["type"].split("$")[0]!=contract["module"] or not outputs.issubset(ports) or ports!=declared:
            raise ValueError(f"elaborated module or pins differ from the macro manifest at {path}")
        macro_ports[path]=ports
        mem=wrapper["cells"]["mem"]
        fields=("WIDTH","SIZE","RD_PORTS","WR_PORTS","RD_CLK_ENABLE","WR_CLK_ENABLE",
                "RD_CLK_POLARITY","WR_CLK_POLARITY")
        params={key:int(mem["parameters"][key],2) for key in fields}
        clocked_reads=(1<<reads)-1
        if mem["type"]!="$mem_v2" or tuple(params.values())!=(width,depth,reads,1,clocked_reads,1,clocked_reads,1):
            raise ValueError(f"unexpected memory at {parent}.{instance}: {params}")
        signals=mem["connections"]
        clock=wrapper["ports"]["clk"]["bits"]
        if signals["RD_CLK"]!=clock*reads or signals["WR_CLK"]!=clock:
            raise ValueError(f"memory ports use a different clock at {path}")
        enables=signals["WR_EN"]
        byte_lanes=[enables[i:i+8] for i in range(0,width,8)]
        if (len(enables)!=width or not all(isinstance(bit,int) for bit in enables)
                or len(set(enables))!=4 or any(len(set(lane))!=1 for lane in byte_lanes)):
            raise ValueError(f"unexpected byte write enables at {path}")
        memories[path]=params
    core=mods[top["core"]["type"]]["cells"]
    dots=sorted(n for n,c in core.items() if c["type"].split("$")[0]=="r4_dot4")
    if len(dots)!=4:
        raise ValueError(f"expected four Dot4 lanes, got {dots}")
    summary={"profile":args.profile,"stage":"generic RTLIL before technology mapping","top":"r4_soc",
             "yosys":subprocess.check_output([eda,"yosys","-V"],text=True).strip(),
             "memories":memories,"macro_ports":macro_ports,"dot4_instances":dots,"soc_children":{n:c["type"].split("$")[0] for n,c in top.items() if c["type"] in mods}}
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(f"{args.profile}: 128x32 1RW, 4096x32 1RW+1R, four Dot4, Yosys structural check PASS")

if __name__=="__main__":
    main()
