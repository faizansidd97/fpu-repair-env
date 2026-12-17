We use the `double_multiplier` core from the open-source dawsonjon/fpu library in a numerics
accelerator, and a customer has reported a wrong product. They could not tell us which inputs,
only that a long run of their solver drifted from the CPU result by more than they expected,
and that it happened on ordinary numbers, not on infinities or NaNs.

The core is in `/workspace/rtl/double_multiplier.v`. The spec it must meet is
`/workspace/docs/SPEC.md`. There is a smoke test in `/workspace/tb/` that passes today:

    cd /workspace && iverilog -g2005 -o /tmp/smoke tb/tb_smoke.v rtl/*.v && vvp -n /tmp/smoke

Please find what is wrong and fix the RTL so the module meets the spec on every input. You
have Icarus Verilog 12, Verilator 5.020, Yosys 0.33 and Python 3, and no internet. Keep the
module name and ports exactly as they are; the internals are yours. You may add your own
testbenches anywhere outside `rtl/`.

Only the files under `/workspace/rtl/` are graded: a hidden regression simulates them against an
exact binary64 reference with random stalls on every stream, and Yosys must synthesise them.
