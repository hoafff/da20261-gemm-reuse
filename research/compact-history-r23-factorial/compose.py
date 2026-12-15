#!/usr/bin/env python3
"""Apply four pinned public hunks exactly, in both orders. Fail closed on conflict."""
from pathlib import Path
from hashlib import sha256,sha1
import difflib,json,re,sys
H=Path(__file__).resolve().parent
BASE,PILOT,HIST,R23=(Path(x).resolve() for x in sys.argv[1:5])
def digest(x):return sha256(x.encode()).hexdigest()
def pinned(n,root,name):
    bm={'pilot':'586cbe95074d772a72bd24750fb454b95df11aa6','history':'743913f926b66c3082396c92b8133da4658bd0df',
        'r23':'6da85170899e2c7021125994187be9844b22340b','warm':'cec936d9aa435d22a33abd4574c336a2aacfafa6'}
    mf=(H/'inputs'/f'{n}.sha256').read_bytes()
    assert sha1(b'blob '+str(len(mf)).encode()+b'\0'+mf).hexdigest()==bm[n]
    files={p.removeprefix('./'):h for h,p in (ln.split() for ln in mf.decode().splitlines())}
    b=(root/name).read_bytes()
    assert sha256(b).hexdigest()==files[name],(n,name)
    return b.decode()
def apply(code,patch):
    ls=patch.splitlines(keepends=True)
    assert ls[0].startswith('--- ') and ls[1].startswith('+++ ')
    buf=[]
    for raw in ls[2:]:
        if raw.startswith('@@'):
            m=re.match(r'@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@',raw)
            assert m
            buf.append([int(m[1] or 1),int(m[2] or 1),[],[]])
        else:
            d=raw[0];a,b,old,new=buf[-1]
            assert d in (' ','-','+')
            if d!='+':old.append(raw[1:])
            if d!='-':new.append(raw[1:])
    for x,y,old,new in buf:
        a,b=''.join(old),''.join(new)
        assert x==len(old) and y==len(new) and code.count(a)==1,('conflict',a)
        code=code.replace(a,b,1)
    return code
b=BASE.read_text()
d0='81379e0fa3f1045d7e8af2fb5ce3aa39a1cddca241f4c8f22191fee4540f9500'
d1='af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f'
assert digest(b)==d0
c,h=pinned('pilot',PILOT,'candidate.patch'),pinned('history',HIST,'history.patch')
n,s=pinned('r23',R23,'dual-from-baseline.patch'),pinned('r23',R23,'shared-from-dual.patch')
bc=apply(b,c); d=apply(bc,h)
assert digest(bc)=='295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897' and digest(d)==d1
dual=apply(b,n);rs=apply(dual,s)
assert digest(dual)=='645daf32a320ac31d11d388a7049176d922a0315115e274dcbb9a5447a68769c'
assert digest(rs)=='1074658ef56503b132f2f2fd08a37d360753b3331087deef86430d8fabbdf34b'
x=apply(apply(d,n),s)
assert x==apply(apply(rs,c),h),'commuting edits differ'
for rtl in (d,x):
    states=re.search(r'typedef enum logic \[3:0\] \{([^}]+)\} state_t;',rtl)[1].replace(' ','').replace('\n','').split(',')
    assert states[8]=='PACK' and states[9]=='WAIT_LAST'
    for k in ('logic signed [17:0] sums[0:3];','r4_dot4 u_dot4', 'wire compute = state==ISSUE || state==RETIRE;',
              'wire commit_ready = rst_n && compute && c_owned;', 'wire commit_intent = p1_live && commit_ready;', 'wire commit_fire = commit_intent && !fatal_now;',
              'wire pipeline_fault = compute &&', '(p1_live && (p1_tag.slab!=slab_tag || !ctx_live(p1_tag.ctx,last_ctx) ||',
              'p1_tag.ctx!=retire_ctx || |overflow_lane ||',
              'issue_read_fault || response_fault || missing_lanes || pipeline_fault || pack_fault || ab_fault;',
              'assign fatal_now = rst_n && state!=FAILED && (internal_error || frame_error);',
              'end else if(fatal_now) begin\n            state<=FAILED;',
              'rv_fifo #(.WIDTH(37),.DEPTH(8)) outfifo',
              'wire a_started = ab_group && ab_group_q;',
              'wire ab_join = ab_group && a_started && ab_a_done && ab_b_done;'):
        assert rtl.count(k)==1,('source guard',k)
for k in ('logic signed [22:0] accum[0:15][0:3];','wire signed [23:0] updated[0:3];',
          'wire signed [22:0] old_c = bank_read[u];',
          '$signed({old_c[22],old_c}) +\n                            $signed({{6{sums[u][17]}},sums[u]});',
          'assign overflow_lane[u] = updated[u][23]!=updated[u][22];',
          'for(int u=0;u<4;u++) accum[p1_tag.ctx][u]<=updated[u][22:0];',
          'wire [3:0] bank_ctx = (state==PACK) ? pack_ctx : p1_tag.ctx;',
          'assign bank_read[j] = accum[bank_ctx][j];',
          'wire signed [22:0] pack_c = bank_read[pack_lane];',
          'wire [31:0] pack_word = {{9{pack_c[22]}},pack_c};',
          '.in_data({last_panel && pack_last,4\'hf,pack_word}),'):
    assert x.count(k)==1,('R23 source guard',k)
for k in range(1,129):
    assert -2**22<=k*(-128*127)<=k*(128*128)<2**22
assert (-128*127)*4>=-2**17 and 128*128*4<2**17
assert 128*128*128>2**21-1 and -(128*127*128)>=-2**21
f=H/'composed';f.mkdir()
(f/'r32.sv').write_text(d);(f/'r23.sv').write_text(x)
(f/'r23-on-d.patch').write_text(''.join(difflib.unified_diff(d.splitlines(keepends=True),x.splitlines(keepends=True),fromfile='D/r4_core.sv',tofile='DplusR23/r4_core.sv')))
result=dict(r32=digest(d),r23=digest(x),baseline=d0,other_original_r23=digest(rs),other_original_dual=digest(dual),
    exact_commuting_patch_orders=True,int8_product=[-16256,16384],signed18_dot4=[-65024,65536],signed23_prefix=[-2080768,2097152],
    signed22_endpoint_insufficient=True,structural_active_overflow_inhibits_commit_and_prioritizes_fatal=True,
    scope='legal nominal only; local math and source guards, no dynamic injected overflow, no LEC/PPA')
(f/'composition.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(json.dumps(result,sort_keys=True,indent=2))
