#!/usr/bin/env python3
"""Stage task fpu-add-cancel from a local clone of dawsonjon/fpu.

Usage: python tools/build_t2.py <path-to-fpu-clone>

Ships double_adder.v as it was at d46c760, the parent of upstream 927ab13 ("Fix A+-A bug in
double adder"), with the synthetic defects in SYNTHETIC injected. Gold is upstream's fixed file
with the synthetic defects left out. Also writes the task's copy of the reference model and the
hidden testbench. File contents only: no git history is copied.
"""
import pathlib
import subprocess
import sys

PIN = "d46c76062ec2cfeb626f7d121644d1cc8508c55c"   # parent of 927ab13
FIX = "927ab1347ca373d0fb371c00c838d23e46abcb61"
SRC = "double_adder/double_adder.v"
ROOT = pathlib.Path(__file__).resolve().parent.parent
TASK = ROOT / "tasks" / "fpu-add-cancel"

# (good text, bad text): each must occur exactly once in the upstream file.
# carry_sticky: when the sum carries out, the sticky bit keeps only sum[0] (as the no-carry
# branch does) and drops sum[1], so a result 1/8 ulp past a midpoint rounds as a tie.
SYNTHETIC = [("          sticky <= sum[1] | sum[0];\n", "          sticky <= sum[0];\n")]


def show(repo, rev, path):
    out = subprocess.run(["git", "-C", repo, "show", f"{rev}:{path}"],
                         check=True, capture_output=True)
    return out.stdout.replace(b"\r\n", b"\n").decode("ascii")


def inject(text, pairs):
    for good, bad in pairs:
        if text.count(good) != 1:
            sys.exit(f"anchor not unique: {good!r}")
        text = text.replace(good, bad)
    return text


def main():
    repo = sys.argv[1]
    for rev in (PIN, FIX):
        subprocess.run(["git", "-C", repo, "cat-file", "-e", rev], check=True)
    shipped = show(repo, PIN, SRC)
    gold = show(repo, FIX, SRC)
    if "z_m[52:0] == 0" in shipped or "z_m[52:0] == 0" not in gold:
        sys.exit("upstream files do not match the expected bug and fix")
    shipped = inject(shipped, SYNTHETIC)
    ws = TASK / "environment" / "workspace"
    (ws / "rtl").mkdir(parents=True, exist_ok=True)
    (ws / "rtl" / "double_adder.v").write_text(shipped, newline="\n")
    (ws / "LICENSE-fpu.txt").write_text(show(repo, PIN, "COPYING.txt"), newline="\n")
    (TASK / "solution" / "gold").mkdir(parents=True, exist_ok=True)
    (TASK / "solution" / "gold" / "double_adder.v").write_text(gold, newline="\n")

    tests = TASK / "tests"
    tests.mkdir(parents=True, exist_ok=True)
    ref = (ROOT / "lib" / "fpref64.py").read_text()
    (tests / "fpref.py").write_text(ref, newline="\n")
    tb = (ROOT / "tasks" / "fpu-mul-round" / "tests" / "tb_dmul.v").read_text()
    tb = tb.replace("double_multiplier", "double_adder").replace("tb_dmul_hidden", "tb_dadd_hidden")
    (tests / "tb_dadd.v").write_text(tb, newline="\n")
    grade = (ROOT / "tasks" / "fpu-mul-round" / "tests" / "grade.py").read_text()
    grade = grade.replace("fpu-mul-round", "fpu-add-cancel").replace("double_multiplier", "double_adder")
    grade = grade.replace("tb_dmul_hidden", "tb_dadd_hidden").replace("tb_dmul.v", "tb_dadd.v")
    (tests / "grade.py").write_text(grade, newline="\n")
    for f in ("test.sh", "Dockerfile"):
        text = (ROOT / "tasks" / "fpu-mul-round" / "tests" / f).read_text()
        text = text.replace("fpu-mul-round", "fpu-add-cancel").replace("tb_dmul.v", "tb_dadd.v")
        (tests / f).write_text(text, newline="\n")
    env = TASK / "environment"
    text = (ROOT / "tasks" / "fpu-mul-round" / "environment" / "Dockerfile").read_text()
    (env / "Dockerfile").write_text(text.replace("fpu-mul-round", "fpu-add-cancel"), newline="\n")
    print("staged", ws / "rtl" / "double_adder.v")


if __name__ == "__main__":
    main()
