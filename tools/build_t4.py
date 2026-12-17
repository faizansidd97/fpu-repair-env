#!/usr/bin/env python3
"""Stage task fpu-release from a local clone of dawsonjon/fpu.

Usage: python tools/build_t4.py <path-to-fpu-clone>

Ships all twelve modules from upstream master (c45d5e0). Bugs (see REAL and SYNTHETIC):
real, still in upstream master:
  - double_divider: rounding carry check uses the single-precision constant 53'hffffff
    (upstream issue/PR 31); a subnormal quotient whose significand is 0xffffff and rounds up is
    packed as a normal number.
  - double_to_float: carry out of the fraction dropped, ties never to even, carry into the
    smallest normal dropped (upstream PR 32).
  - double_to_long: a positive value too large for 64 bits (or +infinity) gives 0, and one in
    [2^63, 2^64) gives a wrapped value, where the spec (like float_to_int) asks for the
    integer-indefinite pattern.
synthetic, chosen from tools/mutate_t4.py by measurement:
  - multiplier: exact ties round away from zero (the round-up test drops z_m[0]).
  - double_multiplier: denormalising a subnormal product drops the sticky bit.
  - divider: the sign of b is read from the input port after the word has moved.
  - long_to_double: a zero input leaves the exponent of the previous operation in place.
Gold is upstream master with the real bugs fixed here (not copied from the upstream PRs).
Also writes the reference model, hidden testbenches, grader, Dockerfiles and the smoke test.
"""
import pathlib
import pprint
import random
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
import fpall  # noqa: E402

PIN = "c45d5e0a9f1b7e945e2be6770dbc1203825a05c4"
TASK = ROOT / "tasks" / "fpu-release"
MODULES = list(fpall.MODULES)

REAL = {
    "double_divider": [
        ("          if (z_m == 53'hffffff) begin\n",
         "          if (z_m == 53'h1fffffffffffff) begin\n")],
    "double_to_float": [
        ("            if (a[28] && (a[27] || a[26:0])) begin\n"
         "                z[22:0] <= a[51:29] + 1;\n"
         "            end else begin\n"
         "                z[22:0] <= a[51:29];\n"
         "            end\n",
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
         "            end\n")],
    "double_to_long": [
        ("          //too big\n"
         "          if (a_s) begin\n"
         "              z <= 64'h8000000000000000;\n"
         "          end else begin\n"
         "              z <= 64'h0000000000000000;\n"
         "          end\n",
         "          //too big, either sign, or infinity: integer indefinite\n"
         "          z <= 64'h8000000000000000;\n"),
        ("          if (a_m[63] && a_s) begin\n",
         "          if (a_m[63]) begin\n")],
}

SYNTHETIC = {
    "multiplier": [
        ("        if (guard && (round_bit | sticky | z_m[0])) begin\n",
         "        if (guard && (round_bit | sticky)) begin\n")],
    "double_multiplier": [
        ("          sticky <= sticky | round_bit;\n", "          sticky <= round_bit;\n")],
    "divider": [
        ("        b_s <= b[31];\n", "        b_s <= input_b[31];\n")],
    "long_to_double": [
        ("          z_m <= 0;\n          z_e <= -1023;\n", "          z_m <= 0;\n")],
}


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


SAFE = {"binary": {"rounded", "exact"}, "i2f": {"rounded", "exact"},
        "f2i": {"integral", "fractional"}, "f2d": {"normal"}, "d2f": {"rounded", "exact"}}


