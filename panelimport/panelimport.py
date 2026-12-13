import math
import os
import re
import unicodedata
from types import SimpleNamespace

import numpy  as np
import pandas as pd

from .errors  import PanelImportError
from .periods import (MISS, utrim, strtoreal, freq_code, fname, fadj, perv, days,
                      ndist, hdr2, mode, down, mk, tdisplay, tlabel, tdate)
from .readers import (kind, detect_encoding, detect_delimiter, read_delimited,
                      delimiter_chars, Workbook, read_dta)

# panelimport() is the Python port of Stata's xtimportu 2.0.2: the file is
# read as a grid of strings; the header with the time periods (or the time
# column of a long table), the identifiers, the data rows and the values
# are found in it, and the panel of units, a time variable and one or more
# value variables is built. The functions follow the Mata functions
# _xu_*() of xtimportu.ado one by one.

_CODES = (".", "n/a", "na", "n.a.", "nan", "null", "none", "-", "--", "---",
          "–", "—", "..", "...", "x", ":", "#n/a", "#value!",
          "#div/0!", "#ref!", "#num!", "nd")
_RES   = ("_all", "_b", "byte", "_coef", "_cons", "double", "float", "if",
          "in", "int", "long", "_n", "_N", "_pi", "_pred", "_rc", "_skip",
          "strl", "using", "with")
_AGG   = ("mean", "sum", "first", "last", "min", "max")


def _err(msg, code):
    return PanelImportError(msg, code)


# names, columns and groups -------------------------------------------------
def _isL(ch):
    return unicodedata.category(ch)[0] == "L"


def _isN(ch):
    return unicodedata.category(ch)[0] == "N"


def _isname(n: str) -> bool:
    # Stata's st_isname(): a letter or underscore followed by letters,
    # digits and underscores, at most 32 characters
    return 0 < len(n) <= 32 and (_isL(n[0]) or n[0] == "_") and              \
           all(_isL(c) or _isN(c) or c == "_" for c in n)


def _name(s: str, fb: str) -> str:
    """``_xu_name()``: a variable name from a header (lower case, letters,
    digits and underscores, leading digits dropped before a letter)."""
    n = "".join(c for c in s.lower() if c == "_" or _isL(c) or _isN(c))
    i = 0
    while i < len(n) and (n[i] == "_" or _isN(n[i])):
        i += 1
    if 0 < i < len(n) and _isL(n[i]):
        n = n[i:]
    n = n[:32]
    if n == "" or not _isname(n) or n in _RES or re.match(r"^str\d+$", n):
        return fb
    return n


def _dedup(n0: list, taken: list) -> list:
    """``_xu_dedup()``: unique names (name_2, name_3, ...)."""
    n, u = list(n0), list(taken)
    for i in range(len(n)):
        b, k = n[i], 1
        while n[i] in u:
            k += 1
            n[i] = b[:32 - len(str(k)) - 1] + "_" + str(k)
        u.append(n[i])
    return n


def _letter(c: int) -> str:
    """``_xu_letter()``: the Excel letters of a column (1 a, 27 aa)."""
    s = ""
    while c > 0:
        s = chr(97 + (c - 1) % 26) + s
        c = (c - 1) // 26
    return s


def _cols(tok: list, nm, hd, lt, cn, opt: str) -> list:
    """``_xu_cols()``: the positions of the columns named in an option (the
    name, the original header, the Excel letter or v1, v2, ...)."""
    r = []
    for t in tok:
        k = None
        for j in range(len(nm)):
            if t == nm[j].lower() or t == lt[j].lower() or                   \
               t == _name(hd[j], "") or t == f"v{cn[j]}" or                    \
               (re.match(r"^v\d+$", lt[j]) and t == _letter(cn[j])):
                k = j
                break
        if k is None and _name(t, "") != "":
            # a header given with its blanks, e.g. "Country Name"
            for j in range(len(nm)):
                if _name(t, "") == _name(hd[j], ""):
                    k = j
                    break
        if k is None:
            raise _err(f"{opt}: column {t} not found", 111)
        r.append(k)
    return r


def _key(row, cols) -> str:
    return "".join("\x1f" + row[j] for j in cols)


def _group(k: list):
    """``_xu_group()``: group numbers (0-based) in the sorted order of the
    keys and their number."""
    lev = {v: i for i, v in enumerate(sorted(set(k)))}
    return [lev[v] for v in k], len(lev)


def _prefix(S, kv, x) -> int:
    """``_xu_prefix()``: the shortest prefix of the columns kv that, with
    x, identifies the rows."""
    for k in range(1, len(kv) + 1):
        if len({_key(S[i], kv[:k]) + "\x1f" + x[i]
                for i in range(len(S))}) == len(S):
            return k
    return len(kv)


def _varies(S, j) -> bool:
    return len({row[j] for row in S}) > 1


def _strofreal(x) -> str:
    # Stata's strofreal() with the default format %9.0g for integers
    if x is None:
        return "."
    return str(int(x)) if x == int(x) else repr(x)


def _f12(x) -> str:
    return "." if x is None else f"{x:.0f}"


# Eurostat TSV and decimal commas -------------------------------------------
def _ncomma(s: str) -> int:
    return s.count(",")


def _split(s: str, k: int) -> list:
    p = [""] * (k + 1)
    for j in range(k):
        i = s.find(",")
        p[j] = s[:i].strip(" ") if i >= 0 else ""
        s = s[i + 1:] if i >= 0 else s
    p[k] = s.strip(" ")
    return p


