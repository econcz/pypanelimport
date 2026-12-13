import datetime as _dt
import math
import re
from functools import lru_cache

# Time periods as in Stata's xtimportu 2.0.2 (_xu_per() and its helpers):
# a period is a pair (t, f) of a Stata date value t (years; half years,
# quarters, months and weeks since 1960; days since 1 January 1960) and a
# frequency f (1, 2, 4, 12, 52 or 365); a missing period is (None, None).

MISS  = (None, None)
FREQS = (1, 2, 4, 12, 52, 365)
_D0   = _dt.date(1960, 1, 1).toordinal()
_MON  = ("january", "february", "march", "april", "may", "june", "july",
         "august", "september", "october", "november", "december")
_ABB  = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
         "nov", "dec")

# Unicode white space (ICU), removed by Stata's ustrtrim()
WS    = ("\t\n\x0b\x0c\r \x85\xa0       "
         "         　")
_REAL = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eEdD][+-]?[0-9]+)?")


def utrim(s: str) -> str:
    """Stata's ``ustrtrim()``: remove leading and trailing white space."""
    return s.strip(WS)


def strtoreal(s: str):
    """
    Stata's ``strtoreal()``: the number in a string, or None.

    Leading and trailing blanks are allowed, ``d`` is an exponent as ``e``,
    and anything else (``inf``, ``nan``, ``1_000``, ``1,5``, non-ASCII
    digits) is missing, as in Stata.

    >>> strtoreal("1.5e3"), strtoreal(".5"), strtoreal("1d3"), strtoreal("1,5")
    (1500.0, 0.5, 1000.0, None)
    """
    t = s.strip(" ")
    if not _REAL.fullmatch(t):
        return None
    x = float(t.replace("d", "e").replace("D", "e"))
    if not math.isfinite(x) or abs(x) > 8.988465674311579e307:
        return None
    return x


def _int(s: str):
    x = strtoreal(s)
    return None if x is None else int(x)


# Stata's date functions (missing values propagate as None) ---------------
def mdy(m, d, y):
    if m is None or d is None or y is None:
        return None
    try:
        return _dt.date(int(y), int(m), int(d)).toordinal() - _D0
    except (ValueError, OverflowError):
        return None


def dofd(t) -> _dt.date:
    return _dt.date.fromordinal(int(t) + _D0)


def yh(y, k):
    return None if y is None or k is None else (y - 1960) * 2 + k - 1


def yq(y, k):
    return None if y is None or k is None else (y - 1960) * 4 + k - 1


def ym(y, k):
    return None if y is None or k is None else (y - 1960) * 12 + k - 1


def yw(y, k):
    return None if y is None or k is None else (y - 1960) * 52 + k - 1


def mk(y, f, k):
    """``_xu_mk()``: the period k of frequency f in year y."""
    if y is None or k is None:
        return None
    if f == 1:
        return y
    if f == 2:
        return yh(y, k) if 1 <= k <= 2 else None
    if f == 4:
        return yq(y, k) if 1 <= k <= 4 else None
    if f == 12:
        return ym(y, k) if 1 <= k <= 12 else None
    if f == 52:
        return yw(y, k) if 1 <= k <= 52 else None
    return None


def freq_code(s) -> int | None:
    """``_xu_freq()``: the frequency of ``tfrequency`` (first letter)."""
    if s is None:
        return None
    t = utrim(str(s))[:1].lower()
    if t == "":
        return None
    if t in ("y", "a"):
        return 1
    if t in ("h", "s"):
        return 2
    if t == "q":
        return 4
    if t == "m":
        return 12
    if t == "w":
        return 52
    if t == "d":
        return 365
    from .errors import PanelImportError
    raise PanelImportError("tfrequency() must be Y, H, Q, M, W or D", 198)


FNAME = {1: "year", 2: "halfyear", 4: "quarter", 12: "month", 52: "week",
         365: "date"}
