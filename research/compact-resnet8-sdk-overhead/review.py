#!/usr/bin/env python3
"""Read-only A/B functional audit parameterizing only layout / test fixture of sealed narrow audit."""
from pathlib import Path as P
from hashlib import sha256
import struct,json,re,os
assert __debug__
H=lambda x:sha256(x).hexdigest()
root=P(os.environ['NARROW_CUT']).resolve()
known=P(os.environ['NARROW_RUN']).resolve()
pr=root.joinpath('prep.py').read_text()
src=root.joinpath('audit.py').read_text()
assert H(pr.encode())=='8282633f4607118a112523a7211e5ecb4cc45bcbd0176118944355fa9d977144'
assert H(src.encode())=='170ebe40df4210e20106c619a1832520227072b73014fb997b3f3bc265b50368'
b=root.joinpath('results.json').read_bytes()
assert H(b)=='215c833ed6d460641b66c1a43a8fe24ef229c90b70002ae53762d63a3d9ef59e'
baseline=json.loads(b)
ctx={'__name__':'narrow_fixture','__file__':str(root/'prep.py')}
exec(compile(pr,'<sealed original preparation>','exec'),ctx)
code=src[src.index('from collections'):src.index('def main()')]
def replace(old,new):
 global code
 assert code.count(old)==1,old
 code=code.replace(old,new)
replace('wb[-1][1]==0x52e',"wb[-1][1]==sym['__wrap_main']+0xc")
replace("(sym['store_at_text_boundary']-4,0x518)","(sym['store_at_text_boundary']-4,sym['da20261_put_i32'])")
replace("assert [x for x in calls if 0x53c<=x[0]<0x5a2]==[(0x55e,0x5a2),(0x592,0x28c) if ip else (0x56c,sym['cpu']),(0x578,sym['quantize'])]",
"assert [x for x in calls if sym['main']<=x[0]<sym['im2col']]==[(sym['main']+0x22,sym['im2col']),(sym['main']+0x56,sym['gemm_run']),(sym['main']+0x3c,sym['quantize'])]")
replace("def audit(n,arm,lines):\n ip=arm=='D1';d=P(f'N{n}')\n prog,sym,dots,mulh=verify(n)\n gem,cp=[readhex(d/(x+'.hex')) for x in ('gemm','cpu')]\n assert len(gem)==len(cp)==16384 and [i for i in range(16384) if gem[i]!=cp[i]]==[0xf8c] and gem[0xf8c]==0 and cp[0xf8c]==1\n assert gem==image(n)",
"""def audit(n,variant,lines):
 ip=True
 d=P(variant)/f'N{n}'
 prog=(d/'firmware.bin').read_bytes()
 sym={name:int(pc,16) for pc,_,name in (ln.split() for ln in (d/'firmware.nm').read_text().splitlines())}
 assert sym['__bss_start']==len(prog)<sym['__bss_end']<0xb00
 assert struct.unpack_from('<7I',prog,sym['main.desc'])==(1,n,28,A,B,C,8192)
 dots=sym['cpu']+(0x30 if n==4 else 0x32)
 mulh=sym['quantize']+0x2e
 for loc,op in [(pc,0x08004033) for pc in range(dots,dots+8,4)]+[(mulh,0x02001033),(mulh+4,0x02000033)]:
  assert struct.unpack_from('<I',prog,loc)[0]&0xfe00707f==op
 gem=readhex(d/'gemm.hex')
 old_img=readhex(KNOWN/f'N{n}/gemm.hex')
 assert len(gem)==16384 and gem[0x1000:]==old_img[0x1000:] and gem[:len(prog)]==prog and gem[0xf8c]==0
 assert (gem==old_img)==(variant=='old')""")
replace('mem=bytearray(gem if ip else cp)','mem=bytearray(gem)')
replace('assert [dict(wb)[tick+1] for tick in marks]==[0x558,0x564,0x572,0x57e]',
        "assert [dict(wb)[tick+1] for tick in marks]==[sym['main']+delta for delta in [0x1c,0x28,0x36,0x42]]")
replace('return metrics,(common(*marks[:2]),common(*marks[2:]))',
"""sdk_mul_sites={hex(p):count for p,count in sites.items() if sym['gemm_run']<=p<sym['da20261_put_i32'] and U(prog[p:p+4])&0xfe00707f==0x02000033}
 assert sum(sdk_mul_sites.values())==(4 if variant=='old' else 1)
 metrics.update(sdk_mul_sites=sdk_mul_sites,WB_2_to_launch=sum(marks[1]<t<=la[0] for t,p in wb),
 prelaunch=la[0]-marks[1],done_to_3=marks[2]-done[0],BSS_range=[hex(sym['__bss_start']),hex(sym['__bss_end'])],
 out_readback_addresses=[hex(a) for phase,a in loads if phase==3 and Q<=a<Q+n])
 return metrics,(common(*marks[:2]),common(*marks[2:])),([q[1:] for q in req],[q[1:] for q in ret],bytes(mem),[q[1:] for q in apb], [x[1:] for x in abx])""")
ctx['KNOWN']=known
exec(compile(code,'<sealed original frame and PC audit adapted to relocated ELF symbols>','exec'),ctx)
all_results={}
for n in (4,8):
 rows={}; phases={};buses={}
 for variant in ('old','new'):
  d=P(variant)/f'N{n}'
  log=d.joinpath('sim.log').read_bytes()
  assert not d.joinpath('sim.stderr').read_bytes()
  lines=log.decode().splitlines()
  r,phases[variant],buses[variant]=ctx['audit'](n,variant,lines)
  norm=[w for w in lines if not w.startswith(('RAM ','-'))]+sorted(w for w in lines if w.startswith('RAM '))
  r['semantic_sha256']=H(('\n'.join(norm)+'\n').encode())
  if variant=='old':
   assert r['semantic_sha256']==baseline[f'N{n}']['D1']['semantic_sha256']
   for key in ('total','marks','phases','checksum','launch','done','ack','ram_initial','ram_final','golden'):
    assert r[key]==baseline[f'N{n}']['D1'][key]
  rows[variant]=r
 o,x=rows['old'],rows['new']
 assert [j['ticks'] for j in x['phases'][::2]]==[j['ticks'] for j in o['phases'][::2]]
 assert x['launch_to_done']==o['launch_to_done']
 assert x['done_to_3']==o['done_to_3'] and o['prelaunch']-x['prelaunch']==5
 for key in ('checksum','exit','golden','raw_i32','q_i8','out_readback_addresses','apb_status','apb_total','low_sp','states','events'):
  assert o[key]==x[key],key
 q0,r0,m0,p0,b0=buses['old'];q1,r1,m1,p1,b1=buses['new']
 assert q0==q1 and r0==r1 and p0==p1 and b0==b1
 assert m0[0xf80:]==m1[0xf80:]
 rows['CPU_reference_marker_1_to_4']=baseline[f'N{n}']['CPU']['total']
 rows['new_D1_minus_CPU']=x['total']-rows['CPU_reference_marker_1_to_4']
 all_results[f'N{n}']=rows
for arm in all_results.values():
 for mode in ('old','new'):
  for key in ('raw_i32','q_i8'):
   del arm[mode][key]
output=dict(scope='Two widths x old/new D1 polling of Chelsea M=1 only, exact hardware/inputs, no further boots',results=all_results)
expected=json.loads(P(__file__).with_name('results.json').read_text())
assert json.loads(json.dumps(output))==expected,'Drifted numbers, outputs, or semantic log'
print('PASS four exact SDK A/B traces; expected timing, guards, outputs, PC/DMA/APB and normalized hashes')
