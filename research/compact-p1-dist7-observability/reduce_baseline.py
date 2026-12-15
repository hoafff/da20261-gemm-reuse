"""Read only: deterministic reduction of exact P1-DIST7 B capability log and pinned Liberty."""
from pathlib import Path
from hashlib import sha256
from decimal import Decimal as D
import json,re,sys
if not __debug__: raise RuntimeError("assertions required")
def check(fn,k):
 s=Path(fn).read_bytes()
 assert sha256(s).hexdigest()==k
 return s.decode()
log=check(sys.argv[1],"40fdc87131ed37c47079daecbbd5fe102a1e7d806d9239c9e67a89af6cd1afa5")
lib=check(sys.argv[2],"fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42")
assert "OpenROAD v2.0-17598-ga008522d8" in log 
assert "BASELINE_CAPABILITY_ONLY_DONE" in log and not re.search(r"^(FAILED |Error:|\[ERROR)",log,re.M)
assert not re.search(r"/(?:home|workspace)/",log)
assert re.search(r'^  time_unit : "1ns";$',lib,re.M) and re.search(r"^  capacitive_load_unit \(1,pf\);$",lib,re.M)
assert re.search(r"^  slew_derate_from_library : 1;$",lib,re.M)
D1=r"[-+]?\d+(?:\.\d+)?"
def section(tag):
 m=re.findall(r"^BEGIN "+re.escape(tag)+r"\n([\s\S]+?)^END "+re.escape(tag)+r"$",log,re.M)
 return one(m)
def one(m):
 assert len(m)==1,m[:3]
 return m[0]
def slew(pin):
 pat=r"^"+re.escape(pin)+r" \^ ("+D1+r"):("+D1+r") v ("+D1+r"):("+D1+r")$"
 return list(one(re.findall(pat,section("PIN_"+pin),re.M)))
def tb_axis(s,name):
 return [D(k) for k in one(re.findall(r'index_'+str(name)+r'\s*\("([^"]+)"\)',s)).split(",")]
def cell(name):
 return one(re.findall(r"^  cell \("+name+r"\).*?(?=^  cell \()",lib,re.M|re.S))
def arc_blocks(c,pin,related,role):
 sect=one(re.findall(r"^    pin \("+pin+r"\) \{.*?^    \}",cell(c),re.M|re.S))
 blocks=re.findall(r"^      timing \(.*?^      \}",sect,re.M|re.S)
 out=[s for s in blocks if re.search(r'^        related_pin : "'+related+r'";$',s,re.M) and re.search(r"^        timing_type : "+role+";$",s,re.M)]
 assert out
 return out
def tables(bs,attrs):
 return [v for s in bs for v in re.findall(r"^        (?:"+attrs+r") \(.*?^        \}",s,re.M|re.S)]
def bounds(tt,axis):
 mma=[(min(v),max(v)) for v in (tb_axis(t,axis) for t in tt)]
 return [str(float(max(a for a,b in mma))),str(float(min(b for a,b in mma)))]
rx=arc_blocks("MX4X1","Y","S0","combinational")
rt=tables(rx,"cell_rise|cell_fall|rise_transition|fall_transition")
assert len(rx)==13 and len(rt)==52 
assert sum(bool(re.search(r"\bwhen\s*:",s)) for s in rx)==12
rx_bnd={a:bounds(rt,i) for a,i in (("input_slew_ns",1),("output_load_pF",2))}
ck=arc_blocks("DFFRX1","Q","CK","rising_edge")
ck_bnd=bounds(tables(ck,"cell_rise|cell_fall|rise_transition|fall_transition"),1)
assert ck_bnd[0]=="0.01"
related={}
for m,role in (("max","setup"),("min","hold")):
 q=arc_blocks("DFFRX1","D","CK",role+"_rising")
 bounds_data=bounds(tables(q,"rise_constraint|fall_constraint"),1)
 bounds_ck=bounds(tables(q,"rise_constraint|fall_constraint"),2)
 assert bounds_ck[0]=="0.01"
 related[m]=(bounds_data,bounds_ck)
