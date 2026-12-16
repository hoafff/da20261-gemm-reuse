from pathlib import Path
import hashlib,json
p=Path("a3b1_tb.sv")
first=Path("first-observer/a3b1_tb.sv").read_bytes()
before=p.read_bytes()
assert before==first
program=json.loads(Path("fw/expected.json").read_text())
assert {r["name"]:r["pc"] for r in program["events"] if r["kind"]=="P0"}=={
    "marker_1":0x1d8,"poll_probe":0x208,"marker_2":0x2c4,"read_c":0x2d8,
    "read_q":0x314,"marker_3":0x380,"value":0x384,"exit":0x388}
assert program["pc_start"]==0x1e4 and program["pc_w1c"]==0x29c
assert next(r for r in program["events"] if r["name"]=="rq_status")["expected_rdata"]==0x00011140
assert b".rq_epoch_i(8'd1)" in Path("a3b1_soc.sv").read_bytes()
x=b"soc.livecore.req_epoch!==8'h15"
y=b"soc.livecore.req_epoch!==8'h01"
assert before.count(x)==1 and y not in before
after=before.replace(x,y,1)
assert after.replace(y,x,1)==before
p.write_bytes(after)
print("Corrected exactly one hardcoded monitor epoch: old 0x15 to frozen capsule 0x01",
      hashlib.sha256(before).hexdigest(),hashlib.sha256(after).hexdigest())
