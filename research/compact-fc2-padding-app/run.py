#!/usr/bin/env python3
"""Paired DA20261 Optdigits application test. Builds in a new directory only."""
import argparse
import concurrent.futures as cf
from pathlib import Path
import hashlib, json, re, shlex, subprocess, sys, tempfile

HERE=Path(__file__).resolve().parent
PIN="508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb"
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument("repo",type=Path)
ap.add_argument("out",type=Path)
ap.add_argument("--ref",default=PIN,help="read Git blobs at this revision, each must match sources.tsv")
ap.add_argument("--eda",default="ic-eda verilator",help="Verilator command, e.g. verilator")
ap.add_argument("--batch",nargs="+",choices=("probe","1","32"),default=["probe","32","1"])
args=ap.parse_args()
out=args.out.resolve(); out.mkdir(exist_ok=False,parents=True)
src=out/'src'; source=args.repo.resolve()
log={}
for line in (HERE/'sources.tsv').read_text().splitlines():
    digest,rel=line.split('\t')
    dest=src/rel
    blob=subprocess.check_output(["git","-C",str(source),"show",f"{args.ref}:{rel}"])
    if hashlib.sha1(b"blob "+str(len(blob)).encode()+b"\0"+blob).hexdigest()!=digest:
        raise ValueError(f"wrong pinned input: {rel}")
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(blob)
    log[rel]=hashlib.sha256(blob).hexdigest()
if len(log)!=108: raise ValueError("incorrect inventory size")
obj=out/"obj"
dp=src/"front-end/dv/tb/tb_compact_mlp.sv"
tb=out/"tb_compact_mlp.sv"
text=dp.read_text()
for a,b in [
    ("int rows, phase","int width;\n    int rows, phase"),
    ("0:32*67-1","0:32*69-1"),
    ("        wait(loaded);",'        wait(loaded);\n        if (!$value$plusargs("WIDTH=%d",width) || !(width inside {10,12})) $fatal(1,"width");'),
    ("rows*67-1","rows*(57+width)-1"),("stride=10;","stride=width;"),
    ("oracle_start=66;","oracle_start=56+width;"),
    ("expected[66*rows+printed]","expected[(56+width)*rows+printed]")]:
    if text.count(a)!=1: raise ValueError(a)
    text=text.replace(a,b)
tb.write_text(text)
cmd=shlex.split(args.eda)+[
    "--binary","--timing","--assert","-j","3","--top-module","tb_compact_mlp",
    "-Wno-fatal","-Wno-WIDTHEXPAND","-Wno-WIDTHTRUNC","-Wno-TIMESCALEMOD",
    "-MAKEFLAGS","VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=",
    "--Mdir",str(obj),"--timescale","1ns/1ps","-Idv/tb","-DR4_MACRO_SIM","-f","rtl/compact.f",
    "../vendor/sky130-sram/sram22/sram22_128x32m4w8.v",
    "../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v",str(tb)]
with (out/"build.log").open("w") as f:
    subprocess.run(cmd,cwd=src/"front-end",stdout=f,stderr=subprocess.STDOUT,check=True,timeout=600)
tools={tool:subprocess.check_output(cmd,text=True).splitlines()[0] for tool,cmd in (
    ("verilator",shlex.split(args.eda)+["--version"]),("clang",["clang","--version"]),("lld",["ld.lld","--version"]))}
(out/"manifest.json").write_text(json.dumps(dict(pin=PIN,selected_ref=args.ref,tool_versions=tools,
    generated_tb_sha256=hashlib.sha256(tb.read_bytes()).hexdigest(),
    simulator_sha256=hashlib.sha256((obj/"Vtb_compact_mlp").read_bytes()).hexdigest(),
    source_sha256=log),indent=2)+"\n")
app=src/'software/apps/optdigits_mlp'
sys.path.insert(0,str(src/'front-end/dv'))
from sequences.optdigits import read_test,ram_image,bytes_i8
from env.scoreboard import golden
def run(argv,cwd,timeout=120):
    cmd=list(map(str,argv))
    r=subprocess.run(cmd,cwd=cwd,check=False,timeout=timeout,capture_output=True,text=True)
    if r.returncode: raise RuntimeError((cmd,r.returncode,r.stdout,r.stderr))
    return r.stdout+r.stderr
def require(x,msg): 
    if not x: raise ValueError(msg)
def replace(s,a,b):
    require(s.count(a)==1,a)
    return s.replace(a,b)
def sha(x): return hashlib.sha256(x).hexdigest()
def hexwords(p,b):
    require(len(b)%4==0,'word sequence')
    p.write_text(''.join(f'{int.from_bytes(b[i:i+4],"little"):08x}\n' for i in range(0,len(b),4)))