def _esplit(G, vn, cc, say):
    """``_xu_esplit()``: a first column "a,b,c\\time" (Eurostat TSV) is
    split into the identifiers."""
    rx = re.compile(r"^[^\\,]+(,[^\\,]+)+\\[^\\]*$")
    R, C = len(G), len(G[0])
    for c in range(min(C, 3)):
        h = None
        for r in range(min(R, 100)):
            if rx.search(G[r][c]):
                h = r
                break
        if h is None:
            continue
        k = _ncomma(G[h][c])
        n = ok = 0
        for r in range(h + 1, R):
            if G[r][c] == "":
                continue
            n += 1
            ok += _ncomma(G[r][c]) == k
        if not n or ok < 0.9 * n:
            continue
        H = []
        for r in range(R):
            if r == h:
                H.append(_split(G[r][c][:G[r][c].find("\\")], k))
            elif r > h and _ncomma(G[r][c]) == k:
                H.append(_split(G[r][c], k))
            else:
                H.append([G[r][c]] + [""] * k)
        G  = [G[r][:c] + H[r] + G[r][c + 1:] for r in range(R)]
        vn = vn[:c] + [vn[c]] + [f"{vn[c]}_{i}" for i in range(2, k + 2)]    \
             + vn[c + 1:]
        cc = cc[:c] + [cc[c]] * (k + 1) + cc[c + 1:]
        say(f"note: the identifiers joined in column {c + 1} are split at "
            "the commas")
        return G, vn, cc
    return G, vn, cc


_DC_SEL = re.compile(r"^[(+-]?\d*[.,]\d")
_DC_DOT = re.compile(r"^[(+-]?(\d*\.(\d{1,2}|\d{4,})|0\.\d+|"
                     r"\d{1,3}(,\d{3})+\.\d+)\)?$")
_DC_DC  = re.compile(r"^[(+-]?(\d*,(\d{1,2}|\d{4,})|0,\d+|"
                     r"\d{1,3}(\.\d{3})+,\d+)\)?$")
_DC_TH  = re.compile(r"^[(+-]?\d{1,3}(,\d{3})+\)?$")


def _dcscan(G, dpcomma: bool, dlm: str) -> bool:
    """``_xu_dcscan()``: commas are decimal separators if no cell has a
    decimal point and some cell can only be read so (1,5; 0,123;
    1.234,5), or in a file delimited by semicolons or pipes (15,278)."""
    if dpcomma or not G:
        return False
    cells = {c for row in G for c in row}
    s = [re.sub(r"[\s  '%]", "", utrim(c)) for c in cells]
    s = [c for c in s if _DC_SEL.search(c)]
    if not s:
        return False
    dot = any(_DC_DOT.search(c) for c in s)
    dc  = any(_DC_DC.search(c) for c in s)
    if not dc and dlm in (";", "|"):
        dc = any(_DC_TH.search(c) for c in s)
    return dc and not dot


class _Num:
    """``_xu_num()``: the values of cells (missing-value codes, flags,
    thousands separators, decimal commas, parentheses, percent signs)."""

    def __init__(self, o, dc: bool):
        self.codes = set(_CODES) | set(o.missing)
        self.ign   = o.ignore or ""
        self.dp    = o.dpcomma
        self.dc    = dc
        self.pct   = o.percent
        self.cache = {}

    def __call__(self, s0: str):
        r = self.cache.get(s0)
        if r is None:
            r = self.cache[s0] = self._one(s0)
        return r

    def _one(self, s0: str):
        s = utrim(s0)
        # flags after the value (12.3 p, : c) and footnote marks (12.3*)
        s = re.sub(r"^(\S+)\s+[A-Za-z]{1,3}$", r"\1", s)
        s = re.sub(r"\*+$", "", s)
        if s.lower() in self.codes:
            return (None, True)
        s = s.replace("−", "-")
        for ch in self.ign:
            s = s.replace(ch, "")
        s = re.sub(r"[\s  ']", "", s)
        s = re.sub(r"^\((.+)\)$", r"-\1", s)
        s = re.sub(r"%$", "", s)
        if self.dp:
            s = s.replace(".", "").replace(",", ".")
        elif self.dc:
            if re.search(r"^[+-]?\d{1,3}(\.\d{3})+(,\d*)?$", s):
                s = s.replace(".", "")
            s = s.replace(",", ".")
        elif re.search(r"^[+-]?\d{1,3}(,\d{3})+(\.\d*)?$", s):
            s = s.replace(",", "")
        x = strtoreal(s)
        if x is not None and self.pct:
            x = x / 100
        return (x, False)


def _regex_keep(rx, S, kv) -> list:
    return [any(rx.search(row[j]) for j in kv) for row in S]


def _encode(S, j, o):
    """``_xu_regex1()``: the cells of column j matched by the alternatives
    of ``regex`` are replaced by the names of ``encode``, in order."""
    alt = [a for a in o.regex.split("|") if a != ""]
    enc = [e.strip(" ") for e in o.encode.split("|") if e != ""]
    for i in range(min(len(alt), len(enc))):
        rx = _compile(alt[i])
        for row in S:
            if rx.search(row[j]):
                row[j] = enc[i]


def _compile(p: str):
    try:
        return re.compile(p)
    except re.error as e:
        raise _err(f"regex(): {e}", 198) from None


def _fixed(x: list, g: list) -> bool:
    """``_xu_fixed()``: whole numbers, constant within each group."""
    if not any(v is not None for v in x):
        return False
    f = {}
    for v, gi in zip(x, g):
        if v is None:
            continue
        if v != math.floor(v):
            return False
        if gi not in f:
            f[gi] = v
        elif f[gi] != v:
            return False
    return True


def _agg(x: list, u: list, ng: int, a: str) -> list:
    """``_xu_agg()``: repeated rows of a unit and period combined."""
    A, Nn = [None] * ng, [0] * ng
    for v, g in zip(x, u):
        if v is None:
            continue
        if a == "first":
            if not Nn[g]:
                A[g] = v
        elif a == "last":
            A[g] = v
        elif a == "min":
            A[g] = min(A[g], v) if Nn[g] else v
        elif a == "max":
            A[g] = max(A[g], v) if Nn[g] else v
        else:
            A[g] = A[g] + v if Nn[g] else v
        Nn[g] += 1
    if a == "mean":
        A = [A[g] / Nn[g] if Nn[g] else None for g in range(ng)]
    return A


# output columns --------------------------------------------------------------
def _addstr(name, s, lab, auto):
    """``_xu_addstr()``: an identifier, numeric if all its values are
    numbers without leading zeros, else a string."""
    t = [v for v in s if v != ""]
    if auto and t:
        if all(strtoreal(v) is not None for v in t) and                       \
           not any(re.match(r"^0\d", v) for v in t):
            return SimpleNamespace(name=name, kind="num", label=lab[:80],
                                   values=[strtoreal(v) if v != "" else None
                                           for v in s])
    return SimpleNamespace(name=name, kind="str", label=lab[:80],
                           values=list(s))


