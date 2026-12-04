# Tiny checkers engine: negamax alpha-beta with PVS, transposition table,
# killer moves and history ordering, capture quiescence, incremental eval.
# Deterministic: fixed node budgets per move, never a clock.
import json, os, sys, urllib.request

R = [i // 4 for i in range(32)]
C = [(i % 4) * 2 + (i // 4 & 1) for i in range(32)]
S = []
J = []
for i in range(32):
    s = []
    j = []
    for dr, dc in ((1, -1), (1, 1), (-1, -1), (-1, 1)):
        n = m = -1
        if 0 <= R[i] + dr < 8 and 0 <= C[i] + dc < 8:
            n = (R[i] + dr) * 4 + (C[i] + dc) // 2
        if 0 <= R[i] + 2 * dr < 8 and 0 <= C[i] + 2 * dc < 8:
            m = (R[i] + 2 * dr) * 4 + (C[i] + 2 * dc) // 2
        s.append(n)
        j.append((n, m) if m >= 0 else (-1, -1))
    S.append(s)
    J.append(j)
ADV = [0, 0, 2, 4, 7, 11, 16, 0]
PM = []
PK = []
for i in range(32):
    r, f = R[i], C[i]
    v = ADV[r]
    if 2 <= r <= 5 and 2 <= f <= 5:
        v += 3
    if f == 0 or f == 7:
        v -= 1
    if r == 0:
        v += 8 if f in (2, 6) else 4 if f == 4 else 0
    PM.append(v)
    PK.append(3 * (min(f, 7 - f) + min(r, 7 - r)) - 6)
MP = [-150, -100, 0, 100, 150]
PS = []
for i in range(32):
    PS.append([-PK[31 - i], -PM[31 - i], 0, PM[i], PK[i]])
INF = 10 ** 9
BUD = [6500]
N = [0]
TT = {}
import random
_rnd = random.Random(20261201)
Z = [[_rnd.getrandbits(64) for _ in range(5)] for _ in range(32)]
SIDEK = _rnd.getrandbits(64)
TOT = [0]
KIL = {}
HIST = {}


def dirs(p):
    if p == 2 or p == -2:
        return (0, 1, 2, 3)
    return (0, 1) if p > 0 else (2, 3)


def caps(b, i, path, out):
    p = b[i]
    col = 1 if p > 0 else -1
    ext = 0
    for d in dirs(p):
        mid, land = J[i][d]
        if mid >= 0:
            v = b[mid]
            if v * col < 0 and not b[land]:
                ext = 1
                b[land] = p
                b[i] = 0
                b[mid] = 0
                if (p == 1 and R[land] == 7) or (p == -1 and R[land] == 0):
                    out.append(path + [land])
                else:
                    caps(b, land, path + [land], out)
                b[i] = p
                b[mid] = v
                b[land] = 0
    if not ext and len(path) > 1:
        out.append(path)


def moves(b, col):
    out = []
    for i, p in enumerate(b):
        if p * col > 0:
            caps(b, i, [i], out)
    if out:
        return out
    for i, p in enumerate(b):
        if p * col > 0:
            for d in dirs(p):
                t = S[i][d]
                if t >= 0 and not b[t]:
                    out.append([i, t])
    return out


def apply(b, m, h):
    nb = b[:]
    p = nb[m[0]]
    nb[m[0]] = 0
    h ^= Z[m[0]][p + 2] ^ SIDEK
    dmat = 0
    dpos = -PS[m[0]][p + 2]
    dpc = 0
    cur = m[0]
    for nxt in m[1:]:
        if abs(R[nxt] - R[cur]) == 2:
            mr = (R[nxt] + R[cur]) // 2
            mc = (C[nxt] + C[cur]) // 2
            mi = mr * 4 + mc // 2
            v = nb[mi]
            h ^= Z[mi][v + 2]
            dmat -= MP[v + 2]
            dpos -= PS[mi][v + 2]
            dpc -= 1
            nb[mi] = 0
        cur = nxt
    q = p
    if p == 1 and R[m[-1]] == 7:
        q = 2
    elif p == -1 and R[m[-1]] == 0:
        q = -2
    nb[m[-1]] = q
    h ^= Z[m[-1]][q + 2]
    dmat += MP[q + 2] - MP[p + 2]
    dpos += PS[m[-1]][q + 2]
    return nb, h, dmat, dpos, dpc


def parts(b):
    mat = 0
    pos = 0
    pc = 0
    for i, p in enumerate(b):
        if p:
            mat += MP[p + 2]
            pos += PS[i][p + 2]
            pc += 1
    return mat, pos, pc


def tot(mat, pos, pc):
    t = mat * (24 - pc)
    return mat + pos + (t // 96 if t >= 0 else -((-t) // 96))


def iscap(m):
    return abs(R[m[1]] - R[m[0]]) == 2


class Out(Exception):
    pass


def search(b, col, d, al, be, h, mat, pos, pc, ply):
    N[0] += 1
    if N[0] > BUD[0]:
        raise Out
    ms = moves(b, col)
    if not ms:
        return -100000 - d
    cap = iscap(ms[0])
    if d <= 0 and not cap:
        return col * tot(mat, pos, pc)
    key = None
    tt = None
    if d > 0:
        key = (h, d)
        hit = TT.get(key)
        if hit is not None:
            v, fl, tt = hit
            if fl == 0:
                return v
            if fl == 1:
                al = max(al, v)
            else:
                be = min(be, v)
            if al >= be:
                return v
    if cap:
        ms.sort(key=len, reverse=True)
    else:
        kk = KIL.get(ply, ())
        def hk(m):
            return HIST.get((col, m[0], m[-1]), 0)
        ms.sort(key=hk, reverse=True)
        for k in reversed(kk):
            if k in ms:
                ms.remove(k)
                ms.insert(0, k)
    if tt is not None and tt in ms:
        ms.remove(tt)
        ms.insert(0, tt)
    best = -INF
    bm = ms[0]
    a0 = al
    first = 1
    for m in ms:
        nb, nh, dm, dp, dc = apply(b, m, h)
        nd = d - 1 if d > 0 else 0
        if first or d <= 1:
            v = -search(nb, -col, nd, -be, -al, nh, mat + dm, pos + dp, pc + dc, ply + 1)
        else:
            v = -search(nb, -col, nd, -al - 1, -al, nh, mat + dm, pos + dp, pc + dc, ply + 1)
            if al < v < be:
                v = -search(nb, -col, nd, -be, -al, nh, mat + dm, pos + dp, pc + dc, ply + 1)
        first = 0
        if v > best:
            best = v
            bm = m
        if v > al:
            al = v
        if al >= be:
            if not cap:
                kk = KIL.setdefault(ply, [])
                if m not in kk:
                    kk.insert(0, m)
                    del kk[2:]
                key3 = (col, m[0], m[-1])
                HIST[key3] = HIST.get(key3, 0) + d * d
            break
    if key is not None:
        fl = 2 if best <= a0 else 1 if best >= be else 0
        TT[key] = (best, fl, bm)
    return best


def choose(b, col):
    ms = moves(b, col)
    if len(ms) <= 1:
        return ms[0]
    pc = sum(1 for x in b if x)
    BUD[0] = 6500 if pc <= 6 else 5500 if pc <= 12 else 5000
    if TOT[0] > 8000000:
        BUD[0] = 2000
    N[0] = 0
    KIL.clear()
    HIST.clear()
    if len(TT) > 200000:
        TT.clear()
    h = 0
    for i, p in enumerate(b):
        if p:
            h ^= Z[i][p + 2]
    if col < 0:
        h ^= SIDEK
    mat, pos, pc0 = parts(b)
    best = ms[0]
    d = 1
    while d <= 20:
        try:
            cur = None
            bv = -INF
            al = -INF
            if best in ms:
                ms.remove(best)
                ms.insert(0, best)
            for m in ms:
                nb, nh, dm, dp, dc = apply(b, m, h)
                v = -search(nb, -col, d - 1, -INF, -al, nh, mat + dm, pos + dp, pc0 + dc, 1)
                if v > bv:
                    bv = v
                    cur = m
                if v > al:
                    al = v
            best = cur
        except Out:
            break
        d += 1
    TOT[0] += N[0]
    return best


def nm(i):
    return chr(97 + C[i]) + str(R[i] + 1)


def main():
    url = os.environ["MAKEFUN_ENV_URL"]

    def post(path, body):
        req = urllib.request.Request(url + path, data=json.dumps(body).encode(),
                                     headers={"content-type": "application/json"})
        with urllib.request.urlopen(req) as res:
            return json.load(res)

    while True:
        g = post("/game", {})
        if g["status"] == "done":
            break
        while g["status"] == "your_move":
            pos = g["position"].split()
            b = [{"b": 1, "B": 2, "w": -1, "W": -2, ".": 0}[ch] for ch in pos[0]]
            col = 1 if pos[1] == "b" else -1
            mv = "".join(nm(x) for x in choose(b, col))
            if mv not in g["legal_moves"]:
                mv = g["legal_moves"][0]
            g = post("/move", {"game": g["game"], "move": mv})


if __name__ == "__main__":
    main()
