#!/usr/bin/env python3
"""Candidate synthetic defects for T2, each applied to the gold double_adder.v.

Writes work/mut_t2/<name>.v for every candidate; tools/experiment.sh then shows which vector
classes each one fails. A candidate is kept only if the smoke test passes, it fails a small set
of classes, and it reads like natural code.
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
GOLD = (ROOT / "tasks/fpu-add-cancel/solution/gold/double_adder.v").read_text()

CANDIDATES = {
    "sticky_align": [("          b_m[0] <= b_m[0] | b_m[1];\n", "          b_m[0] <= b_m[1];\n"),
                     ("          a_m[0] <= a_m[0] | a_m[1];\n", "          a_m[0] <= a_m[1];\n")],
    "zero_sign_or": [("          z[63] <= a_s & b_s;\n", "          z[63] <= a_s | b_s;\n")],
    "sub_sticky": [("          sticky <= sticky | round_bit;\n", "          sticky <= round_bit;\n")],
    "norm1_round": [("          round_bit <= 0;\n", "          round_bit <= sticky;\n")],
    "carry_sticky": [("          sticky <= sum[1] | sum[0];\n", "          sticky <= sum[0];\n")],
    "tie_away": [("        if (guard && (round_bit | sticky | z_m[0])) begin\n",
                  "        if (guard && (round_bit | sticky)) begin\n")],
    "carry_guard": [("          guard <= sum[3];\n          round_bit <= sum[2];\n",
                     "          guard <= sum[3];\n          round_bit <= sum[2] | sum[1];\n")],
}


def main():
    out = ROOT / "work" / "mut_t2"
    out.mkdir(parents=True, exist_ok=True)
    for name, pairs in CANDIDATES.items():
        text = GOLD
        for good, bad in pairs:
            assert text.count(good) == 1, (name, good)
            text = text.replace(good, bad)
        (out / f"{name}.v").write_text(text, newline="\n")
    print(" ".join(CANDIDATES))


if __name__ == "__main__":
    main()
