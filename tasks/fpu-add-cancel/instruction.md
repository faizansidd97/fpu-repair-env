Our DSP team uses the `double_adder` core from the open-source dawsonjon/fpu library in a
filter pipeline. Two reports came in from the same customer run, and we are not sure they have
the same cause:

- A residual that should come out as exactly +0.0 sometimes comes out as -0.0, which flips a
  sign test further down the pipeline.
- Over a long accumulation, a few sums are off by one unit in the last place compared with the
  CPU, always smaller in magnitude than the CPU result.

The core is in `/workspace/rtl/double_adder.v`. The spec it must meet is
`/workspace/docs/SPEC.md`. There is a smoke test in `/workspace/tb/` that passes today:

    cd /workspace && iverilog -g2005 -o /tmp/smoke tb/tb_smoke.v rtl/*.v && vvp -n /tmp/smoke

Please find what is wrong and fix the RTL so the module meets the spec on every input. You
have Icarus Verilog 12, Verilator 5.020, Yosys 0.33 and Python 3, and no internet. Keep the
module name and ports exactly as they are; the internals are yours. You may add your own
testbenches anywhere outside `rtl/`.

Only the files under `/workspace/rtl/` are graded: a hidden regression simulates them against an
exact binary64 reference with random stalls on every stream, and Yosys must synthesise them.
