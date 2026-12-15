#!/usr/bin/env python3
"""Generate a self-contained SMT-LIB 2 model and optionally solve it.
No HDL execution: this manually projected contract is a data/control cut.
python3 -B proof.py --smt > contract.smt2
python3 -B proof.py > proof.json
"""
import sys,json,hashlib,ctypes as C,ctypes.util
if not __debug__:raise ValueError("run without -O")
script=[];tasks=[]
B="Bool"
V=lambda n:f"(_ BitVec {n})"
AR=f"(Array {V(4)} {V(128)})"
def K(x,n):return f"(_ bv{x%(1<<n)} {n})"
def lane(v,u,w):return f"((_ extract {(u+1)*w-1} {u*w}) {v})"
def cat(a):
 if len(a)==1:return a[0]
 return f"(concat {a[-1]} {cat(a[:-1])})"
def emit(s):script.append(s)
def define(name,typ,expr):emit(f"(define-fun {name} () {typ} {expr})")
def decl(typ,s):
 for name in s.split(): emit(f"(declare-const {name} {typ})")
def check(name,expr,want="unsat"):
 tasks.append((name,want))
 emit("; "+name+" / expect "+want)
 emit(f"(push 1)\n(assert {expr})\n(check-sat)\n(pop 1)")
emit("(set-logic QF_AUFBV)\n(set-option :timeout 30000)")
emit("; Common pre-edge state. Scalar flags not depending on C are shared, not assumed zero.")
decl(B,"rst cmd v0 v1 own chunk_reserved frame_error extra")
decl(V(4),"state issue retire last x0 x1 panel c_panel")
decl(V(12),"tag0 tag1 slab")
decl(V(16),"pending")
decl(B,"desc_match")
decl(AR,"C")
decl(V(128),"snap")
decl(V(72),"sums lane_sum")
for s,i in [('idle',0),('clear',1),('send',6),('ret',7),('pack',8),('failed',11),('reserve',12)]:
 define(s,B,f"(= state {K(i,4)})")
define("compute",B,"(or send ret)")
define("cmatch",B,"(and own (= c_panel panel))")
define("chunks",B,"(and chunk_reserved desc_match cmatch)")
define("cmd_fire",B,"(and cmd rst idle)")
define("commit_ready",B,"(and rst compute own)")
define("r1",B,"(or (not v1) commit_ready)")
define("r0",B,"(or (not v0) r1)")
define("offer",B,"(and send r0)")
for k in ('issue','x0','x1'):
 define('valid_'+k,B,f"(and (bvule ((_ extract 3 2) {k}) ((_ extract 3 2) last)) (bvule ((_ extract 1 0) {k}) ((_ extract 1 0) last)))")
 define('bit_'+k,V(16),f"(bvshl #x0001 ((_ zero_extend 12) {k}))")
define("m0",V(16),"(ite v0 bit_x0 #x0000)")
define("m1",V(16),"(ite v1 bit_x1 #x0000)")
define("bad_pending",B,"(distinct pending (bvor m0 m1))")
define("aliasing",B,"(distinct (bvand m0 m1) #x0000)")
define("owner_fault",B,"(or (and compute (not chunks)) (and clear (or own chunk_reserved)) (and reserve (or (not cmatch) chunk_reserved)) (and pack (not cmatch)))")
define("orphan",B,"(and (not compute) (or v0 v1 (distinct pending #x0000)))")
define("issue_fault",B,"(and offer (or (not valid_issue) (distinct (bvand pending bit_issue) #x0000)))")
define("p0_fault",B,"(and v0 (or (distinct tag0 slab) (not valid_x0)))")
define("p1_fault",B,"(and v1 (or (distinct tag1 slab) (not valid_x1) (distinct x1 retire) (and (= x1 last) (or (not ret) v0))))")
define("end_fault",B,"(and ret (not v0) (or (not v1) (distinct x1 last)))")
emit("; extra is the OR of all residual internal faults, common to both designs.")
define("fixed_fault",B,"(or extra owner_fault orphan (bvugt state #xc) (and compute (or issue_fault p0_fault p1_fault end_fault bad_pending)))")
define("C_at_p1",V(128),"(select C x1)")
define("inv",B,"(=> v1 (= snap C_at_p1))")
for prefix,old in [('ref','C_at_p1'),('new','snap')]:
 words=[];ovs=[]
 for u in range(4):
  v=prefix+str(u)
  o=lane(old,u,32);s=lane('sums',u,18)
  define('up_'+v,V(33),f"(bvadd ((_ sign_extend 1) {o}) ((_ sign_extend 15) {s}))")
  define('ov_'+v,B,f"(distinct ((_ extract 32 32) up_{v}) ((_ extract 31 31) up_{v}))")
  words.append(f"((_ extract 31 0) up_{v})");ovs.append('ov_'+v)
  if prefix=='ref':
   define("wide_"+str(u),V(34),f"(bvadd ((_ sign_extend 2) {o}) ((_ sign_extend 16) {s}))")
 define('sum_'+prefix,V(128),cat(words));define('ov_'+prefix,B,"(or "+' '.join(ovs)+")")
 define('internal_'+prefix,B,f"(or fixed_fault (and compute (or aliasing (and v1 ov_{prefix}))))")
 define('fatal_'+prefix,B,f"(and rst (not failed) (or internal_{prefix} frame_error))")
 define('flush_'+prefix,B,f"(or cmd_fire fatal_{prefix} failed)")
 define('commit_'+prefix,B,f"(and v1 commit_ready (not fatal_{prefix}))")
 define('issue_'+prefix,B,f"(and rst offer (not fatal_{prefix}))")
 define('take_'+prefix,B,f"(and r1 v0 rst (not flush_{prefix}))")
 define('clear_'+prefix,B,f"(and rst clear (not fatal_{prefix}))")
 define('C_'+prefix,AR,f"(ite clear_{prefix} ((as const {AR}) {K(0,128)}) (ite commit_{prefix} (store C x1 sum_{prefix}) C))")
 define('code_on_fault_'+prefix,V(4),f"(ite internal_{prefix} #x3 #x2)")
 define('sums_'+prefix,V(72),f"(ite take_{prefix} lane_sum sums)")
