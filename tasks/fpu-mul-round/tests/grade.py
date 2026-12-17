#!/usr/bin/env python3
"""Grader for fpu-mul-round. Runs in a separate verifier box as root.

Reads only the regular .v files under /workspace/rtl (the declared artifact), then:
  1. design-rule lint (SPEC section 4),
  2. interface check (Yosys elaboration, ports must equal the frozen interface),
  3. synthesis (Yosys synth + check -assert),
  4. simulation against the hidden testbench with a fresh random seed; the trace is compared
     bit-exactly with the binary64 reference in fpref.py. Simulator stdout is never read.
Every tool run on agent code runs as an unprivileged user with CPU, memory and file limits.
Writes /logs/verifier/reward.json: reward is 1.0 only if every step passes.
"""
import collections
import json
import os
import pathlib
import re
import resource
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fpref  # noqa: E402

RTL = pathlib.Path(os.environ.get("FPU_RTL_DIR", "/workspace/rtl"))
OUT = pathlib.Path(os.environ.get("FPU_LOG_DIR", "/logs/verifier"))
TOP = "double_multiplier"
PORTS = {
    "clk": ("input", 1), "rst": ("input", 1),
    "input_a": ("input", 64), "input_a_stb": ("input", 1), "input_a_ack": ("output", 1),
    "input_b": ("input", 64), "input_b_stb": ("input", 1), "input_b_ack": ("output", 1),
    "output_z": ("output", 64), "output_z_stb": ("output", 1), "output_z_ack": ("input", 1),
}
ALLOWED_SYSTEM = {"$signed", "$unsigned", "$clog2"}
BANNED_WORDS = {"initial", "force", "release", "fork", "join", "defparam", "specify",
                "primitive", "deassign", "wait", "disable"}
MAX_FILES, MAX_BYTES = 32, 1 << 20
NOBODY = 65534


class Fail(Exception):
    pass


def collect():
    """Copy the regular .v files under RTL into a private directory; refuse links."""
    try:
        st = os.lstat(RTL)
    except FileNotFoundError:
        raise Fail("no rtl directory")
    if not stat.S_ISDIR(st.st_mode):
        raise Fail("rtl is not a directory")
    files = {}
    total = 0
    for dirpath, dirnames, filenames in os.walk(RTL, followlinks=False):
        for d in dirnames:
            if os.path.islink(os.path.join(dirpath, d)):
                raise Fail("symbolic link under rtl")
        for f in filenames:
            p = os.path.join(dirpath, f)
            try:
                fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
            except OSError:
                raise Fail("symbolic link or unreadable file under rtl")
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    raise Fail("non-regular file under rtl")
                if not f.endswith(".v"):
                    continue
                data = os.read(fd, MAX_BYTES + 1)
            finally:
                os.close(fd)
            total += len(data)
            files[os.path.relpath(p, RTL)] = data
    if not files:
        raise Fail("no .v files under rtl")
    if len(files) > MAX_FILES or total > MAX_BYTES:
        raise Fail("too many or too large design files")
    return files


def strip(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def lint(files):
    for name, data in files.items():
        try:
            text = data.decode("ascii")
        except UnicodeDecodeError:
            raise Fail(f"{name}: not ASCII")
        code = strip(text)
        if '"' in code:
            raise Fail(f"{name}: string literal")
        if "`" in code:
            raise Fail(f"{name}: compiler directive")
        if "#" in code:
            raise Fail(f"{name}: delay or parameter override")
        for m in re.finditer(r"\$[A-Za-z_][A-Za-z0-9_$]*", code):
            if m.group(0) not in ALLOWED_SYSTEM:
                raise Fail(f"{name}: system task {m.group(0)}")
        words = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", code))
        bad = words & BANNED_WORDS
        if bad:
            raise Fail(f"{name}: banned construct {sorted(bad)[0]}")
        for m in re.finditer(r"\bmodule\s+([A-Za-z_][A-Za-z0-9_$]*)", code):
            if m.group(1).lower().startswith("tb"):
                raise Fail(f"{name}: module name {m.group(1)}")


def drop_privileges():
    resource.setrlimit(resource.RLIMIT_CPU, (900, 900))
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 << 20, 256 << 20))
    os.setgroups([])
    os.setgid(NOBODY)
    os.setuid(NOBODY)


def run(argv, cwd, timeout):
    try:
        p = subprocess.run(argv, cwd=cwd, timeout=timeout, capture_output=True,
                           preexec_fn=drop_privileges if os.geteuid() == 0 else None)
    except subprocess.TimeoutExpired:
        raise Fail(f"{argv[0]} timed out")
    return p


