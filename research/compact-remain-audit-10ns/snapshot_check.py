"""Finite control abstraction, not RTL equivalence. A token stands for all four lane values (opaque)."""
import itertools,json,sys,hashlib
if not __debug__:raise RuntimeError('Assertions required')
if len(sys.argv)>1:
 b=open(sys.argv[1],'rb').read()
 if hashlib.sha256(b).hexdigest()!='af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f':raise ValueError("wrong D1 source")
tally=dict(edges=0,captures=0,held_valid=0,commits_beside_capture=0,clears=0,colliding_squashed=0,reset=0,overflow_squashed=0,captured_without_compute=0)
for st in ['ISSUE','RETIRE','CLEAR_C','IDLE','FAILED','other']:
 compute=st in ('ISSUE','RETIRE')
 for rst,owned,cmd,ext,ov,p0,p1 in itertools.product([0,1],repeat=7):
  for i,j in itertools.product(range(16),repeat=2):
   tally['edges']+=1
   # Use over-approximation of all other fatal causes, including tag/owner/order checks.
   # Caller distinguishes those cases through ext, not treating all arbitrary states as reachable.
   collision=bool(p0 and p1 and i==j); orphan=not compute and (p0 or p1)
   fatal=rst and st!='FAILED' and (ext or orphan or (compute and (collision or (p1 and ov))))
   flush=(rst and st=='IDLE' and cmd) or fatal or st=='FAILED'
   commit_ready=rst and compute and owned
   ready=not p1 or commit_ready
   clear=rst and st=='CLEAR_C' and not fatal
   commit=p1 and commit_ready and not fatal
   capture=rst and ready and p0 and not flush
   live_next=False if not rst or flush else (p0 if ready else p1)
   # Inductive invariant: when p1_live, current snapshot and selected accumulator already agree.
   # Token identity is (ctx,lane,version); a write never assumed equal to previous data.
   for lane in range(4):
    tag=i if ready else j
    snapshot=(i,lane,0) if capture else (j,lane,0) if p1 else None
    after=(tag,lane,1 if clear or (commit and tag==j) else 0)
    assert not live_next or snapshot==after
   assert not capture or (compute and not clear and (not commit or i!=j))
   assert not clear or (not capture and not live_next and not commit)
   if p1 and ov:assert not commit and not live_next
   if collision: assert not capture and not commit and not live_next
   if not rst or flush:assert not capture and not live_next and not commit
   tally['captures']+=bool(capture);tally['held_valid']+=bool(live_next and not ready)
   tally['commits_beside_capture']+=bool(commit and capture);tally['clears']+=bool(clear)
   tally['colliding_squashed']+=bool(collision and compute and rst)
   tally['reset']+=not rst;tally['overflow_squashed']+=bool(p1 and ov and compute and rst)
   tally['captured_without_compute']+=bool(capture and not compute)
# Independent occupancy timing check on uninterrupted valid schedules, arbitrary context labels,
# each new issue has a fresh context 0..C-1; context position, not rectangular geometry.
latencies=[]
for count in range(1,17):
 p0=p1=None;snap=None
 for e in range(count+2):
  if p1 is not None:
   assert p1==snap;latencies.append(e-p1)
  snap=p0;p1=p0;p0=e if e<count else None
assert len(latencies)==136 and set(latencies)=={2}
# Guards: without the disjoint-context rule, a simultaneous transfer and write can stale old_C.
def wrong_transition(old,next0,allow_duplicate,allow_hold,held):
 assert old>=0 and next0>=0
 duplicate=(old==next0)
 flush=duplicate and not allow_duplicate
 transfer=not held and not flush
 commit=not held and not flush
 advance_snapshot=(not held or not allow_hold) and not flush
 next_tag=next0 if transfer else old
 next_snapshot=(next0 if advance_snapshot else old,0)
 return flush or next_snapshot==(next_tag, int(commit and old==next_tag))
assert wrong_transition(3,3,False,True,False)
assert not wrong_transition(3,3,True,True,False)
# Without hold, a second valid context overwrites the snapshot for stalled context 5.
assert wrong_transition(5,6,False,True,True)
assert not wrong_transition(5,6,False,False,True)
print(json.dumps(dict(control_projection=tally,uninterrupted_issue_cases=len(latencies),issue_to_commit_edges=sorted(set(latencies)),scope='Binary local induction step plus ideal schedule sanity; not RTL, X equivalence, whole SoC, or measured PPA.'),indent=2,sort_keys=True))

