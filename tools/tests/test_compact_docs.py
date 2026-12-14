"""Negative controls for the A1-Compact evidence and contract checker."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_compact_docs as docs
import compact_transactions as transactions
from compact_rtl import report
from compact_workloads import classify


class CompactDocsTest(unittest.TestCase):
    def test_history_is_pinned_independently_of_new_rtl_run(self):
        with ZipFile(docs.E / "review-20261213.zip") as z:
            origin = json.loads(z.read(docs.HISTORY + "factor/origin.json"))
        with ZipFile(docs.E / "rebuild.zip") as z:
            info = json.loads(z.read("rebuild.json"))
        docs.validate_rebuild_revision(origin, info)
        other = "a655de3b3e0e4b2b8efbcf2f2ebbbf021d8fb9ce"
        with self.assertRaisesRegex(ValueError, "rebuild revision"):
            docs.validate_rebuild_revision(origin, dict(info, revision=other))
        with self.assertRaisesRegex(ValueError, "original study revision"):
            docs.validate_rebuild_revision(dict(origin, commit=other), dict(info, revision=other))

    def test_regression_rejects_changed_inputs_or_malformed_provenance(self):
        run = dict(git="a655de3b3e0e4b2b8efbcf2f2ebbbf021d8fb9ce", working_tree=[], input_sha256=docs.inputs())
        docs.validate_inputs(run)
        for key, value in (("git", "main"), ("working_tree", None)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Git provenance"):
                docs.validate_inputs({**run, key: value})
        for name in ("Makefile", "front-end/rtl/compact/instruction_decoder.v"):
            digests = {**run["input_sha256"], name: "0"*64}
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "input drift"):
                docs.validate_inputs(dict(run, input_sha256=digests))

    def test_trace_drift(self):
        rows = docs.read_csv(docs.VP / "compact-traceability.csv")
        for key, value in (("id", rows[1]["id"]), ("testpoints", "VT-MISSING"),
                           ("status", "PASS"), ("configuration_and_execution", "I · PLAN"),
                           ("evidence", "NONE")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                docs.validate_trace([{**rows[0], key: value}, *rows[1:]])

    def test_csr_drift(self):
        rows = docs.read_csv(docs.VP / "compact-csr.csv")
        for idx, key, value in ((1, "reset", "0x00030000"), (16, "access", "RW"),
                                (16, "write_mask", "0xFFFFFFFF"), (23, "effect", "always_read")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                changed = [dict(row) for row in rows]
                changed[idx][key] = value
                docs.validate_csr(changed)

    def test_thesis_drift(self):
        jobs = docs.read_csv(docs.E / "jobs.csv")
        effects = docs.read_csv(docs.E / "effects.csv")
        modes = json.loads((docs.E / "modes.json").read_text())
        thesis = (docs.ROOT / "report/luan-diem-compact.md").read_text()
        for question, old in (("Q1", "5,02%"), ("Q2", "2.103 / 2.128"), ("Q3", "58,61%"), ("Q4", "145.156")):
            with self.subTest(question=question), self.assertRaisesRegex(ValueError, question):
                docs.validate_thesis(jobs, effects, modes, thesis.replace(old, "bogus"))

    def test_incomplete_run(self):
        with tempfile.TemporaryDirectory() as tmp, ZipFile(docs.E / "front-end-logs.zip") as archive:
            root = Path(tmp)
            for name in archive.namelist():
                if name.endswith((".json", ".log")):
                    archive.extract(name, root)
            self.assertEqual(report(root)["lint_review"], "OPEN")
            for name, old, new, reason in (
                ("lint.log", "", "%Warning-NEW: test\n", "new lint warnings"),
                ("csr.log", "5600", "5599", "CSR"),
                ("panels/case2.log", "writes=65", "writes=64", "partial C"),
                ("compact/blocks/compact-ocr/negative.log", "marker=3", "marker=4", "negative FC1"),
            ):
                with self.subTest(name=name):
                    f = root / name
                    saved = f.read_text()
                    f.write_text(saved.replace(old, new, 1))
                    try:
                        with self.assertRaisesRegex(ValueError, reason):
                            report(root)
                    finally:
                        f.write_text(saved)

    def test_command_identity_and_failures(self):
        with ZipFile(docs.E / "front-end-logs.zip") as archive:
            steps = json.loads(archive.read("run.json"))["commands"]
            docs.validate_commands(archive, steps)
            for name, patch in (("write-address", {"exit": 0}), ("write-ack", {"expected_failure": "timeout"}),
                                ("irq-drop", {"sha256": "0"*64}), ("irq-3", {"name": "irq-4"}),
                                ("write-sweep", {"exit": 1, "expected_failure": "timeout"})):
                altered = [step if step["name"] != name else {**step, **patch} for step in steps]
                with self.subTest(name=name), self.assertRaises(ValueError):
                    docs.validate_commands(archive, altered)
            raw = archive.read("irq-drop.log").decode()
            with self.assertRaisesRegex(ValueError, "IRQ_LEVEL_MISMATCH"):
                transactions.check_negative("%Error: Bad build\n" + raw, transactions.NEGATIVE["irq-drop"])

    def test_ram_fixtures(self):
        with ZipFile(docs.E / "front-end-logs.zip") as archive:
            images = json.loads(archive.read("run.json"))["transaction_images"]
            transactions.check_images(archive, images)
            with self.assertRaisesRegex(ValueError, "fixture hashes"):
                transactions.check_images(archive, {**images, "faultirq-0.hex": images["faultirq-7.hex"]})

    def test_write_monitor_evidence(self):
        with ZipFile(docs.E / "front-end-logs.zip") as archive:
            raw = archive.read("write-sweep.log").decode()
        for old, new in (("words=72", "words=71"), ("forced=6", "forced=5"),
                         ("ack=2", "ack=1"), ("irq=0", "irq=1"), ("gap=34", "gap=4096")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                docs.validate_traffic(raw.replace(old, new, 1))
        # An identical error in both members of each pair evades a comparison within the pair.
        with self.assertRaisesRegex(ValueError, "DMA byte prediction"):
            docs.validate_traffic(raw.replace("dma_r=1576", "dma_r=1580"))
        self.assertEqual(docs.expected_read_words(7, 32, 73)[0], 138)
        self.assertEqual(docs.expected_read_words(6, 8, 80)[0], 120)

    def test_fault_irq_evidence(self):
        with ZipFile(docs.E / "front-end-logs.zip") as archive:
            for case, old, new in ((2, "both=1", "both=0"), (4, "collision=1", "collision=0"),
                                   (5, "value=00003220", "value=00003224"), (3, "partial=64", "partial=65"),
                                   (6, "step=6 wr=1", "step=6 wr=0"), (0, "done_isr=1", "done_isr=2"),
                                   (7, "wd_pre=4095", "wd_pre=4094")):
                log = archive.read(f"irq-{case}.log").decode()
                transactions.check_irq(log, case)
                with self.subTest(case=case), self.assertRaises(ValueError):
                    transactions.check_irq(log.replace(old, new, 1), case)

    def test_unsupported_instruction_side_effects(self):
        with ZipFile(docs.E / "front-end-logs.zip") as z:
            oracle = docs.progress.access
            locked, fixed = [z.read(f"{side}-reserved.log").decode() for side in ("locked","fixed")]
            self.assertEqual(oracle.review("reserved", locked, original=True)["traps"], 8)
            self.assertEqual(oracle.review("reserved", fixed)["traps"], 16)
            for wrong, original in ((locked,False), (fixed,True),
                                    (fixed.replace("0020c023", "0020d023",1),False),
                                    (locked.replace("40001020 1 1", "40001020 1 3",1),True)):
                with self.assertRaises(ValueError):
                    oracle.review("reserved", wrong, original=original)

    def test_access_progress_corruption(self):
        with ZipFile(docs.E / "front-end-logs.zip") as z:
            for name, old, new in (("fetch","TRAP 00003ffe","TRAP 00004000"),
                                   ("rvc","DENY 00004000","DENY 00004004"),
                                   ("apb","4000105c 0 0 00000000 1","4000105c 0 0 00000000 0"),
                                   ("p-15-32-73","gap=34","gap=49"),
                                   ("p-15-32-73","groups=152","groups=151"),
                                   ("p-15-32-73","compete=946","compete=945")):
                raw = z.read("fixed-"+name+".log").decode()
                self.assertIn(old,raw)
                with self.subTest(name=name,old=old), self.assertRaises(ValueError):
                    docs.progress.access.review(name,raw.replace(old,new,1))

    def test_formal_and_lint_records(self):
        with ZipFile(docs.E / "mutations.zip") as z:
            raw = z.read("fabric/sim.log").decode()
            for code, change in ((0,raw),(2,raw.replace("compact_fabric.sv:43.","compact_fabric.sv:44."))):
                with self.assertRaises(ValueError):
                    docs.mutations.check("fabric",change,code)
        with ZipFile(docs.E / "front-end-logs.zip") as z:
            lint = docs.read_csv(docs.VP / "compact-lint-review.csv")
            raw = z.read("lint.log").decode()
            for rows in (lint[:-1], [{**lint[0],"status":"WAIVED"},*lint[1:]],
                         [{**lint[0],"line":"1"},*lint[1:]]):
                with self.assertRaises(ValueError):
                    docs.validate_lint(rows,raw)
            with self.assertRaisesRegex(ValueError,"fabric-cover reachability"):
                docs.progress.review(lambda key:z.read(key+".log").decode().replace("Reached cover statement","",1))

    def test_decoder_identity_and_known_status(self):
        with ZipFile(docs.E / "front-end-logs.zip") as z:
            for field in ("decoder_sha256","locked_aliases","images","argv"):
                run = json.loads(z.read("run.json"))
                if field == "images":
                    run["progress"][field]["mcu-apb.hex"] = "0"*64
                elif field == "argv":
                    cmd = next(c for c in run["commands"] if c["name"]=="locked-build")
                    cmd["argv"] = [docs.progress.ACTIVE if a.endswith("/instruction_decoder.v") else a
                                   for a in cmd["argv"]]
                else:
                    run["progress"][field] = "wrong"
                with self.subTest(field=field), self.assertRaises(ValueError):
                    docs.validate_progress(z,run)
        rows = docs.read_csv(docs.VP / "compact-traceability.csv")
        next(r for r in rows if r["id"]=="CMP-ISA-01")["status"] = "BLOCKED"
        with self.assertRaisesRegex(ValueError, "review status"):
            docs.validate_trace(rows)

    def test_global_progress_evidence(self):
        proof=(docs.ROOT/"research/compact-bounds/README.md").read_text()
        docs.validate_bounds(docs.SPEC,docs.PLAN,proof)
        for term in ("4.977.409","**44**","**46**"):
            with self.subTest(term=term), self.assertRaises(ValueError):
                docs.validate_bounds(docs.SPEC.replace(term,"wrong"),docs.PLAN,proof)
        runner=docs.runpy.run_path(str(docs.ROOT/"research/compact-bounds/run.py"))
        with ZipFile(docs.E/"bounds.zip") as z:
            il=z.read("global-prove/design.il")
            with self.assertRaisesRegex(ValueError,"initial state"):
                runner["structure"](il.replace(b'"fresh"',b'"stale"'))
            with self.assertRaisesRegex(ValueError,"cutpoints"):
                runner["structure"](il+b"assume")
            for name, phrase, code in (("link-cover",b"Reached cover statement",0),
                                       ("global-prove",b"Checking assertions in step 2",0),
                                       ("stuck-read",b"Assert failed in",2),
                                       ("reach",b"reachable at bound k = 45",0)):
                raw=z.read(name+".log")
                self.assertIn(phrase,raw)
                with self.subTest(name=name), self.assertRaises(ValueError):
                    runner["inspect"](name, raw.replace(phrase,b"removed"),code)

    def test_uci_thesis(self):
        data=json.loads((docs.E/"digits/result.json").read_text())
        thesis=(docs.ROOT/"report/luan-diem-compact.md").read_text()
        docs.validate_uci(data,thesis)
        data["runs"][0]["compact"]["app"]+=1
        with self.assertRaisesRegex(ValueError,"UCI thesis"):
            docs.validate_uci(data,thesis)

    def test_strip_boundaries(self):
        for rows, limit in ((5, 102), (6, 85), (7, 73)):
            for m in (rows, rows + 24):
                self.assertTrue(classify(m, 9, limit)[1])
                self.assertFalse(classify(m, 9, limit + 1)[1])
                self.assertFalse(classify(m, 8, limit)[1])
        self.assertEqual(classify(4, 9, 128), (True, False))
        self.assertEqual(classify(8, 9, 65), (False, False))
        with self.assertRaises(ValueError):
            classify(0, 9, 65)


if __name__ == "__main__":
    unittest.main()