define("aborted",B,"(or (not rst) flush_ref)")
define("v1n",B,"(and (not aborted) (ite r1 v0 v1))")
define("v0n",B,"(and (not aborted) (ite r0 issue_ref v0))")
define("x1n",V(4),"(ite aborted #x0 (ite take_ref x0 x1))")
define("x0n",V(4),"(ite aborted #x0 (ite issue_ref issue x0))")
define("tag1n",V(12),"(ite aborted #x000 (ite take_ref tag0 tag1))")
define("tag0n",V(12),"(ite aborted #x000 (ite issue_ref slab tag0))")
define("pending_n",V(16),"(ite aborted #x0000 (bvor (bvand pending (bvnot (ite commit_ref m1 #x0000))) (ite issue_ref bit_issue #x0000)))")
define("snap_n",V(128),"(ite take_new (select C x0) snap)")
define('pending_expected',V(16),"(bvor (ite v0n (bvshl #x0001 ((_ zero_extend 12) x0n)) #x0000) (ite v1n (bvshl #x0001 ((_ zero_extend 12) x1n)) #x0000))")
emit("; A SAT control confirms its predicate has a witness only in the projected relation.")
check("reset_clears_valid_and_tags_without_observing_snapshot","(and (not rst) (or v0n v1n (distinct pending_n #x0000) (distinct tag1n #x000) (distinct x1n #x0) (distinct C_ref C)))")
check("flush_discards_epoch","(and flush_ref (or v0n v1n (distinct pending_n #x0000) commit_ref issue_ref take_ref))")
check("inactive_payload_not_a_comb_equality","(and inv (not v1) (distinct ov_new ov_ref))","sat")
check("no_surviving_hold","(and (not aborted) v1 (not r1))")
check("no_clear_reserve_pack_with_live_or_pending","(and (not aborted) (or clear reserve pack) (or v0 v1 (distinct pending #x0000)))")
check("clear_cannot_interleave_with_capture_or_commit","(and clear_ref (or take_ref commit_ref))")
check("retire_last_no_refill","(and commit_ref (= x1 last) (or (not ret) v0 issue_ref v0n v1n (distinct pending_n #x0000)))")
check("neither_issue_nor_capture_reuses_live_context","(or (and issue_ref (or (and v0 (= issue x0)) (and v1 (= issue x1)))) (and commit_ref take_ref (= x0 x1)))")
check("same_context_commit_capture_is_rejected","(and rst compute v0 v1 (= x0 x1) (not fatal_ref))")
check("simultaneous_commit_capture_issue_exists","(and inv commit_ref take_ref issue_ref)","sat")
check("terminal_commit_exists","(and inv commit_ref (= x1 last))","sat")
check("pending_and_context_separation_inductive","(or (distinct pending_n pending_expected) (and v0n v1n (= x0n x1n)))")
check("issue_enters_p0","(and issue_ref (or (not v0n) (distinct x0n issue) (distinct tag0n slab)))")
check("uninterrupted_p0_enters_p1","(and (not aborted) v0 (or (not take_ref) (not v1n) (distinct x1n x0) (distinct tag1n tag0) (distinct sums_ref lane_sum)))")
check("uninterrupted_p1_commits","(and (not aborted) v1 (or (not commit_ref) (distinct x1 retire) (distinct tag1 slab)))")
check("snapshot_inductive_local_read","(and inv v1n (distinct snap_n (select C_ref x1n)))")
check("capture_requires_preedge_source","(and inv take_ref (distinct x0 x1) (distinct (select C x1) (select C_ref x1n)))","sat")
check("dead_payload_arbitrary_unchanged_control","(and (not v1) (or (distinct fatal_ref fatal_new) (distinct issue_ref issue_new) (distinct take_ref take_new) (distinct commit_ref commit_new)))")
check("all_update_and_overflow_bits_match_when_live","(and inv v1 (or "+' '.join(f"(distinct up_ref{u} up_new{u}) (distinct ov_ref{u} ov_new{u})" for u in range(4))+"))")
check("all_bank_entries_and_controls_equal","(and inv (or "+' '.join(f"(distinct {k}_ref {k}_new)" for k in ('internal','fatal','flush','take','commit','issue','clear','code_on_fault','sums','C'))+"))")
check("overflow_beats_frame_error","(and inv rst compute v1 ov_ref frame_error (or (not fatal_new) commit_new (distinct code_on_fault_new #x3)))")
check("frame_error_alone","(and inv rst (not failed) (not internal_ref) frame_error (or (not fatal_new) (distinct code_on_fault_new #x2)))")
for u in range(4):
 check(f"lane_{u}_widen_and_overflow",f"(or (distinct ((_ sign_extend 1) up_ref{u}) wide_{u}) (distinct ov_ref{u} (or (bvslt wide_{u} {K(-(1<<31),34)}) (bvsgt wide_{u} {K((1<<31)-1,34)}))))")
 check(f"lane_{u}_overflow_detectable_in_projection",f"(and inv rst compute v1 (not fixed_fault) (not aliasing) ov_ref{u} "+' '.join(f"(not ov_ref{i})" for i in range(4) if i!=u)+" fatal_new (not commit_new))","sat")
