"""Exercise OCR build validation and both comparison policies."""
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
COMPARE = ROOT / "tools/compare_ocr.py"
ARCHIVE = ROOT / "evidence/standalone/ocr"


class OcrCommandTests(unittest.TestCase):
    def command(self, *args):
        return subprocess.run(args, cwd=ROOT, text=True, capture_output=True)

    def test_invalid_firmware_optimization_leaves_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "new run"
            result = self.command("make", "ocr-build", f"RUN={run}", "OCR_OPT=-O3")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("invalid choice", result.stderr)
            self.assertFalse(run.exists())

    def test_invalid_jobs_leave_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "new run"
            for jobs in ("0", "-3", "", "1.5"):
                with self.subTest(jobs=jobs):
                    result = self.command("make", "ocr-build", f"RUN={run}", f"JOBS={jobs}")
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("positive integer", result.stderr)
                    self.assertFalse(run.exists())

    def test_invalid_jobs_stop_parallel_regression_at_make_parse_time(self):
        result = self.command("make", "--no-print-directory", "-n", "-j4", "regression", "JOBS=0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("JOBS must be a positive integer", result.stderr)
        self.assertEqual("", result.stdout)

    def test_legacy_and_explicit_exact_agree(self):
        args = (sys.executable, "-B", COMPARE, "--runs", ARCHIVE, "--batches", "32")
        old = self.command(*args)
        exact = self.command(*args, "--exact-reference")
        self.assertEqual(old.returncode, 0, old.stderr)
        self.assertEqual(exact.returncode, 0, exact.stderr)
        self.assertEqual(old.stdout, exact.stdout)
        self.assertEqual(exact.stdout.count(" MATCH\n"), 6)

    def test_exact_rejects_size_without_reference(self):
        result = self.command(sys.executable, "-B", COMPARE, "--runs", ARCHIVE, "--batches", "31",
                              "--exact-reference")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no exact reference", result.stderr)
        self.assertNotIn("MATCH", result.stdout)

    def test_functional_replays_raw_evidence_and_uses_its_own_verdict(self):
        result = self.command(sys.executable, "-B", COMPARE, "--runs", ARCHIVE, "--batches", "32",
                              "--functional")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count(" FUNCTIONAL PASS\n"), 6)
        self.assertNotIn("MATCH", result.stdout)

    def test_functional_rejects_corrupt_capture_even_with_the_reference_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            for src in ARCHIVE.iterdir():
                if src.is_file():
                    (raw / src.name).symlink_to(src)
            shutil.copytree(ARCHIVE / "m32", raw / "m32")
            capture = raw / "m32/negative-stages.bin.gz"
            damaged = bytearray(gzip.decompress(capture.read_bytes()))
            damaged[64] ^= 1  # First byte of the negative singleton's FC1 output.
            capture.write_bytes(gzip.compress(damaged))
            result = self.command(sys.executable, "-B", COMPARE, "--runs", raw, "--batches", "32",
                                  "--functional")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("negative-retain: FC1 capture differs from oracle", result.stderr)
            self.assertNotIn("FUNCTIONAL PASS", result.stdout)

    def test_reference_size_never_falls_back_on_cycle_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "m32").mkdir()
            summary = json.loads((ARCHIVE / "m32/summary.json").read_text())
            summary["modes"]["retain"]["cycles"]["total"] += 1
            (run / "m32/summary.json").write_text(json.dumps(summary))
            for args in ((), ("--exact-reference",)):
                with self.subTest(args=args):
                    result = self.command(sys.executable, "-B", COMPARE, "--runs", run, "--batches", "32", *args)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("simulation summary differs", result.stderr)
                    self.assertEqual("", result.stdout)


if __name__ == "__main__":
    unittest.main()
