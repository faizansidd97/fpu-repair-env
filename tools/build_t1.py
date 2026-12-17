#!/usr/bin/env python3
"""Stage the upstream RTL for task fpu-mul-round from a local clone of dawsonjon/fpu.

Usage: python tools/build_t1.py <path-to-fpu-clone>

Copies double_multiplier.v as it was at the parent of upstream commit 5f0e0fb ("fix rounding
error in double multiplier") into the agent workspace, and the upstream licence next to it.
The gold RTL is the same file with upstream's one-line fix applied. File contents only: no git
history is copied.
"""
import pathlib
import subprocess
import sys

PIN = "927ab1347ca373d0fb371c00c838d23e46abcb61"   # parent of 5f0e0fb
FIX = "5f0e0fbcf16af9357efe533a63153157fab00f1d"
SRC = "double_multiplier/double_multiplier.v"
ROOT = pathlib.Path(__file__).resolve().parent.parent
TASK = ROOT / "tasks" / "fpu-mul-round"


def show(repo, rev, path):
    out = subprocess.run(["git", "-C", repo, "show", f"{rev}:{path}"],
                         check=True, capture_output=True)
    return out.stdout.replace(b"\r\n", b"\n")


def main():
    repo = sys.argv[1]
    full = subprocess.run(["git", "-C", repo, "rev-parse", "927ab13"], check=True,
                          capture_output=True, text=True).stdout.strip()
    if full != PIN:
        sys.exit(f"unexpected commit {full}")
    shipped = show(repo, PIN, SRC)
    gold = show(repo, FIX, SRC)
    if shipped.count(b"53'hffffff") != 1 or gold.count(b"53'h1fffffffffffff") != 1:
        sys.exit("upstream files do not match the expected bug and fix")
    if shipped.replace(b"53'hffffff", b"53'h1fffffffffffff") != gold:
        sys.exit("the upstream fix is not the expected one-line change")
    lic = show(repo, PIN, "COPYING.txt")

    rtl = TASK / "environment" / "workspace" / "rtl"
    rtl.mkdir(parents=True, exist_ok=True)
    (rtl / "double_multiplier.v").write_bytes(shipped)
    (TASK / "environment" / "workspace" / "LICENSE-fpu.txt").write_bytes(lic)
    gold_dir = TASK / "solution" / "gold"
    gold_dir.mkdir(parents=True, exist_ok=True)
    (gold_dir / "double_multiplier.v").write_bytes(gold)
    print("staged", rtl / "double_multiplier.v")
    print("gold  ", gold_dir / "double_multiplier.v")


if __name__ == "__main__":
    main()
