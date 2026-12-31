"""Measures the five splitters and writes bench/results/.

    sh scripts/bench.sh     # builds, installs, downloads and runs everything

Every measurement runs in its own Python process (the "worker" half of this file).
"""
import csv
import ctypes
import hashlib
import importlib
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPORA = ROOT / "build" / "corpora"
RESULTS = ROOT / "bench" / "results"

SIZE, OVERLAP = 1000, 200  # in characters
RUNS = 15            # timed splits per library and corpus, after WARMUP
WARMUP = 3
MIN_SECONDS = 0.2    # a timed run repeats the split until it lasts at least this long
PROCESSES = 10       # fresh processes for memory and import time
CALLS = 20_000       # calls per timed run for the call overhead

MODULES = {"bloodsplit": "bloodsplit", "langchain": "langchain_text_splitters",
           "fast-text-splitter": "fast_text_splitter",
           "chonkie": "chonkie", "semantic-text-splitter": "semantic_text_splitter"}
PACKAGES = {"bloodsplit": "bloodsplit", "langchain": "langchain-text-splitters",
            "fast-text-splitter": "fast-text-splitter",
            "chonkie": "chonkie", "semantic-text-splitter": "semantic-text-splitter"}
NAMES = ["english", "markdown", "code", "persian"]


def splitter(library):
    """Returns a function from a text to a list of chunks."""
    module = importlib.import_module(MODULES[library])
    if library in ("bloodsplit", "langchain"):
        return module.RecursiveCharacterTextSplitter(chunk_size=SIZE, chunk_overlap=OVERLAP).split_text
    if library == "fast-text-splitter":  # its own class, which has no dependencies
        return module.RecursiveSplitter(chunk_size=SIZE, chunk_overlap=OVERLAP).split_text
    if library == "chonkie":  # its recursive chunker has no overlap setting
        return module.RecursiveChunker(tokenizer="character", chunk_size=SIZE).chunk
    return module.TextSplitter(SIZE, overlap=OVERLAP).chunks


def read(corpus):
    return (CORPORA / f"{corpus}.txt").read_bytes().decode()


def timed(function, argument, repeat):
    start = time.perf_counter()
    for _ in range(repeat):
        function(argument)
    return (time.perf_counter() - start) / repeat


def memory_kib(field):
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(field + ":"):
            return int(line.split()[1])
    raise RuntimeError(f"no {field} in /proc/self/status")


# Workers. Each prints one JSON value.

def work_throughput(library, corpus):
    split, text = splitter(library), read(corpus)
    for _ in range(WARMUP):
        split(text)
    repeat = max(1, int(MIN_SECONDS / timed(split, text, 1)) + 1)
    seconds = [timed(split, text, repeat) for _ in range(RUNS)]
    chunks = split(text)
    texts = [getattr(c, "text", c) for c in chunks]
    lengths = [len(t) for t in texts]
    return {"mb_per_s": [len(text.encode()) / 1e6 / s for s in seconds],
            "chunks": len(lengths), "mean_length": statistics.mean(lengths),
            "sha256": hashlib.sha256(json.dumps(texts).encode()).hexdigest()}


def work_memory(library, corpus):
    split, text = splitter(library), read(corpus)
    split("warm up")
    # Give freed heap back to the system first. Otherwise a split can reuse it and look free.
    ctypes.CDLL(None).malloc_trim(0)
    Path("/proc/self/clear_refs").write_text("5")  # reset the peak (VmHWM) to the current RSS
    before = memory_kib("VmRSS")
    chunks = split(text)
    peak = memory_kib("VmHWM")
    del chunks
    return {"added_mib": (peak - before) / 1024, "process_mib": peak / 1024}


def work_import(library):
    start = time.perf_counter()
    importlib.import_module(MODULES[library])
    return (time.perf_counter() - start) * 1000


def work_overhead():
    from bloodsplit import splitter as blood  # for the raw library handle
    prose = read("english")
    functions = {name: splitter(name) for name in ("bloodsplit", "langchain", "fast-text-splitter")}
    cases = {("bare C call into the library", "bloodsplit"):
             (lambda _: blood._lib.blood_last_trap_code(), "")}
    for size in (0, 100, 1000, 10000):
        label = f"split_text, {size} characters"
        for name, function in functions.items():
            cases[label, name] = (function, prose[2000:2000 + size])
    rows = []
    for (label, library), (function, argument) in cases.items():
        once = timed(function, argument, 100)
        repeat = min(CALLS, max(100, int(MIN_SECONDS / once)))
        timed(function, argument, repeat)
        rows.append([label, library, [timed(function, argument, repeat) * 1e9 for _ in range(RUNS)]])
    return rows