FADJ  = {1: "yearly", 2: "half-yearly", 4: "quarterly", 12: "monthly",
         52: "weekly", 365: "daily"}


def fname(f) -> str:
    return FNAME.get(f, "date")


def fadj(f) -> str:
    return FADJ.get(f, "daily")


def tdisplay(t, f) -> str:
    """Stata's %t display of a period: 2020, 2020h1, 2020q1, 2020m1,
    2020w5, 01jan2020."""
    if t is None:
        return ""
    t = int(t)
    if f == 1:
        return str(t)
    if f == 365:
        d = dofd(t)
        return f"{d.day:02d}{_ABB[d.month - 1]}{d.year}"
    c = {2: "h", 4: "q", 12: "m", 52: "w"}[f]
    return f"{t // f + 1960}{c}{t % f + 1}"


def tlabel(t, f) -> str:
    """The canonical label of a period (option ``tstring``): 2020,
    2020-H1, 2020-Q1, 2020-M1, 2020-W5, 2020-01-31."""
    if t is None:
        return ""
    t = int(t)
    if f == 1:
        return str(t)
    if f == 365:
        return dofd(t).isoformat()
    c = {2: "H", 4: "Q", 12: "M", 52: "W"}[f]
    return f"{t // f + 1960}-{c}{t % f + 1}"