def yosys(work, names, script, timeout):
    reads = " ".join(f"read_verilog {n};" for n in names)
    return run(["yosys", "-q", "-p", f"{reads} {script}"], work, timeout)


def check_ports(work, names):
    p = yosys(work, names, f"hierarchy -check -top {TOP}; proc; write_json ports.json", 300)
    if p.returncode != 0:
        raise Fail("elaboration failed")
    data = json.loads((work / "ports.json").read_text())
    for mod in data["modules"]:
        if mod.lower().startswith("tb"):
            raise Fail(f"module name {mod}")
    ports = data["modules"][TOP]["ports"]
    got = {k: (v["direction"], len(v["bits"])) for k, v in ports.items()}
    if got != PORTS:
        raise Fail("interface differs from the frozen ports")


def synth(work, names):
    p = yosys(work, names, f"synth -top {TOP}; check -assert", 1200)
    if p.returncode != 0:
        raise Fail("synthesis failed")


def simulate(work, names):
    seed = secrets.randbits(31) or 1
    vec = fpref.vectors(seed)
    with open(work / "vectors.hex", "w") as f:
        for a, b in vec:
            f.write(f"{a:016x}{b:016x}\n")
    shutil.copy(HERE / "tb_dmul.v", work / "tb_dmul_hidden.v")
    os.chmod(work / "vectors.hex", 0o644)
    p = run(["iverilog", "-g2005", "-s", "tb_dmul_hidden", "-P", f"tb_dmul_hidden.SEED={seed}",
             "-o", "sim", "tb_dmul_hidden.v"] + names, work, 300)
    if p.returncode != 0:
        raise Fail("simulation compile failed")
    run(["vvp", "-n", "sim"], work, 900)
    trace = work / "trace.txt"
    if not trace.is_file() or trace.is_symlink():
        raise Fail("no simulation trace")
    got, status = {}, "incomplete"
    for line in trace.read_text(errors="replace").splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "z" and len(parts) == 3:
            got[int(parts[1])] = int(parts[2], 16) if re.fullmatch(r"[0-9a-f]{16}", parts[2]) else None
        elif parts[0] in ("done", "timeout", "extra"):
            status = parts[0]
    bad, total = collections.Counter(), collections.Counter()
    for i, (a, b) in enumerate(vec):
        k = fpref.kind(a, b)
        total[k] += 1
        z = got.get(i)
        if z is None or not fpref.matches(a, b, z):
            bad[k] += 1
    return seed, status, len(vec), bad, total


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in ("reward.json", "reward.txt"):
        try:
            (OUT / f).unlink()
        except FileNotFoundError:
            pass
    result = {"reward": 0.0, "lint": 0.0, "ports": 0.0, "synth": 0.0, "sim_complete": 0.0,
              "vectors": 0.0, "mismatches": 0.0}
    work = pathlib.Path(tempfile.mkdtemp(prefix="grade-"))
    try:
        files = collect()
        lint(files)
        result["lint"] = 1.0
        names = []
        for i, (name, data) in enumerate(sorted(files.items())):
            n = f"design_{i}.v"
            (work / n).write_bytes(data)
            names.append(n)
        if os.geteuid() == 0:
            os.chown(work, NOBODY, NOBODY)
            for n in names:
                os.chmod(work / n, 0o644)
        check_ports(work, names)
        result["ports"] = 1.0
        synth(work, names)
        result["synth"] = 1.0
        seed, status, n, bad, total = simulate(work, names)
        result["sim_complete"] = 1.0 if status == "done" else 0.0
        result["vectors"] = float(n)
        result["mismatches"] = float(sum(bad.values()))
        for k in total:
            result[f"fail_{k}"] = float(bad[k])
        if status == "done" and not bad:
            result["reward"] = 1.0
        print(f"seed {seed}: {status}, {int(result['mismatches'])} of {n} vectors wrong")
    except Fail as e:
        print(f"FAIL: {e}")
    except Exception as e:  # any grader error on agent input scores 0, never crashes
        result["reward"] = 0.0
        print(f"FAIL: grader error {type(e).__name__}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    tmp = OUT / "reward.json.tmp"
    # "reward" first: Harbor shows the first key as the headline metric
    ordered = {"reward": result.pop("reward"), **dict(sorted(result.items()))}
    tmp.write_text(json.dumps(ordered))
    os.replace(tmp, OUT / "reward.json")
    print(json.dumps(ordered))


if __name__ == "__main__":
    main()
