"""Elaborate coarse-grain RTLIL and check each intended macro boundary in Yosys."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {"base":(0,0,0), "reload":(1,0,1), "retain":(1,1,1)}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--profile",choices=PROFILES,default="base")
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    flags=" ".join(f"-G {key}={val}" for key,val in zip(("A_ONLY","RETAIN_A","DMA_E1"),PROFILES[args.profile]))
    # Source paths in the filelist are repository-relative. Run via local 'rtl' link in the output.
    (out/"rtl").symlink_to(ROOT/"rtl",target_is_directory=True)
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
    memories={}
    for parent,instance,width,depth,reads in (("core","u_operand",32,128,1),("fabric","u_sysram",32,4096,2)):
        cell=mods[top[parent]["type"]]["cells"][instance]
        mem=mods[cell["type"]]["cells"]["mem"]
        fields=("WIDTH","SIZE","RD_PORTS","WR_PORTS","RD_CLK_ENABLE","WR_CLK_ENABLE")
        params={key:int(mem["parameters"][key],2) for key in fields}
        if mem["type"]!="$mem_v2" or tuple(params.values())!=(width,depth,reads,1,(1<<reads)-1,1):
            raise ValueError(f"unexpected memory at {parent}.{instance}: {params}")
        memories[f"r4_soc.{parent}.{instance}"]=params
    core=mods[top["core"]["type"]]["cells"]
    dots=sorted(n for n,c in core.items() if c["type"].split("$")[0]=="r4_dot4")
    if len(dots)!=4:
        raise ValueError(f"expected four Dot4 lanes, got {dots}")
    summary={"profile":args.profile,"stage":"generic RTLIL before technology mapping","top":"r4_soc",
             "yosys":subprocess.check_output([eda,"yosys","-V"],text=True).strip(),
             "memories":memories,"dot4_instances":dots,"soc_children":{n:c["type"].split("$")[0] for n,c in top.items() if c["type"] in mods}}
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(f"{args.profile}: 128x32 1RW, 4096x32 1RW+1R, four Dot4, Yosys structural check PASS")

if __name__=="__main__":
    main()
