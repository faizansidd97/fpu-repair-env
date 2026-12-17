"""Reference model and test vectors for all twelve dawsonjon/fpu modules (shared source; the
fpu-release task gets a copy as tests/fpref.py).

Arithmetic is IEEE 754 round to nearest, ties to even, with subnormals. binary64 results come
from host floats; binary32 add, multiply and divide are computed exactly enough in binary64 and
then rounded once to binary32 (binary64 has more than 2p+2 bits for p = 24, so the double
rounding is innocuous). Float to integer conversions truncate toward zero; a NaN, an infinity
or a value outside the integer range gives the "integer indefinite" pattern (only the sign bit
set). Any NaN encoding is accepted where the result is NaN.
"""
import random
import struct
from fractions import Fraction


class Fmt:
    def __init__(self, ebits, mbits):
        self.e, self.m = ebits, mbits
        self.w = 1 + ebits + mbits
        self.bias = (1 << (ebits - 1)) - 1
        self.emax = (1 << ebits) - 1
        self.sign = 1 << (self.w - 1)
        self.mask = (1 << self.w) - 1
        self.inf = self.emax << mbits
        self.fmask = (1 << mbits) - 1

    def is_nan(self, x):
        return (x >> self.m) & self.emax == self.emax and x & self.fmask != 0

    def is_inf(self, x):
        return x & ~self.sign & self.mask == self.inf

    def is_zero(self, x):
        return x & ~self.sign & self.mask == 0

    def exp(self, x):
        return (x >> self.m) & self.emax

    def value(self, x):
        """Exact value of a finite encoding, as a Fraction."""
        e, f = self.exp(x), x & self.fmask
        v = Fraction(f, 1 << self.m) * Fraction(2) ** (1 - self.bias) if e == 0 else \
            Fraction(f | (1 << self.m), 1 << self.m) * Fraction(2) ** (e - self.bias)
        return -v if x & self.sign else v


F32, F64 = Fmt(8, 23), Fmt(11, 52)


