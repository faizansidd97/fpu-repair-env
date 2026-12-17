We are about to ship the open-source dawsonjon/fpu floating-point library (all twelve modules)
inside a customer's product, and it has to pass our release sign-off first. A customer's
early-access build has already hit wrong results, and we do not trust the library beyond the
few cases it was tested on.

The modules are in `/workspace/rtl/`. The specification they must meet, including the stream
handshake rules, is `/workspace/docs/SPEC.md`. There is a smoke test in `/workspace/tb/` that
passes today:

    cd /workspace && iverilog -g2005 -o /tmp/smoke tb/tb_smoke.v rtl/*.v && vvp -n /tmp/smoke

Please find and fix whatever stops the library from meeting the spec, so that every module is
right on every input. You have Icarus Verilog 12, Verilator 5.020, Yosys 0.33 and Python 3, and
no internet. Keep the module names and ports exactly as they are; the internals are yours. You
may add your own testbenches anywhere outside `rtl/`.

Only the files under `/workspace/rtl/` are graded. Sign-off simulates every module against an
exact reference on a large set of inputs, with random stalls and changing data on every stream,
and Yosys must synthesise every module.
