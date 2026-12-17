"""Reference model and test vectors for the format converters (shared source; a task gets a copy).

double_to_float: binary64 -> binary32, round to nearest with ties to even, binary32 subnormals
kept, overflow to signed infinity, any NaN accepted for a NaN input.
int_to_float: signed 32-bit integer -> binary32, round to nearest with ties to even.
The reference is the host's own conversion (struct), checked in dev against exact integer
rounding (see _d2f_exact).
"""
import random
import struct

F32_INF = 0x7F800000


def d2f(a):
    x = struct.unpack("<d", struct.pack("<Q", a))[0]
    try:
        return struct.unpack("<I", struct.pack("<f", x))[0]
    except OverflowError:        # finite double that rounds past the largest binary32
        return F32_INF | ((a >> 63) << 31)


def i2f(a):
    v = a - (1 << 32) if a >> 31 else a
    return struct.unpack("<I", struct.pack("<f", float(v)))[0]


def _d2f_exact(a):
    """Independent integer implementation of d2f, for checking the reference in dev."""
    s, e, f = a >> 63, (a >> 52) & 0x7FF, a & ((1 << 52) - 1)
    if e == 0x7FF:
        return (s << 31) | F32_INF | (0x400000 if f else 0)
    if e == 0:
        m, e2 = f, -1074                  # value = m * 2^e2
    else:
        m, e2 = f | (1 << 52), e - 1075
    if m == 0:
        return s << 31
    # binary32 grid at this magnitude: spacing 2^q, q >= -149
    top = m.bit_length() - 1 + e2         # floor(log2(value))
    q = max(top - 23, -149)
    sh = q - e2
    if sh <= 0:
        n = m << -sh
    else:
        n, rem = m >> sh, m & ((1 << sh) - 1)
        half = 1 << (sh - 1)
        if rem > half or (rem == half and n & 1):
            n += 1
    if n >= 1 << 24:
        n >>= 1
        q += 1
    if n < 1 << 23:                       # subnormal (or rounded up to FLT_MIN: n == 2^23)
        return (s << 31) | n
    ef = q + 23 + 127
    if ef >= 255:
        return (s << 31) | F32_INF
    return (s << 31) | (ef << 23) | (n - (1 << 23))


def is_nan32(z):
    return (z & F32_INF) == F32_INF and (z & 0x7FFFFF) != 0


def f2d(a):
    x = struct.unpack("<f", struct.pack("<I", a))[0]
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def l2d(a):
    v = a - (1 << 64) if a >> 63 else a
    return struct.unpack("<Q", struct.pack("<d", float(v)))[0]


def is_nan64(z):
    return (z >> 52) & 0x7FF == 0x7FF and z & ((1 << 52) - 1) != 0


REF = {"double_to_float": d2f, "int_to_float": i2f, "float_to_double": f2d, "long_to_double": l2d}
NAN = {"double_to_float": is_nan32, "int_to_float": is_nan32, "float_to_double": is_nan64,
       "long_to_double": is_nan64}


def matches(top, a, z):
    want = REF[top](a)
    if NAN[top](want):
        return NAN[top](z)
    return z == want


def kind(top, a):
    if top in ("float_to_double", "long_to_double"):
        return "any"
    if top == "int_to_float":
        v = a - (1 << 32) if a >> 31 else a
        m = abs(v)
        if m < (1 << 24):
            return "exact_small"
        lost = m & ((1 << (m.bit_length() - 24)) - 1)
        half = 1 << (m.bit_length() - 25)
        if lost == 0:
            return "exact_large"
        if lost == half:
            return "tie"
        z = i2f(a)
        if ((z >> 23) & 0xFF) != m.bit_length() - 1 + 127:
            return "round_carry"
        return "rounded"
    e, f = (a >> 52) & 0x7FF, a & ((1 << 52) - 1)
    if e == 0x7FF:
        return "special"
    z = d2f(a)
    ze = (z >> 23) & 0xFF
    if e == 0 or e < 897 - 25:
        return "underflow"
    if ze == 0xFF:
        return "overflow"
    if e < 897:
        return "to_min_normal" if ze == 1 else "subnormal_result"
    if ze != e - 896:
        return "round_carry"
    low = f & ((1 << 29) - 1)
    if low == 0:
        return "exact"
    if low == 1 << 28:
        return "tie"
    return "rounded"