def _addnum(name, x, lab, o):
    return SimpleNamespace(name=name, kind="float" if o.float else "value",
                           label=lab[:80], values=list(x))


def _label(S, i, o, nm, hd, lt, cn) -> str:
    """``_xu_label()``: the label of a series from the columns of
    ``labels``."""
    if not o.labels:
        return ""
    k = _cols(o.labels, nm, hd, lt, cn, "labels()")
    return "; ".join(S[i][j] for j in k if S[i][j] != "")


# main ------------------------------------------------------------------------
def _main(G0, vn0, hdr, o, say):
    """``_xu_main()``: the panel from a grid of strings."""
    mask = o.tformat or ""
    F    = freq_code(o.tfrequency)
    gen  = o.generate or ""
    tos  = o.tostring
    ncol = max([len(vn0)] + [len(r) for r in G0])
    vn   = list(vn0) + [f"v{j + 1}" for j in range(len(vn0), ncol)]
    G    = [[utrim(x) for x in list(r) + [""] * (ncol - len(r))] for r in G0]
    if hdr:
        G = [[utrim(x) for x in vn]] + G
    rr = [i for i, r in enumerate(G) if any(x != "" for x in r)]
    if not rr:
        raise _err("no data found", 2000)
    cx = [j for j in range(ncol) if any(G[i][j] != "" for i in rr)]
    G  = [[G[i][j] for j in cx] for i in rr]
    vn = [vn[j] for j in cx]
    cc = [j + 1 for j in cx]
    G, vn, cc = _esplit(G, vn, cc, say)
    num = _Num(o, _dcscan(G, o.dpcomma, o.dlm))
    o.dc = num.dc
    R, C = len(G), len(G[0])
    # wide: a header row (or two) with periods; long: a column of periods
    best, h, two, Ph = 0, None, False, [MISS] * C
    if not o.timevar:
        for r in range(min(R, 100)):
            P   = perv(G[r], mask, F)
            cnt = ndist(P)
            if cnt > best:
                best, h, two, Ph = cnt, r, False, P
            if r < R - 1 and mask == "":
                P2  = hdr2(G[r], G[r + 1], mask)
                cnt = ndist([p for p in P2 if p[1] is None or p[1] > 1])
                if cnt >= 2 and ndist(P2) > best:
                    best, h, two, Ph = ndist(P2), r, True, P2
    lc, tcol = 0, None
    nl = min(R, 500)
    named = None
    if o.timevar:
        if o.series:
            raise _err("series() requires a wide table", 198)
        hd = [""] * C
        tvn = _name(" ".join(o.timevar), "-")
        # Last matching heading before the first observation, across columns.
        for r, row in enumerate(G):
            if sum(cell != "" for cell in row) < 2:
                continue
            if any(p[1] is not None for p in perv(row, mask, 365)):
                break
            for j, cell in enumerate(row):
                if _name(cell, "") == tvn:
                    named = r
                    hd = [""] * C
                    hd[j] = cell
                    break
        kv = _cols(o.timevar, vn, hd, vn, cc, "timevar()")
        if len(kv) != 1:
            raise _err("timevar(): one column required", 198)
        tcol = kv[0]
        if not hd[tcol]:
            named = None
    else:
        for j in range(C):
            col = [G[r][j] for r in range(nl)]
            P   = perv(col, mask, F)
            k   = sum(1 for p in P if p[1] is not None)
            if k >= 2 and k >= sum(1 for x in col if x != "") / 2:
                cnt = ndist(P)
                if cnt > lc:
                    lc, tcol = cnt, j
    wide = not o.timevar and best >= 2 and best >= lc
    if not wide and tcol is None:
        raise _err("no time periods found in the header or in a column", 459)
    if wide:
        return _wide(G, vn, cc, rr, hdr, h, two, Ph, F, num, o, say, gen, tos)
    return _long(G, vn, cc, rr, hdr, tcol, named, F, mask, num, o, say, gen, tos)