def smoke_vectors(top, n=4):
    """Ordinary operands, away from ties, subnormals, zeros and range limits."""
    rng = random.Random(f"smoke:{top}")
    k, fin, fout, iw, ow, short = fpall.MODULES[top]
    group = "binary" if k == "binary" else "i2f" if fin is None else "f2i" if fout is None \
        else "f2d" if fin is fpall.F32 else "d2f"
    out = []
    while len(out) < n:
        if k == "binary":
            a = fpall._rand_fp(rng, fin, fin.bias - 8, fin.bias + 8)
            b = fpall._rand_fp(rng, fin, fin.bias - 8, fin.bias + 8)
        elif fin is None:
            a, b = rng.getrandbits(rng.randrange(4, iw - 2)), None
            if rng.getrandbits(1):
                a = (-a) % (1 << iw)
        elif fout is None:
            a, b = fpall._rand_fp(rng, fin, fin.bias - 1, fin.bias + 20), None
        else:
            a, b = fpall._rand_fp(rng, fin, fin.bias - 20, fin.bias + 20), None
        c = fpall.kind(top, a, b)
        if c in SAFE[group] and (k != "binary" or fout.exp(fpall.expected(top, a, b)) != 0):
            out.append((a, b, fpall.expected(top, a, b)))
    return out


def smoke_tb():
    lines = [
        "// Smoke test: a few ordinary operations on each of the twelve modules, sink always",
        "// ready, operands held after they are taken.",
        "// Run: iverilog -g2005 -o /tmp/smoke tb/tb_smoke.v rtl/*.v && vvp -n /tmp/smoke",
        "`timescale 1ns/1ps",
        "module tb_smoke;",
        "  reg clk = 0;",
        "  reg rst = 1;",
        "  integer fails = 0;",
        "  always #5 clk = ~clk;",
        "",
    ]
    body = []
    for top in MODULES:
        k, fin, fout, iw, ow, s = fpall.MODULES[top]
        lines += [f"  reg [{iw - 1}:0] {s}_a = 0;", f"  reg {s}_a_stb = 0;",
                  f"  wire {s}_a_ack, {s}_z_stb;", f"  wire [{ow - 1}:0] {s}_z;"]
        ports = [f".input_a({s}_a)", f".input_a_stb({s}_a_stb)", f".input_a_ack({s}_a_ack)"]
        if k == "binary":
            lines += [f"  reg [{iw - 1}:0] {s}_b = 0;", f"  reg {s}_b_stb = 0;",
                      f"  wire {s}_b_ack;"]
            ports += [f".input_b({s}_b)", f".input_b_stb({s}_b_stb)", f".input_b_ack({s}_b_ack)"]
        ports += [".output_z_ack(1'b1)", ".clk(clk)", ".rst(rst)", f".output_z({s}_z)",
                  f".output_z_stb({s}_z_stb)"]
        lines += [f"  {top} u_{s}({', '.join(ports)});", ""]
        args = f"input [{iw - 1}:0] a;" + (f" input [{iw - 1}:0] b;" if k == "binary" else "")
        lines += [f"  task check_{s};", f"    {args} input [{ow - 1}:0] want;", "    begin",
                  f"      @(negedge clk); {s}_a = a; {s}_a_stb = 1;",
                  f"      while (!{s}_a_ack) @(negedge clk);",
                  f"      @(negedge clk); {s}_a_stb = 0;"]
        if k == "binary":
            lines += [f"      {s}_b = b; {s}_b_stb = 1;",
                      f"      while (!{s}_b_ack) @(negedge clk);",
                      f"      @(negedge clk); {s}_b_stb = 0;"]
        shown = "%h, %h" if k == "binary" else "%h"
        vals = "a, b" if k == "binary" else "a"
        lines += [f"      while (!{s}_z_stb) @(negedge clk);",
                  f"      if ({s}_z !== want) begin",
                  "        fails = fails + 1;",
                  f"        $display(\"FAIL {top}({shown}) = %h, expected %h\", {vals}, {s}_z, want);",
                  "      end",
                  "      @(negedge clk);",
                  "    end", "  endtask", ""]
        for a, b, z in smoke_vectors(top):
            d = iw // 4
            ops = f"{iw}'h{a:0{d}x}" + (f", {iw}'h{b:0{d}x}" if b is not None else "")
            body.append(f"    check_{s}({ops}, {ow}'h{z:0{ow // 4}x});")
    lines += ["  initial begin", "    repeat (3) @(negedge clk);", "    rst = 0;"] + body + [
        "    if (fails == 0) $display(\"SMOKE PASS\");",
        "    else $display(\"SMOKE FAIL (%0d)\", fails);",
        "    $finish;", "  end", "endmodule", ""]
    return "\n".join(lines)


