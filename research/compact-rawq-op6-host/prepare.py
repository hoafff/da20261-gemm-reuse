"""Offline staging for an empty scratch directory. Reads only the locked inputs."""
import csv
import hashlib
from pathlib import Path, PurePosixPath
import tarfile
import zipfile

from PIL import Image


INPUT = Path("input")
TF = Path("tf")
TF_COMMIT = "fcc4b966f1265f466e82617020af93670141b009"
TF_TREE = "5fe7293a2797c9cd048b81e38d54c2ddb0849dd7"
DL = TF / "tensorflow/lite/tools/make/downloads"


def require(ok, name):
    if not ok:
        raise RuntimeError(str(name))


def put(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("xb") as f:
        f.write(data)


def git_id(kind, data):
    header = kind + b" " + str(len(data)).encode() + b"\0"
    return hashlib.sha1(header + data).digest()


def tree_id(entries):
    items = []
    for name, value in entries.items():
        if isinstance(value, dict):
            items.append((name + b"/", b"40000 " + name + b"\0" + tree_id(value)))
        else:
            mode, oid = value
            items.append((name, mode + b" " + name + b"\0" + oid))
    return git_id(b"tree", b"".join(item for _, item in sorted(items)))


def parts(name):
    p = PurePosixPath(name)
    require(not p.is_absolute() and ".." not in p.parts and len(p.parts) > 1, name)
    return p.parts[1:]


def stage_tensorflow():
    # Only the Lite package plus compile prerequisites are materialized.
    keep = {
        "tensorflow/core/kernels/eigen_spatial_convolutions-inl.h",
        "tensorflow/core/kernels/eigen_convolution_helpers.h",
        "tensorflow/core/public/version.h",
        "tensorflow/workspace.bzl",
        "WORKSPACE",
        "LICENSE",
    }
    tree = {}
    with tarfile.open(INPUT / "tensorflow.tar.gz", "r:gz") as tar:
        for item in tar:
            if item.isdir():
                continue
            name = parts(item.name)
            require(item.name.startswith("tensorflow-" + TF_COMMIT + "/"), item.name)
            entry = tree
            for key in name[:-1]:
                entry = entry.setdefault(key.encode(), {})
            if item.issym():
                data, mode = item.linkname.encode(), b"120000"
            else:
                require(item.isfile(), item.name)
                data = tar.extractfile(item).read()
                mode = b"100755" if item.mode & 0o100 else b"100644"
                rel = "/".join(name)
                if rel in keep or rel.startswith(("tensorflow/lite/", "third_party/")):
                    put(TF.joinpath(*name), data)
            entry[name[-1].encode()] = mode, git_id(b"blob", data)
    require(tree_id(tree).hex() == TF_TREE, "TensorFlow Git tree")
    print("TensorFlow Git tree:", TF_TREE)


def stage_dependency(archive):
    folder = DL / archive.stem
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            for item in z.infolist():
                if not item.is_dir():
                    put(folder.joinpath(*parts(item.filename)), z.read(item))
    else:
        with tarfile.open(archive, "r:gz") as tar:
            for item in tar:
                if item.isfile():
                    put(folder.joinpath(*parts(item.name)), tar.extractfile(item).read())


def image_data(name, expected):
    with Image.open(INPUT / (name + ".png")) as image:
        require(image.mode == "RGB", image.mode)
        w, h = image.size
        s = min(w, h)
        x0, y0 = (w - s) // 2, (h - s) // 2
        edges = [i * s // 32 for i in range(33)]
        data = bytearray()
        for y in range(32):
            for x in range(32):
                sums = [0, 0, 0]
                count = 0
                for r in range(y0 + edges[y], y0 + edges[y + 1]):
                    for c in range(x0 + edges[x], x0 + edges[x + 1]):
                        for channel, v in enumerate(image.getpixel((c, r))):
                            sums[channel] += v
                        count += 1
                data.extend(((v + count // 2) // count - 128) & 255 for v in sums)
    require(len(data) == 3072 and hashlib.sha256(data).hexdigest() == expected, name)
    put(Path("data/work") / (name + "-input.i8"), data)


def main():
    for root in (TF, Path("data"), Path("out"), Path("historic")):
        require(not root.exists() and not root.is_symlink(), "need clean directory: " + str(root))
    with open("sources.tsv", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    require(len(rows) == len({row["file"] for row in rows}) == 14, "source count")
    for row in rows:
        path = INPUT / row["file"]
        require(path.parent == INPUT and path.is_file(), path)
        require(hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"], path)
    stage_tensorflow()
    for row in rows:
        path = INPUT / row["file"]
        if path.suffix == ".archive":
            stage_dependency(path)
    for sub in ("fixedpoint/fixedpoint.h", "internal/detect_platform.h"):
        put(Path("historic") / sub, (INPUT / ("historic-" + Path(sub).name)).read_bytes())
    model = "pretrainedResnet_quant.tflite"
    put(Path("data") / model, (INPUT / model).read_bytes())
    image_data("chelsea", "ce7b01a92eb7a09e15107126b3ddf70c8b6bfb50ec67cdd252c9378f5e1afb1f")
    image_data("coffee", "2544be99d59dcaeb15f772aac8f4b9f4844cc937e785a2f1c59a41bdb7127531")
    print("14 sources and two 3072-byte inputs verified")


if __name__ == "__main__":
    main()