def _d2f_vectors(rng, n_random, n_each):
    out = []
    specials = [0, 1 << 63, 0x7FF0000000000000, 0xFFF0000000000000, 0x7FF8000000000000,
                0x7FF0000000000001, 0x3FF0000000000000, 0x47EFFFFFE0000000, 0x47EFFFFFF0000000,
                0x47F0000000000000, 0x3810000000000000, 0x380FFFFFFFFFFFFF, 0x36A0000000000000,
                0x3690000000000000, 0x3690000000000001, 0x000FFFFFFFFFFFFF]
    out += specials + [x ^ (1 << 63) for x in specials]
    for _ in range(n_each):
        s = rng.getrandbits(1) << 63
        e = rng.randrange(897, 1151)
        hi = rng.getrandbits(23)
        out.append(s | (e << 52) | (hi << 29) | (1 << 28))                     # exact tie
        out.append(s | (e << 52) | (0x7FFFFF << 29) | (1 << 28) | rng.getrandbits(28))  # carry
        es = rng.randrange(870, 897)
        out.append(s | (es << 52) | rng.getrandbits(52))                       # subnormal result
        sh = 897 - es                     # bits of the significand that fall below the grid
        keep = rng.getrandbits(max(0, 23 - sh + 1))
        tail = rng.choice((0, 1 << (28 + sh - 1)))   # an exact subnormal tie, or exact grid
        out.append(s | (es << 52) | ((keep << (29 + sh - 1)) & ((1 << 52) - 1)) | tail)
        out.append(s | (896 << 52) | (((1 << 24) - 1 - rng.getrandbits(2)) << 28)
                   | rng.getrandbits(28))                                      # near FLT_MIN
    for _ in range(n_random):
        r = rng.random()
        if r < 0.3:
            out.append(rng.getrandbits(64))
        else:
            out.append((rng.getrandbits(1) << 63) | (rng.randrange(860, 1160) << 52)
                       | rng.getrandbits(52))
    return out


def _i2f_vectors(rng, n_random, n_each):
    out = [0, 1, 0xFFFFFFFF, 0x80000000, 0x7FFFFFFF, 0x80000001, 0x01000000, 0x01000001,
           0x01000003, 0x00FFFFFF, 0x155635CA, 0xFFFFFF80, 0x7FFFFFC0, 0x7FFFFF80]
    for _ in range(n_each):
        b = rng.randrange(25, 32)          # significant bits beyond the 24 kept
        m = (1 << (b - 1)) | rng.getrandbits(b - 1)
        sh = b - 24
        m = (m >> sh << sh) | (1 << (sh - 1))                                  # exact tie
        out.append(m)
        m2 = ((1 << b) - 1) ^ rng.getrandbits(sh - 1) if sh > 1 else (1 << b) - 1  # carry
        out.append(m2)
        out.append(rng.getrandbits(b - 1) | (1 << (b - 1)))
    out = [(-x) & 0xFFFFFFFF if rng.getrandbits(1) and x < (1 << 31) else x & 0xFFFFFFFF
           for x in out]
    for _ in range(n_random):
        r = rng.random()
        if r < 0.5:
            out.append(rng.getrandbits(32))
        else:
            out.append(rng.getrandbits(rng.randrange(1, 33)) ^ (0xFFFFFFFF if rng.getrandbits(1) else 0))
    return out


def vectors(top, seed, n_random=3000, n_each=300):
    rng = random.Random(f"{top}:{seed}")
    if top == "float_to_double":
        out = [rng.getrandbits(32) for _ in range(n_random)] + [rng.getrandbits(23) | (rng.getrandbits(1) << 31) for _ in range(n_each)]
    elif top == "long_to_double":
        out = [rng.getrandbits(rng.randrange(1, 65)) ^ ((1 << 64) - 1 if rng.getrandbits(1) else 0) for _ in range(n_random)]
        out += [0, 1, 1 << 63, (1 << 64) - 1, (1 << 63) - 1]
    else:
        gen = _d2f_vectors if top == "double_to_float" else _i2f_vectors
        out = gen(rng, n_random, n_each)
    rng.shuffle(out)
    return out
