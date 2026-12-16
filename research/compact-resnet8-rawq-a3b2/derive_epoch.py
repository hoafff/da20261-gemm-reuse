from pathlib import Path
import hashlib
orig=Path("a3b1_soc.base.sv").read_text()
edits=[
(" logic q_valid;\n"," logic q_valid;\n logic [7:0] admitted_epoch;\n wire [7:0] next_epoch = admitted_epoch + 8'd1;\n"),
("pwd==32'h00010001&&vp&&vq&&stage_policy;", "pwd==32'h00010001&&vp&&vq&&stage_policy&&admitted_epoch!=8'hff;"),
("vq<=0;q_valid<=0;end\n   else begin","vq<=0;q_valid<=0;admitted_epoch<=0;end\n   else begin\n     if(launch&&start_route)admitted_epoch<=next_epoch;"),
(".rq_epoch_i(8'd1)",".rq_epoch_i(next_epoch)")
]
out=orig
for a,b in edits:
    assert out.count(a)==1,a
    out=out.replace(a,b)
back=out
for a,b in edits[::-1]:
    assert back.count(b)==1,b
    back=back.replace(b,a)
assert back==orig
Path("a3b1_soc.sv").write_text(out)
print(hashlib.sha256(out.encode()).hexdigest())
