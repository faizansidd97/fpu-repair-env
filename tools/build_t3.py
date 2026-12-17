#!/usr/bin/env python3
"""Stage task fpu-convert from a local clone of dawsonjon/fpu.

Usage: python tools/build_t3.py <path-to-fpu-clone>

Ships two converters from upstream master (c45d5e0):
- double_to_float.v as upstream has it. Its rounding is wrong in three ways (reported upstream
  in issue/PR 32, not merged): a carry out of the fraction is dropped, exact ties never round
  to even, and in the subnormal path a carry into the smallest normal number is dropped.
  Gold is written here (FIX_D2F), not copied from the PR.
- int_to_float.v with one synthetic defect (SYNTHETIC_I2F): the sticky bit is taken from the
  low bits of the magnitude before normalisation, so after a left shift it can include bits
  that became the guard or round bits. Gold is upstream's file.
Also writes the task's reference model, hidden testbenches, grader and Dockerfiles.
"""
import pathlib
import subprocess
import sys

PIN = "c45d5e0a9f1b7e945e2be6770dbc1203825a05c4"
ROOT = pathlib.Path(__file__).resolve().parent.parent
TASK = ROOT / "tasks" / "fpu-convert"
DUTS = {"double_to_float": (64, 32, "d2f"), "int_to_float": (32, 32, "i2f")}

FIX_D2F = [
    ("            z[30:23] <= (a[62:52] - 1023) + 127;\n"
     "            if (a[28] && (a[27] || a[26:0])) begin\n"
     "                z[22:0] <= a[51:29] + 1;\n"
     "            end else begin\n"
     "                z[22:0] <= a[51:29];\n"
     "            end\n",
     "            z[30:23] <= (a[62:52] - 1023) + 127;\n"
     "            z[22:0] <= a[51:29];\n"
     "            //round to nearest, ties to even: add one to exponent and fraction\n"
     "            //together, so a carry out of the fraction moves into the exponent\n"
     "            //(and the largest finite number rounds up to infinity)\n"
     "            if (a[28] && (a[27] || a[26:0] != 0 || a[29])) begin\n"
     "                z[30:0] <= {a[62:52] - 11'd896, a[51:29]} + 1;\n"
     "            end\n"),
    ("            z[22:0] <= z_m;\n"
     "            if (guard && (round || sticky)) begin\n"
     "                z[22:0] <= z_m + 1;\n"
     "            end\n",
     "            z[22:0] <= z_m;\n"
     "            //round to nearest, ties to even; rounding up from the largest\n"
     "            //subnormal gives the smallest normal number\n"
     "            if (guard && (round || sticky || z_m[0])) begin\n"
     "                z[30:0] <= {7'd0, z_m} + 1;\n"
     "            end\n"),
]

SYNTHETIC_I2F = [
    ("        z_r <= value[7:0];\n",
     "        z_r <= value[7:0];\n        sticky <= value[5:0] != 0;\n"),
    ("          sticky <= z_r[5:0] != 0;\n", ""),
]


def show(repo, rev, path):
    out = subprocess.run(["git", "-C", repo, "show", f"{rev}:{path}"],
                         check=True, capture_output=True)
    return out.stdout.replace(b"\r\n", b"\n").decode("ascii")


def apply(text, pairs):
    for good, bad in pairs:
        if text.count(good) != 1:
            sys.exit(f"anchor not unique: {good!r}")
        text = text.replace(good, bad)
    return text


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, newline="\n")


def main():
    repo = sys.argv[1]
    subprocess.run(["git", "-C", repo, "cat-file", "-e", PIN], check=True)
    d2f = show(repo, PIN, "double_to_float/double_to_float.v")
    i2f = show(repo, PIN, "int_to_float/int_to_float.v")
    ws = TASK / "environment" / "workspace"
    write(ws / "rtl" / "double_to_float.v", d2f)
    write(ws / "rtl" / "int_to_float.v", apply(i2f, SYNTHETIC_I2F))
    write(ws / "LICENSE-fpu.txt", show(repo, PIN, "COPYING.txt"))
    write(TASK / "solution" / "gold" / "double_to_float.v", apply(d2f, FIX_D2F))
    write(TASK / "solution" / "gold" / "int_to_float.v", i2f)

    tests = TASK / "tests"
    write(tests / "fpref.py", (ROOT / "lib" / "fpconv.py").read_text())
    tb = (ROOT / "lib" / "tb_unary.v").read_text()
    for top, (iw, ow, _) in DUTS.items():
        t = tb.replace("@DUT@", top).replace("@TB@", f"tb_{top}_hidden")
        write(tests / f"tb_{top}.v", t.replace("@IW@", str(iw)).replace("@OW@", str(ow)))
    grade = (ROOT / "lib" / "grade_conv.py").read_text().replace("@DUTS@", repr(DUTS))
    write(tests / "grade.py", grade)
    mul = ROOT / "tasks" / "fpu-mul-round"
    write(tests / "test.sh", (mul / "tests" / "test.sh").read_text())
    dock = (mul / "tests" / "Dockerfile").read_text()
    files = "test.sh grade.py fpref.py " + " ".join(f"tb_{t}.v" for t in DUTS)
    if dock.count("test.sh grade.py fpref.py tb_dmul.v") != 1:
        sys.exit("unexpected verifier Dockerfile")
    write(tests / "Dockerfile", dock.replace("test.sh grade.py fpref.py tb_dmul.v", files)
          .replace("fpu-mul-round", "fpu-convert"))
    env_dock = (mul / "environment" / "Dockerfile").read_text()
    write(TASK / "environment" / "Dockerfile", env_dock.replace("fpu-mul-round", "fpu-convert"))
    print("staged", TASK)


if __name__ == "__main__":
    main()
