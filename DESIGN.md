# fpu-repair: design

Status: design only. Nothing here is built or measured yet. Every number marked "target" or
"to verify" must be confirmed by a real run before it is written as a result.

## 1. What this is

An open set of long-horizon RTL repair tasks for coding agents, published on the Prime
Intellect Environments Hub as a verifiers v1 taskset. Each task gives the agent a small,
synthesisable IEEE 754 floating-point library in Verilog that contains several bugs, a
behavioural spec, a couple of smoke tests, and open-source EDA tools. The agent must find and
fix every bug. A hidden, bit-exact regression grades the result in a separate box that the agent
never touches.

It is built from scratch for this repo. It shares no code, defects, spec text or grader with any
other task the author has built for anyone else.

## 2. Upstream

- Repo: https://github.com/dawsonjon/fpu (MIT, COPYING.txt, "Copyright (c) 2012 Jonathan P
  Dawson"). The licence and the per-file headers are kept in every shipped copy.
- Why this repo:
  - Plain Verilog-2001, one module per function, runs on Icarus Verilog and synthesises with
    Yosys. No SystemVerilog, no vendor IP.
  - The README promises round-to-nearest-even and denormal support, which gives a precise,
    checkable spec (IEEE 754 binary32 and binary64).
  - Real bugs with known fixes exist in its history and issue tracker (section 4), so every task
    can start from at least one genuine bug instead of only invented ones.
  - It has 12 modules with the same stream handshake, so tasks can grow from one module to the
    whole library without changing the format.
- Pinned commit: to choose per task (section 4). The repo's compiled binaries (`c_test/test`,
  `float_to_int/a.out`) and the C reference models are never shipped.

## 3. Task format

Each task is a Harbor 0.24 single-step task (task.toml, instruction.md, environment/,
solution/, tests/), so it also runs under `harbor run`. The Hub package is a verifiers v1
taskset that loads them through the built-in `HarborTaskset`.

Facts from the verifiers docs (docs/harbor.md, read 2026-12-17) that shape the design:

- verifiers needs a pullable image per task, not a Dockerfile built on the fly. Plan: build one
  image per task and push it to the GitHub Container Registry (ghcr.io) of the repo owner, then
  set the image in `load()` with `task.with_data(image=..., verifier_image=...)`.
- `[verifier].environment_mode = "separate"` grades in a second box the agent never touched,
  holding only the declared artifacts. This replaces a root daemon: the agent cannot read or
  tamper with the grader because the grader is not in its box.
- The verifier may write `/logs/verifier/reward.json` with several named values. `reward` is
  the training reward; the others become metrics. So partial progress (per module, per check)
  is visible in evals without making the reward itself partial.
- `no-network` is enforced on Docker and Prime runtimes from agent start to the end of
  grading.
- To verify during the build: the exact keys for separate verifiers and artifacts in Harbor
  0.24, and whether the taskset can load tasks from a `registry.json` in this repo
  (`registry_url`) or must be published to the Harbor Hub first.

## 4. Tasks (proposal)

Four tasks in rising difficulty, so the set is useful for both small and frontier models.
"Real" means a bug that exists in upstream history or its issue tracker. "Synthetic" means a
bug injected for this task. Synthetic bugs must read like natural code and are named honestly in
each task's metadata.

| Task | Modules in scope | Bugs | Target |
| --- | --- | --- | --- |
| T1 fpu-mul-round | double_multiplier | Real: the rounding error fixed upstream in 5f0e0fbc (checked out at its parent) | Easy: most strong models solve |
| T2 fpu-add-cancel | double_adder | Real: the A + (-A) bug fixed in 927ab13, plus 1 synthetic (sticky bit dropped after a carry-out; chosen from 7 measured candidates in tools/mutate_t2.py) | Medium |
| T3 fpu-convert | double_to_float, int_to_float | Real, still open upstream: issue 32 (double_to_float drops the rounding carry, never rounds ties up, flushes near FLT_MIN). Issue 15 (int_to_float) turned out not to reproduce: upstream int_to_float, float_to_double and long_to_double all match the reference, so int_to_float carries 1 synthetic bug (sticky bit taken before normalisation) | Medium to hard |
| T4 fpu-release | all 12 modules | Real: issue 31 (double_divider rounding-carry constant), issue 32, and double_to_long's out-of-range result (0 for large positive values and +inf). Synthetic: 4 layered bugs from tools/mutate_t4.py (multiplier ties, double_multiplier subnormal sticky, divider operand capture, long_to_double zero exponent; section 5) | Hard, long horizon: target 100+ agent steps, about 1 in 3 frontier attempts solve |

Each real bug must be confirmed by experiment before it is used: run the pinned RTL against the
reference model and record a failing vector. Issue 15 has no exact input/output pair yet, so it
is dropped if it cannot be reproduced.

## 5. Making T4 long horizon (lessons from earlier work)

General lessons from earlier long-horizon RTL task work:

- One bug, or a bug that is visible by reading, is solved in 25-55 steps.
- A strong agent writes its own random stress testbench against a software model. Any bug that
  random inputs hit often is found in a few steps.
- What lasted: several independent bug layers in different modules, each needing a different,
  rare stimulus, and each still failing after the others are fixed.
- Never grade a rule the docs do not state. Never make the task hard by hiding information.

Here the agent can build a perfect float model with Python's `struct` module, so value bugs on
common inputs will fall fast. The synthetic layers therefore sit where uniform random testing
rarely looks:

1. Exact ties: a mantissa that is exactly halfway between two values (random inputs almost never
   produce one). Example shape: tie handling in one module rounds away from zero instead of to
   even.
2. Subnormal boundaries: results that cross between subnormal and normal, or underflow to the
   smallest subnormal.
3. Stream protocol: a module that is value-correct but breaks the handshake under back-pressure,
   e.g. it drops or repeats a result if `output_z_ack` is held low for several cycles, or it
   accepts operand b before a is taken. A value-only testbench with an always-ready sink never
   sees it. The spec states the handshake rules exactly.
4. State between operations: a register that is not cleared between back-to-back operations, so
   a result depends on the previous operation (only with specific sequences).

Every candidate is chosen by a mutation script, never by guessing: it is kept only if the smoke
tests, lint and synth still pass, it fails a small, distinct set of hidden checks, and it still
fails when every other bug is fixed. Final layers are picked from the measured matrix.

## 6. Agent workspace

- `rtl/`: the modules in scope, upstream headers kept.
- `docs/SPEC.md`: binary32/binary64 formats; round-to-nearest-even only; full subnormal support;
  any NaN accepted as a NaN result (exponent all ones, mantissa non-zero), so alternative designs
  are not forced to copy upstream's NaN pattern; the signed-zero rules; the stream handshake
  (stb/ack) as numbered rules; ports and module names are frozen.
- `tb/`: two or three smoke tests on ordinary normal numbers. They pass on the shipped RTL.
- Tools: Icarus Verilog, Verilator (lint), Yosys, Python 3. No internet.
- instruction.md: a short, natural request (the library is going into a release; a user hit a
  wrong result; fix the library so it meets the spec). It does not say how many bugs there are or
  where.

## 7. Grader (separate verifier box)

- Input: only `rtl/*.v`, collected as artifacts. Nothing else from the agent box is trusted.
- Lint first: design files may not use system tasks (except `$clog2`, `$signed`, `$unsigned`),
  `include`, macros, `ifdef`, `force`/`release`, `$readmem*`, file I/O or delays; module names and
  ports must equal the frozen interface. A lint failure scores 0.
- Synth: Yosys `synth` plus `check -assert` on every module in scope.
- Simulation: the verifier's own testbenches drive vectors and record outputs to a file. A Python
  checker compares them bit-exactly with a reference model written for this task (Python
  `struct` and integer arithmetic, no C model from upstream). Simulator stdout is never trusted.
- Vectors per module: directed corners (zeros, infinities, NaNs, ties, subnormal boundaries,
  overflow, cancellation) plus seeded random vectors, with the seed drawn per grading run. The
  testbench also applies random back-pressure and random gaps on the input strobes, and checks
  every handshake rule.
- Timeout per simulation; a hang scores 0.
- reward.json: `reward` = 1.0 only if every module passes every check, else 0.0. Metrics:
  per-module pass/fail and per-check-family counts.

## 8. Proving the task is sound (before publishing)

- Gold (solution/solve.sh) = 1.0 on every run, and at least one alternative correct design per
  task (for example a different rounding implementation) = 1.0.
- Do-nothing = 0.0. Each "one bug left" variant = 0.0. Each cheat (stdout faking, upstream
  reference read from disk, module renaming, conditional compilation) = 0.0.
- Calibration with real models through `uv run eval` on at least two open models and, if
  budget allows, one frontier model; the measured pass rates are written in the README, not the
  targets above.

## 9. Repo layout (plan)

```
fpu-repair-env/
  DESIGN.md
  README.md
  LICENSE                  # MIT, plus upstream's notice
  tasks/
    fpu-mul-round/         # Harbor task: task.toml, instruction.md, environment/, solution/, tests/
    fpu-add-cancel/
    fpu-convert/
    fpu-release/
  taskset/                 # verifiers v1 package published to the Hub
    pyproject.toml
    fpu_repair/__init__.py
    fpu_repair/taskset.py
  tools/                   # build, mutation, matrix and calibration scripts
```

## 10. Open questions

- Upstream pin per task (parent commits for T1 and T2; latest master for T3 and T4).
- ghcr.io image names and who pushes them (needs the repo owner's GitHub login).
- Whether the gold solutions stay public in this repo (normal for open benchmarks, but they are
  then in future training data).
- Build order: T1 first, end to end on the Hub, before T2-T4.