def tdate(t, f) -> _dt.date | None:
    """The first day of a period (Stata's weeks: week w of year y starts on
    1 January + 7(w - 1))."""
    if t is None:
        return None
    t = int(t)
    if f == 365:
        return dofd(t)
    y, k = t // f + 1960, t % f
    if f == 52:
        return _dt.date(y, 1, 1) + _dt.timedelta(days=7 * k)
    return _dt.date(y, 12 // f * k + 1, 1)


# month names and roman numerals ----------------------------------------
def mon(m: str) -> int:
    """``_xu_mon()``: the month of a name or of its first three or more
    letters (0 if none)."""
    if m == "sept":
        return 9
    if len(m) < 3:
        return 0
    for i, name in enumerate(_MON):
        if name.startswith(m):
            return i + 1
    return 0


def _roman(r: str):
    return {"i": 1, "ii": 2, "iii": 3, "iv": 4}.get(r)


# masks of tformat() (an approximation of Stata's date(), monthly(), ...) --
def _mask_parts(s: str, mask: str):
    # elements of the mask: (letter, century) as in "DMY" or "MD20Y"
    els, cent = [], ""
    for ch in mask:
        if ch.isdigit():
            cent += ch
        elif ch.upper() in "DWMQHY":
            els.append((ch.upper(), int(cent) if cent else None))
            cent = ""
    tok = re.findall(r"[0-9]+|[^\W\d_]+", s.lower())
    # runs of digits without separators (20200131) are split by the mask
    if len(tok) == 1 and tok[0].isdigit() and len(els) > 1:
        w = {"Y": 4, "M": 2, "D": 2, "Q": 1, "H": 1, "W": 2}
        widths = [2 if (e == "Y" and c is not None) else w[e] for e, c in els]
        if sum(widths) == len(tok[0]):
            tok, p = [], 0
            for n in widths:
                tok.append(s[p:p + n])
                p += n
    vals, i = {}, 0
    for e, c in els:
        while i < len(tok):
            t = tok[i]
            i += 1
            if t.isdigit() and t.isascii():
                v = int(t)
                if e == "Y":
                    if c is not None and len(t) <= 2:
                        v = c * 100 + v
                    elif len(t) <= 2:
                        return None
                vals[e] = v
                break
            if e == "M" and mon(t):
                vals[e] = mon(t)
                break
        else:
            return None
    return vals


def per_mask(s: str, mask: str):
    """``_xu_mask()``: a period read with a mask of ``tformat()``."""
    M = mask.upper()
    v = _mask_parts(s, mask)
    if not v:
        return MISS
    y = v.get("Y")
    if "D" in M:
        t = mdy(v.get("M"), v.get("D"), y)
        return (t, 365) if t is not None else MISS
    if "W" in M:
        t = mk(y, 52, v.get("W"))
        return (t, 52) if t is not None else MISS
    if "M" in M:
        t = mk(y, 12, v.get("M"))
        return (t, 12) if t is not None else MISS
    if "Q" in M:
        t = mk(y, 4, v.get("Q"))
        return (t, 4) if t is not None else MISS
    if "H" in M:
        t = mk(y, 2, v.get("H"))
        return (t, 2) if t is not None else MISS
    return (y, 1) if y is not None else MISS


# the period parser -------------------------------------------------------
_Y  = r"(1[6-9]\d\d|2[0-2]\d\d)"
_SP = r"\s?[-/._]?\s?"


def _c(p):
    return re.compile(p)


_R = {
    "flag":  _c(r"\s*(\*+|\([^)]*\)|\[[^\]]*\])$"),
    "year":  _c(r"^" + _Y + r"(\.0+)?(\s?[epf])?$"),
    "fy":    _c(r"^" + _Y + r"\s?[/-]\s?(\d{1,2})$"),
    "h1":    _c(r"^" + _Y + _SP + r"[hs]([12])$"),
    "h2":    _c(r"^[hs]([12])" + _SP + _Y + r"$"),
    "h3":    _c(r"^([12])[hs]" + _SP + _Y + r"$"),
    "q1":    _c(r"^" + _Y + _SP + r"[qkt]([1-4])$"),
    "q2":    _c(r"^[qkt]([1-4])" + _SP + _Y + r"$"),
    "q3":    _c(r"^([1-4])[qkt]" + _SP + _Y + r"$"),
    "q4":    _c(r"^" + _Y + _SP + r"([1-4])[qkt]$"),
    "q5":    _c(r"^(iv|iii|ii|i)" + _SP + _Y + r"$"),
    "q6":    _c(r"^" + _Y + _SP + r"(iv|iii|ii|i)$"),
    "w1":    _c(r"^" + _Y + _SP + r"w(\d{1,2})$"),
    "w2":    _c(r"^w(\d{1,2})" + _SP + _Y + r"$"),
    "m1":    _c(r"^" + _Y + _SP + r"m(\d{1,2})$"),
    "m2":    _c(r"^m(\d{1,2})" + _SP + _Y + r"$"),
    "m3":    _c(r"^(\d{1,2})[-/.]" + _Y + r"$"),
    "m4":    _c(r"^([a-z]+)\.?" + _SP + r"(\d{4}|\d\d)$"),
    "m5":    _c(r"^" + _Y + _SP + r"([a-z]+)\.?$"),
    "d1":    _c(r"^" + _Y + r"-(\d{1,2})-(\d{1,2})([ t].*)?$"),
    "d2":    _c(r"^(\d{1,2})([/.-])(\d{1,2})[/.-]" + _Y + r"( .*)?$"),
    "d3":    _c(r"^(\d{1,2})[-/ ]?([a-z]+)\.?[-/ ]?" + _Y + r"$"),
    "d5":    _c(r"^(\d{1,2})[-/ ]([a-z]+)\.?[-/ ](\d\d)$"),
    "d4":    _c(r"^([a-z]+)\.? (\d{1,2}),? " + _Y + r"$"),
    "dmy":   _c(r"^\d{1,2}[/.-]\d{1,2}[/.-]\d{4}"),
    "dmy2":  _c(r"^(\d{1,2})([/.-])(\d{1,2})"),
    "fycell": _c(r"^(1[6-9]|2[0-2])\d\d\s?[/-]\s?\d\d$"),
    "sq1":   _c(r"^[qkt]([1-4])$"),
    "sq2":   _c(r"^([1-4])[qkt]$"),
    "sq3":   _c(r"^(iv|iii|ii|i)$"),
    "sh1":   _c(r"^[hs]([12])$"),
    "sh2":   _c(r"^([12])[hs]$"),
    "sm":    _c(r"^m(\d{1,2})$"),
    "sname": _c(r"^[a-z]+$"),
}


@lru_cache(maxsize=200000)
def per(s0: str, dmy: int = 0, mask: str = ""):
    """
    ``_xu_per()``: the period of a cell as (t, f), or (None, None).

    Parameters
    ----------
    s0 : str
        The cell.
    dmy : int
        The order of day and month of the column or row: 1 day first, 2
        month first, 0 decided by the cell.
    mask : str
        A mask of ``tformat()`` instead of the automatic recognition.

    Examples
    --------
    >>> per("2020Q1"), per("Jan 2020"), per("2019/20"), per("31.12.2020")
    ((240, 4), (720, 12), (2019, 1), (22280, 365))
    """
    if mask:
        return per_mask(utrim(s0), mask)
    s = utrim(s0).lower()
    if s == "":
        return MISS
    s = re.sub(r"\s+", " ", s)
    s = _R["flag"].sub("", s)
    R = _R
    # years, possibly marked as estimates or forecasts: 2020, 2020e
    if (m := R["year"].search(s)):
        return (_int(m.group(1)), 1)
    # fiscal years 2013/14 and months 2020-01, 2020/1
    if (m := R["fy"].search(s)):
        y, k = _int(m.group(1)), _int(m.group(2))
        if y is not None and k is not None:
            if (k > 12 or k == 0) and k == (y + 1) % 100:
                return (y, 1)
            if 1 <= k <= 12:
                return (ym(y, k), 12)
        return MISS
    # half years
    if (m := R["h1"].search(s)):
        return (yh(_int(m.group(1)), _int(m.group(2))), 2)
    if (m := R["h2"].search(s)):
        return (yh(_int(m.group(2)), _int(m.group(1))), 2)
    if (m := R["h3"].search(s)):
        return (yh(_int(m.group(2)), _int(m.group(1))), 2)
    # quarters
    if (m := R["q1"].search(s)):
        return (yq(_int(m.group(1)), _int(m.group(2))), 4)
    if (m := R["q2"].search(s)):
        return (yq(_int(m.group(2)), _int(m.group(1))), 4)
    if (m := R["q3"].search(s)):
        return (yq(_int(m.group(2)), _int(m.group(1))), 4)
    if (m := R["q4"].search(s)):
        return (yq(_int(m.group(1)), _int(m.group(2))), 4)
    if (m := R["q5"].search(s)):
        return (yq(_int(m.group(2)), _roman(m.group(1))), 4)
    if (m := R["q6"].search(s)):
        return (yq(_int(m.group(1)), _roman(m.group(2))), 4)
    # weeks
    if (m := R["w1"].search(s)):
        k = mk(_int(m.group(1)), 52, _int(m.group(2)))
        return (k, 52) if k is not None else MISS
    if (m := R["w2"].search(s)):
        k = mk(_int(m.group(2)), 52, _int(m.group(1)))
        return (k, 52) if k is not None else MISS
    # months
    if (m := R["m1"].search(s)):
        k = mk(_int(m.group(1)), 12, _int(m.group(2)))
        return (k, 12) if k is not None else MISS
    if (m := R["m2"].search(s)):
        k = mk(_int(m.group(2)), 12, _int(m.group(1)))
        return (k, 12) if k is not None else MISS
    if (m := R["m3"].search(s)):
        k = mk(_int(m.group(2)), 12, _int(m.group(1)))
        return (k, 12) if k is not None else MISS
    if (m := R["m4"].search(s)):
        mo = mon(m.group(1))
        y  = _int(m.group(2))
        if y is not None and y < 100:
            y = y + (2000 if y <= 50 else 1900)
        if mo:
            return (ym(y, mo), 12)
    if (m := R["m5"].search(s)):
        mo = mon(m.group(2))
        if mo:
            return (ym(_int(m.group(1)), mo), 12)
    # days
    if (m := R["d1"].search(s)):
        d = mdy(_int(m.group(2)), _int(m.group(3)), _int(m.group(1)))
        return (d, 365) if d is not None else MISS
    if (m := R["d2"].search(s)):
        a, b, y = _int(m.group(1)), _int(m.group(3)), _int(m.group(4))
        if dmy == 0:                              # missing > 12 in Stata
            dmy = 1 if (a is None or a > 12) else                             \
                  (2 if (b is None or b > 12) else
                   (1 if m.group(2) == "." else 2))
        d = mdy(b, a, y) if dmy == 1 else mdy(a, b, y)
        return (d, 365) if d is not None else MISS
    if (m := R["d3"].search(s)):
        mo = mon(m.group(2))
        if mo:
            d = mdy(mo, _int(m.group(1)), _int(m.group(3)))
            return (d, 365) if d is not None else MISS
    if (m := R["d5"].search(s)):                # d-mmm-yy, as Excel shows
        mo = mon(m.group(2))
        if mo:
            y = int(m.group(3))
            y += 2000 if y <= 50 else 1900
            d = mdy(mo, _int(m.group(1)), y)
            return (d, 365) if d is not None else MISS
    if (m := R["d4"].search(s)):
        mo = mon(m.group(1))
        if mo:
            d = mdy(mo, _int(m.group(2)), _int(m.group(3)))
            return (d, 365) if d is not None else MISS
    return MISS


@lru_cache(maxsize=100000)
def sub(s0: str):
    """``_xu_sub()``: a sub-period label under a row of years (Q1, 1Q,
    I-IV, H1, S2, M01, Jan) as (f, k), or (None, None)."""
    s = re.sub(r"[\s.]+", "", utrim(s0).lower())
    if s == "":
        return MISS
    R = _R
    if (m := R["sq1"].search(s)):
        return (4, _int(m.group(1)))
    if (m := R["sq2"].search(s)):
        return (4, _int(m.group(1)))
    if R["sq3"].search(s):
        return (4, _roman(s))
    if (m := R["sh1"].search(s)):
        return (2, _int(m.group(1)))
    if (m := R["sh2"].search(s)):
        return (2, _int(m.group(1)))
    if (m := R["sm"].search(s)):
        k = _int(m.group(1))
        return (12, k) if k is not None and 1 <= k <= 12 else MISS
    if R["sname"].search(s):
        k = mon(s)
        if k:
            return (12, k)
    return MISS


def dmy_order(cells) -> int:
    """``_xu_dmy()``: the order of day and month of a set of cells: 1
    day-month-year, 2 month-day-year."""
    s = [utrim(c) for c in cells]
    s = [c for c in s if _R["dmy"].search(c)]
    if not s:
        return 2
    a, b, dot = [], [], 0
    for c in s:
        m = _R["dmy2"].search(c)
        if m:
            a.append(strtoreal(m.group(1)))
            b.append(strtoreal(m.group(3)))
            dot += m.group(2) == "."
        else:
            a.append(None)
            b.append(None)
    gt = lambda v: v is None or v > 12            # missing > 12 in Stata
    if any(gt(v) for v in a):
        return 1
    if any(gt(v) for v in b):
        return 2
    if dot:
        return 1
    if all(v == 1 for v in a) and not all(v == 1 for v in b):
        return 1
    if all(v == 1 for v in b) and not all(v == 1 for v in a):
        return 2
    return 2


def days(P: list, F, has_mask: bool) -> list:
    """``_xu_days()``: days that are all first (or all last) days of months
    become months, quarters, half years or years; ``tfrequency()``
    converts days directly."""
    i = [r for r, p in enumerate(P) if p[1] == 365]
    if not i:
        return P
    P = list(P)
    dd = [dofd(P[r][0]) for r in i]
    m  = [d.month for d in dd]
    y  = [d.year for d in dd]
    if F is not None and F != 365:
        for r, mm, yy in zip(i, m, y):
            if F == 1:
                P[r] = (yy, 1)
            elif F == 2:
                P[r] = (yh(yy, math.ceil(mm / 6)), 2)
            elif F == 4:
                P[r] = (yq(yy, math.ceil(mm / 3)), 4)
            elif F == 12:
                P[r] = (ym(yy, mm), 12)
        return P
    if F == 365 or has_mask:
        return P
    first = all(d.day == 1 for d in dd)
    last  = all((d + _dt.timedelta(days=1)).day == 1 for d in dd)
    if not first and not last:
        return P
    if first:
        if all(v == 1 for v in m):
            f = 1
        elif all(v in (1, 7) for v in m):
            f = 2
        elif all(v % 3 == 1 for v in m):
            f = 4
        else:
            f = 12
    else:
        if all(v == 12 for v in m):
            f = 1
        elif all(v in (6, 12) for v in m):
            f = 2
        elif all(v % 3 == 0 for v in m):
            f = 4
        else:
            f = 12
    for r, mm, yy in zip(i, m, y):
        if f == 1:
            P[r] = (yy, 1)
        elif f == 2:
            P[r] = (yh(yy, math.ceil(mm / 6)), 2)
        elif f == 4:
            P[r] = (yq(yy, math.ceil(mm / 3)), 4)
        else:
            P[r] = (ym(yy, mm), 12)
    return P


def perv(cells, mask: str, F) -> list:
    """``_xu_perv()``: the periods of a row or column of cells."""
    P   = [MISS] * len(cells)
    dmy = dmy_order(cells)
    for i, c in enumerate(cells):
        if c != "":
            P[i] = per(c, dmy, mask)
    # fiscal years: every YYYY/YY cell is followed by the next year
    if not mask:
        t  = [utrim(c) for c in cells]
        fy = [bool(_R["fycell"].search(c)) for c in t]
        if sum(fy) >= 2:
            ok = all((_int(c[:4]) + 1) % 100 == _int(c[-2:])
                     for c, f in zip(t, fy) if f)
            if ok:
                for i, f in enumerate(fy):
                    if f:
                        P[i] = (_int(t[i][:4]), 1)
    return days(P, F, bool(mask))


def ndist(P) -> int:
    """``_xu_ndist()``: the number of distinct periods."""
    return len({p for p in P if p[1] is not None})


def hdr2(a: list, b: list, mask: str) -> list:
    """``_xu_hdr2()``: the periods of a row of years and the row of
    sub-labels below it (a year extends over the empty cells to its
    right)."""
    P = [MISS] * len(a)
    y = None
    for c in range(len(a)):
        pa = per(a[c], 0, mask) if a[c] != "" else MISS
        if pa[1] == 1:
            y = pa[0]
        elif a[c] != "":
            y = None
        sb = sub(b[c])
        if sb[0] is not None and y is not None:
            P[c] = (mk(y, sb[0], sb[1]), sb[0])
        elif pa[1] == 1 and b[c] == "":
            P[c] = pa
    return P


def mode(f: list):
    """``_xu_mode()``: the most frequent frequency (ties: the higher)."""
    cnt, F = 0, None
    for h in FREQS:
        n = sum(1 for v in f if v == h)
        if n and n >= cnt:
            cnt, F = n, h
    return F


def down(P: list, F) -> list:
    """``_xu_down()``: periods of a higher frequency (months, quarters,
    half years) converted to the lower frequency F of ``tfrequency()``."""
    P = list(P)
    for i, (t, f) in enumerate(P):
        if f is None or f <= F or f > 12 or f % F or t is None:
            continue
        y = t // f + 1960
        k = t % f
        P[i] = (y, 1) if F == 1 else ((y - 1960) * F + (k * F) // f, F)
    return P
