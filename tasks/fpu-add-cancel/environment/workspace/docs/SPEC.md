# double_adder: specification

`rtl/double_adder.v` adds two IEEE 754 binary64 numbers. Release sign-off checks
the module against this document, on every input.

## 1. Interface (frozen)

The module name, port names, widths and directions must not change.

| Port | Dir | Width | Meaning |
| --- | --- | --- | --- |
| clk | in | 1 | clock, everything happens on the rising edge |
| rst | in | 1 | synchronous reset, active high |
| input_a, input_a_stb, input_a_ack | in, in, out | 64, 1, 1 | operand a stream |
| input_b, input_b_stb, input_b_ack | in, in, out | 64, 1, 1 | operand b stream |
| output_z, output_z_stb, output_z_ack | out, out, in | 64, 1, 1 | result stream |

## 2. Stream handshake

1. A word moves on a stream at a rising edge where its `stb` and `ack` are both high.
2. The producer holds data and `stb` steady until the word moves. The consumer may raise or
   lower `ack` at any time.
3. Each operation takes one word from stream a, then one word from stream b, then offers
   exactly one result on stream z.
4. `output_z` and `output_z_stb` stay steady from the first cycle `output_z_stb` is high until
   the result moves. No further result is offered until the next operation's operands have
   moved.
5. After reset the module is idle, with no result offered.
6. Any number of idle cycles may come between words, on either side. Results must not depend
   on them.

## 3. Arithmetic

- `output_z` is `input_a + input_b` in IEEE 754 binary64, rounded to nearest with ties to
  even. The result is the exact sum rounded once.
- Subnormal inputs and subnormal results are fully supported (no flush to zero).
- A result too large for the largest finite number is infinity with the correct sign.
- Zeros: when the exact sum of two non-zero numbers is zero (x + (-x)), the result is +0.
  (+0) + (+0) = +0, (-0) + (-0) = -0, (+0) + (-0) = +0. x + 0 = x for any non-zero x.
- Infinities: inf + finite = inf of the same sign; inf + inf of the same sign is that infinity;
  inf + (-inf) is NaN.
- Any NaN operand gives NaN. Any NaN encoding is accepted for a NaN result (exponent all ones,
  fraction not zero).

## 4. Design rules

Design files under `rtl/` must be synthesisable Verilog-2005:

- no system tasks or functions other than `$signed`, `$unsigned` and `$clog2`;
- no compiler directives (backtick lines), no `initial` blocks, no delays (`#`);
- no `force`, `release`, `fork`, `defparam`, `specify` or `primitive`;
- extra helper modules are allowed; their names must not start with `tb`.

Sign-off reads every `.v` file under `rtl/` and nothing else. It elaborates
`double_adder` as the top module and synthesises it with Yosys.
