"""Independent stable edge/address/byte replay from original fixture plus actual fabric trace."""
import collections
import hashlib
import json
from pathlib import Path
import sys

fixture=json.loads(Path("src/fixture.json").read_text())
STOCK=0x31b00f5a
KINDS={0:"A",1:"B",2:"C",3:"P",4:"Q"}
def parse(path):
 lines=path.read_text().splitlines()
 sent=collections.Counter()
 retired=collections.Counter()
 ack=collections.Counter()
 old=None
 edge_order=0
 frontier={}
 readbacks={}
 e1=0
 e1c=0
 transaction_lines=[l.split() for l in lines if l.startswith(("N_REQ ","N_RET "))]
 original_ticks=[int(l[1]) for l in transaction_lines]
 assert original_ticks==sorted(original_ticks)
 transaction_lines.sort(key=lambda l:(int(l[1]),l[0]=="N_REQ"))
 ordered=[" ".join(l) for l in transaction_lines]+[l for l in lines if l.startswith("N_CPU_R ")]
 for line in ordered:
  tok=line.split()
  if tok[:1]==["N_REQ"]:
   _,edge,key,pan,seq,addr,data,mask=tok
   edge,key,pan,seq=map(int,(edge,key,pan,seq)); addr,data,mask=[int(x,16) for x in (addr,data,mask)]
   assert old is None and edge>=edge_order
   n=sent[key]; sent[key]+=1
   if key in (2,3,4):
    rec=fixture[KINDS[key]][n]
    div={2:64,3:24,4:16}[key]
    assert (addr,pan,seq)==(rec["addr"],n//div,n%div)
    assert (data,mask)==((0,0) if key==3 else (rec["word"],15))
   else:
    assert (addr,pan,seq,data,mask)==((0x1c00,1,3,0,0) if key==0 else (0x2804,2,4,0,0))
   if edge==edge_order:
    e1+=1
    if frontier[edge]==(2,1,0) and key in (0,1,3):e1c+=1
   old=(edge,key,pan,seq,addr)
   edge_order=edge
  if tok[:1]==["N_RET"]:
   _,edge,key,pan,seq,addr,data,ackbits=tok
   edge,key,pan,seq=map(int,(edge,key,pan,seq)); addr,data=[int(x,16) for x in (addr,data)]
   assert old==(edge-1,key,pan,seq,addr) and edge>edge_order
   n=retired[key]; retired[key]+=1
   assert data==(0 if key in (2,4) else fixture["P"][n]["word"] if key==3 else STOCK)
   ca,qa=[int(v) for v in ackbits]
   assert ca==(key==2 and n%64==63) and qa==(key==4 and n%16==15)
   if ca:ack["C"]+=1
   if qa:ack["Q"]+=1
   frontier[edge]=(key,ca,qa)
   old=None
   edge_order=edge
  if tok[:1]==["N_CPU_R"]:
   addr,data=[int(x,16) for x in tok[1:]]
   assert addr==4*len(readbacks) and addr not in readbacks
   readbacks[addr]=data
 assert old is None and sent==retired=={0:1,1:1,2:256,3:96,4:64}
 assert ack=={"C":4,"Q":4} and e1c==2
 expected={addr:STOCK for addr in range(0,0x4000,4)}
 touched=set()
 for k,ls in fixture.items():
  for rec in ls:
   addr,val=rec["addr"],rec["word"]
   expected[addr]=val
   touched.add(addr)
 assert len(touched)==368 and all(readbacks[i]==expected[i] for i in expected) and len(readbacks)==4096
 keep=[l for l in lines if l.startswith(("DIR_","A2_DESC_PASS","A2A_DIRECTED_AND_NOMINAL_PASS"))]
 assert len(keep)==10 and "A2A_DIRECTED_AND_NOMINAL_PASS" in keep
 assert keep[0]=="DIR_GUARD_PASS dma=88 cpu_fetch=10"
 return {"edge_records":sum(retired.values()), "retired":{KINDS[k]:i for k,i in sorted(retired.items())},
         "ack":dict(ack), "same_edge_replacements_total":e1,"c_last_ack_with_next_read":e1c,
         "byte_readback":4096*4,"distinct_C_Q_P_result_addresses":368,"directed":keep}

if __name__=="__main__":
 files=[Path(n) for n in sys.argv[1:]] or [Path("logical.log"),Path("macro.log")]
 a,b=[parse(p) for p in files]
 assert a==b and files[0].read_bytes()==files[1].read_bytes()
 print(json.dumps(a,sort_keys=True,indent=2))
