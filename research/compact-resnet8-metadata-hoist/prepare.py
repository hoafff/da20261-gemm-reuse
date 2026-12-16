#!/usr/bin/env python3
from pathlib import Path as P
from argparse import ArgumentParser
import hashlib,re,struct
assert __debug__
H=lambda b:hashlib.sha256(b).hexdigest()
ELFS={'base':'42b90e66a86cd932bd94f14e425229540354376b16c2f92a4e4ea2638575cfaa',
      'hoist':'0c28ecd48d713c1b9ea827db5a111c03fc4ab636596f7d915cee3647c2633a39'}
HEX={('base','D1'):'c4c681ae88cc24b56d9e549a8036e653a63973e83580e22e0f1783287d160cbb',
     ('base','CPU'):'3da0858d6453104e56d3d6d70823f0a39527ddbb0328b38b8e957fa0ad33034b',
     ('hoist','D1'):'de0c867fc8cbed671c611b6171327cca49a36dfeddbe83a147c94694c95a9148',
     ('hoist','CPU'):'1892f87c8eac92e97ff085169ec15b9ed9164d35f8ebc17dec2314d7ae8c78d9'}
EXE_SHA='9139d4a5928f8d731e58a865537a836c47b077c2b22e0bbc3a93b086a4062b88'
BASE_BIN='6e131f5f89b8db6915eccccecba8bc4da485015e7294948f459b6427352f1748'
NEW_BIN='7559ebaba1951793a44b3deead36de9588e8a7675bb474f9598d310bbdad8528'
NAMES=('begin','pack','compute','post','consume','commit','end')
MARKS=dict(zip(NAMES,(0x580,0x5dc,0x5fc,0x62e,0x64c,0x666,0x680)))
def lock(path,hash):
 b=P(path).read_bytes()
 assert H(b)==hash,(path,H(b))
 return b
def unpack(s):
 w=s.decode().splitlines()
 assert len(w)==4096 and all(re.fullmatch('[0-9a-f]{8}',x) for x in w)
 return struct.pack('<4096I',*(int(x,16) for x in w))
def arm(d):
 p=P(d)
 b=lock(p/'firmware.bin',BASE_BIN if d=='base' else NEW_BIN)
 elf=lock(p/'firmware.elf',ELFS[d])
 assert elf[:6]==b'\x7fELF\x01\x01' and struct.unpack_from('<H',elf,18)[0]==243
 n={s:int(a,16) for a,_,s in (l.split() for l in (p/'firmware.nm').read_text().splitlines())}
 assert n['main']==0x542 and {k:n['strip_'+k] for k in NAMES}==MARKS
 for k,v in dict(quantize8=0x7a4,consume8=0x9c0,__bss_start=0xa78,__bss_end=0xac8,
                 __user_stack=0xd00,__irq_stack=0xf80,mailbox=0xf80).items():assert n[k]==v
 assert len(b)==n['__bss_start'] and n['__bss_end']+512<=n['__user_stack']
 assert b[-56:]==struct.pack('<14I',8,16,28,0x1c00,0x2800,0x2000,8192,16,16,28,0x1c00,0x2800,0x2000,8192)
 op={}
 pat=r'\s*([a-f0-9]+):\s+([a-f0-9]{4}(?:[a-f0-9]{4})?)\s+(.+)'
 for ln in (p/'firmware.dump').read_text().splitlines():
  mm=re.match(pat,ln)
  if mm:
   pc,w,desc=mm.groups();pc=int(pc,16);assert pc not in op and b[pc:pc+len(w)//2]==bytes.fromhex(w)[::-1]
   op[pc]=(int(w,16),desc.split()[0],desc)
 qop={p:v for p,v in op.items() if 0x7a4<=p<0x9c0}
 dots=[p for p,v in op.items() if n['cpu8']<=p<0x7a4 and v[0]&0xfe00707f==0x08004033]
 hi=[p for p,v in qop.items() if v[0]&0xfe00707f==0x02001033]
 assert dots==[0x746,0x74a,0x74e,0x752] and not [v for v in qop.values() if v[0]&0xfe00707f==0x02000033]
 assert hi==([0x7f4] if d=='base' else [0x8a0,0x8c6,0x8e8,0x90a])
 assert all(op[p][0]==1 for p in MARKS.values())
 ret=0x83e if d=='base' else 0x966
 assert [p for p,v in qop.items() if v[1]=='ret']==[ret]
 assert not any(v[1] in ('jal','jalr','sb','sh') for v in qop.values())
 store=0x82e if d=='base' else 0x934
 assert op[store][1]=='sw' and op[0x9c4][1]=='lw'
 return dict(b=b,n=n,op=op,dots=dots,hi=hi,ret=ret,store=store)

def checks():
 a,b=arm('base'),arm('hoist')
 assert a['n']==b['n'] and a['b'][:0x7a4]==b['b'][:0x7a4] and a['b'][0x9c0:]==b['b'][0x9c0:]
 assert a['b'][0x9c0:0xa30]==b['b'][0x9c0:0xa30]
 assert a['op'][0x63c]==b['op'][0x63c] and a['op'][0x658]==b['op'][0x658]
 return a,b

def prep(packed):
 a,b=checks()
 ims={}
 for backend,mode in [('D1',2),('CPU',3)]:
  name='M16-'+backend+'.hex'
  im=unpack(lock(packed/name,HEX['base',backend]))
  assert im[0xf8c]==mode and im[:0xa78]==a['b'] and im[0x3800:0x3a04]==b'\xa5'*516
  for group,fw in [('base',a),('hoist',b)]:
   new=fw['b']+im[0xa78:]
   assert new[:0x7a4]==im[:0x7a4] and new[0x9c0:]==im[0x9c0:]
   imgs=''.join(f'{x:08x}\n' for x in struct.unpack('<4096I',new)).encode()
   assert H(imgs)==HEX[group,backend],(group,backend)
   ims[group,backend]=(new,imgs)
 for group in ('base','hoist'):
  a0,a1=ims[group,'D1'][0],ims[group,'CPU'][0]
  assert [i for i,(x,y) in enumerate(zip(a0,a1)) if x!=y]==[0xf8c]
 for (group,backend),(_,imgs) in ims.items():
  with (P(group)/('M16-'+backend+'.hex')).open('xb') as f: f.write(imgs)
 print('PASS all four image pins, paired ELF identity and exact code/markers/consumer outside fixed producer slot')

if __name__=='__main__':
 p=ArgumentParser(description='Check the two fixed-ELF builds and prepare the four paired RAM images.')
 p.add_argument('--packed',required=True,type=P);p.add_argument('--sim',required=True,type=P)
 a=p.parse_args(); lock(a.sim,EXE_SHA); prep(a.packed)
