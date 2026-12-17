#!/usr/bin/env python3
"""Candidate synthetic defects for T4, each applied to one upstream module (work/up/<module>.v).

Writes work/mut_t4/<name>/<module>.v; tools/experiment_all.sh then shows which vector classes
each one fails. A candidate is kept only if it fails a small, rare set of classes (or only under
the stream rules), the smoke tests still pass, and it reads like natural code.
Prints "<name> <module>" per line.
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

CANDIDATES = {
    # exact ties
    "mul32_tie_away": ("multiplier", [
        ("        if (guard && (round_bit | sticky | z_m[0])) begin\n",
         "        if (guard && (round_bit | sticky)) begin\n")]),
    "add32_carry_sticky": ("adder", [
        ("          sticky <= sum[1] | sum[0];\n", "          sticky <= sum[0];\n")]),
    # subnormal boundary
    "mul64_sub_sticky": ("double_multiplier", [
        ("          sticky <= sticky | round_bit;\n", "          sticky <= round_bit;\n")]),
    "mul32_sub_sticky": ("multiplier", [
        ("          sticky <= sticky | round_bit;\n", "          sticky <= round_bit;\n")]),
    "div32_sub_sticky": ("divider", [
        ("          sticky <= sticky | round_bit;\n", "          sticky <= round_bit;\n")]),
    "f2d_sub_exp": ("float_to_double", [
        ("                z_e <= 897;\n", "                z_e <= 896;\n")]),
    # stream rules: an operand field read from the port after the word has moved
    "mul64_b_sign_port": ("double_multiplier", [
        ("        b_s <= b[63];\n", "        b_s <= input_b[63];\n")]),
    "div32_b_sign_port": ("divider", [
        ("        b_s <= b[31];\n", "        b_s <= input_b[31];\n")]),
    "f2i_sign_port": ("float_to_int", [
        ("        a_s <= a[31];\n", "        a_s <= input_a[31];\n")]),
    # state carried between operations
    "l2d_zero_exp": ("long_to_double", [
        ("          z_m <= 0;\n          z_e <= -1023;\n", "          z_m <= 0;\n")]),
}


def main():
    out = ROOT / "work" / "mut_t4"
    for name, (mod, pairs) in CANDIDATES.items():
        text = (ROOT / "work" / "up" / f"{mod}.v").read_text()
        for good, bad in pairs:
            assert text.count(good) == 1, (name, good)
            text = text.replace(good, bad)
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{mod}.v").write_text(text, newline="\n")
        print(name, mod)


if __name__ == "__main__":
    main()
