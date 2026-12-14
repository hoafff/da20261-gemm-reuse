"""Explicit, checksum-pinned Accellera UVM setup. No automatic network access."""
import argparse
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

ARCHIVE = Path(__file__).resolve().parents[1] / "third_party/uvm2020.3.2.gz"
URL = "https://www.accellera.org/images/downloads/standards/uvm/1800.2-2020.3.2%20Release.gz"
ACCELLERA = "4664ac015f23c72106dd785906aa874d70932ea63f74b85de1e32fa5339c15eb"
SIZE = 754457


def validate(data):
    if len(data) != SIZE or hashlib.sha256(data).hexdigest() != ACCELLERA:
        raise ValueError("wrong Accellera UVM 2020.3.2 archive; no file replaced")


def install(stream, target):
    # Read one extra byte to reject a longer source before creating any file.
    data = stream.read(SIZE + 1)
    validate(data)
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, prefix=".uvm-") as tmp:
        tmp.write(data)
        tmp.flush()
        os.link(tmp.name, target)  # Atomic create-only; never replace a local file.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--download", action="store_true", help="fetch from accellera.org")
    mode.add_argument("--from-file", type=Path, help="use an existing local archive")
    args = parser.parse_args()
    if ARCHIVE.exists():
        with ARCHIVE.open("rb") as source:
            validate(source.read(SIZE + 1))
    elif args.download or args.from_file:
        with (urlopen(URL, timeout=30) if args.download else args.from_file.open("rb")) as source:
            install(source, ARCHIVE)
    else:
        parser.error("archive missing; use --from-file FILE or explicitly --download")
    print("UVM_SOURCE_OK", ACCELLERA)


if __name__ == "__main__":
    main()
