"""Byte-preserving local research captures. Archive only the named raw inputs and outputs."""

import gzip
import hashlib
import json
import tarfile
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def archive(source, names, destination):
    with (
        destination.open("wb") as raw,
        gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as zipped,
        tarfile.open(fileobj=zipped, mode="w|") as bundle,
    ):
        for name in sorted(names):
            file = source / name
            member = tarfile.TarInfo(name)
            member.size = file.stat().st_size
            with file.open("rb") as stream:
                bundle.addfile(member, stream)


def verify_files(root, expected):
    for name, digest in expected.items():
        if sha(root / name) != digest:
            raise ValueError(f"Changed input or output: {name}")
