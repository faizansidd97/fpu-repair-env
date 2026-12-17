"""Reference model and test vectors for binary64 operations (shared source; each task gets a copy).

The reference is the host's IEEE 754 binary64 arithmetic (Python floats: round to nearest,
ties to even, subnormals kept). Vectors are classified with exact rational arithmetic, so the
grader can report which kinds of input fail.
"""
import random
import struct
from fractions import Fraction

OP = "add"   # the build script sets this per task; vectors() is written for "add"

MASK64 = (1 << 64) - 1
EXP_MASK = 0x7FF0000000000000
FRAC_MASK = 0x000FFFFFFFFFFFFF
SIGN = 1 << 63


def to_float(bits):
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def to_bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def is_nan(bits):
    return (bits & EXP_MASK) == EXP_MASK and (bits & FRAC_MASK) != 0


def is_inf(bits):
    return (bits & ~SIGN & MASK64) == EXP_MASK


def is_zero(bits):
    return (bits & ~SIGN & MASK64) == 0


def apply(fa, fb):
    return fa + fb if OP == "add" else fa * fb


def exact(fa, fb):
    return Fraction(fa) + Fraction(fb) if OP == "add" else Fraction(fa) * Fraction(fb)


def expected(a, b):
    return to_bits(apply(to_float(a), to_float(b)))


def matches(a, b, z):
    """True if z is an acceptable result (any NaN is accepted for a NaN result)."""
    want = expected(a, b)
    if is_nan(want):
        return is_nan(z)
    return z == want


def ulp_of(bits):
    """The spacing of binary64 numbers at |x| (x finite)."""
    mag = bits & ~SIGN & MASK64
    nxt = to_float(mag + 1) if mag + 1 < EXP_MASK else None
    if nxt is None:
        return Fraction(to_float(mag)) - Fraction(to_float(mag - 1))
    return Fraction(nxt) - Fraction(to_float(mag))


def kind(a, b):
    """Coarse class of a vector, for the report."""
    if is_nan(a) or is_nan(b) or is_inf(a) or is_inf(b):
        return "special"
    if is_zero(a) or is_zero(b):
        return "zero_operand"
    fa, fb = to_float(a), to_float(b)
    z = expected(a, b)
    ex = exact(fa, fb)
    if is_inf(z):
        return "overflow"
    if is_zero(z):
        return "cancel_zero" if ex == 0 else "underflow_zero"
    if (z & EXP_MASK) == 0:
        return "subnormal_result"
    fz = Fraction(to_float(z))
    if fz == ex:
        return "exact"
    if abs(fz) > abs(ex) and (z & FRAC_MASK) == 0:
        return "round_carry"
    mag = z & ~SIGN & MASK64
    if abs(fz) < abs(ex):
        lower, upper = abs(fz), abs(fz) + ulp_of(z)
    else:
        lower, upper = Fraction(to_float(mag - 1)), abs(fz)
    off = (abs(ex) - lower) / (upper - lower)    # position between the two neighbours
    if off == Fraction(1, 2):
        return "tie"
    if abs(off - Fraction(1, 2)) < Fraction(1, 1 << 20):
        return "near_tie"
    return "rounded"


def _rand_normal(rng, lo=700, hi=1350):
    return rng.getrandbits(52) | (rng.randrange(lo, hi) << 52) | (rng.getrandbits(1) << 63)


def _cancel_pair(rng):
    a = rng.getrandbits(52) | (rng.randrange(0, 2047) << 52) | (rng.getrandbits(1) << 63)
    if rng.random() < 0.7:
        return a, a ^ SIGN                   # exact cancellation
    return a, (a ^ SIGN) + rng.randrange(-4, 5) & MASK64


def _carry_pair(rng):
    """a + b rounds up across a power of two."""
    while True:
        k = rng.randrange(-60, 60)
        a = to_bits(2.0 ** k) - 1 - rng.randrange(0, 3)
        u = ulp_of(a)
        frac = Fraction(rng.randrange(1 << 20, 1 << 21), 1 << 21)   # in [1/2, 1)
        fb = float(u * (rng.randrange(1, 4) + frac))
        b = to_bits(fb)
        z = expected(a, b)
        if (z & FRAC_MASK) == 0 and Fraction(to_float(z)) > exact(to_float(a), fb):
            if rng.getrandbits(1):
                a, b = a ^ SIGN, b ^ SIGN
            return (a, b) if rng.getrandbits(1) else (b, a)