def fw(case):
    name,n,base=case
    work=out/name
    work.mkdir(exist_ok=True)
    text=(app/'mlp.c').read_text()
    if base!=0x3000: text=replace(text,'W2 = 0x3000',f'W2 = {base:#x}')
    if name=='mixed':
        text=replace(text,'if (!rows || rows>32 || cpu>3) return 10;', 'if (!rows || rows>32 || (cpu>3 && cpu!=4)) return 10;')
        text=replace(text,'layer(rows,32,64,W1,CPU_W1T,cpu);','layer(rows,32,64,W1,CPU_W1T,cpu==4 ? 0 : cpu);')
        text=replace(text,'layer(rows,10,32,W2,CPU_W2T,cpu);','layer(rows,10,32,W2,CPU_W2T,cpu==4 ? (rows==1 ? 1 : 0) : cpu);')
    if n!=10: 
        text=replace(text, 'layer(rows,10,32,W2,CPU_W2T,cpu);',f'layer(rows,{n},32,W2,CPU_W2T,cpu);')
        text=replace(text, 'scores+=10',f'scores+={n}')
    c=work/'mlp.c';c.write_text(text)
    opts=['clang','--target=riscv32-unknown-elf','-fuse-ld=lld','-march=rv32ic_zicsr','-mabi=ilp32','-Os','-ffreestanding','-fno-builtin','-fno-stack-protector','-msmall-data-limit=0','-nostdlib','-ffunction-sections','-fdata-sections','-DR4_DEMO45','-DMLP_RESEARCH_ABI','-DMLP_ROWWISE_ACTIVATION','-DHIDDEN_SHIFT=6']
    sdk=src/'software/sdk';bsp=sdk/'bsp'
    opts+=['-I'+str(bsp),'-I'+str(sdk/'include'),'-Wl,--gc-sections,--no-relax,--wrap=main,-Map,firmware.map','-T',bsp/'ram.ld','-T',sdk/'host.ld',bsp/'start.S',app/'job-identified.c',sdk/'runtime.c',sdk/'memory.c',c,'-o','firmware.elf']
    (work/'compile.json').write_text(json.dumps(list(map(str,opts)))+'\n')
    run(opts,work)
    run(['llvm-objcopy','-O','binary','firmware.elf','firmware.bin'],work)
    syms=run(['llvm-nm','-n','firmware.elf'],work)
    bss=int(re.search(r'^([0-9a-f]+) \w __bss_end$',syms,re.M)[1],16)
    require(bss<=0xb00,f'BSS {bss:x}')
    b=(work/'firmware.bin').read_bytes()
    print('BUILD',name,n,hex(base),len(b),hex(bss),sha(b),flush=True)
    return b
def go(case,cases,key):
    name,n,base=case
    work=out/name
    f=fw(case)
    rowsout=[]
    with tempfile.TemporaryDirectory(prefix=str(key)+'.',dir=work) as td:
        p=Path(td)
        for start,m in cases:
            require(start+m<=len(raw),'shape range')
            mm=4 if name=='mixed' else 0
            img=ram_image(f,weights,transposed,q,raw,truth,start,m,mm,False,preload_transposed=True)
            if base!=0x3000:
                require(base==0x3c00 and 0x3bc0<=base and base+32*n<=0x4000,'W2 region')
                img[0x3000:0x3140]=bytes([0xa5])*320
                img[base:base+32*n]=bytes_i8([row+[0]*(n-10) for row in q['w2']])
            answers=refs[start:start+m]
            expected=b''.join(t[i]+(bytes(4*(n-10)) if i==3 else b'') for i in range(5) for t,_ in answers)
            hexwords(p/'ram.hex',img);hexwords(p/'gold.hex',expected)
            try:
                log=run([out/'obj/Vtb_compact_mlp','+IMAGE=ram.hex','+GOLD=gold.hex',f'+WIDTH={n}','+verilator+seed+73'],p)
            except RuntimeError as e:
                (work/f'FAILED-{key}-{start}-{m}.log').write_text(repr(e)); raise
            stages={int(a):int(c) for a,_,c in re.findall(r'^COMPACT_OCR_STAGE marker=(\d+) tick=(\d+) cycles=(\d+)$',log,re.M)}
            launches={int(layer):[int(x),int(y),int(z)] for layer,x,y,z in re.findall(r'^COMPACT_FC layer=(\d+) starts=(\d+) dones=(\d+) dma=(\d+)$',log,re.M)}
            z=re.search(r'^COMPACT_OCR_BATCH rows=(\d+) cycles=(\d+)$',log,re.M)
            require(z and int(z[1])==m and set(stages)==set(range(2,7)) and int(z[2])==sum(stages.values()),'complete and sum')
            require(launches.keys()=={1,2} and all(launches[i][:2]==([0,0] if name=='mixed' and i==2 and m==1 else [1,1]) for i in (1,2)), 'exact dispatch')
            rowsout.append(dict(start=start,m=m,cycles=int(z[2]),phase=stages,fc=launches,expected_sha256=sha(expected),image_sha256=sha(img),matching_labels=sum(x[1]==truth[start+j][-1] for j,x in enumerate(answers))))
            if len(cases)<100: (work/f'{key}-{start}-{m}.log').write_text(log)
    report=dict(name=name,width=n,base=hex(base),fw_sha256=sha(f),rows=rowsout,images=sum(r['m'] for r in rowsout),matching_labels=sum(r['matching_labels'] for r in rowsout),cycles=sum(r['cycles'] for r in rowsout),fc2=sum(r['phase'][5] for r in rowsout))
    (work/f'{key}.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',key,name,report['images'],report['cycles'],report['fc2'],flush=True)
    return report
q=json.loads((app/'model.json').read_text())
raw,truth=read_test(app/'data/uci.zip')
refs=[golden(t[:-1],q) for t in truth]
weights=[bytes_i8(q[name]) for name in ('w1','w2')]
transposed=[bytes_i8(zip(*q[name])) for name in ('w1','w2')]
variants=[('original',10,0x3000),('relocated',10,0x3c00),('padded',12,0x3c00),('mixed',10,0x3000)]
smoke=[(0,1),(37,1),(637,1),(0,8),(0,32)]
for key in args.batch:
    cases=smoke if key=="probe" else [(i,min(int(key),len(raw)-i)) for i in range(0,len(raw),int(key))]
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        reports=list(ex.map(lambda v:go(v,cases,key),variants))
    for row_group in zip(*(x["rows"] for x in reports),strict=True):
        if len({(r["start"],r["m"],r["matching_labels"]) for r in row_group})!=1:
            raise ValueError("workload mismatch")
    (out/f"report-{key}.json").write_text(json.dumps(reports,indent=2)+"\n")

