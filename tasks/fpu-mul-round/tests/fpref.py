"""Reference model and test vectors for binary64 multiplication.

The reference is the host's IEEE 754 binary64 multiply (Python floats, round to nearest, ties
to even, subnormals kept). Every vector is also classified with exact rational arithmetic, so
the grader can report which kinds of input fail.
"""
import random
import struct
from fractions import Fraction

MASK64 = (1 << 64) - 1
EXP_MASK = 0x7FF0000000000000
FRAC_MASK = 0x000FFFFFFFFFFFFF


def to_float(bits):
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def to_bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def is_nan(bits):
    return (bits & EXP_MASK) == EXP_MASK and (bits & FRAC_MASK) != 0


def expected(a, b):
    return to_bits(to_float(a) * to_float(b))


def matches(a, b, z):
    """True if z is an acceptable result of a * b (any NaN is accepted for a NaN result)."""
    want = expected(a, b)
    if is_nan(want):
        return is_nan(z)
    return z == want


def kind(a, b):
    """Coarse class of a vector, for the report."""
    fa, fb = to_float(a), to_float(b)
    if is_nan(a) or is_nan(b) or fa in (float("inf"), float("-inf")) \
            or fb in (float("inf"), float("-inf")) or fa == 0.0 or fb == 0.0:
        return "special"
    z = expected(a, b)
    exact = Fraction(fa) * Fraction(fb)
    fz = to_float(z)
    if fz in (float("inf"), float("-inf")):
        return "overflow"
    if (z & EXP_MASK) == 0:
        return "subnormal_result"
    if (a & EXP_MASK) == 0 or (b & EXP_MASK) == 0:
        return "subnormal_input"
    if Fraction(fz) != exact:
        # rounded up across a power of two: the significand carried out
        mag = abs(exact)
        if abs(Fraction(fz)) > mag and (z & FRAC_MASK) == 0:
            return "round_carry"
        lo = abs(Fraction(fz)) - mag
        ulp = Fraction(to_float(to_bits(abs(fz)) + 1)) - abs(Fraction(fz))
        if abs(lo) * 2 == ulp:
            return "tie"
    return "normal"


def _carry_pair(rng):
    """a, b whose exact product lies just below a power of two and rounds up to it."""
    while True:
        a = rng.getrandbits(52) | (rng.randrange(900, 1150) << 52)
        fa = to_float(a)
        target = 2.0 ** rng.randrange(-20, 20)
        b0 = to_bits(target / fa)
        for d in range(-3, 4):
            b = (b0 + d) & MASK64
            fb = to_float(b)
            if fb <= 0 or fb != fb:
                continue
            exact = Fraction(fa) * Fraction(fb)
            z = to_float(to_bits(fa * fb))
            if z == target and exact < Fraction(target):
                if rng.getrandbits(1):
                    a ^= 1 << 63
                return a, b


def _subnormal_pair(rng):
    a = rng.getrandbits(52) | (rng.randrange(1, 300) << 52) | (rng.getrandbits(1) << 63)
    b = rng.getrandbits(52) | (rng.randrange(300, 1100) << 52)
    if rng.getrandbits(1):
        a, b = b, a
    return a, b


SPECIALS = [0x0000000000000000, 0x8000000000000000, 0x7FF0000000000000, 0xFFF0000000000000,
            0x7FF8000000000000, 0x7FF0000000000001, 0x0000000000000001, 0x000FFFFFFFFFFFFF,
            0x0010000000000000, 0x7FEFFFFFFFFFFFFF, 0x3FF0000000000000, 0xBFF0000000000000,
            0x3FEFFFFFFFFFFFFF, 0x3FF0000000000001, 0x4000000000000000, 0x3FE0000000000000]


def vectors(seed, n_random=6000, n_carry=600, n_sub=600):
    rng = random.Random(seed)
    out = [(a, b) for a in SPECIALS for b in SPECIALS]
    out += [_carry_pair(rng) for _ in range(n_carry)]
    out += [_subnormal_pair(rng) for _ in range(n_sub)]
    for _ in range(n_random):
        r = rng.random()
        if r < 0.5:
            a, b = rng.getrandbits(64), rng.getrandbits(64)
        else:
            a = rng.getrandbits(52) | (rng.randrange(800, 1250) << 52) | (rng.getrandbits(1) << 63)
            b = rng.getrandbits(52) | (rng.randrange(800, 1250) << 52) | (rng.getrandbits(1) << 63)
        out.append((a, b))
    rng.shuffle(out)
    return out
