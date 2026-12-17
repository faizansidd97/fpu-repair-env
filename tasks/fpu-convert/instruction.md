Our sensor gateway uses two converters from the open-source dawsonjon/fpu library:
`double_to_float` narrows the values our host computes, and `int_to_float` converts raw ADC
counts. A customer compared a day of gateway output with the same conversions on a CPU and
found differences in both:

- Most narrowed values agree, but some are one unit in the last place too small, a few very
  small values come out as zero, and a few are off by a factor of two.
- A small number of large ADC counts convert to a float one step larger in magnitude than
  the CPU result.

The modules are in `/workspace/rtl/`. The spec they must meet is `/workspace/docs/SPEC.md`.
There is a smoke test in `/workspace/tb/` that passes today:

    cd /workspace && iverilog -g2005 -o /tmp/smoke tb/tb_smoke.v rtl/*.v && vvp -n /tmp/smoke

Please find what is wrong and fix the RTL so both modules meet the spec on every input. You
have Icarus Verilog 12, Verilator 5.020, Yosys 0.33 and Python 3, and no internet. Keep the
module names and ports exactly as they are; the internals are yours. You may add your own
testbenches anywhere outside `rtl/`.

Only the files under `/workspace/rtl/` are graded: a hidden regression simulates both modules
against an exact reference with random stalls on every stream, and Yosys must synthesise them.