# Driver.

def worker(*arguments):
    done = subprocess.run([sys.executable, __file__, "worker", *arguments],
                          capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"worker {' '.join(arguments)} failed:\n{done.stderr}")
    return json.loads(done.stdout)


def environment():
    def first(path, prefix=""):
        try:
            for line in Path(path).read_text().splitlines():
                if line.startswith(prefix):
                    return line.split(":", 1)[-1].strip()
        except OSError:
            return "unknown"

    return {
        "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cpu": first("/proc/cpuinfo", "model name"),
        "logical_cpus": os.cpu_count(),
        "governor": first("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"),
        "kernel": platform.release(),
        "python": platform.python_version(),
        "blood": (ROOT / ".blood-version").read_text().strip(),
        "packages": {name: version(package) for name, package in PACKAGES.items()},
        "load_average_at_start": os.getloadavg(),
        "chunk_size": SIZE, "chunk_overlap": OVERLAP,
        "corpus_bytes": {c: (CORPORA / f"{c}.txt").stat().st_size for c in NAMES},
    }


def main():
    env = environment()
    rows, shapes = [], []  # rows: metric, library, corpus, run, value, unit

    def add(metric, library, corpus, values, unit):
        rows.extend([metric, library, corpus, i, f"{v:.6g}", unit] for i, v in enumerate(values))

    jobs = [(library, corpus) for library in MODULES for corpus in NAMES]
    random.Random(0).shuffle(jobs)  # so that slow drift does not favour one library
    for library, corpus in jobs:
        print(f"throughput {library} {corpus}", file=sys.stderr)
        result = worker("throughput", library, corpus)
        add("throughput", library, corpus, result["mb_per_s"], "MB/s")
        shapes.append([library, corpus, result["chunks"], round(result["mean_length"]),
                       result["sha256"]])

    print("memory", file=sys.stderr)
    samples = [[worker("memory", *job) for job in jobs] for _ in range(PROCESSES)]
    for i, (library, corpus) in enumerate(jobs):
        add("peak memory added by split", library, corpus, [s[i]["added_mib"] for s in samples], "MiB")
        add("peak memory of process", library, corpus, [s[i]["process_mib"] for s in samples], "MiB")

    print("import time", file=sys.stderr)
    for library in MODULES:
        worker("import", library)  # warm-up: writes .pyc files and fills the file cache
    times = [{library: worker("import", library) for library in MODULES} for _ in range(PROCESSES)]
    for library in MODULES:
        add("import time", library, "", [t[library] for t in times], "ms")

    print("call overhead", file=sys.stderr)
    for label, library, values in worker("overhead"):
        add(f"call: {label}", library, "", values, "ns")

    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "raw.csv", "w", newline="") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(["metric", "library", "corpus", "run", "value", "unit"])
        out.writerows(rows)

    groups = {}
    for metric, library, corpus, _, value, unit in rows:
        groups.setdefault((metric, corpus, library, unit), []).append(float(value))
    summary = []
    for (metric, corpus, library, unit), values in groups.items():
        q1, median, q3 = statistics.quantiles(values, n=4)
        summary.append([metric, corpus, library, f"{median:.4g}", f"{q1:.4g}", f"{q3:.4g}",
                        f"{min(values):.4g}", f"{max(values):.4g}", unit, len(values)])
    summary.sort(key=lambda row: (row[0], row[1], list(MODULES).index(row[2])))
    with open(RESULTS / "summary.csv", "w", newline="") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(["metric", "corpus", "library", "median", "q1", "q3", "min", "max", "unit", "runs"])
        out.writerows(summary)
    with open(RESULTS / "chunks.csv", "w", newline="") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(["library", "corpus", "chunks", "mean_length", "sha256"])
        out.writerows(sorted(shapes, key=lambda row: (row[1], list(MODULES).index(row[0]))))
    (RESULTS / "environment.json").write_text(json.dumps(env, indent=2) + "\n")

    for row in summary:
        print(f"{row[0]:38} {row[1]:9} {row[2]:23} {row[3]:>9} [{row[4]}, {row[5]}] {row[8]}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]:
        kind, *arguments = sys.argv[2:]
        print(json.dumps(globals()[f"work_{kind}"](*arguments)))
    else:
        main()
