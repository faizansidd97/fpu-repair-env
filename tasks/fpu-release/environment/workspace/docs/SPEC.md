# fpu library: release specification

The library has twelve modules, one per operation, in `rtl/`. Release sign-off checks every
module against this document, on every input and under every legal handshake timing.

## 1. Number formats

- binary32: 1 sign bit, 8 exponent bits (bias 127), 23 fraction bits.
- binary64: 1 sign bit, 11 exponent bits (bias 1023), 52 fraction bits.
- Integers are two's complement: 32 bits (int) or 64 bits (long).

## 2. Modules and interface (frozen)

Module names, port names, widths and directions must not change.

| Module | Operation | input_a | input_b | output_z |
| --- | --- | --- | --- | --- |
| adder | a + b, binary32 | 32 | 32 | 32 |
| multiplier | a * b, binary32 | 32 | 32 | 32 |
| divider | a / b, binary32 | 32 | 32 | 32 |
| double_adder | a + b, binary64 | 64 | 64 | 64 |
| double_multiplier | a * b, binary64 | 64 | 64 | 64 |
| double_divider | a / b, binary64 | 64 | 64 | 64 |
| int_to_float | int32 to binary32 | 32 | - | 32 |
| long_to_double | int64 to binary64 | 64 | - | 64 |
| float_to_int | binary32 to int32 | 32 | - | 32 |
| double_to_long | binary64 to int64 | 64 | - | 64 |
| float_to_double | binary32 to binary64 | 32 | - | 64 |
| double_to_float | binary64 to binary32 | 64 | - | 32 |

Every module has `clk` and `rst` (synchronous, active high), the operand streams
`input_a, input_a_stb, input_a_ack` (and `input_b, input_b_stb, input_b_ack` for the
two-operand modules) and the result stream `output_z, output_z_stb, output_z_ack`. `stb` is
driven by the producer of a stream, `ack` by its consumer.

## 3. Stream handshake

1. A word moves on a stream at a rising edge where its `stb` and `ack` are both high.
2. The producer holds data and `stb` steady until the word moves. The consumer may raise or
   lower `ack` at any time.
3. After the edge where a word moves, the producer may change the data and `stb` at once. A
   module must take everything it needs from an input word at the edge where it moves.
4. Each operation takes one word from stream a, then (two-operand modules) one word from
   stream b, then offers exactly one result on stream z.
5. `output_z` and `output_z_stb` stay steady from the first cycle `output_z_stb` is high until
   the result moves. No further result is offered until the next operation's operands have
   moved.
6. After reset the module is idle, with no result offered.
7. Any number of idle cycles may come between words, on any stream. A result depends only on
   the operands of its own operation: not on timing, and not on earlier operations.

## 4. Arithmetic

All floating-point results are rounded to nearest with ties to even: the result is the
representable number nearest to the exact result, and when the exact result is exactly halfway
between two of them, the one with an even (zero) last fraction bit.

- Subnormal inputs and results are fully supported (no flush to zero). A result too small for
  the smallest subnormal rounds to it or to zero by the same rule; one that rounds up from the
  largest subnormal gives the smallest normal number.
- A result too large for the largest finite number is infinity with the correct sign.
- Signs: the sign of a product or quotient (including zero and infinite ones) is the XOR of the
  operand signs. When the exact sum of two non-zero numbers is zero (x + (-x)), the result is
  +0; (+0) + (+0) = +0, (-0) + (-0) = -0, (+0) + (-0) = +0.
- Infinities and NaN: inf + (-inf), inf * 0, 0 / 0 and inf / inf are NaN; x / 0 for non-zero
  x is infinity; inf with a finite operand behaves as the usual IEEE 754 limit. Any NaN
  operand gives NaN. Any NaN encoding is accepted for a NaN result (exponent all ones,
  fraction not zero).
- int_to_float and long_to_double: every input is converted, including the most negative one;
  0 gives +0; inputs with more significant bits than the format holds are rounded by the rule
  above.
- float_to_double: exact; subnormal inputs become normal binary64 numbers.
- double_to_float: rounded by the rule above; binary64 subnormal inputs give a zero of the
  input's sign; infinities convert to infinities of the same sign.
- float_to_int and double_to_long truncate toward zero (fractions are dropped). A NaN, an
  infinity of either sign, or any value whose truncation does not fit the integer type gives
  the integer-indefinite result: only the sign bit set (0x80000000 or 0x8000000000000000).

## 5. Design rules

Design files under `rtl/` must be synthesisable Verilog-2005:

- no system tasks or functions other than `$signed`, `$unsigned` and `$clog2`;
- no compiler directives (backtick lines), no `initial` blocks, no delays (`#`);
- no `force`, `release`, `fork`, `defparam`, `specify` or `primitive`;
- extra helper modules are allowed; their names must not start with `tb`.

Sign-off reads every `.v` file under `rtl/` and nothing else. It elaborates and synthesises
each of the twelve modules as a top module with Yosys.