def _tie_pair(rng, near):
    """b puts a + b exactly on (or just past) the midpoint between two neighbours."""
    while True:
        a = _rand_normal(rng)
        u = ulp_of(a)
        j = rng.randrange(3, 48)
        m = Fraction(rng.randrange(0, 4)) + Fraction(1, 2)
        if near:
            m += Fraction(rng.choice((1, -1)), 1 << j)
        fb = float(u * m)
        if fb == 0 or Fraction(fb) != u * m:
            continue
        b = to_bits(fb) | (rng.getrandbits(1) << 63)
        if near and kind(a, b) != "near_tie":
            continue
        return (a, b) if rng.getrandbits(1) else (b, a)


def _carry_offset_pair(rng):
    """Same-sign a + b that carries into a new binade and lands k/8 of an ulp past a neighbour."""
    while True:
        e = rng.randrange(800, 1250)
        a = (rng.getrandbits(50) | (3 << 50)) | (e << 52)        # significand >= 1.75
        b = rng.getrandbits(52) | ((e - rng.randrange(1, 4)) << 52)
        z = expected(a, b)
        if (z >> 52) & 0x7FF != e + 1:
            continue
        ex = exact(to_float(a), to_float(b))
        fz = Fraction(to_float(z))
        lower = fz if fz <= ex else fz - ulp_of(z - 1)
        off = (ex - lower) / ulp_of(to_bits(float(lower)))
        if off.denominator == 8 and off.numerator in (1, 3, 5, 7):
            s = rng.getrandbits(1) << 63
            return (a | s, b | s) if rng.getrandbits(1) else (b | s, a | s)


def _subnormal_pair(rng):
    a = rng.getrandbits(52) | (rng.randrange(0, 4) << 52) | (rng.getrandbits(1) << 63)
    b = rng.getrandbits(52) | (rng.randrange(0, 3) << 52) | (rng.getrandbits(1) << 63)
    return (a, b) if rng.getrandbits(1) else (b, a)


SPECIALS = [0x0000000000000000, 0x8000000000000000, 0x7FF0000000000000, 0xFFF0000000000000,
            0x7FF8000000000000, 0x7FF0000000000001, 0x0000000000000001, 0x8000000000000001,
            0x000FFFFFFFFFFFFF, 0x0010000000000000, 0x7FEFFFFFFFFFFFFF, 0xFFEFFFFFFFFFFFFF,
            0x3FF0000000000000, 0xBFF0000000000000, 0x3FEFFFFFFFFFFFFF, 0x3FF0000000000001]


def vectors(seed, n_random=5000, n_each=500):
    rng = random.Random(seed)
    out = [(a, b) for a in SPECIALS for b in SPECIALS]
    out += [_carry_pair(rng) for _ in range(n_each)]
    out += [_subnormal_pair(rng) for _ in range(n_each)]
    if OP == "add":
        out += [_cancel_pair(rng) for _ in range(n_each)]
        out += [_tie_pair(rng, near=False) for _ in range(n_each)]
        out += [_tie_pair(rng, near=True) for _ in range(n_each)]
        out += [_carry_offset_pair(rng) for _ in range(n_each)]
    for _ in range(n_random):
        r = rng.random()
        if r < 0.4:
            a, b = rng.getrandbits(64), rng.getrandbits(64)
        elif r < 0.8:
            a, b = _rand_normal(rng), _rand_normal(rng)
        else:
            a = _rand_normal(rng)
            b = (a & ~(0x7FF << 52)) | ((((a >> 52) & 0x7FF) - rng.randrange(0, 60)) % 2047 << 52)
            b ^= rng.getrandbits(1) << 63
        out.append((a, b))
    rng.shuffle(out)
    return out