groups={}
for src,dst in (("_105101_/CK","_105101_/Q"),("_055521_/S0","_055521_/Y"),("_105103_/CK","_105103_/D"),("fanout1/A","fanout1/Y")):
 for mode in ("max","min"):
  s=section("ARC_"+src+"_"+dst+"_"+mode)
  assert not re.search(r"(?i)\b(?:when|sdf_cond)\b",s)
  pol=re.findall(r"^\S+ [\^v] -> \S+ [\^v]$",s,re.M)
  d=dict(library_groups=s.count("Arc type:"),polarity_reports=len(pol),
         polarity_hist={k:pol.count(k) for k in sorted(set(pol))})
  caps=re.findall(r"\bCeff=("+D1+r")",s)
  args=re.findall(r"input_net_transition = ("+D1+r")",s)
  data=re.findall(r"constrained_pin_transition = ("+D1+r")",s)
  rel=re.findall(r"related_pin_transition = ("+D1+r")",s)
  if dst.endswith("/D"):
   assert len(data)==len(rel)==len(pol)==2 and set(rel)=={"0.000000000"}
   d.update(data_slew_ns=data,related_slew_ns=rel)
  else:
   assert len(caps)==len(pol) and len(args)==2*len(pol)
   d.update(Ceff_pF=caps,slew_axis_ns_once_per_polarity=args[::2])
   assert args[::2]==args[1::2]
  if src=="_055521_/S0": assert len(pol)==28 and d["library_groups"]==len(rx)
  groups[src+">"+dst+":"+mode]=d
rules=section("RULES_NET")
s,c=rules.split("max capacitance\n")
lines=re.findall(r"^([^\s]+) +("+D1+r") +("+D1+r") +("+D1+r") \(VIOLATED\)$",s,re.M)
assert len(lines)==40 and sum(a=="_105101_/Q" for a,*_ in lines)==1 and all(a!="_055521_/S0" for a,*_ in lines)
out_slew=slew("_105101_/Q")
in_slew=slew("_055521_/S0")
assert D(in_slew[1])>D(rx_bnd["input_slew_ns"][1]) and D(in_slew[1])>D(2)
assert "default_max_transition : 2;" in lib
cap=one(re.findall(r"^_105101_/Q +("+D1+r") +("+D1+r") +"+D1+r" \(VIOLATED\)$", c,re.M))
rn=section("ROOT_NET")
counts={a:int(one(re.findall(r"^ Number of "+a+r": (\d+)$",rn,re.M))) for a in ("drivers","loads","pins")}
assert list(counts.values())==[1,522,523]
ca={a:list(one(re.findall(r"^ "+a+r" capacitance: ("+D1+r")-("+D1+r")$",rn,re.M))) for a in ("Pin","Wire","Total")}
ann=section("ANNOTATION").splitlines()
assert ann[0]=="Found 6549 unannotated drivers." and ann[-1]=="Found 0 partially unannotated drivers."
missing={s.strip() for s in ann[1:-1]}
assert len(missing)==len(ann)-2==6549 and "clk" in missing
assert {"_105101_/Q","_055521_/Y","fanout1/Y"}.isdisjoint(missing)
d=dict(kind="known same exact-tool B observable only",status="HOLD_NO_T",timing_interpretation=False,
 cap_rule_limit_and_load_pF=cap,cap_net_minmax_pF=ca,pin_fanout=counts,driver_slews_ns=out_slew,example_receiver_slews_ns=in_slew,
 receiver_missing_from_net_rule_report=True,observed_net_slew_rows_violated=40,observed_receiver_slew_rows_violated=39,
 receiver_table_intersection=rx_bnd,receiver_conditional_liberty_groups=12,receiver_default_liberty_groups=1,
 DFFRX1_ck_Q_input_table_intersection_ns=ck_bnd,DFFRX1_check_axes_data_then_related_intersection_ns=related,
 annotation=dict(global_count_not_annotated=6549,global_count_partial=0,clock_ideal_unannotated=True),
 missing_for_full_experiment=["receiver-wide per-pin and all applicable arc table binding","active conditional Liberty arc identities not named by report_dcalc","complete old/new annotation identities and branch/per-pin no-regression census not collected","BUFX4 does not exist in static B", "0ps ideal clock is immutable and outside DFFRX1 table minimum, so no strict timing verdict"],
 slew_values_order=["rise_min","rise_max","fall_min","fall_max"],observed=groups)
print(json.dumps(d,indent=2,sort_keys=True))