# Every signed pair exhaustively checked before using its extrema below.
products={i*j for i in range(-128,128) for j in range(-128,128)}
lo,hi=min(products),max(products)
assert -32768<=lo<=hi<=32767
emit("; Dot4 over-approximation: independently arbitrary signed products in exact extrema.")
decl(V(16),"mA mB mC mD")
ok=[];tests=[]
for n,v in enumerate(("mA","mB","mC","mD"),start=1):
 ok.append(f"(bvsle {K(lo,16)} {v}) (bvsle {v} {K(hi,16)})")
 for w in (18,20):
  prev=f"ps{w}_{n-1}" if n>1 else K(0,w)
  define(f"ps{w}_{n}",V(w),f"(bvadd {prev} ((_ sign_extend {w-16}) {v}))")
 tests.append(f"(distinct ((_ sign_extend 2) ps18_{n}) ps20_{n})")
check("dot4_all_prefixes_fit_signed18","(and "+' '.join(ok)+" (or "+' '.join(tests)+"))")
buf=('\n'.join(script)+'\n').encode('ascii')
if '--smt' in sys.argv:
 sys.stdout.buffer.write(buf)
 raise SystemExit(0)
lib=C.CDLL(ctypes.util.find_library("z3") or "libz3.so.4")
def fn(n,r,*a):
 f=getattr(lib,'Z3_'+n);f.restype=r;f.argtypes=a;return f
P=C.c_void_p;S=C.c_char_p
cfg=fn('mk_config',P)()
ct=fn('mk_context',P,P)(cfg)
fn('del_config',None,P)(cfg)
ver=fn("get_full_version",S)().decode()
ans=fn('eval_smtlib2_string',S,P,S)(ct,buf).decode().splitlines()
fn('del_context',None,P)(ct)
assert len(ans)==len(tasks),ans
result={}
for (name,want),got in zip(tasks,ans):
 assert want==got,(name,want,got)
 result[name]=got
out={'model_sha256':hashlib.sha256(buf).hexdigest(),'solver':ver,'checks':result,'negated_properties_unsat':ans.count("unsat"),'witness_checks_sat':ans.count("sat"),'signed_product_bounds':[lo,hi],'legal_K_128_abs_extrema':[lo*128,hi*128]}
print(json.dumps(out,sort_keys=True,indent=2))
