"""Check full OCR runs against r4.5 measurements or replay their functional evidence."""
import argparse
import tempfile
from pathlib import Path

from archive_ocr import archive_batch, archive_build
from audit_evidence import Workload, audit_batch, audit_build
from ocr_reference import COUNTERS, REFERENCE_BATCHES, STAGES, compare


def compare_functional(runs, batches):
    """Replay raw simulator outputs with the same byte, traffic and log checks as the archive."""
    checked = []
    live = (runs / "ocr-build").is_dir()
    with tempfile.TemporaryDirectory(prefix="ocr-replay-") as scratch:
        # Normalize the runner's per-mode dumps with the archive writer. It verifies
        # each capture against its record before retaining one copy per measured batch.
        package = Path(scratch) if live else runs
        if live:
            archive_build(runs / "ocr-build", package)
        elf = audit_build(package, exact_reference=False)
        workload = Workload((package / "firmware.bin").read_bytes())
        for m in batches:
            dest = package / f"m{m}"
            if live:
                archive_batch(runs / f"m{m}", dest)
            summary = audit_batch(dest, m, workload, elf)
            for mode, data in summary["modes"].items():
                checked.append((m, mode, data["hits"], data["cycles"]["total"]))
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "By default sizes 1, 2, 3 and 32 require the exact reference. Other sizes use functional replay. "
        "A mismatch at a reference size fails. To measure a different compiler at those sizes, select --functional."
    ))
    parser.add_argument("--runs", type=Path, required=True,
                        help="runner directory with ocr-build and mM subdirectories, or a compact OCR archive")
    parser.add_argument("--batches", type=int, nargs="+", choices=range(1, 33), metavar="M",
                        default=REFERENCE_BATCHES, help="full-run batch sizes in 1..32 (default: 1 2 3 32)")
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument("--exact-reference", action="store_true",
                        help="require an r4.5 reference for every size, including ELF, complete summary and CSV cycles")
    policy.add_argument("--functional", action="store_true",
                        help="replay dumps, labels, traffic and measured cycles for every size using its own build")
    args = parser.parse_args()
    batches = list(dict.fromkeys(args.batches))
    exact = [m for m in batches if m in REFERENCE_BATCHES and not args.functional]
    functional = [m for m in batches if m not in exact]
    if args.exact_reference and functional:
        parser.error(f"no exact reference for M={functional[0]} (available sizes: 1, 2, 3, 32)")

    try:
        matched = compare(args.runs, exact)
        replayed = compare_functional(args.runs, functional) if functional else []
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"OCR comparison failed: {error}\n")
    for rows, verdict in ((matched, "MATCH"), (replayed, "FUNCTIONAL PASS")):
        for m, mode, hits, cycles in rows:
            print(f"M={m:2d} {mode:13s} hits={hits}/1797 cycles={cycles} {verdict}")


if __name__ == "__main__":
    main()
