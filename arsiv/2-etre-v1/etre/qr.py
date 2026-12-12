"""Küçük QR üretici (bayt kipi, hata düzeltme seviyesi M, sürüm 1-10); dış bağımlılık yok. Cüzdan adresi içindir.

ISO/IEC 18004: Reed-Solomon GF(256) (x^8+x^4+x^3+x^2+1), 8 maske denenir ve ceza puanı en düşük olan seçilir.
Çıktı: modül matrisi (1 = koyu) ya da PIL ile PNG.
"""
from __future__ import annotations

import io

# sürüm -> (blok başına EC kod sözcüğü, [(blok sayısı, veri kod sözcüğü), ...])  (seviye M)
_EC_M = {1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]), 4: (18, [(2, 32)]), 5: (24, [(2, 43)]),
         6: (16, [(4, 27)]), 7: (18, [(4, 31)]), 8: (22, [(2, 38), (2, 39)]), 9: (22, [(3, 36), (2, 37)]),
         10: (26, [(4, 43), (1, 44)])}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
          9: [6, 26, 46], 10: [6, 28, 50]}

_EXP = [0] * 512
_LOG = [0] * 256
_v = 1
for _i in range(255):
    _EXP[_i] = _v
    _LOG[_v] = _i
    _v <<= 1
    if _v & 0x100:
        _v ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a: int, b: int) -> int:
    return 0 if not a or not b else _EXP[_LOG[a] + _LOG[b]]


def _gen(n: int) -> list[int]:
    g = [1]
    for i in range(n):
        q = [1, _EXP[i]]
        out = [0] * (len(g) + 1)
        for a, x in enumerate(g):
            for b, y in enumerate(q):
                out[a + b] ^= _mul(x, y)
        g = out
    return g


def _rs(data: list[int], n: int) -> list[int]:
    g = _gen(n)
    msg = list(data) + [0] * n
    for i in range(len(data)):
        c = msg[i]
        if c:
            for j in range(1, len(g)):
                msg[i + j] ^= _mul(g[j], c)
    return msg[len(data):]


def _bch(data: int, shift: int, g: int) -> int:
    d = data << shift
    top = g.bit_length()
    while d.bit_length() >= top:
        d ^= g << (d.bit_length() - top)
    return (data << shift) | d


def _codewords(data: bytes, v: int) -> list[int]:
    ec_n, blocks = _EC_M[v]
    data_n = sum(nb * dc for nb, dc in blocks)
    bits: list[int] = []

    def put(val: int, n: int):
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)
    put(0b0100, 4)
    put(len(data), 16 if v >= 10 else 8)
    for b in data:
        put(b, 8)
    put(0, min(4, data_n * 8 - len(bits)))
    while len(bits) % 8:
        bits.append(0)
    k = 0
    while len(bits) < data_n * 8:
        put((0xEC, 0x11)[k % 2], 8)
        k += 1
    cw = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    blks, pos = [], 0
    for nb, dc in blocks:
        for _ in range(nb):
            blks.append(cw[pos:pos + dc])
            pos += dc
    ecs = [_rs(b, ec_n) for b in blks]
    out = []
    for i in range(max(len(b) for b in blks)):
        out += [b[i] for b in blks if i < len(b)]
    for i in range(ec_n):
        out += [e[i] for e in ecs]
    return out


