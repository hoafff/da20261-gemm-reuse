"""Check the Compact document set and evidence snapshot. This is not RTL signoff."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import compact_transactions as transactions
import compact_progress as progress
import compact_mutations as mutations
from compact_rtl import inputs, report
from compact_workloads import study, require, classify

ROOT = Path(__file__).resolve().parents[1]
VP = ROOT / "report/vplan"
E = ROOT / "evidence/compact/rtl-study"
BASE = (ROOT / "reference/r4.5/SPEC.md").read_text()
SPEC = (ROOT / "SPEC.md").read_text()
PLAN = (ROOT / "report/verification-plan.md").read_text()
HISTORY = "DA20261-evidence/"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def validate_trace(rows, plan=PLAN):
    original = {s.upper() for s in re.findall(r'id="req-(v2-[a-z]+-\d+)"', BASE)}
    ic = set(re.findall(r"^\| (IC-[A-Z]+-\d+) \|", SPEC, re.M))
    new = set(re.findall(r"\*\*(CMP-[A-Z0-9]+-\d+)\.", SPEC))
    require((len(original), len(ic), len(new)) == (76, 5, 14), "source IDs")
    require(Counter(r["id"] for r in rows) == Counter(original | ic | new), "missing or duplicate ID")
    points = re.findall(r"^\| (VT-[A-Z0-9]+) \| ([A-Z/]+ · (?:RUN|REPLAY|PLAN|DEFER)) \|", plan, re.M)
    tests = dict(points)
    require(len(tests) == len(points) == 43, "testpoint inventory")
    deferred = {"V2-RST-004", "V2-PERF-004", "IC-PHY-01"}
    linked = set()
    for r in rows:
        key = r["id"]
        require(all(r.values()) and (ROOT / r["implementation"]).is_file(), key + " source")
        require(r["status"] in {"OPEN", "PARTIAL", "DEFERRED", "BLOCKED"}, key + " status")
        require((r["status"] == "DEFERRED") == (key in deferred), key + " scope")
        expected = ({"DEFERRED"} if key in deferred else {"INHERIT", "OVERRIDE"} if key in original
                    else {"NEW"} if key in new else {"BASELINE"} if key == "IC-REUSE-01" else {"PROJECT"})
        require(r["applies"] in expected, key + " disposition")
        if key in ("CMP-ISA-01", "V2-WD-002", "CMP-WD-01", "V2-LIVE-001"):
            require(r["status"] == "PARTIAL", key + " review status")
        if key=="CMP-ISA-01":
            require(r["implementation"] == "front-end/"+progress.ACTIVE, "decoder source")
        if key in original:
            require(r["origin"] == "reference/r4.5/SPEC.md#req-" + key.lower(), key + " origin")
        elif key in new:
            section = SPEC.split('id="' + r["spec"].split("#")[1] + '"')[-1].split("<a id=")[0]
            require(key in section, key + " section")
        require(r["spec"].startswith("SPEC.md#") and 'id="' + r["spec"].split("#")[1] + '"' in SPEC,
                key + " missing SPEC anchor")
        refs = r["testpoints"].split()
        if key in ("CMP-WD-01", "V2-LIVE-001", "V2-WD-002"):
            require({"VT-BOUND", "VT-FLINK"} <= set(refs), key+" missing system proof")
        if key in ("IC-REUSE-02", "CMP-MEAS-01", "CMP-STRIP-01", "V2-PERF-003"):
            require("VT-UCI" in refs, key+" missing Fourier comparison")
        linked.update(refs)
        require(all(t in tests for t in refs), key + " test")
        require(r["configuration_and_execution"] == " | ".join(tests[t] for t in refs), key + " DUT")
        for test, evidence in (("VT-WRITE", "write-sweep"), ("VT-FAULTIRQ", "irq-2"),
                               ("VT-WATCH", "control-edges"), ("VT-DECODE", "locked-reserved"),
                               ("VT-DECODE", "fixed-reserved"), ("VT-PRESS", "locked-p-15-32-73"),
                               ("VT-FFAB", "fabric-prove"), ("VT-FFIFO", "fifo2-prove"),
                               ("VT-FFIFO", "fifo8-prove"), ("VT-FSTEP", "core_steps-prove"),
                               ("VT-FDEC", "decode-prove"), ("VT-FWAIT", "reader_wait-prove"),
                               ("VT-FWAIT", "writer_wait-prove")):
            if test in refs:
                require("evidence/compact/rtl-study/front-end-logs.zip!" + evidence + ".log"
                        in r["evidence"].split(" | "), key + " missing " + test + " evidence")
        for point, logs in (("VT-UCI", ("digits/result.json", "digits/runs.zip!jobs.jsonl")),
                            ("VT-FLINK", ("bounds.zip!link-prove.log", "bounds.zip!link-cover.log")),
                            ("VT-BOUND", ("bounds.zip!global-prove.log", "bounds.zip!global-cover.log"))):
            if point in refs:
                for log in logs:
                    require("evidence/compact/rtl-study/"+log in r["evidence"].split(" | "),
                            key+" missing "+point)
        if "VT-MUTATE" in refs:
            require("evidence/compact/rtl-study/mutations.zip!manifest.json" in r["evidence"], key + " counterexamples")
        if r["evidence"] == "NONE":
            require(r["status"] != "PARTIAL", key + " missing evidence")
        else:
            for path in r["evidence"].split(" | "):
                name, _, member = path.partition("!")
                require((ROOT / name).is_file(), key + " artifact")
                if member:
                    with ZipFile(ROOT / name) as archive:
                        require(member in archive.namelist(), key + " log")
    require(linked == set(tests), "unlinked testpoint")
    print("Requirements", len(rows), dict(Counter(r["status"] for r in rows)))
    print("Testpoints", len(tests), dict(Counter(v.split()[-1] for v in tests.values())))


def validate_csr(rows):
    # Reference defines the shared offsets, modes and masks. Three identity values change on TK64.
    original = re.findall(r"^\| `(0x[0-9A-F]{3})` \| `(\w+)` \| ([^|]+) \| `(0x[0-9A-F]{8})` \|", BASE, re.M)
    masks = {n: (m, w) for n, m, w in re.findall(
        r"^\| `(\w+)` \| `(0x[0-9A-F]{8})` \| `(0x[0-9A-F]{8})` \|", BASE, re.M)}
    require(len(original) == len(rows) == len(masks) == 25, "register count")
    identity = {1: "0x80030001", 2: "0x0000707F", 3: "0x40080802"}
    rtl = (ROOT / "front-end/rtl/gemm/control/r4_control.sv").read_text().lower()
    sdk = (ROOT / "software/sdk/bsp/job.c").read_text().lower()
    for i, (row, (offset, name, mode, reset)) in enumerate(zip(rows, original, strict=True)):
        fields, write = masks[name]
        reset = identity.get(i, reset)
        if i == 2:
            fields = reset
        mode = mode.split()[0]
        require((row["offset"], row["name"], row["access"], row["reset"]) == (offset, name, mode, reset), name)
        require((row["field_mask"], row["write_mask"]) == (fields, write), name + " masks")
        state = ("unlocked" if 8 <= i <= 14 else "admission_on_start" if i == 6
                 else "all" if i in (16, 17, 21) else "none")
        require(row["write_state"] == state and row["effect"], name + " state")
        require(f"| {offset} | {name} | {mode} | {reset} |" in SPEC, name + " SPEC")
        if i < 6:
            value = int(reset, 16)
            require(re.search(rf"^\s*{i}: rd = (?:experiment \? )?32'h{value:08x}\b", rtl, re.M),
                    name + " RTL")
            field = ("id", "abi", "caps", "geometry", "limits", "memory")[i]
            require(re.search(rf"\b{field}\s*(?:==|!=)\s*0x0*{value:x}\b", sdk), name + " SDK")
    require(rows[16]["effect"] == "event_wins_clear" and rows[22]["effect"] == "capture_64_return_low"
            and rows[23]["effect"] == "require_snapshot_return_high", "IRQ or snapshot")
    print("CSR 25 offsets, modes, masks, reset values and six identity constants")


def validate_rebuild_revision(origin, info):
    # The paired study predates V4 and is independent of the Git base of a fresh RTL run.
    require(origin["commit"] == "7600d0367defcf5814fd5086ee0b69fdc11df94f", "original study revision")
    require(info["revision"] == origin["commit"] and info["input_file_count"] == 123, "rebuild revision")


def validate_rebuild(jobs):
    with ZipFile(E / "rebuild.zip") as rebuilt, ZipFile(E / "review-20261213.zip") as original:
        origin = json.loads(original.read(HISTORY + "factor/origin.json"))
        info = json.loads(rebuilt.read("rebuild.json"))
        validate_rebuild_revision(origin, info)
        require(set(rebuilt.namelist()) == {"rebuild.json", *info["sha256"]}, "rebuild inventory")
        for member, digest in info["sha256"].items():
            require(sha256(rebuilt.read(member)).hexdigest() == digest, "rebuild hash " + member)
        require(rebuilt.read("inputs.sha256") == original.read(HISTORY + "logs/inputs.sha256"),
                "clean checkout inputs")
        require(rebuilt.read("replay-strip/jobs.csv") == original.read(HISTORY + "strip1/jobs.csv"),
                "rebuilt jobs vs original")
        for variant in ("compact", "split"):
            log = rebuilt.read(f"replay-strip/{variant}/trace.log").decode()
            observed = [list(map(int, line.split()[1:])) for line in log.splitlines() if line.startswith("WINDOW ")]
            require("COMPACT_SOC_PASS jobs=16 irqs=8" in log and len(observed) == len(jobs), variant)
            for i, (row, values) in enumerate(zip(jobs, observed, strict=True)):
                expected = [int(row[k]) for k in "MNK"] + [i] + [
                    int(row[k]) for k in ("cycles_" + variant, "A_" + variant, "B", "C")]
                require(values == expected and row["policy"] == ("irq" if i % 2 else "poll"),
                        f"rebuilt job {variant} {i}")
        isa = rebuilt.read("logs/replay-isa.log").decode()
        stores = re.findall(r"OBSERVED store.*addr=(\w+) word=(\w+)", isa)
        require(stores == [("00000ff0", "00000046"), ("00000ff4", "00000000"), ("00000ff8", "00000046")]
                and "ENCODING_COLLISION_REPRODUCED" in isa, "ISA collision")


def validate_thesis(jobs, effects, modes, thesis):
    def vi(number):
        return f"{int(number):,}".replace(",", ".")

    def pct(number):
        return f"{number:.2f}%".replace(".", ",")

    require(all(f"| Q{i} ·" in thesis and f"| Q{i} ·" in PLAN for i in range(1, 5)), "research questions")
    for r in effects:
        base, hold = int(r["reload"]), int(r["hold"])
        require(base - hold == int(r["saved"]) and abs(100*(base-hold)/base - float(r["percent"])) < 1e-9,
                "reuse arithmetic")
        if int(r["batch"]) == 32 or (r["fw"], r["reader"]) == ("rowwise", "fast"):
            fw = {"reference": "Tham chiếu", "rowwise": "Rowwise"}[r["fw"]]
            reader = {"fast": "Compact", "legacy": "Cũ"}[r["reader"]]
            line = f"| {fw} | {r['batch']} | {reader} | {vi(base)} | {vi(hold)} | {pct(100*(base-hold)/base)} |"
            require(line in thesis.replace("**", ""), "Q1 " + line)
    for poll, irq in zip(jobs[::2], jobs[1::2], strict=True):
        shape = ",".join(poll[k] for k in "MNK")
        require(all(poll[k] == irq[k] for k in ("M", "N", "K", "A_split", "A_compact", "B", "C")), "Q2 pair")
        line = (f"| {shape} | {vi(poll['A_split'])} → {vi(poll['A_compact'])} | "
                f"{vi(poll['cycles_split'])} → {vi(poll['cycles_compact'])} | "
                f"{vi(poll['saved'])} / {vi(irq['saved'])} |")
        require(line in thesis.replace("**", ""), "Q2 " + line)
    for batch in (1, 32):
        selected = [r for r in modes if r["max_batch"] == batch]
        cycles = {r["execution_mode"]: r["marker_1_to_6_cycles"] for r in selected}
        require(len(selected) == 4 and set(cycles) == {0, 1, 2, 3}, "Q3 modes")
        line = "| " + " | ".join([str(batch), *(vi(cycles[i]) for i in (2, 3, 1, 0)),
                                   pct(100*(cycles[1]-cycles[0])/cycles[1])]) + " |"
        require(line in thesis, "Q3 " + line)
    trace = study()
    require(trace == json.loads((E / "workloads.json").read_text()), "VWW eligibility")
    for key, label in [("original", "VWW gốc"), ("narrow", "VWW rút gọn")]:
        entry = trace[key]
        line = (f"| {label} | {entry['jobs']} | {entry['reusable_jobs']} | "
                f"{entry['extra_over_split']} | {vi(entry['C_words'])} |")
        require(line in thesis.replace("**", ""), "Q4 " + line)


COMMANDS = (
    "verilator yosys sby sources lint contract-fw contract-build contract "
    "write-fw write-build write-smoke write-address write-data write-ack write-sweep "
    "faultirq-fw faultirq-build irq-0 irq-1 irq-2 irq-3 irq-4 irq-drop irq-5 irq-6 irq-7 "
    "control-build control-edges control-base apb-prove apb-cover csr compact-formal "
    "compact-preflight compact-blocks compact-reader-boundary panels dispatch-replay"
).split()


COMMANDS += ["decoder-patch", *(name for _, _, name, _ in progress.task_names())]
for variant in ("locked", "fixed"):
    COMMANDS += [variant + "-build", *(variant + "-" + name for name in progress.access.NAMES)]
COMMANDS += ["no-credit", "locked-write-build", "locked-write", "locked-irq-build",
             *(f"locked-irq-{i}" for i in range(8)), "locked-ocr-build", "locked-ocr"]


def validate_commands(archive, commands):
    require([step["name"] for step in commands] == COMMANDS, "incomplete run or command order")
    for step in commands:
        name = step["name"]
        marker = (transactions.NEGATIVE | progress.NEGATIVE).get(name)
        log = archive.read(name + ".log")
        require(step.get("expected_failure") == marker and step["exit"] == int(marker is not None)
                and sha256(log).hexdigest() == step["sha256"], "command " + name)
        if marker:
            transactions.check_negative(log.decode(), marker)


def expected_read_words(m, n, k):
    """Count distinct word addresses per frame from dense row intervals, without any DUT tags."""
    def frame(base, rows, stride, width):
        words = set()
        for i in range(rows):
            start = base + i * stride
            words.update(range(start // 4, (start + width - 1) // 4 + 1))
        return len(words)

    a, b = 0, 0
    for x in range(0, m, 8):
        rows = min(m - x, 8)
        for y in range(0, n, 8):
            for t in range(0, k, 64):
                depth = min(k - t, 64)
                if y == 0 or rows * k > 512:
                    a += frame(x*k + t, rows, k, depth)
                b += frame(t*n + y, depth, n, min(n - y, 8))
    return a, b


def validate_traffic(raw):
    summary = transactions.check_writes(raw, len(transactions.SHAPES))
    require(summary == dict(jobs=704, max_idle=34, irq=352, words=143000, ack=3168,
                            forced=4752, stalls=4986), "write totals vs vPlan")
    bins = Counter()
    for line in raw.splitlines():
        if not line.startswith("WRITE_JOB "):
            continue
        fields = dict((key, int(v)) for key, v in re.findall(r"(\w+)=(\d+)", line))
        m, n, k = (fields[key] for key in ("m", "n", "k"))
        a, b = expected_read_words(m, n, k)
        require(fields["dma_r"] == 4 * (a + b), "DMA byte prediction " + str(fields["id"]))
        tail = m - 8
        group = ("single" if n == 8 else "overflow" if tail*k > 512 else
                 "extra" if classify(m, n, k)[1] else "shared")
        bins[group, fields["irq"], bool(fields["forced"])] += 1
    for group, poll, irq in (("single", 48, 40), ("overflow", 34, 38),
                             ("shared", 76, 80), ("extra", 18, 18)):
        for stress in (False, True):
            require((bins[group, 0, stress], bins[group, 1, stress]) == (poll, irq), group + " bins")
    print("704 write jobs, predicted DMA read bytes, 16 shape/policy/stall combinations")


def validate_lint(rows, raw):
    records = []
    for i, row in enumerate(rows, 1):
        source = row["source"]
        require(row["id"] == f"L{i:03}" and all(row.values()) and (ROOT / source).is_file()
                and row["status"] == "OPEN" and row["priority"] in ("P1","P2","P3"),
                "lint record " + str(i))
        file = "../" + source if source.startswith("vendor/") else source.removeprefix("front-end/")
        records.append(f"%Warning-{row['rule']}: {file}:{row['line']}:{row['column']}: {row['message']}")
    observed = Counter(line for line in raw.splitlines() if line.startswith("%Warning-"))
    require(Counter(records) == observed and len(rows) == 138, "lint inventory")
    require(Counter(r["priority"] for r in rows) == {"P1":3,"P2":51,"P3":84}, "lint priorities")
    print("138 lint findings individually indexed, 3 P1, 51 P2, 84 P3, no waivers")


def validate_progress(z, run):
    meta = run["progress"]
    data = z.read("candidate/instruction_decoder.v")
    require(sha256(data).hexdigest() == meta["decoder_sha256"] == progress.CANDIDATE_SHA,
            "candidate decoder")
    require(meta["selected"]==progress.ACTIVE and data==(ROOT/"front-end"/progress.ACTIVE).read_bytes(),
            "selected decoder")
    require(meta["locked_aliases"] == "REPRODUCED", "locked decoder status")
    require(len(meta["images"]) == len(progress.access.NAMES) == 15, "access inventory")
    for name in progress.access.NAMES:
        image = f"mcu-{name}.hex"
        raw = z.read(image)
        require(progress.access.build(name).image() == raw and
                sha256(raw).hexdigest() == meta["images"][image], image)
    for _, phase, tag, _ in progress.task_names():
        require(z.read(tag+"/status").split()[0] == b"PASS" and z.read(tag+"/PASS"), tag)
        if phase == "cover":
            traces = [path for path in z.namelist() if path.startswith(tag+"/engine_0/trace") and path.endswith(".vcd")]
            require(traces and all(b"$enddefinitions" in z.read(t) for t in traces), tag + " witnesses")
    require(json.loads(z.read("locked-ocr/result.json")) == run["observations"]["ocr"], "locked OCR")
    arch = run["observations"]["progress"]
    require(arch["geometry"]["full_soc_proof"] is False and arch["geometry"]["slabs"] == 34816
            and arch["local_proofs"] == 7 and arch["cover_points"] == 22, "formal scope")
    for name, count in (("locked",379859),("fixed",379853)):
        side = arch["variants"][name]
        require(sum(r["events"] for r in side.values()) == count, name + " event total")
        cases = [side[k] for k in progress.access.SHAPES]
        require([sum(r[k] for r in cases) for k in ("compete","stalls","cpu_wait","groups","writes","traps")]
                == [5160,591,4569,1396,3441,81] and max(r["gap"] for r in cases) == 34
                and max(r["group"] for r in cases) == 33, name + " contention")
    builds = {c["name"]: c["argv"] for c in run["commands"]}
    for name in ("locked", "fixed", "locked-write", "locked-irq", "locked-ocr"):
        args = builds[name + "-build"]
        start = args.index("-DR4_MACRO_SIM")+1
        paths = (ROOT/"front-end/rtl/compact.f").read_text().splitlines()
        if name.startswith("locked"):
            paths[paths.index(progress.ACTIVE)] = progress.DECODER
        require(args[start:start+len(paths)] == paths, name+" decoder selection")
    print("15 MCU images on 2 decoders, original alias reproduced, active decoder and 9 contested jobs checked")


def validate_inputs(run):
    require(re.fullmatch(r"[0-9a-f]{40}", run["git"]) and isinstance(run["working_tree"], list),
            "regression Git provenance")
    require(run["input_sha256"] == inputs(), "input drift, review the saved run against current inputs")


def validate_evidence():
    run = json.loads((E / "run.json").read_text())
    require(run["profile"] == "A1-Compact" and run["parameters"] == {"A_ONLY": 1, "RETAIN_A": 1, "DMA_E1": 1}
            and run["filelist"] == "front-end/rtl/compact.f" and run["result"] == "CHECKS_PASSED", "run profile")
    validate_inputs(run)
    with ZipFile(E / "mutations.zip") as mutants:
        mutations.verify(mutants)
    with ZipFile(E / "front-end-logs.zip") as z, TemporaryDirectory() as tmp:
        require(z.testzip() is None and json.loads(z.read("run.json")) == run, "log archive")
        validate_commands(z, run["commands"])
        transactions.check_images(z, run["transaction_images"])
        validate_progress(z, run)
        validate_lint(read_csv(VP / "compact-lint-review.csv"), z.read("lint.log").decode())
        validate_traffic(z.read("write-sweep.log").decode())
        require(len([n for n in z.namelist() if n.endswith("/manifest.json")]) == 6, "firmware inventory")
        for task in ("apb-prove", "apb-cover", "compact/formal/prove", "compact/formal/cover",
                     "compact/formal/column-history", "compact/formal/issuer-prove", "compact/formal/issuer-cover"):
            require(z.read(task + "/status").split()[0] == b"PASS" and z.read(task + "/PASS"), task)
        for entry in z.namelist():
            if entry.endswith((".log", ".json")):
                z.extract(entry, tmp)
            if entry.endswith("/manifest.json"):
                manifest = json.loads(z.read(entry))
                require(manifest["isa"] == "rv32ic_zicsr" and manifest["abi"] == "ilp32", entry)
                for file, tag in (("firmware.elf", "elf_sha256"), ("ram.hex", "ram_hex_sha256")):
                    data = z.read(str(Path(entry).with_name(file)))
                    require(sha256(data).hexdigest() == manifest["firmware"][tag], entry + file)
                binary = z.read(str(Path(entry).with_name("firmware.bin")))
                ram = z.read(str(Path(entry).with_name("ram.hex")))
                image = b"".join(int(word, 16).to_bytes(4, "little") for word in ram.split())
                require(len(binary) == manifest["firmware"]["image_bytes"] and len(image) == 16384
                        and image.startswith(binary), "firmware bytes " + entry)
                if entry.startswith("contract-fw/"):
                    require(manifest["firmware"] == run["contract_firmware"], "contract firmware")
        require(report(Path(tmp)) == run["observations"], "observations")
        require(len(COMMANDS) == 99 and len(run["input_sha256"]) == 143, "run inventory")
        print("99 commands including 5 targeted failures, 25 RAM fixtures and 8 IRQ cases on both decoders")
        print("Default decoder fixed, locked control reproduces aliases. Full ISA review open.")
    with ZipFile(E / "review-20261213.zip") as z:
        for line in z.read(HISTORY + "SHA256SUMS").decode().splitlines():
            expected, member = line.split("  ", 1)
            require(sha256(z.read(HISTORY + member)).hexdigest() == expected, member)
        for name, member in (("effects.csv", "factor/effects.csv"), ("jobs.csv", "strip1/jobs.csv"),
                             ("modes.json", "modes1/comparison.json")):
            require((E / name).read_text() == z.read(HISTORY + member).decode().replace("\r\n", "\n"), name)
    jobs = read_csv(E / "jobs.csv")
    require(len(jobs) == 16 and len(read_csv(E / "effects.csv")) == 10, "experiment size")
    for row in jobs:
        m, n, k = (int(row[x]) for x in "MNK")
        _, extra = classify(m, n, k)
        require(int(row["C"]) == m*n and int(row["saved"]) == int(row["cycles_split"]) - int(row["cycles_compact"]),
                "pair totals")
        diff = int(row["A_split"]) - int(row["A_compact"])
        require(diff > 0 if extra else diff == 0, "A reads vs strip prediction")
    validate_rebuild(jobs)
    validate_thesis(jobs, read_csv(E / "effects.csv"), json.loads((E / "modes.json").read_text()),
                    (ROOT / "report/luan-diem-compact.md").read_text())
    print("Rebuilt ISA stores, both 16-job traces and all four thesis tables verified")
    print("Saved logs, firmware hashes, paired results and both VWW traces checked")


def validate_uci(result,thesis):
    def vi(n):
        return f"{n:,}".replace(",", ".")
    def pair(row, name):
        return vi(row["split"][name]) + " → " + vi(row["compact"][name])
    require(len(result["runs"])==24 and result["correct"]==367, "UCI schedule")
    for a,b in zip(result["runs"][::2],result["runs"][1::2],strict=True):
        line = f"| {a['batch']} | {a['eligible']}/{a['jobs']} | {pair(a,'A')} | {pair(a,'app')} | {pair(b,'app')} |"
        require(line in thesis and a["batch"]==b["batch"] and a["policy"]=="poll" and b["policy"]=="irq"
                and pair(a,"A")==pair(b,"A"),"UCI thesis "+str(a["batch"]))


def validate_bounds(spec,plan,proof):
    # The 45 possible ranks are 0..44. Count the launch, command and two error edges.
    slots = 13*(16*(2*128 + 32*8)) + 12 + 4*(16*64) + 3 + 1
    cycles = f"{(slots+1)*45+4:,}".replace(",",".")
    require(slots==110608 and all(cycles in s and "44" in s and "46" in s
                                 for s in (spec,plan,proof)), "system bounds")
    require("**44**" in spec and "**46**" in spec and "44 cạnh" in plan
            and "tối đa 46" in plan,"watchdog limits")
    with ZipFile(E/"bounds-debug.zip") as z:
        sums=z.read("SHA256SUMS").decode().splitlines()
        require(z.testzip() is None and len(sums)==10,"debug inventory")
        for line in sums:
            digest,name=line.split("  ")
            require(sha256(z.read(name)).hexdigest()==digest,"debug hash "+name)
        for name in ("global5","global6"):
            require(b"Assert failed in global_check" in z.read(name+"/prove.log")
                    and b"$enddefinitions" in z.read(name+"/trace.vcd"), name+" debug")
    print("Progress bound", cycles, "edges including launch and terminal, 44 silent + 2 fault edges")


def main():
    require((ROOT / "docs/verification-plan.md").read_bytes() == (ROOT / "report/verification-plan.md").read_bytes(),
            "vPlan mirror")
    for path in (ROOT / "SPEC.md", ROOT / "report/verification-plan.md", ROOT / "docs/verification-plan.md",
                 ROOT / "report/luan-diem-compact.md", E / "README.md",
                 ROOT / "research/compact-bounds/README.md", ROOT / "research/compact-digits/README.md"):
        for dest in re.findall(r"\]\(([^)]+)\)", path.read_text()):
            if not dest.startswith(("http:", "https:", "#")):
                require((path.parent / dest.split("#")[0]).exists(), f"Broken link in {path}: {dest}")
    validate_trace(read_csv(VP / "compact-traceability.csv"))
    validate_csr(read_csv(VP / "compact-csr.csv"))
    validate_evidence()
    validate_bounds(SPEC,PLAN,(ROOT/"research/compact-bounds/README.md").read_text())
    runpy.run_path(str(ROOT/"research/compact-bounds/run.py"))["verify"](E/"bounds.zip")
    result = runpy.run_path(str(ROOT/"research/compact-digits/run.py"))["review"](E/"digits")
    validate_uci(result,(ROOT/"report/luan-diem-compact.md").read_text())
    print("COMPACT_DOCS_OK (consistency and replay only)")


if __name__ == "__main__":
    main()