def solve_sh():
    """The reference solution: shipped -> gold, as exact text edits on the agent's files."""
    edits = {}
    for top in MODULES:
        pairs = [(bad, good) for good, bad in SYNTHETIC.get(top, [])] + REAL.get(top, [])
        if pairs:
            edits[f"{top}.v"] = pairs
    return "\n".join([
        "#!/bin/bash",
        "# Reference solution: fixes the real bugs (double_divider rounding carry constant,",
        "# double_to_float rounding, double_to_long out-of-range result) and the injected ones",
        "# (multiplier ties, double_multiplier subnormal sticky bit, divider operand capture,",
        "# long_to_double zero exponent). Generated by tools/build_t4.py.",
        "set -euo pipefail",
        "python3 - <<'PY'",
        "EDITS = " + pprint.pformat(edits, width=96),
        "for name, pairs in EDITS.items():",
        "    path = '/workspace/rtl/' + name",
        "    text = open(path).read()",
        "    for old, new in pairs:",
        "        assert text.count(old) == 1, (name, old)",
        "        text = text.replace(old, new)",
        "    open(path, 'w').write(text)",
        "PY",
        ""])


def main():
    repo = sys.argv[1]
    subprocess.run(["git", "-C", repo, "cat-file", "-e", PIN], check=True)
    ws = TASK / "environment" / "workspace"
    for top in MODULES:
        up = show(repo, PIN, f"{top}/{top}.v")
        write(ws / "rtl" / f"{top}.v", apply(up, SYNTHETIC.get(top, [])))
        write(TASK / "solution" / "gold" / f"{top}.v", apply(up, REAL.get(top, [])))
    write(ws / "LICENSE-fpu.txt", show(repo, PIN, "COPYING.txt"))
    write(TASK / "solution" / "solve.sh", solve_sh())
    write(ws / "tb" / "tb_smoke.v", smoke_tb())

    tests = TASK / "tests"
    write(tests / "fpref.py", (ROOT / "lib" / "fpall.py").read_text())
    duts = {}
    for top in MODULES:
        k, fin, fout, iw, ow, short = fpall.MODULES[top]
        duts[top] = (k, iw, ow, short)
        tb = (ROOT / "lib" / f"tb_{k}.v").read_text()
        tb = tb.replace("@DUT@", top).replace("@TB@", f"tb_{top}_hidden")
        tb = tb.replace("@W@", str(iw)).replace("@IW@", str(iw)).replace("@OW@", str(ow))
        write(tests / f"tb_{top}.v", tb)
    write(tests / "grade.py", (ROOT / "lib" / "grade_multi.py").read_text()
          .replace("@DUTS@", repr(duts)))
    mul = ROOT / "tasks" / "fpu-mul-round"
    write(tests / "test.sh", (mul / "tests" / "test.sh").read_text())
    dock = (mul / "tests" / "Dockerfile").read_text()
    if dock.count("COPY test.sh grade.py fpref.py tb_dmul.v /tests/") != 1:
        sys.exit("unexpected verifier Dockerfile")
    dock = dock.replace("COPY test.sh grade.py fpref.py tb_dmul.v /tests/",
                        "COPY test.sh grade.py fpref.py tb_*.v /tests/")
    write(tests / "Dockerfile", dock.replace("fpu-mul-round", "fpu-release"))
    env_dock = (mul / "environment" / "Dockerfile").read_text()
    write(TASK / "environment" / "Dockerfile", env_dock.replace("fpu-mul-round", "fpu-release"))
    print("staged", TASK)


if __name__ == "__main__":
    main()
