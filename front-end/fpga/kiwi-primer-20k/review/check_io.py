"""Audit expected SP-independent I/O topology after synth_gowin on these two builds."""
import json, sys
from pathlib import Path
from hashlib import sha256


def require(test, msg):
    if not test:
        raise ValueError(msg)


def check(file):
    buf = file.read_bytes()
    m = json.loads(buf)["modules"]["kiwi_host"]
    ports, nets, cells = m["ports"], m["netnames"], list(m["cells"].values())

    def driver(key, bits):
        found = [c for c in cells if c["connections"].get(key) == bits
                 and c["port_directions"].get(key) == "output"]
        require(len(found) == 1, (key, bits, len(found)))
        return found[0]

    def inbuf(port):
        found = [c["connections"]["O"] for c in cells if c["type"] == "IBUF"
                 and c["connections"]["I"] == ports[port]["bits"]]
        require(len(found) == 1, port)
        return found[0]

    ref = inbuf("ref_clk")
    ce = set()
    phase = nets["phase"]["bits"]
    for pin, reg in [("load_ready","ready_i"), ("boot_run","run_i"),
                     ("boot_error","error_i"), ("boot_timeout","timeout_i"),
                     ("result_valid","valid_i"), ("result_data","data_i")]:
        ib = inbuf(pin)
        dff = driver("Q", nets[reg]["bits"])
        p = dff["connections"]
        require(dff["type"] == "DFFE" and p["CLK"] == ref and p["D"] == ib, pin)
        users = [(k, c["type"]) for c in cells for k, bits in c["connections"].items()
                 if c["port_directions"].get(k) == "input" and ib[0] in bits]
        require(users == [("D","DFFE")], (pin, users))
        ce.add(tuple(p["CE"]))
    require(len(ce) == 1, "not one common receive strobe")
    lut = driver("F", list(ce.pop()))
    require(lut["type"] == "LUT4", "strobe not LUT4")
    inputs = [lut["connections"][f"I{k}"][0] for k in range(4)]
    require(sorted(inputs) == sorted(phase), "strobe does not use all phase bits")
    mask = int(lut["parameters"]["INIT"], 2)
    active = [i for i in range(16)
              if (mask >> sum(((i >> phase.index(b)) & 1) << j
                               for j,b in enumerate(inputs))) & 1]
    require(active == [14], ("RX sampling phase", active))
    for pin in ["chip_clk", "sys_rst_n", "load_valid", "load_data"]:
        ob = driver("O", ports[pin]["bits"])
        require(ob["type"] == "OBUF", pin)
        source = ob["connections"]["I"]
        dff = driver("Q", source)
        require(dff["connections"]["CLK"] == ref, pin)
        if pin == "chip_clk":
            require(source == [phase[3]] and dff["type"] == "DFF", "forwarded clock")
        else:
            require(dff["type"] == "DFFRE", (pin, dff["type"]))
    prev = inbuf("reset_n")
    for name in ["meta", "host_rst_n"]:
        ff = driver("Q", nets[name]["bits"])
        p = ff["connections"]
        require(ff["type"] == "DFF" and p["D"] == prev and p["CLK"] == ref, name)
        prev = p["Q"]
    print(file.name, sha256(buf).hexdigest(), "RX=6xIBUF->DFFE CE=phase14 only",
          "TX=3xDFFRE->OBUF clk=phase[3]DFF->OBUF reset=2xDFF")


if __name__ == "__main__":
    for demo in [0, 1]:
        check(Path(sys.argv[1]) / f"mapped{demo}.json")
