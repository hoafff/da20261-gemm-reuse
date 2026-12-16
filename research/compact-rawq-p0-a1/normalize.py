"""Derive/validate the small public summary, not a substitute for check.py."""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
PIN = "9796bb2eccb4771c404ca6f840f8cb461d099343"
COUNT_FIELDS = {
    "cpu_accepts":21, "cpu_returns":20, "cpu_aborted":1,
    "dma_accepts":5, "dma_physical":4, "dma_returns":3, "dma_aborted":2,
    "dma_read_ok":2, "dma_write_ok":0, "dma_errors":1, "dma_e1_replaces":1,
    "p0_accesses":25, "p0_writes":10, "p1_accepts":1, "p1_returns":1,
}
EXPECTED = {
    "schema": "legacy-p0-a1/1",
    "source_commit": PIN,
    "clock_ns": 12,
    "finish_ns": 931,
    "samples_per_view": 78,
    "working_set_bytes": 32,
    "counts_per_view": COUNT_FIELDS,
    "sample_rows_identical": True,
    "non_sample_rows_different": 1,
    "cuts": {
        "H": {"preceding_rise":31, "reset_assert_ns":368, "async_clear_probe_ns":369},
        "R": {"preceding_rise":40, "reset_assert_ns":476, "async_clear_probe_ns":477},
        "W": {"preceding_rise":50, "reset_assert_ns":596, "async_clear_probe_ns":597},
    },
    "held": {"write_addr":"2000","offered_word":"d53af6b7","read_rise":39,"read_word":"55aabb99"},
    "read_after_reset": {
        "old_addr":"1800","old_raw_probe_ns":484,"old_raw_word":"1020fdb7","old_dma_valid_at_probe":0,
        "first_addr":"1804","first_accept_rise":47,"first_return_rise":48,"first_word":"09ee78c1",
        "e1_next_addr":"1000","next_accept_rise":48,"next_return_rise":49,"next_word":"ae091ac3",
    },
    "write_after_reset": {
        "addr":"2004", "before_falling_ns":597, "after_falling_ns":601,
        "pre_fall_logical":"906bd42d","pre_fall_openram":"19d2e4f3","post_fall_both":"906bd42d",
        "read_rise":58,"read_word":"906bd42d",
    },
    "guard": {
        "accept_rise":59, "return_rise":60, "error_addr":"1004", "physical_dma":0,
        "cpu_word":"8c7e5a1b","p1_word":"21c2bac4","replacement":0,
    },
}

def find(rows, prefix):
    candidates = [line.split() for line in rows if line.startswith(prefix)]
    assert len(candidates) == 1, prefix
    return candidates[0]

def mapping(parts):
    return dict(word.split("=",1) for word in parts)

def normalized(out):
    logs = [(out / f"run-{view}.log").read_text().splitlines() for view in ("logical","macro")]
    validations = [json.loads((out / f"result-{view}.json").read_text()) for view in ("logical","macro")]
    a,b = logs
    e0,e1 = [[line for line in log if line.startswith("T ")] for log in logs]
    assert all(j["status"]=="PASS" for j in validations)
    assert validations[0]["counts"] == validations[1]["counts"]
    assert validations[0]["sampled_working_set_bytes"] == validations[1]["sampled_working_set_bytes"]
    assert len(a) == len(b) and len(e0)==len(e1)==validations[0]["rising_samples"]
    anchors = {s[3]:(int(s[1]),mapping(s[4:])) for s in map(str.split,e1)}
    diffs = [(x,y) for x,y in zip(a,b) if x!=y]
    early0,early1 = [find(log,"W_MEM early ") for log in logs]
    assert diffs == [(" ".join(early0)," ".join(early1))]
    late = find(b,"W_MEM late ")
    rd = find(b,"RAW_RESET_B ")
    rdstate=mapping(rd[3:])
    h_tick, h=anchors["H_OLD"]
    hrd_tick,hrd=anchors["H_C0_RET"]
    r_old_tick,ro=anchors["R_OLD"]
    r_b_tick,rb=anchors["R_NEW_B"]
    r_a_tick,ra=anchors["R_NEW_A"]
    r_done_tick,r_done=anchors["R_NEW_DONE"]
    w_tick,w=anchors["W_OLD"]
    wrd_tick,wrd=anchors["W_C1_RET"]
    g_tick,g=anchors["G_REQ"]
    gd_tick,gd=anchors["G_ERR"]

    def address(word):
        return f"{int(word,16):04x}"

    cuts = {}
    for key, prior in (("H",h_tick),("R",r_old_tick),("W",w_tick)):
        cut,flush=find(b,f"CUT {key} "),find(b,f"FLUSH {key} ")
        assert int(cut[2]) == prior == int(flush[2])
        cuts[key]={"preceding_rise":prior,"reset_assert_ns":int(cut[3]),"async_clear_probe_ns":int(flush[3])}
    return {
        "schema":"legacy-p0-a1/1","source_commit":PIN,
        "clock_ns":int(e1[1].split()[2])-int(e1[0].split()[2]),
        "finish_ns":int(find(b,"COMPLETE ")[2]),
        "samples_per_view":len(e1),"working_set_bytes":validations[1]["sampled_working_set_bytes"],
        "counts_per_view":validations[1]["counts"],"sample_rows_identical":e0==e1,
        "non_sample_rows_different":len(diffs),
        "cuts":cuts,
        "held":{"write_addr":address(h["da"]),"offered_word":h["dw"],"read_rise":hrd_tick,"read_word":hrd["cr"]},
        "read_after_reset":{
            "old_addr":address(ro["da"]),"old_raw_probe_ns":int(rd[2]),"old_raw_word":rdstate["raw"],
            "old_dma_valid_at_probe":int(rdstate["rv"]),"first_addr":address(rb["da"]),
            "first_accept_rise":r_b_tick,"first_return_rise":r_a_tick,"first_word":ra["dr"],
            "e1_next_addr":address(ra["da"]),"next_accept_rise":r_a_tick,"next_return_rise":r_done_tick,
            "next_word":r_done["dr"],
        },
        "write_after_reset":{
            "addr":address(w["da"]),"before_falling_ns":int(early1[3]),"after_falling_ns":int(late[3]),
            "pre_fall_logical":mapping(early0[4:])["word"],"pre_fall_openram":mapping(early1[4:])["word"],
            "post_fall_both":mapping(late[4:])["word"],"read_rise":wrd_tick,"read_word":wrd["cr"],
        },
        "guard":{
            "accept_rise":g_tick,"return_rise":gd_tick,"error_addr":address(gd["faul"]),
            "physical_dma":int(g["P"][1]),"cpu_word":gd["cr"],"p1_word":gd["fr"],
            "replacement":int(gd["D"][0]) & int(gd["D"][1]),
        },
    }

if __name__ == "__main__":
    arg = sys.argv[1]
    published = json.loads((HERE/"results.json").read_text())
    assert published == EXPECTED
    if arg != "--verify-published":
        replay = normalized(pathlib.Path(arg))
        assert replay == published
    print("A1 summary PASS")
