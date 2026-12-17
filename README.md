# fpu-repair-env

Long-horizon RTL repair tasks for coding agents, built on the MIT-licensed
[dawsonjon/fpu](https://github.com/dawsonjon/fpu) IEEE 754 floating-point library in Verilog.
The tasks are packaged as a [verifiers](https://github.com/PrimeIntellect-ai/verifiers) v1
taskset for the Prime Intellect Environments Hub, and each task also runs as a plain Harbor task.

Design: [DESIGN.md](DESIGN.md).

## Status

| Task | State |
| --- | --- |
| `tasks/fpu-mul-round` (T1) | Built. Local verifier checks green. Not yet run under `harbor run` or with a model. |
| T2-T4 | Not started. |

## T1: fpu-mul-round

`double_multiplier.v` from upstream commit 927ab13, which still has the rounding-carry bug that
upstream fixed in 5f0e0fb. Grading runs in a separate verifier box and reads only
`/workspace/rtl`: design-rule lint, frozen-interface check, Yosys synthesis, then about 7,500
vectors (directed corners, round-carry cases, subnormals and random) with random stalls on every
stream, compared bit-exactly with a binary64 reference.

Local check (Docker only, no model):

    python tools/build_t1.py <path-to-a-clone-of-dawsonjon/fpu>
    bash tools/check_t1.sh

Last run (2026-12-17): gold (solve.sh) and an alternative fix score 1.0; the shipped RTL, a
wrong constant, a system task, a compiler directive, an `initial` block, a renamed port, a
`tb*` module, a hang, a non-synthesisable loop and a symlinked design file all score 0.0.