def _mask(p: int, r: int, c: int) -> bool:
    return ((r + c) % 2 == 0, r % 2 == 0, c % 3 == 0, (r + c) % 3 == 0, (r // 2 + c // 3) % 2 == 0,
            (r * c) % 2 + (r * c) % 3 == 0, ((r * c) % 2 + (r * c) % 3) % 2 == 0,
            ((r * c) % 3 + (r + c) % 2) % 2 == 0)[p]


def _penalty(m: list[list[int]]) -> int:
    n = len(m)
    score = 0
    for lines in (m, [list(col) for col in zip(*m)]):
        for line in lines:
            run, prev = 0, -1
            for x in line + [-1]:
                if x == prev:
                    run += 1
                else:
                    if run >= 5:
                        score += 3 + run - 5
                    run, prev = 1, x
            s = "".join(map(str, line))
            score += 40 * (s.count("10111010000") + s.count("00001011101"))
    for r in range(n - 1):
        for c in range(n - 1):
            if m[r][c] == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]:
                score += 3
    dark = sum(map(sum, m))
    score += 10 * (abs(dark * 100 // (n * n) - 50) // 5)
    return score


def matrix(text: str) -> list[list[int]]:
    """Modül matrisi (sessiz bölge yok). 1 = koyu."""
    data = text.encode("utf-8")
    for v in range(1, 11):
        ec_n, blocks = _EC_M[v]
        if len(data) <= (sum(nb * dc for nb, dc in blocks) * 8 - 4 - (16 if v >= 10 else 8)) // 8:
            break
    else:
        raise ValueError("metin QR için çok uzun")
    n = 17 + 4 * v
    m: list = [[None] * n for _ in range(n)]
    for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):          # bulucu + ayırıcı
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr, cc = r0 + r, c0 + c
                if 0 <= rr < n and 0 <= cc < n:
                    inner = 0 <= r <= 6 and 0 <= c <= 6
                    m[rr][cc] = 1 if inner and (r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4)) else 0
    al = _ALIGN[v]
    for r0 in al:                                               # hizalama (bulucuya çakışanlar atlanır)
        for c0 in al:
            if (r0 <= 8 and c0 <= 8) or (r0 <= 8 and c0 >= n - 9) or (r0 >= n - 9 and c0 <= 8):
                continue
            for r in range(-2, 3):
                for c in range(-2, 3):
                    m[r0 + r][c0 + c] = 1 if max(abs(r), abs(c)) != 1 else 0
    for i in range(8, n - 8):                                   # zamanlama
        if m[6][i] is None:
            m[6][i] = 1 - i % 2
        if m[i][6] is None:
            m[i][6] = 1 - i % 2
    for i in range(9):                                          # biçim bilgisi yerleri (sonra yazılır)
        if m[8][i] is None:
            m[8][i] = 0
        if m[i][8] is None:
            m[i][8] = 0
    for i in range(8):
        m[8][n - 1 - i] = 0
        m[n - 1 - i][8] = 0
    m[n - 8][8] = 1                                             # karanlık modül
    if v >= 7:
        vb = _bch(v, 12, 0x1F25)
        for i in range(18):
            bit = (vb >> i) & 1
            m[i // 3][i % 3 + n - 11] = bit
            m[i % 3 + n - 11][i // 3] = bit
    free = [(r, c) for c in range(n) for r in range(n) if m[r][c] is None]
    cw = _codewords(data, v)
    bits = [(b >> i) & 1 for b in cw for i in range(7, -1, -1)]
    order = []
    col, up = n - 1, True
    while col > 0:
        if col == 6:
            col -= 1
        for r in (range(n - 1, -1, -1) if up else range(n)):
            for c in (col, col - 1):
                if m[r][c] is None:
                    order.append((r, c))
        col -= 2
        up = not up
    assert len(order) == len(free)
    best, best_score = None, None
    for p in range(8):
        mm = [row[:] for row in m]
        for k, (r, c) in enumerate(order):
            bit = bits[k] if k < len(bits) else 0
            mm[r][c] = bit ^ (1 if _mask(p, r, c) else 0)
        fb = _bch(p, 10, 0x537) ^ 0x5412                        # seviye M = 00
        for i in range(15):
            bit = (fb >> i) & 1
            if i < 6:
                mm[i][8] = bit
            elif i < 8:
                mm[i + 1][8] = bit
            else:
                mm[n - 15 + i][8] = bit
            if i < 8:
                mm[8][n - 1 - i] = bit
            elif i < 9:
                mm[8][7] = bit
            else:
                mm[8][14 - i] = bit
        sc = _penalty(mm)
        if best is None or sc < best_score:
            best, best_score = mm, sc
    return best


def png(text: str, scale: int = 6, quiet: int = 4) -> bytes:
    """PNG (siyah modüller, beyaz zemin, 4 modül sessiz bölge)."""
    from PIL import Image
    m = matrix(text)
    n = len(m)
    size = (n + 2 * quiet) * scale
    im = Image.new("L", (size, size), 255)
    px = im.load()
    for r in range(n):
        for c in range(n):
            if m[r][c]:
                for dy in range(scale):
                    for dx in range(scale):
                        px[(c + quiet) * scale + dx, (r + quiet) * scale + dy] = 0
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()
