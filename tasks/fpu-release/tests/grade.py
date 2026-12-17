#!/usr/bin/env python3
"""Grader for tasks with several graded modules (one- or two-operand). Runs in a separate
verifier box as root.

Reads only the regular .v files under /workspace/rtl (the declared artifact), then:
  1. design-rule lint (SPEC section 4),
  2. interface check (Yosys elaboration, ports must equal the frozen interface),
  3. synthesis (Yosys synth + check -assert),
  4. simulation of every graded module against its hidden testbench with a fresh random seed;
     each trace is compared bit-exactly with the reference in fpref.py. Simulator stdout is
     never read.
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
# graded top modules: operand count ("unary" or "binary"), input width, output width,
# short name for metrics
DUTS = {'adder': ('binary', 32, 32, 'add32'), 'multiplier': ('binary', 32, 32, 'mul32'), 'divider': ('binary', 32, 32, 'div32'), 'double_adder': ('binary', 64, 64, 'add64'), 'double_multiplier': ('binary', 64, 64, 'mul64'), 'double_divider': ('binary', 64, 64, 'div64'), 'int_to_float': ('unary', 32, 32, 'i2f'), 'long_to_double': ('unary', 64, 64, 'l2d'), 'float_to_int': ('unary', 32, 32, 'f2i'), 'double_to_long': ('unary', 64, 64, 'd2l'), 'float_to_double': ('unary', 32, 64, 'f2d'), 'double_to_float': ('unary', 64, 32, 'd2f')}


def ports(kind, iw, ow):
    p = {
        "clk": ("input", 1), "rst": ("input", 1),
        "input_a": ("input", iw), "input_a_stb": ("input", 1), "input_a_ack": ("output", 1),
        "output_z": ("output", ow), "output_z_stb": ("output", 1), "output_z_ack": ("input", 1),
    }
    if kind == "binary":
        p.update({"input_b": ("input", iw), "input_b_stb": ("input", 1),
                  "input_b_ack": ("output", 1)})
    return p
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


def check_ports(work, names, top, kind, iw, ow):
    p = yosys(work, names, f"hierarchy -check -top {top}; proc; write_json ports.json", 300)
    if p.returncode != 0:
        raise Fail(f"elaboration failed ({top})")
    data = json.loads((work / "ports.json").read_text())
    for mod in data["modules"]:
        if mod.lower().startswith("tb"):
            raise Fail(f"module name {mod}")
    got = {k: (v["direction"], len(v["bits"])) for k, v in data["modules"][top]["ports"].items()}
    if got != ports(kind, iw, ow):
        raise Fail(f"interface of {top} differs from the frozen ports")


def synth(work, names, top):
    p = yosys(work, names, f"synth -top {top}; check -assert", 1200)
    if p.returncode != 0:
        raise Fail(f"synthesis failed ({top})")


def simulate(work, names, top, kind, iw, seed):
    vec = fpref.vectors(top, seed)
    if kind == "unary":
        vec = [(a, None) for a in vec]
    with open(work / f"{top}.hex", "w") as f:
        for a, b in vec:
            f.write(f"{a:0{iw // 4}x}" + ("" if b is None else f"{b:0{iw // 4}x}") + "\n")
    tb = f"tb_{top}_hidden"
    shutil.copy(HERE / f"tb_{top}.v", work / f"{tb}.v")
    os.chmod(work / f"{top}.hex", 0o644)
    p = run(["iverilog", "-g2005", "-s", tb, "-P", f"{tb}.SEED={seed}",
             "-o", f"sim_{top}", f"{tb}.v"] + names, work, 300)
    if p.returncode != 0:
        raise Fail(f"simulation compile failed ({top})")
    run(["vvp", "-n", f"sim_{top}"], work, 900)
    trace = work / f"{top}.trace"
    if not trace.is_file() or trace.is_symlink():
        raise Fail(f"no simulation trace ({top})")
    got, status = {}, "incomplete"
    hexpat = re.compile(r"[0-9a-f]{%d}" % (DUTS[top][2] // 4))
    for line in trace.read_text(errors="replace").splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "z" and len(parts) == 3:
            got[int(parts[1])] = int(parts[2], 16) if hexpat.fullmatch(parts[2]) else None
        elif parts[0] in ("done", "timeout", "extra"):
            status = parts[0]
    bad, total = collections.Counter(), collections.Counter()
    for i, (a, b) in enumerate(vec):
        k = fpref.kind(top, a, b)
        total[k] += 1
        z = got.get(i)
        if z is None or not fpref.matches(top, z, a, b):
            bad[k] += 1
    return status, len(vec), bad, total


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
        for top, (kind, iw, ow, _) in DUTS.items():
            check_ports(work, names, top, kind, iw, ow)
        result["ports"] = 1.0
        for top in DUTS:
            synth(work, names, top)
        result["synth"] = 1.0
        seed = secrets.randbits(31) or 1
        all_done, n_all, n_bad = True, 0, 0
        for top, (kind, iw, ow, short) in DUTS.items():
            status, n, bad, total = simulate(work, names, top, kind, iw, seed)
            all_done = all_done and status == "done"
            n_all += n
            n_bad += sum(bad.values())
            for k in total:
                result[f"fail_{short}_{k}"] = float(bad[k])
            print(f"{top}: {status}, {sum(bad.values())} of {n} vectors wrong")
        result["sim_complete"] = 1.0 if all_done else 0.0
        result["vectors"] = float(n_all)
        result["mismatches"] = float(n_bad)
        if all_done and n_bad == 0:
            result["reward"] = 1.0
        print(f"seed {seed}: {'done' if all_done else 'incomplete'}, {n_bad} of {n_all} vectors wrong")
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