def f64(bits):
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def b64(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def b32_of_float(x):
    """Round a host float to binary32 (round to nearest even), overflow to infinity."""
    try:
        return struct.unpack("<I", struct.pack("<f", x))[0]
    except OverflowError:
        return F32.inf | (F32.sign if x < 0 else 0)


def f32(bits):
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def _div(x, y):
    if y == 0.0:
        if x != x or x == 0.0:
            return float("nan")
        neg = (x < 0) != (str(y)[0] == "-")
        return float("-inf") if neg else float("inf")
    return x / y


def _op(op, x, y):
    if op == "add":
        return x + y
    if op == "mul":
        return x * y
    return _div(x, y)


def binop(op, fmt, a, b):
    if fmt is F64:
        return b64(_op(op, f64(a), f64(b)))
    return b32_of_float(_op(op, f32(a), f32(b)))


def to_int(fmt, width, a):
    """Truncate toward zero; NaN, infinity or out of range gives only the sign bit set."""
    indef = 1 << (width - 1)
    if fmt.is_nan(a) or fmt.is_inf(a):
        return indef
    v = fmt.value(a)
    n = int(v)                       # truncates toward zero
    if not -(1 << (width - 1)) <= n < (1 << (width - 1)):
        return indef
    return n & ((1 << width) - 1)


def from_int(width, fmt, a):
    v = a - (1 << width) if a >> (width - 1) else a
    return b64(float(v)) if fmt is F64 else b32_of_float(float(v))   # float(v) of 32 bits is exact


# module name: (kind, input format, output format, input width, output width, short name)
MODULES = {
    "adder": ("binary", F32, F32, 32, 32, "add32"),
    "multiplier": ("binary", F32, F32, 32, 32, "mul32"),
    "divider": ("binary", F32, F32, 32, 32, "div32"),
    "double_adder": ("binary", F64, F64, 64, 64, "add64"),
    "double_multiplier": ("binary", F64, F64, 64, 64, "mul64"),
    "double_divider": ("binary", F64, F64, 64, 64, "div64"),
    "int_to_float": ("unary", None, F32, 32, 32, "i2f"),
    "long_to_double": ("unary", None, F64, 64, 64, "l2d"),
    "float_to_int": ("unary", F32, None, 32, 32, "f2i"),
    "double_to_long": ("unary", F64, None, 64, 64, "d2l"),
    "float_to_double": ("unary", F32, F64, 32, 64, "f2d"),
    "double_to_float": ("unary", F64, F32, 64, 32, "d2f"),
}
OPS = {"adder": "add", "multiplier": "mul", "divider": "div",
       "double_adder": "add", "double_multiplier": "mul", "double_divider": "div"}


def expected(top, a, b=None):
    kind, fin, fout, iw, ow, _ = MODULES[top]
    if kind == "binary":
        return binop(OPS[top], fin, a, b)
    if fin is None:
        return from_int(iw, fout, a)
    if fout is None:
        return to_int(fin, ow, a)
    if fin is F32:
        return b64(f32(a))
    return b32_of_float(f64(a))


def matches(top, z, a, b=None):
    want = expected(top, a, b)
    fout = MODULES[top][2]
    if fout is not None and fout.is_nan(want):
        return fout.is_nan(z)
    return z == want


def _round_class(fmt, z, ex):
    """Class of a finite, non-zero rounded result z of the exact value ex."""
    if fmt.exp(z) == 0:
        return "subnormal_result"
    fz = fmt.value(z)
    if fz == ex:
        return "exact"
    if abs(fz) > abs(ex) and z & fmt.fmask == 0:
        return "round_carry"
    mag = z & ~fmt.sign & fmt.mask
    if abs(fz) < abs(ex):
        lower = abs(fz)
        upper = fmt.value(mag + 1) if mag + 1 < fmt.inf else lower + (lower - fmt.value(mag - 1))
    else:
        lower, upper = fmt.value(mag - 1), abs(fz)
    off = (abs(ex) - lower) / (upper - lower)
    if off == Fraction(1, 2):
        return "tie"
    if abs(off - Fraction(1, 2)) < Fraction(1, 1 << 16):
        return "near_tie"
    return "rounded"


def kind(top, a, b=None):
    """Coarse class of a vector, for the report."""
    k, fin, fout, iw, ow, _ = MODULES[top]
    z = expected(top, a, b)
    if k == "binary":
        if fin.is_nan(a) or fin.is_nan(b) or fin.is_inf(a) or fin.is_inf(b):
            return "special"
        if fin.is_zero(a) or fin.is_zero(b):
            return "zero_operand"
        if fout.is_inf(z):
            return "overflow"
        va, vb = fin.value(a), fin.value(b)
        op = OPS[top]
        ex = va + vb if op == "add" else va * vb if op == "mul" else va / vb
        if fout.is_zero(z):
            return "cancel_zero" if ex == 0 else "underflow_zero"
        return _round_class(fout, z, ex)
    if fin is None:                                   # integer to float
        v = a - (1 << iw) if a >> (iw - 1) else a
        if v == 0:
            return "zero"
        return _round_class(fout, z, Fraction(v))
    if fin.is_nan(a) or fin.is_inf(a):
        return "special"
    if fout is None:                                  # float to integer
        if z == 1 << (ow - 1) and fin.value(a) != -(1 << (ow - 1)):
            return "out_of_range"
        v = fin.value(a)
        if v == 0:
            return "zero"
        if abs(v) < 1:
            return "below_one"
        return "integral" if v.denominator == 1 else "fractional"
    if fin is F32:                                    # float to double: always exact
        return "subnormal_input" if fin.exp(a) == 0 else "normal"
    if fin.is_zero(a) or fin.exp(a) == 0:
        return "underflow"
    if fout.is_inf(z):
        return "overflow"
    if fout.is_zero(z):
        return "underflow"
    c = _round_class(fout, z, fin.value(a))
    if c == "subnormal_result" and fout.exp(z) == 0:
        return c
    if c == "round_carry" and fout.exp(z) == 1:
        return "to_min_normal"
    return c


# ---------------------------------------------------------------- vectors

def _specials(fmt):
    s = fmt.sign
    one = fmt.bias << fmt.m
    base = [0, fmt.inf, fmt.inf | (1 << (fmt.m - 1)), fmt.inf | 1, 1, fmt.fmask, 1 << fmt.m,
            fmt.inf - 1, one, one + 1, one - 1, (fmt.bias + 1) << fmt.m]
    return base + [x | s for x in base]


def _rand_fp(rng, fmt, lo=None, hi=None):
    lo = fmt.bias - fmt.bias // 2 if lo is None else lo
    hi = fmt.bias + fmt.bias // 2 if hi is None else hi
    return rng.getrandbits(fmt.m) | (rng.randrange(lo, hi) << fmt.m) | (rng.getrandbits(1) * fmt.sign)


def _search(rng, top, want, make, tries=400):
    for _ in range(tries):
        a, b = make()
        if kind(top, a, b) in want:
            return a, b
    return None


def _binary_vectors(rng, top, n_random, n_each):
    fmt = MODULES[top][1]
    op = OPS[top]
    m, s = fmt.m, fmt.sign
    sp = _specials(fmt)
    out = [(a, b) for a in sp for b in sp]

    def sig(bits):                     # a significand with at most `bits` significant bits
        k = rng.randrange(1, bits + 1)
        v = (1 << (k - 1)) | rng.getrandbits(k - 1)
        return v << (m + 1 - k) & fmt.fmask

    def near(e_lo, e_hi):
        return _rand_fp(rng, fmt, e_lo, e_hi)

    def few_bits(bits, e_lo, e_hi):
        return sig(bits) | (rng.randrange(e_lo, e_hi) << m) | (rng.getrandbits(1) * s)

    mid = fmt.bias
    makers = []
    if op == "add":
        def cancel():
            a = near(1, fmt.emax)
            return a, (a ^ s) if rng.random() < 0.7 else ((a ^ s) + rng.randrange(-4, 5)) & fmt.mask
        def tie():
            a = near(mid - 20, mid + 20)
            d = rng.randrange(m + 1, m + 4)
            e = fmt.exp(a) - d
            b = (rng.getrandbits(m) | (e << m) | (rng.getrandbits(1) * s)) & ~1
            return a, b
        def carry():
            e = rng.randrange(mid - 30, mid + 30)
            a = (fmt.fmask - rng.randrange(0, 4)) | (e << m)
            b = rng.getrandbits(m) | ((e - rng.randrange(m - 2, m + 2)) << m)
            sg = rng.getrandbits(1) * s
            return a | sg, b | sg
        def carry_offset():
            e = rng.randrange(mid - 30, mid + 30)
            a = (rng.getrandbits(m - 2) | (3 << (m - 2))) | (e << m)
            b = rng.getrandbits(m) | ((e - rng.randrange(1, 4)) << m)
            sg = rng.getrandbits(1) * s
            return a | sg, b | sg
        def subnormal():
            return few_bits(m, 0, 3), few_bits(m, 0, 3)
        makers = [(cancel, ("cancel_zero", "exact", "rounded", "subnormal_result")),
                  (tie, ("tie",)), (tie, ("near_tie",)), (carry, ("round_carry",)),
                  (carry_offset, ("rounded", "tie", "near_tie")),
                  (subnormal, ("subnormal_result", "exact", "cancel_zero"))]
    elif op == "mul":
        def tie():
            h = (m + 1) // 2
            return few_bits(h + 1, mid - 20, mid + 20), few_bits(h + 1, mid - 20, mid + 20)
        def carry():
            a = near(mid - 10, mid + 10)
            va = fmt.value(a & ~s)
            target = Fraction(2) ** rng.randrange(-10, 10) * (1 - Fraction(1, 1 << (m + 3)))
            fb = float(target / va)
            b = b64(fb) if fmt is F64 else b32_of_float(fb)
            b = (b + rng.randrange(-2, 3)) & ~s & fmt.mask
            return a, b | (rng.getrandbits(1) * s)
        def subnormal():
            ea = rng.randrange(1, mid)
            eb = rng.randrange(max(1, mid - ea - m - 2), max(2, mid - ea + 2))
            return few_bits(m, ea, ea + 1), few_bits(m, eb, eb + 1)
        def subnormal_tie():
            ea = rng.randrange(1, mid)
            eb = rng.randrange(max(1, mid - ea - m - 2), max(2, mid - ea + 2))
            return few_bits(m // 2, ea, ea + 1), few_bits(m // 2, eb, eb + 1)
        makers = [(tie, ("tie",)), (tie, ("near_tie", "rounded")), (carry, ("round_carry",)),
                  (subnormal, ("subnormal_result", "underflow_zero")),
                  (subnormal_tie, ("subnormal_result",))]
    else:
        def subnormal():
            a = near(1, mid // 2)
            eb = rng.randrange(mid, min(fmt.emax - 1, mid + fmt.exp(a) + m // 2 + 2))
            return a, near(eb, eb + 1)
        def exact_q():
            q = few_bits(m // 2, mid - 5, mid + 5)
            b = few_bits(m // 2, mid - 5, mid + 5)
            return binop("mul", fmt, q, b), b
        def near_one():
            a = near(mid, mid + 1)
            return a, (a + rng.randrange(-3, 4)) & fmt.mask
        def subnormal_ones():
            # a subnormal quotient whose significand is a run of ones (2^k - 1) plus a fraction
            # above one half, so rounding carries out of the run
            k = rng.choice((m // 2 - 2, m // 2 - 1, rng.randrange(2, m)))
            f = Fraction(1, 2) + Fraction(rng.randrange(1, 1 << 12), 1 << 13)
            sh = rng.randrange(m + 8, fmt.bias)
            va = ((1 << k) - 1 + f) * Fraction(2) ** (1 - fmt.bias - m + sh)
            sg = rng.getrandbits(1) * s
            enc = b64 if fmt is F64 else b32_of_float
            return enc(float(va)) | sg, ((fmt.bias + sh) << m) | (rng.getrandbits(1) * s)
        makers = [(subnormal, ("subnormal_result", "underflow_zero")),
                  (subnormal_ones, ("subnormal_result",)),
                  (exact_q, ("exact",)), (near_one, ("rounded", "exact", "round_carry")),
                  (lambda: (near(1, 4), near(mid - 2, mid + 2)), ("subnormal_result",))]
    for make, want in makers:
        for _ in range(n_each):
            got = _search(rng, top, want, make)
            if got:
                out.append(got)
    for _ in range(n_random):
        r = rng.random()
        if r < 0.3:
            out.append((rng.getrandbits(fmt.w), rng.getrandbits(fmt.w)))
        elif r < 0.8:
            out.append((_rand_fp(rng, fmt), _rand_fp(rng, fmt)))
        else:
            a = _rand_fp(rng, fmt)
            b = (a & ~(fmt.emax << m)) | (((fmt.exp(a) - rng.randrange(0, m + 8)) % fmt.emax) << m)
            out.append((a, b ^ (rng.getrandbits(1) * s)))
    return out


def _unary_vectors(rng, top, n_random, n_each):
    k, fin, fout, iw, ow, _ = MODULES[top]
    out = []
    if fin is None:                                   # integer to float
        p = fout.m + 1
        out += [0, 1, (1 << iw) - 1, 1 << (iw - 1), (1 << (iw - 1)) - 1, (1 << (iw - 1)) + 1,
                1 << p, (1 << p) + 1, (1 << p) + 3, (1 << p) - 1] + [0] * 12
        for _ in range(n_each):
            bits = rng.randrange(p + 1, iw)
            v = (1 << (bits - 1)) | rng.getrandbits(bits - 1)
            sh = bits - p
            out.append((v >> sh << sh) | (1 << (sh - 1)))            # exact tie
            out.append(((1 << bits) - 1) ^ (rng.getrandbits(sh - 1) if sh > 1 else 0))  # carry
            out.append(v)
        out = [(-x) % (1 << iw) if rng.getrandbits(1) else x for x in out]
        for _ in range(n_random):
            v = rng.getrandbits(rng.randrange(1, iw + 1))
            out.append(v ^ ((1 << iw) - 1) if rng.getrandbits(1) else v)
    elif fout is None:                                # float to integer
        out += _specials(fin)
        for _ in range(n_each):
            e = fin.bias + rng.randrange(-3, ow + 2)
            out.append(_rand_fp(rng, fin, e, e + 1))
            out.append(((fin.bias + ow - 1) << fin.m) | (rng.getrandbits(1) * fin.sign))   # +-2^(w-1)
            out.append(_rand_fp(rng, fin, fin.bias + ow - 2, fin.bias + ow))
        for _ in range(n_random):
            out.append(rng.getrandbits(fin.w) if rng.random() < 0.3 else
                       _rand_fp(rng, fin, fin.bias - 4, fin.bias + ow + 4))
    elif fin is F32:                                  # float to double
        out += _specials(F32)
        out += [rng.getrandbits(23) | (rng.getrandbits(1) << 31) for _ in range(n_each)]
        out += [rng.getrandbits(32) for _ in range(n_random)]
    else:                                             # double to float
        out += _specials(F64) + [0x47EFFFFFE0000000, 0x47EFFFFFF0000000, 0x380FFFFFFFFFFFFF,
                                 0x36A0000000000000, 0x3690000000000000, 0x3690000000000001]
        for _ in range(n_each):
            s = rng.getrandbits(1) << 63
            e = rng.randrange(897, 1151)
            out.append(s | (e << 52) | (rng.getrandbits(23) << 29) | (1 << 28))
            out.append(s | (e << 52) | (0x7FFFFF << 29) | (1 << 28) | rng.getrandbits(28))
            es = rng.randrange(870, 897)
            out.append(s | (es << 52) | rng.getrandbits(52))
            sh = 897 - es
            keep = rng.getrandbits(max(0, 23 - sh + 1))
            tail = rng.choice((0, 1 << (28 + sh - 1)))
            out.append(s | (es << 52) | ((keep << (29 + sh - 1)) & ((1 << 52) - 1)) | tail)
            out.append(s | (896 << 52) | (((1 << 24) - 1 - rng.getrandbits(2)) << 28)
                       | rng.getrandbits(28))
        for _ in range(n_random):
            out.append(rng.getrandbits(64) if rng.random() < 0.3 else
                       (rng.getrandbits(1) << 63) | (rng.randrange(860, 1160) << 52) | rng.getrandbits(52))
    return out


def vectors(top, seed, n_random=1500, n_each=150):
    """Operands for one module: a list of (a, b) for binary modules, of a for unary ones."""
    rng = random.Random(f"{top}:{seed}")
    if MODULES[top][0] == "binary":
        out = _binary_vectors(rng, top, n_random, n_each)
    else:
        out = _unary_vectors(rng, top, n_random, n_each)
    rng.shuffle(out)
    return out
