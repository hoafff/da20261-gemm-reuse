from pathlib import Path as P
import hashlib, json, sys
from PIL import Image
import numpy as np
from graph import inspect_op, graph_input, req, numerical_layer
def sha(b):return hashlib.sha256(b).hexdigest()
pins={'chelsea.png':'596aa1e7cb875eb79f437e310381d26b338a81c2da23439704a73c4651e8c4bb','coffee.png':'cc02f8ca188b167c775a7101b5d767d1e71792cf762c33d6fa15a4599b5a8de7'}
for p,h in pins.items():assert sha(P(p).read_bytes())==h
up=P('.')
assert sha((up/'upstream.tsv').read_bytes())=='e9e398389ab79a5cbc5f35fbbbff69f6d32c27f86007de0f1b4b24ccf0d77202'
for line in (up/'upstream.tsv').read_text().splitlines():
 h,f=line.split('\t');b=(up/'upstream'/f).read_bytes()
 assert hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==h
assert sys.argv[1] in ('prep','check')
prep=sys.argv[1]=='prep'
D=P('work');op=inspect_op(0);x,w,b,o=[op[k] for k in 'xwbo']
assert (x['id'],w['id'],b['id'],o['id'])==(graph_input,8,3,22) and graph_input==0
assert [t['shape'] for t in (x,w,b,o)]==[(1,32,32,3),(16,3,3,3),(16,),(1,32,32,16)]
assert tuple(op[k] for k in ('enum','padding','activation','sh','sw','dh','dw'))==(3,0,1,1,1,1,1)
assert x['s']==(1.0,) and x['z']==o['z']==(-128,)
filt=np.frombuffer(w['data'],dtype='i1').reshape(16,3,3,3)
W=filt.reshape(16,27).T
bias=np.frombuffer(b['data'],dtype='<i4')
corr=bias.astype('i8')+128*W.astype('i8').sum(axis=0)
W28=np.pad(W,((0,1),(0,0)))
def keep(name,buf):
 if prep:(D/name).write_bytes(buf)
 else:assert (D/name).read_bytes()==buf
keep('weights.ohwi',w['data']);keep('bias.i32',b['data'])
keep('W.i8',W28.tobytes());keep('Wt.i8',W28.T.tobytes());keep('corr.i32',corr.astype('<i4').tobytes())
keep('scales.txt',(' '.join(map(str,x['s']+o['s']+w['s']))+'\n').encode())
def item(name):
 im=np.asarray(Image.open(name+'.png'))
 assert im.dtype=='uint8' and im.ndim==3 and im.shape[2]==3
 h,wid,_=im.shape;s=min(h,wid);y=(h-s)//2;u=(wid-s)//2
 t=np.arange(33)*s//32
 inp=np.empty((32,32,3),dtype='i1')
 for a in range(32):
  for k in range(32):
   pix=im[y+t[a]:y+t[a+1],u+t[k]:u+t[k+1]]
   n=pix.size//3
   inp[a,k]=((pix.sum((0,1),dtype=np.int64)+n//2)//n-128).astype('i1')
 keep(name+'-input.i8',inp.tobytes())
 full,mul,sh=numerical_layer(inp,op)
 keep('quant.i32',np.array([mul,sh],dtype='<i4').tobytes())
 A=np.stack([inp[14:17,z-1:z+2,:].ravel() for z in range(8,24)])
 A28=np.pad(A,((0,0),(0,1)))
 C=A28.astype('i8')@W28.astype('i8')
 assert np.array_equal(C,A.astype('i8')@W.astype('i8'))
 assert (-2**31<=(C+corr)).all() and ((C+corr)<2**31).all()
 Q=req(C+corr,op)[0]
 assert np.array_equal(Q,full[15,8:24])
 for i in range(16):
  for j in range(16):
   raw=0;centered=int(bias[j])
   for ky in range(3):
    for kx in range(3):
     for ch in range(3):
      val=int(inp[14+ky,7+i+kx,ch]);coef=int(filt[j,ky,kx,ch])
      raw+=val*coef;centered+=(val+128)*coef
   assert raw==C[i,j] and centered==C[i,j]+corr[j]
 if not prep:
  assert (D/'upstream.i32').read_bytes()==(D/'quant.i32').read_bytes()
  assert (D/(name+'-cpp.i8')).read_bytes()==full.tobytes()
 # Deliberately corrupt activation, warp filter layout, or omit the activation offset.
 corrupted=A28.copy();corrupted[0,0]^=1
 bad=[int(np.count_nonzero(corrupted.astype('i8')@W28.astype('i8')!=C)),
      int(np.count_nonzero(A28.astype('i8')@W28.T.copy().reshape(28,16).astype('i8')!=C)),
      int(np.count_nonzero(req(C+bias,op)[0]!=Q))]
 assert min(bad)>0
 for suffix,arr in [('A.i8',A28),('raw.i32',C.astype('<i4')),('Q.i8',Q)]:
  keep(name+'-'+suffix,arr.tobytes())
 return dict(input=sha(inp.tobytes()),A=sha(A28.tobytes()),C=sha(C.astype('<i4').tobytes()),Q=sha(Q.tobytes()),full=sha(full.tobytes()),
             raw_range=[int(C.min()),int(C.max())],raw00=int(C[0,0]),corrected00=int(C[0,0]+corr[0]),Q00=int(Q[0,0]),
             changed_by_controls=bad,nonzero_above_relu_floor=int((Q>-128).sum()))
stats={s:item(s) for s in ('chelsea','coffee')}
assert all(stats['chelsea'][k]!=stats['coffee'][k] for k in ('input','A','C','Q','full'))
assert W28.shape==(28,16) and W28.nbytes==448
ranges=[(0x1000,3072),(0x1c00,448),(0x2000,1024),(0x2800,448),(0x3000,448),(0x3400,192),(0x3800,256)]
assert all(base%4==0 and base>=0x1000 and base+length<=0x4000 for base,length in ranges)
assert all(a+n<=b for (a,n),(b,_) in zip(ranges,ranges[1:]))
assert all(8*k<=512 for k in (27,28))
print(sys.argv[1],json.dumps({'model_weight_SHA256':sha(w['data']),'data_bytes':sum(i for _,i in ranges),'corr0':int(corr[0]),'inputs':stats},indent=2))
