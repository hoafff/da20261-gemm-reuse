"""Run the packaged SDK with the real RV32 toolchain and RTL simulator."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest


SOURCE_SDK = Path(__file__).resolve().parents[1]
if (SOURCE_SDK.parent / "SHA256SUMS").is_file():
    SOURCE_ROOT = SOURCE_FRONTEND = SOURCE_SDK.parent
else:
    SOURCE_ROOT = SOURCE_SDK.parents[1]
    SOURCE_FRONTEND = SOURCE_ROOT / "front-end"
SOURCE_ENTRY = SOURCE_SDK.relative_to(SOURCE_ROOT) / "da20261.py"
EXAMPLE = "sdk/examples/gemm/main.c"

APPLICATION = """\
#include <da20261.h>
#include <string.h>
#include "settings.h"

int product(int a, int b);

int main(void) {
    static const int factors[] = {-15, 823};
    int words[4];
    memset(words, 0x5a, sizeof words);
    memcpy(words, factors, sizeof factors);
    memmove(words + 1, words, sizeof factors);
    if (memcmp(words + 1, factors, sizeof factors) != 0 || words[3] != 0x5a5a5a5a)
        return 1;
    memmove(words, words + 1, sizeof factors);
    da20261_put_i32(product(words[0], words[1]));
    return APP_RESULT;
}
"""


def tree_state(root):
    """Track source entries and write times, including empty directories."""
    return {(p.relative_to(root), p.stat().st_mtime_ns) for p in (root, *root.rglob("*"))}


class PackagedSdkTests(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.gettempdir()).resolve()
        scratch = tempfile.TemporaryDirectory(dir="/tmp" if base.is_relative_to(SOURCE_ROOT) else base)
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name)
        self.kit = self.work / "installed SDK" / "da20261-sdk-r4.5"

    def cli(self, root, *args, entry="sdk/da20261.py", python_flags=()):
        return subprocess.run(
            [sys.executable, *python_flags, entry, *args], cwd=root,
            env={**os.environ, "TMPDIR": str(self.work)}, capture_output=True,
            text=True, timeout=480,
        )

    def run_app(self, *args, status, values, cache=None, root=None, entry="sdk/da20261.py"):
        out = self.work / "run outputs"
        before = set(out.glob("da20261-run-*"))
        # Ignore inherited PYTHONPATH and bytecode settings when exercising the kit.
        proc = self.cli(root or self.kit, "run", *args, "--out", out, "--cache",
                        cache or self.work / "simulator cache", entry=entry, python_flags=("-E",))
        log = f"{proc.args} returned {proc.returncode}\n{proc.stdout}{proc.stderr}"
        self.assertEqual(proc.returncode, 0 if status == "ok" else 1, log)
        after = set(out.glob("da20261-run-*"))
        self.assertLessEqual(before, after, log)
        fresh = after - before
        self.assertEqual(len(fresh), 1, log)
        manifest = json.loads((fresh.pop() / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], status, log)
        lines = [line for line in proc.stdout.splitlines() if line.startswith("SDK_VALUE")]
        self.assertEqual(lines, [f"SDK_VALUE value={n}" for n in values], log)
        return manifest, proc.stdout

    def assert_abnormal_stop(self, *args, marker):
        manifest, stdout = self.run_app(*args, status="failed", values=[])
        self.assertRegex(stdout, rf"(?m)^{marker}\b")
        self.assertNotIn("SDK_EXIT ", stdout)
        self.assertIsNone(manifest.get("exit"))

    def install_kit(self):
        archive = self.work / "sdk.tar.gz"
        pack = self.cli(SOURCE_ROOT, "pack", "-o", archive, entry=SOURCE_ENTRY, python_flags=("-B",))
        self.assertEqual(pack.returncode, 0, pack.stdout + pack.stderr)
        with tarfile.open(archive, "r:gz") as bundle:
            if hasattr(tarfile, "data_filter"):
                bundle.extractall(self.kit.parent, filter="data")
            else:  # Python 3.9/3.10 before extraction filters were backported.
                for member in bundle.getmembers():
                    self.assertTrue(member.isfile() or member.isdir(), member.name)
                    dest = (self.kit.parent / member.name).resolve()
                    self.assertTrue(dest.is_relative_to(self.kit), member.name)
                bundle.extractall(self.kit.parent)
        packaged_test = self.kit / "sdk/tests/test_sdk.py"
        self.assertEqual(packaged_test.read_bytes(), Path(__file__).read_bytes())
        return archive

    def test_pack_matches_frontend_and_reproduces_from_install(self):
        archive = self.install_kit()
        filelist = SOURCE_FRONTEND / "rtl/soc.f"
        sources = [line for line in filelist.read_text().splitlines() if line and not line.startswith("+")]
        inputs = [*sources, "rtl/soc.f", "rtl/mcu/defines/riscv_core_defines.vh", "dv/tb/tb_sdk.sv"]
        for name in inputs:
            with self.subTest(name=name):
                self.assertEqual((self.kit / name).read_bytes(), (SOURCE_FRONTEND / name).read_bytes())

        checksums = self.kit / "SHA256SUMS"
        expected = "".join(
            f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(self.kit).as_posix()}\n"
            for path in sorted(self.kit.rglob("*"), key=lambda path: path.as_posix())
            if path.is_file() and path != checksums
        )
        self.assertEqual(checksums.read_text(), expected)

        # Kit users can rename the extracted directory, even to the checkout's "software".
        renamed = self.kit.rename(self.kit.with_name("software"))
        repacked = self.work / "another name.tar.gz"
        pack = self.cli(renamed, "pack", "-o", repacked)
        self.assertEqual(pack.returncode, 0, pack.stdout + pack.stderr)
        self.assertEqual(hashlib.sha256(repacked.read_bytes()).digest(), hashlib.sha256(archive.read_bytes()).digest())

    def test_pack_rejects_nonlocal_source_paths(self):
        archive = self.install_kit()
        original = archive.read_bytes()
        filelist = self.kit / "rtl/soc.f"
        entries = filelist.read_bytes()
        external = self.work / "extra.v"
        external.write_text("// external source\n", encoding="ascii")
        (self.kit / "rtl/linked.v").symlink_to(external)
        for entry in (str(external), "rtl/../README.md", "rtl/linked.v"):
            with self.subTest(entry=entry):
                filelist.write_bytes(entries + f"{entry}\n".encode())
                pack = self.cli(self.kit, "pack", "-o", archive)
                self.assertNotEqual(pack.returncode, 0, pack.stdout + pack.stderr)
                self.assertEqual(archive.read_bytes(), original)

    def test_relocated_sdk_reports_each_application_result(self):
        self.install_kit()

        app = self.work / "external application"
        app.mkdir()
        main, helper = app / "main.c", app / "product.c"
        main.write_text(APPLICATION, encoding="ascii")
        (app / "settings.h").write_text('#include "return code.h"\n', encoding="ascii")
        result_header = app / "return code.h"
        result_header.write_text("#define APP_RESULT 37\n", encoding="ascii")
        # A separate translation unit keeps both RV32IC multiply operands dynamic.
        helper.write_text("int product(int a, int b) { return a * b; }\n", encoding="ascii")
        trap = app / "trap.c"
        trap.write_text(
            "#include <stdint.h>\n"
            "int main(void) { return *(volatile const int *)(uintptr_t)0x4000u; }\n",
            encoding="ascii",
        )
        originals = {root: tree_state(root) for root in (self.kit, app)}

        gemm, _ = self.run_app(EXAMPLE, status="ok", values=[23, -13, 3, 6] * 2)
        stats = gemm["exit"]
        self.assertEqual(stats["code"], 0)
        self.assertGreater(stats["cycles"], 0)
        self.assertEqual((stats["starts"], stats["completes"], stats["dma_writes"]), (2, 2, 8))
        self.assertEqual(stats["irqs"], 1)

        source_example = SOURCE_SDK.relative_to(SOURCE_ROOT) / "examples/gemm/main.c"
        source_run, _ = self.run_app(source_example, root=SOURCE_ROOT, entry=SOURCE_ENTRY,
                                     status="ok", values=[23, -13, 3, 6] * 2)
        for field in ("exit", "simulator", "bsp_sha256"):
            self.assertEqual(source_run[field], gemm[field], field)

        failure, _ = self.run_app(main, helper, status="application_failed", values=[-12345])
        stats = failure["exit"]
        self.assertEqual(stats["code"], 37)
        header_hash = hashlib.sha256(result_header.read_bytes()).hexdigest()
        self.assertEqual(failure["included_headers"][str(result_header)], header_hash)
        self.assertGreater(stats["cycles"], 0)
        for counter in ("starts", "completes", "irqs", "dma_writes"):
            self.assertEqual(stats[counter], 0, counter)

        self.assert_abnormal_stop(trap, marker="SDK_TRAP cause=0x00000005")
        self.assert_abnormal_stop(EXAMPLE, "--max-cycles", "1", marker="SDK_TIMEOUT cycles=1")
        for root, original in originals.items():
            self.assertEqual(tree_state(root), original, f"SDK wrote into {root}")

        # A header-only edit must be visible both to the MCU and in the build record.
        result_header.write_text("#define APP_RESULT 0\n", encoding="ascii")
        changed, _ = self.run_app(main, helper, status="ok", values=[-12345])
        self.assertEqual(changed["application_sources"], failure["application_sources"])
        self.assertNotEqual(changed["included_headers"][str(result_header)], header_hash)
        self.assertNotEqual(changed["firmware"]["elf_sha256"], failure["firmware"]["elf_sha256"])
        self.assertEqual(changed["simulator"]["build_key"], failure["simulator"]["build_key"])

        # The mailbox carries a signed RV32 int. Its low byte alone would look like success.
        result_header.write_text("#define APP_RESULT (-256)\n", encoding="ascii")
        negative, stdout = self.run_app(main, helper, status="application_failed", values=[-12345])
        self.assertEqual(negative["exit"]["code"], -256)
        self.assertIn("SDK_EXIT code=-256 ", stdout)

        shared = self.work / "writable cache"
        shared.mkdir()
        shared.chmod(0o777)
        refused, _ = self.run_app(EXAMPLE, status="failed", values=[], cache=shared)
        self.assertIn("Unsafe simulator cache directory", refused["error"])


if __name__ == "__main__":
    unittest.main()
