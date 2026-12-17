# double_to_float and int_to_float: specification

Two format converters from the same library. Release sign-off checks both modules against this
document, on every input.

- `rtl/double_to_float.v` converts an IEEE 754 binary64 number to binary32.
- `rtl/int_to_float.v` converts a signed 32-bit integer (two's complement) to binary32.

## 1. Interface (frozen)

The module names, port names, widths and directions must not change. Both modules have the
same ports; only the width of `input_a` differs.

| Port | Dir | Width | Meaning |
| --- | --- | --- | --- |
| clk | in | 1 | clock, everything happens on the rising edge |
| rst | in | 1 | synchronous reset, active high |
| input_a, input_a_stb, input_a_ack | in, in, out | 64 (double_to_float) or 32 (int_to_float), 1, 1 | operand stream |
| output_z, output_z_stb, output_z_ack | out, out, in | 32, 1, 1 | result stream |

## 2. Stream handshake

1. A word moves on a stream at a rising edge where its `stb` and `ack` are both high.
2. The producer holds data and `stb` steady until the word moves. The consumer may raise or
   lower `ack` at any time.
3. Each operation takes one word from stream a, then offers exactly one result on stream z.
4. `output_z` and `output_z_stb` stay steady from the first cycle `output_z_stb` is high until
   the result moves. No further result is offered until the next operand has moved.
5. After reset the module is idle, with no result offered.
6. Any number of idle cycles may come between words, on either side. Results must not depend
   on them.

## 3. Arithmetic

Both conversions round to nearest with ties to even: the result is the binary32 number nearest
to the exact input value, and when the input is exactly halfway between two binary32 numbers,
the one with an even (zero) last fraction bit.

double_to_float:

- Binary32 subnormal results are fully supported (no flush to zero). An input whose magnitude
  rounds below the smallest subnormal gives a zero of the input's sign; one that rounds up to
  the smallest normal number gives that number.
- An input that rounds beyond the largest finite binary32 number gives infinity of the input's
  sign. Infinities convert to infinities of the same sign.
- Zeros keep their sign. Binary64 subnormal inputs give a zero of the input's sign.
- A NaN input gives NaN. Any NaN encoding is accepted for a NaN result (exponent all ones,
  fraction not zero).

int_to_float:

- Every 32-bit input, including the most negative one, is converted. 0 gives +0.
- Inputs with more than 24 significant bits are rounded by the rule above.

## 4. Design rules

Design files under `rtl/` must be synthesisable Verilog-2005:

- no system tasks or functions other than `$signed`, `$unsigned` and `$clog2`;
- no compiler directives (backtick lines), no `initial` blocks, no delays (`#`);
- no `force`, `release`, `fork`, `defparam`, `specify` or `primitive`;
- extra helper modules are allowed; their names must not start with `tb`.

Sign-off reads every `.v` file under `rtl/` and nothing else. It elaborates and synthesises
`double_to_float` and `int_to_float` each as a top module with Yosys.