def _wide(G, vn, cc, rr, hdr, h, two, Ph, F, num, o, say, gen, tos):
    R, C = len(G), len(G[0])
    d0 = h + 1 + two
    if d0 > R - 1:
        raise _err("no data rows below the header", 2000)
    Dr = list(range(d0, R))
    Ph = list(Ph)
    # positional periods: years repeated (or merged) and tfrequency()
    if F is not None and 1 < F < 52 and not any(p[1] == F for p in Ph):
        k = None
        for c in range(C):
            if Ph[c][1] == 1:
                k = c
            elif k is not None and G[h][c] == "":
                if any(num(G[r][c])[0] is not None for r in Dr):
                    Ph[c] = (Ph[k][0], 1)
            elif G[h][c] != "":
                k = None
        pc = [c for c in range(C) if Ph[c][1] == 1]
        if len(pc) > len({Ph[c][0] for c in pc}):
            tt, i = [Ph[c][0] for c in pc], 1
            for j in range(len(pc)):
                if j > 0:
                    i = i + 1 if (tt[j] == tt[j - 1] and
                                  pc[j] == pc[j - 1] + 1) else 1
                if i > F:
                    raise _err(f"more than {F} columns for {tt[j]}; use "
                               "preformat() to drop totals", 198)
                Ph[pc[j]] = (mk(tt[j], F, i), F)
    pc = [c for c in range(C) if Ph[c][1] is not None]
    if F is None:
        F = mode([Ph[c][1] for c in pc])
    sel = [c for c in pc if Ph[c][1] == F]
    if not sel:
        raise _err(f"no {fadj(F)} periods in the header", 459)
    if len(sel) < len(pc):
        say(f"note: {len(pc) - len(sel)} column(s) of other frequencies "
            "(e.g. totals) left out")
    # one column per period, in time order
    ordc, seen = [], set()
    for c in sel:
        if Ph[c][0] not in seen:
            ordc.append(c)
            seen.add(Ph[c][0])
    if len(ordc) < len(sel):
        say(f"note: {len(sel) - len(ordc)} column(s) with a repeated period "
            "left out")
    sel = sorted(ordc, key=lambda c: (Ph[c][0] is None, Ph[c][0] or 0))
    tt  = [Ph[c][0] for c in sel]
    nT  = len(sel)
    # data rows: values (or missing codes) under the periods
    keep_r, X, M = [], [], []
    for r in Dr:
        xm = [num(G[r][c]) for c in sel]
        ok = any(x is not None or m for x, m in xm)
        ok = ok and sum(G[r][c] == G[h][c] for c in sel) < nT / 2
        if two:
            ok = ok and sum(G[r][c] == G[h + 1][c] for c in sel) < nT / 2
        if ok:
            keep_r.append(r)
            X.append([x for x, _ in xm])
            M.append([m for _, m in xm])
    Dr = keep_r
    if not Dr:
        raise _err("no data rows below the header", 2000)
    Xs = [[G[r][c] for c in sel] for r in Dr]
    nonnum = 0
    if not tos:
        nonnum = sum(1 for xr, mr, sr in zip(X, M, Xs)
                     for x, m, s in zip(xr, mr, sr)
                     if x is None and s != "" and not m)
    # identifiers
    ic = [c for c in range(C)
          if Ph[c][1] is None and any(G[r][c] != "" for r in Dr)]
    hd, nm = [], []
    for c in ic:
        v = G[h][c]
        if v == "" and two:
            v = G[h + 1][c]
        r = h - 1
        while r >= max(0, h - 3) and v == "":
            v = G[r][c]
            r -= 1
        hd.append(v)
        nm.append(_name(v, f"v{cc[c]}"))
    nm = _dedup(nm, [])
    lt = [vn[c] for c in ic]
    cn = [cc[c] for c in ic]
    S  = [[G[r][c] for c in ic] for r in Dr]
    # series(), panelvar(), keep()
    sc = None
    if o.series:
        kv = _cols(o.series, nm, hd, lt, cn, "series()")
        if len(kv) != 1:
            raise _err("series(): one column required", 198)
        sc = kv[0]
    if o.panel:
        pcol = [j for j in _cols(o.panel, nm, hd, lt, cn, "panelvar()")
                if j != sc]
    else:
        pcol = [j for j in range(len(ic)) if j != sc]
    # regex() and encode(): panel (and series) columns, or all identifiers
    if o.regex:
        kv = (pcol + ([sc] if sc is not None else [])) if o.panel else      \
             list(range(len(ic)))
        keep = _regex_keep(_compile(o.regex), S, kv)
        if o.encode:
            for j in kv:
                _encode(S, j, o)
        Dr = [v for v, k in zip(Dr, keep) if k]
        X  = [v for v, k in zip(X, keep) if k]
        Xs = [v for v, k in zip(Xs, keep) if k]
        S  = [v for v, k in zip(S, keep) if k]
        if not Dr:
            raise _err("no rows match regex()", 2000)
    n  = len(Dr)
    sv = [row[sc] for row in S] if sc is not None else [""] * n
    kcol = []
    if not o.panel and pcol:
        kv = [j for j in pcol if _varies(S, j)]
        if not kv:
            kv = [pcol[0]]
        # constant identifiers (e.g. the unit of a Eurostat table) kept
        if not o.keep:
            kcol = [j for j in pcol if j not in kv]
        pcol = kv[:_prefix(S, kv, sv)]
    if o.keep:
        kcol = _cols(o.keep, nm, hd, lt, cn, "keep()")
        kcol = [j for j in kcol if j not in pcol and j != sc]
    # the panel: units x periods (x series)
    key   = [_key(row, pcol) for row in S] if pcol else                      \
            [_strofreal(i + 1) for i in range(n)]
    u, ng = _group(key)
    if sc is not None:
        s, ns = _group(sv)
    else:
        s, ns = [0] * n, 1
    N    = ng * nT
    V    = [[None] * N for _ in range(ns)]
    Vs   = [[""] * N for _ in range(ns)] if tos else None
    rep  = [None] * ng
    srep = [None] * ns
    fl, dup = set(), 0
    for i in range(n):
        if rep[u[i]] is None:
            rep[u[i]] = i
        if srep[s[i]] is None:
            srep[s[i]] = i
        if (u[i], s[i]) in fl:
            dup += 1
            continue
        b = u[i] * nT
        if tos:
            Vs[s[i]][b:b + nT] = Xs[i]
        else:
            V[s[i]][b:b + nT] = X[i]
        fl.add((u[i], s[i]))
    if dup:
        say(f"note: {dup} repeated row(s) left out")
    # names
    pnm = ["unit"] if len(pcol) <= 1 else [nm[j] for j in pcol]
    knm = [nm[j] for j in kcol]
    tn  = fname(F)
    if sc is not None:
        vnames = [(gen + _name(sv[srep[j]], f"v{j + 1}"))[:32]
                  for j in range(ns)]
    else:
        vnames = [gen if gen != "" else "value"]
    tk = _dedup(pnm + knm + [tn] + vnames, [])
    n1, nk = len(pnm), len(knm)
    # the dataset
    ug   = [i // nT for i in range(N)]
    tv   = [tt[i % nT] for i in range(N)]
    cols = []
    if pcol:
        for j in range(n1):
            cols.append(_addstr(tk[j], [S[rep[g]][pcol[j]] for g in ug],
                                hd[pcol[j]], True))
    else:
        cols.append(_addstr(tk[0], [str(g + 1) for g in ug], "", True))
    for j in range(nk):
        cols.append(_addstr(tk[n1 + j], [S[rep[g]][kcol[j]] for g in ug],
                            hd[kcol[j]], True))
    tcol = SimpleNamespace(name=tk[n1 + nk], kind="time", label="",
                           values=tv)
    cols.append(tcol)
    for j in range(ns):
        lab = _label(S, srep[j], o, nm, hd, lt, cn)
        if tos:
            cols.append(_addstr(tk[n1 + nk + 1 + j], Vs[j], lab, False))
        else:
            cols.append(_addnum(tk[n1 + nk + 1 + j], V[j], lab, o))
    return _finish(cols, tk[:n1], tk[n1:n1 + nk], tk[n1 + nk],
                   tk[n1 + nk + 1:], "wide", rr[h] + 1 - hdr, F, ng, nT,
                   nonnum, dup, o, say)


def _long(G, vn, cc, rr, hdr, tcol, named, F, mask, num, o, say, gen, tos):
    R, C = len(G), len(G[0])
    if o.series:
        raise _err("series() requires a wide table", 198)
    # A year in a title above the named header is not an observation.
    times = [row[tcol] if named is None or r > named else "" for r, row in enumerate(G)]
    raw = perv(times, mask, 365)
    P = days(raw, F, bool(mask))
    # the header is the row above the first period of any frequency, or the
    # row of the name of timevar() above it (before frequency selection)
    Dr = [r for r in range(R) if P[r][1] is not None]
    if not Dr:
        raise _err("no time periods found in the time column", 459)
    h = named if named is not None else (Dr[0] - 1 if Dr[0] > 0 else None)
    if F is not None and F <= 12 and not any(p[1] == F for p in P):
        P = down(P, F)
    if F is None:
        F = mode([p[1] for p in P])
    Dr = [r for r in range(R) if P[r][1] == F] if F is not None else []
    if not Dr:
        fq = [p[1] for p in P if p[1] is not None]
        if F is not None and F <= 12 and any(f > 12 for f in fq):
            raise _err(f"{fadj(max(fq))} periods cannot be converted to "
                       f"{fadj(F)} periods", 459)
        raise _err(f"no {fadj(F)} periods in the time column", 459)
    nper = sum(1 for p in P if p[1] is not None)
    if len(Dr) < nper:
        say(f"note: {nper - len(Dr)} row(s) of other frequencies left out")
    ic = [c for c in range(C)
          if c != tcol and any(G[r][c] != "" for r in Dr)]
    if not ic:
        raise _err("no columns besides the time column", 2000)
    hd = [G[h][c] if h is not None else "" for c in ic]
    nm = _dedup([_name(hd[j], f"v{cc[ic[j]]}") for j in range(len(ic))], [])
    lt = [vn[c] for c in ic]
    cn = [cc[c] for c in ic]
    S  = [[G[r][c] for c in ic] for r in Dr]
    tv = [P[r][0] for r in Dr]
    # numeric columns (values) and text columns
    nonnum, isnum, X = 0, [], []
    for j in range(len(ic)):
        xm = [num(row[j]) for row in S]
        x  = [v for v, _ in xm]
        ne = [row[j] != "" and not m for row, (_, m) in zip(S, xm)]
        isn = sum(v is not None for v in x) >= max(1, sum(ne) / 2)
        if isn and not tos:
            nonnum += sum(1 for v, e in zip(x, ne) if v is None and e)
        isnum.append(isn)
        X.append(x)
    if o.panel:
        pcol = _cols(o.panel, nm, hd, lt, cn, "panelvar()")
    else:
        pcol = [j for j in range(len(ic)) if not isnum[j]]
    if o.regex and pcol:
        keep = _regex_keep(_compile(o.regex), S, pcol)
        if o.encode:
            for j in pcol:
                _encode(S, j, o)
        Dr = [r for r, k in zip(Dr, keep) if k]
        S  = [v for v, k in zip(S, keep) if k]
        X  = [[v for v, k in zip(x, keep) if k] for x in X]
        tv = [v for v, k in zip(tv, keep) if k]
        if not S:
            raise _err("no rows match regex()", 2000)
    if not o.panel and pcol:
        kv = [j for j in pcol if _varies(S, j)]
        if not kv:
            kv = [pcol[0]]
        pcol = kv[:_prefix(S, kv, [_strofreal(t) for t in tv])]
    # one row per unit and period (aggregate() combines repeated rows)
    n   = len(S)
    key = [_key(row, pcol) for row in S] if pcol else [""] * n
    u, ng = _group([k + "\x1f" + _f12(t) for k, t in zip(key, tv)])
    # A reported period takes precedence over converted days for this key.
    if F <= 12 and any(raw[r][1] == 365 for r in Dr):
        reported = {g for g, r in zip(u, Dr) if raw[r][1] != 365}
        if reported:
            keep = [i for i, r in enumerate(Dr)
                    if raw[r][1] != 365 or u[i] not in reported]
            S = [S[i] for i in keep]
            X = [[x[i] for i in keep] for x in X]
            tv = [tv[i] for i in keep]
            u = [u[i] for i in keep]
            n = len(keep)
    rep = [None] * ng
    for i in range(n):
        if rep[u[i]] is None:
            rep[u[i]] = i
    dup = n - ng
    agg = o.aggregate
    if dup and agg:
        for j in range(len(X)):
            A = _agg(X[j], u, ng, agg)
            for g in range(ng):
                X[j][rep[g]] = A[g]
        say(f"note: {dup} repeated row(s) combined by aggregate({agg})")
    elif dup:
        say(f"note: {dup} repeated row(s) left out; aggregate() combines "
            "them")
    rep = sorted(rep)
    S   = [S[i] for i in rep]
    X   = [[x[i] for i in rep] for x in X]
    tv  = [tv[i] for i in rep]
    N   = len(rep)
    kcol = [j for j in range(len(ic)) if j not in pcol and not isnum[j]]
    idx  = [j for j in range(len(ic)) if isnum[j] and j not in pcol]
    if not idx:
        raise _err("no value columns next to the time column", 459)
    # whole numbers constant within the units next to varying values (e.g.
    # the decimals or the unit multiplier of SDMX files) are attributes
    if len(idx) > 1 and N > 2:
        g = _group([_key(row, pcol) for row in S])[0] if pcol else [0] * N
        kf = [_fixed(X[j], g) for j in idx]
        if any(kf) and not all(kf):
            say(f"note: {sum(kf)} column(s) of whole numbers constant within "
                "the units kept as identifiers")
            kcol = sorted(kcol + [j for j, f in zip(idx, kf) if f])
            idx  = [j for j, f in zip(idx, kf) if not f]
    pnm = ["unit"] if len(pcol) == 1 else [nm[j] for j in pcol]
    knm = [nm[j] for j in kcol]
    vnames = [nm[j] for j in idx]
    if gen != "" and idx:
        vnames = [gen] if len(idx) == 1 else [(gen + v)[:32] for v in vnames]
    tk = _dedup(pnm + knm + [fname(F)] + vnames, [])
    n1, nk = len(pnm), len(knm)
    cols = []
    for j in range(n1):
        cols.append(_addstr(tk[j], [row[pcol[j]] for row in S], hd[pcol[j]],
                            True))
    for j in range(nk):
        cols.append(_addstr(tk[n1 + j], [row[kcol[j]] for row in S],
                            hd[kcol[j]], True))
    cols.append(SimpleNamespace(name=tk[n1 + nk], kind="time", label="",
                                values=tv))
    for j in range(len(idx)):
        if tos:
            cols.append(_addstr(tk[n1 + nk + 1 + j],
                                [row[idx[j]] for row in S], hd[idx[j]], False))
        else:
            cols.append(_addnum(tk[n1 + nk + 1 + j], X[idx[j]], hd[idx[j]],
                                o))
    nT = len({_f12(t) for t in tv})
    ng = len({_key(row, pcol) for row in S}) if pcol else 1
    return _finish(cols, tk[:n1], tk[n1:n1 + nk], tk[n1 + nk],
                   tk[n1 + nk + 1:], "long",
                   rr[h] + 1 - hdr if h is not None else 0, F, ng, nT,
                   nonnum, dup, o, say)


def _finish(cols, pv, kv, tv, vv, lay, hrow, F, ng, nT, nonnum, dup, o, say):
    """``_xu_finish()``: ``noempty``, the stored results and the summary;
    the rows are sorted by the units and the time."""
    tcol = next(c for c in cols if c.kind == "time")
    N = len(tcol.values)
    if o.noempty and vv:
        empty = [True] * N
        for c in cols:
            if c.name in vv:
                for i, v in enumerate(c.values):
                    if not (v is None or v == "" or
                            (isinstance(v, float) and v != v)):
                        empty[i] = False
        if any(empty):
            say(f"note: {sum(empty)} observation(s) without values dropped")
            for c in cols:
                c.values = [v for v, e in zip(c.values, empty) if not e]
    t = [v for v in tcol.values if v is not None]
    N = len(tcol.values)
    first = tdisplay(min(t), F) if t else ""
    last  = tdisplay(max(t), F) if t else ""
    # sort by the units and the time (Stata's sort; missing values last)
    byc = [c for c in cols if c.name in pv] + [tcol]

    def skey(i):
        k = []
        for c in byc:
            v = c.values[i]
            k.append((0, v) if c.kind == "str" else
                     ((1, 0) if v is None else (0, v)))
        return tuple(k)
    order = sorted(range(N), key=skey)
    for c in cols:
        c.values = [c.values[i] for i in order]
    msg = f"({lay} table"
    if hrow:
        msg += f", header in row {hrow}"
    msg += f": {ng} unit(s), {nT} {fadj(F)} period(s)"
    if t:
        msg += f" {first}-{last}"
    msg += f", {len(vv)} variable(s), {N} observations)"
    say(msg)
    if nonnum:
        say(f"note: {nonnum} cell(s) not numeric, set to missing")
    info = {"N": N, "N_g": ng, "T": nT, "header": hrow,
            "nonnumeric": nonnum, "duplicates": dup, "first": first,
            "last": last, "freq": fadj(F), "layout": lay,
            "varlist": list(vv), "timevar": tv, "panelvar": list(pv),
            "keep": list(kv), "encoding": o.enc or "",
            "delimiter": o.dlm or ""}
    return SimpleNamespace(cols=cols, info=info, F=F)


# the data frame ------------------------------------------------------------
def _frame(res, o) -> pd.DataFrame:
    F, data, labels = res.F, {}, {}
    for c in res.cols:
        if c.kind == "str":
            data[c.name] = pd.Series(c.values, dtype=object)
        elif c.kind == "time":
            if o.tstring:
                data[c.name] = pd.Series([tlabel(v, F) for v in c.values],
                                         dtype=object)
            elif F == 1:
                data[c.name] = pd.Series([v for v in c.values], dtype="int64"
                                         if all(v is not None
                                                for v in c.values)
                                         else "Int64")
            else:
                data[c.name] = pd.Series(pd.to_datetime(
                    [tdate(v, F) for v in c.values]))
        elif c.kind == "num" and c.values and                                  \
                all(v is not None and v == int(v) and abs(v) < 2 ** 53
                    for v in c.values):
            # numeric identifiers of whole numbers (Stata: double) as int64
            data[c.name] = pd.Series([int(v) for v in c.values],
                                     dtype="int64")
        else:
            x = np.array([np.nan if v is None else v for v in c.values],
                         dtype=np.float64)
            data[c.name] = pd.Series(x.astype(np.float32)
                                     if c.kind == "float" else x)
        labels[c.name] = c.label
    df = pd.DataFrame(data, columns=[c.name for c in res.cols])
    df.attrs["labels"] = labels
    df.attrs["panelimport"] = dict(res.info)
    return df


def _tokens(x) -> list:
    # the column names of an option: a string of names separated by blanks
    # (as in Stata) or a list of names
    if x is None:
        return []
    if isinstance(x, str):
        return x.lower().split()
    return [str(v).lower() for v in x]


def _grid_frame(G, vn) -> pd.DataFrame:
    return pd.DataFrame([list(r) for r in G], columns=list(vn), dtype=object)


def _from_frame(df) -> tuple:
    if not isinstance(df, pd.DataFrame):
        raise _err("preformat() must return a data frame", 198)
    vals = [["" if (v is None or (isinstance(v, float) and v != v))
             else str(v) for v in row]
            for row in df.itertuples(index=False, name=None)]
    return vals, [str(c) for c in df.columns]


def _sheet(wb, path, sheet, cellrange):
    """A worksheet as a grid; the errors of the reader become Stata's
    (603: the workbook could not be read)."""
    try:
        return wb.grid(sheet, cellrange)
    except PanelImportError:
        raise
    except Exception as e:
        raise _err(f"{path} could not be read as an Excel workbook ({e})",
                   603) from e


def panelimport(file, type="auto", panel=None, keep=None, series=None,
                labels=None, regex=None, encode=None, timevar=None,
                tformat=None, tfrequency=None, tstring=False, generate=None,
                float=False, ignore=None, percent=False, dpcomma=False,
                tostring=False, missing=None, noempty=False, aggregate=None,
                sheet=None, cellrange=None, encoding=None, delimiter=None,
                preformat=None, postformat=None, quiet=False):
    """
    Import time series and panel data from a non-trivial spreadsheet or
    text file as units, a time variable and values.

    The Python port of Stata's ``xtimportu`` 2.0.2. The file is read as a
    grid of strings (Excel as ``import excel, allstring``, delimited text
    as ``import delimited`` with all columns as strings, a Stata dataset
    with its variable names as the header). The header with the time
    periods of a "wide" table (or the time column of a "long" table), the
    identifiers, the data rows and the values are found in the grid, and
    the result has one row per unit and period, sorted by the units and
    the time.

    Parameters
    ----------
    file : str or os.PathLike
        The file: an Excel workbook (.xls, .xlsx, .xlsm), delimited text
        (.csv, .tsv, .txt, ...) or a Stata dataset (.dta).
    type : {"auto", "excel", "delimited", "dta"}, default "auto"
        The reader; "auto" chooses it by the extension. A "spreadsheet"
        that is text, such as the .xls exports of the IMF World Economic
        Outlook, is read as delimited text, and an HTML or XML file is an
        error.
    panel : str, list of str or None
        The columns that identify the units (Stata's ``panelvar()``;
        default: the shortest set of varying identifier columns, from the
        left, that identifies the rows). Columns are named by the names
        created from the header (lower case, without blanks, e.g.
        ``"weosubjectcode"``), by Excel letters (``"A"``) or as ``"v1"``,
        ``"v2"``, ... (the position in the file).
    keep : str, list of str or None
        Other identifier columns kept as variables (one value per unit;
        default: the constant identifiers).
    series : str or None
        A column whose values name the series (e.g. the WEO Subject Code):
        every series becomes a variable.
    labels : str, list of str or None
        Columns whose values label the variables of ``series``.
    regex : str or None
        Keeps the rows whose identifiers match a regular expression.
    encode : str or None
        Names, separated by ``|``, that replace the identifiers matched by
        the alternatives of ``regex``, in the same order.
    timevar : str or None
        The time column of a long table (default: found automatically).
        There is no row limit for named headers. Among rows with at least
        two nonempty cells, use the last matching row before any period
        appears, choosing the leftmost match. A data-only name gives 111.
    tformat : str or None
        A mask for the periods instead of the automatic recognition: the
        elements D, W, M, Q, H and Y in the order of the cells, e.g.
        ``"YQ"``, ``"MY"`` or ``"DMY"``; digits before Y give the century
        of two-digit years (``"MD20Y"``).
    tfrequency : str or None
        The frequency: ``"Y"``, ``"H"``, ``"Q"``, ``"M"``, ``"W"`` or
        ``"D"`` (default: the most frequent one). In long tables, a
        reported year, half year, quarter or month takes precedence over
        converted days for the same unit and period before aggregation.
        Weeks cannot be converted to those periods, nor days to weeks.
    tstring : bool, default False
        Stores the periods as strings ("2020", "2020-Q1", "2020-M1", ...,
        "2020-01-31").
    generate : str or None
        The name of the value variable (default ``"value"`` in a wide table;
        the column names in a long table); with ``series`` or several value
        columns, a prefix.
    float : bool, default False
        Stores the values in single precision (float32).
    ignore : str or None
        Characters removed from the values.
    percent : bool, default False
        Divides the values by 100.
    dpcomma : bool, default False
        Reads the values with a decimal comma (also detected without it).
    tostring : bool, default False
        Keeps the values as the strings of the file (not combinable with
        float, ignore, percent, dpcomma and aggregate).
    missing : str, list of str or None
        Further codes of missing values (several codes are recognized by
        default: n/a, na, --, .., :, #N/A, ...).
    noempty : bool, default False
        Drops the rows without any value.
    aggregate : {"mean", "sum", "first", "last", "min", "max"} or None
        Combines the repeated rows of a unit and period of a long table
        (default: the first row is kept).
    sheet : str or None
        The sheet of a workbook (default: the first sheet with periods).
    cellrange : str or None
        The first cell, last cell or both, e.g. ``"A3"``, ``":D5"`` or
        ``"A3:D5"``. Addresses are absolute. An omitted start means the
        first used row and column. The header counts from the first row
        read. Reversed ranges or cells outside the used area give 198.
    encoding : str or None
        The encoding of delimited text (default: detected: utf-8,
        utf-16le, utf-16be or latin1).
    delimiter : str or None
        The delimiter of delimited text (default: detected: tab,
        semicolon, pipe or comma); ``"tab"`` for a tab, ``"space"`` for a
        blank.
    preformat : callable or None
        A function of the grid of strings (a data frame with the columns
        A, B, ... of Excel, v1, v2, ... of delimited text or the variables
        of a dataset) returning the grid, applied before it is parsed.
    postformat : callable or None
        A function of the result returning the result.
    quiet : bool, default False
        Suppresses the notes and the summary line.

    Returns
    -------
    pandas.DataFrame
        The identifiers (a single one named ``unit``), the time variable
        (``year`` as integers; ``halfyear``, ``quarter``, ``month``,
        ``week`` as the first day of the period and ``date`` as dates; or
        strings with ``tstring``) and the values (float64). The variable
        labels (the original headers) are in ``df.attrs["labels"]`` and
        the summary of Stata's ``r()`` (N, N_g, T, header, nonnumeric,
        duplicates, first, last, freq, layout, varlist, timevar, panelvar,
        keep, encoding, delimiter) in ``df.attrs["panelimport"]``.

    Raises
    ------
    PanelImportError
        With Stata's message and return code, e.g. "no time periods found
        in the header or in a column" (459); its text ends with the code
        as Stata shows it, " (r(459))".

    Notes
    -----
    The same importer is available in Stata (xtimportu 2.0.2), R
    (rpanelimport), Julia (PanelImport.jl) and MATLAB/GNU Octave
    (mpanelimport), each with the same arguments; they read the same files
    into the same units, periods, values and labels. The README describes
    the method, the arguments, the stored results, the notes and the
    errors in full, with examples.

    Examples
    --------
    Example 2 of the help of Stata's ``xtimportu``: a semicolon-delimited
    file with a title, decimal commas, a missing-value code and a note
    below the data.

    >>> import os, tempfile
    >>> from panelimport import panelimport
    >>> f = os.path.join(tempfile.mkdtemp(), "gdp.csv")
    >>> with open(f, "w") as h:
    ...     _ = h.write("Table 1. Real GDP growth, percent\\n\\n"
    ...                 "Country;2020Q1;2020Q2;2020Q3\\n"
    ...                 "Austria;-2,4;-11,8;11,3\\n"
    ...                 "Czechia;-3,1;-8,9;n/a\\n\\n"
    ...                 "Note: preliminary\\n")
    >>> df = panelimport(f, dpcomma=True)
    (wide table, header in row 2: 2 unit(s), 3 quarterly period(s) 2020q1-2020q3, 1 variable(s), 6 observations)
    >>> df
          unit    quarter  value
    0  Austria 2020-01-01   -2.4
    1  Austria 2020-04-01  -11.8
    2  Austria 2020-07-01   11.3
    3  Czechia 2020-01-01   -3.1
    4  Czechia 2020-04-01   -8.9
    5  Czechia 2020-07-01    NaN
    >>> df.attrs["panelimport"]["delimiter"], df.attrs["labels"]["unit"]
    (';', 'Country')

    Check the key and distinguish a missing value from a missing row.
    By default all six rows remain. ``noempty`` drops the last quarter
    for Czechia because it has no value.

    >>> df.duplicated(["unit", "quarter"]).sum().item()
    0
    >>> len(df), int(df["value"].isna().sum())
    (6, 1)
    >>> len(panelimport(f, dpcomma=True, noempty=True, quiet=True))
    5

    A reported total takes precedence over daily sales for the same
    store and year. Only store Y needs aggregation.

    >>> with open(f, "w", encoding="utf-8") as h:
    ...     h.writelines(["id,obs,sales\\n", "X,2024-02-28,2\\n",
    ...                   "X,2024-02-29,3\\n", "X,2024,5\\n",
    ...                   "Y,2024-02-28,4\\n", "Y,2024-02-29,7\\n"])
    >>> d = panelimport(f, timevar="obs", tfrequency="Y", aggregate="sum", quiet=True)
    >>> d["sales"].tolist(), d.attrs["panelimport"]["duplicates"]
    ([5.0, 11.0], 1)
    """
    if aggregate is not None:
        aggregate = str(aggregate).strip().lower() or None
    if aggregate is not None and aggregate not in _AGG:
        raise _err("aggregate() must be mean, sum, first, last, min or max",
                   198)
    if aggregate and tostring:
        raise _err("option aggregate() may not be combined with tostring",
                   198)
    if tostring and (float or ignore or percent or dpcomma):
        raise _err("options float, ignore(), percent and dpcomma may not be "
                   "combined with tostring", 198)
    for name, f in (("preformat", preformat), ("postformat", postformat)):
        if f is not None and not callable(f):
            raise _err(f"{name} must be a function", 198)
    if isinstance(missing, str):
        missing = missing.split()
    o = SimpleNamespace(
        panel=_tokens(panel), keep=_tokens(keep), series=_tokens(series),
        labels=_tokens(labels), timevar=_tokens(timevar),
        regex=regex or "", encode=encode or "", tformat=tformat or "",
        tfrequency=tfrequency, tstring=bool(tstring), generate=generate,
        float=bool(float), ignore=ignore or "", percent=bool(percent),
        dpcomma=bool(dpcomma), tostring=bool(tostring),
        missing=[str(m).lower() for m in (missing or [])],
        noempty=bool(noempty), aggregate=aggregate, enc="", dlm="", dc=False)
    notes = []
    say = notes.append

    def flush():
        if not quiet:
            for m in notes:
                print(m)
        notes.clear()

    path = os.fspath(file)
    if not os.path.exists(path):
        raise _err(f"file {path} not found", 601)
    t = (type or "auto").lower()
    if t == "auto":
        ext = os.path.splitext(path)[1].lower()
        t = "excel" if ext in (".xls", ".xlsx", ".xlsm") else                 \
            "dta" if ext == ".dta" else "delimited"
    if t not in ("excel", "delimited", "dta"):
        raise _err('type must be "auto", "excel", "delimited" or "dta"', 198)
    if t in ("excel", "delimited"):
        k = kind(path)
        if k == "markup":
            raise _err(f"{path} is an HTML or XML file, not a table", 610)
        if t == "excel" and k == "text":
            say(f"note: {path} is a text file; it is read as delimited")
            flush()
            t = "delimited"
    hdr, sheets, wb = 0, [], None

    def pre(G, vn):
        if preformat is None:
            return G, vn
        return _from_frame(preformat(_grid_frame(G, vn)))

    if t == "excel":
        try:
            wb = Workbook(path)
        except Exception as e:
            raise _err(f"{path} could not be read as an Excel workbook ({e})",
                       603) from e
        if sheet is None:
            sheets = list(wb.names)
        G, vn = _sheet(wb, path, sheet, cellrange)
    elif t == "delimited":
        o.enc = encoding.lower() if encoding else detect_encoding(path)
        enc = o.enc
        if delimiter:
            dch = delimiter_chars(delimiter)
        else:
            o.dlm = detect_delimiter(path, enc)
            dch = "\t" if o.dlm == "tab" else o.dlm
        G, vn = read_delimited(path, enc, dch)
        if encoding:
            o.enc = ""
    else:
        try:
            G, vn = read_dta(path)
        except Exception as e:
            raise _err(f"{path} not Stata format ({e})", 610) from e
        hdr = 1
    G, vn = pre(G, vn)
    i = 0
    while True:
        try:
            res = _main(G, vn, hdr, o, say)
            break
        except PanelImportError as e:
            if e.code == 459 and i < len(sheets) - 1:
                notes.clear()
                i += 1
                say(f'note: no time periods in sheet "{sheets[i - 1]}"; '
                    f'sheet "{sheets[i]}" is read')
                flush()
                G, vn = pre(*_sheet(wb, path, sheets[i], cellrange))
                continue
            flush()
            raise
    if o.dc:
        say("note: commas were read as decimal separators (no cell has a "
            "decimal point)")
    flush()
    df = _frame(res, o)
    if postformat is not None:
        attrs = dict(df.attrs)
        df = postformat(df)
        if isinstance(df, pd.DataFrame) and not df.attrs:
            df.attrs.update(attrs)
    return df
