"""Compare strip eligibility against the saved VWW packet streams and SoC summaries."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
VWW = ROOT / "evidence/compact/vww-network"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def classify(m, n, k):
    require(1 <= m <= 32 and 1 <= n <= 32 and 1 <= k <= 128, "bad GEMM shape")
    rows = [min(m - i, 8) for i in range(0, m, 8)]
    # Model storage in words, independently of the RTL's byte threshold table.
    sizes = [((r * min(64, k) + 3) // 4, (r * max(0, k - 64) + 3) // 4) for r in rows]
    reuse = n > 8 and any(a + b <= 128 for a, b in sizes)
    extra = n > 8 and any(b > 0 and max(a, b) > 64 and a + b <= 128 for a, b in sizes)
    return reuse, extra


def from_packets(payload, fixture, log):
    digest = hashlib.sha256(payload).hexdigest()
    require(digest == fixture["hashes"]["packets.hex"], "wrong packet trace")
    words = [int(s, 16) for s in payload.split()]
    require(len(words) % 16 == 0 and words[-16:-14] == [6, 31], "packet framing")
    jobs = []
    for i in range(0, len(words) - 16, 16):
        kind, op, m, n, k = words[i:i+5]
        require(1 <= kind <= 5 and op < 31, "unexpected packet")
        if kind == 1:
            jobs.append((op, m, n, k))
    network, = [s for s in log.splitlines() if s.startswith("NETWORK ")]
    totals = list(map(int, network.split()[1:]))
    require(totals[0] == 1 and totals[3] == len(words)//16 - 1 and totals[4] == len(jobs)
            and totals[8] == sum(m*n for _, m, n, k in jobs), "SoC total mismatch")
    per_op = [list(map(int, s.split()[1:])) for s in log.splitlines() if s.startswith("OP ")]
    require([r[0] for r in per_op] == list(range(31)), "missing operator")
    for row in per_op:
        subset = [(m, n) for op, m, n, k in jobs if op == row[0]]
        require((len(subset), sum(m*n for m, n in subset)) == (row[4], row[8]), "SoC operator mismatch")
    flags = [classify(m, n, k) for _, m, n, k in jobs]
    return dict(jobs=len(jobs), C_words=totals[8], reusable_jobs=sum(x for x, _ in flags),
                extra_over_split=sum(x for _, x in flags), rows=dict(sorted(Counter(str(j[1]) for j in jobs).items())),
                packet_sha256=digest)


def study():
    count = 0
    for m in range(1, 33):
        r = (m - 1) % 8 + 1
        for n in range(1, 33):
            for k in range(1, 129):
                _, extra = classify(m, n, k)
                require(extra == (n >= 9 and r in (5, 6, 7) and 65 <= k <= 512 // r), f"{m},{n},{k}")
                count += extra
    require(count == 4 * 24 * (38 + 21 + 9), "geometry")
    result = {"domain": 32 * 32 * 128, "extra_over_split": count}
    with tarfile.open(VWW / "capture.tar.gz") as archive:
        meta = json.load(archive.extractfile("result.json"))
        for graph in ["original", "narrow"]:
            case = graph + "-cat"
            payload = gzip.decompress((VWW / "transport" / (graph + "-packets.hex.gz")).read_bytes())
            fixture = archive.extractfile("fixtures/" + case + ".json").read()
            log = archive.extractfile("logs/" + case + "-p1-f0.log").read()
            require(hashlib.sha256(fixture).hexdigest() == meta["fixtures"][case]["metadata_sha256"], "fixture hash")
            require(hashlib.sha256(log).hexdigest() == meta["cases"][case + "-p1-f0"]["log_sha256"], "log hash")
            result[graph] = from_packets(payload, json.loads(fixture), log.decode())
    return result


if __name__ == "__main__":
    print(json.dumps(study(), indent=2))
