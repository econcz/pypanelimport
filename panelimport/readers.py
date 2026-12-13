import codecs
import datetime as _dt
import io
import math
import re
from collections import Counter

import numpy as np

from .errors  import PanelImportError
from .periods import dofd

# The file as a grid of strings, as Stata's xtimportu 2.0.2 reads it:
# delimited text as `import delimited ..., varnames(nonames)
# stringcols(_all) bindquote(strict)` (variables v1, v2, ...), Excel as
# `import excel ..., allstring` (variables A, B, ...) and Stata datasets as
# `use` (the variable names form the header).

_ABB = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct",
        "Nov", "Dec")


def _bytes(path, n: int) -> bytes:
    with open(path, "rb") as f:
        return f.read(n)


# file type, encoding and delimiter (_xu_kind, _xu_enc, _xu_delim) --------
def kind(path) -> str:
    """``_xu_kind()``: "excel" (OLE or zip), "markup" (HTML or XML) or
    "text"."""
    a = _bytes(path, 512)
    if len(a) >= 4:
        if a[:4] == bytes((208, 207, 17, 224)):
            return "excel"                                    # xls (OLE)
        if a[:4] == bytes((80, 75, 3, 4)):
            return "excel"                                    # xlsx (zip)
    for b in a:
        if b in (0, 9, 10, 13, 32, 187, 191, 239, 254, 255):
            continue
        return "markup" if b == 60 else "text"
    return "text"


def detect_encoding(path) -> str:
    """``_xu_enc()``: utf-8, utf-16le, utf-16be (with or without a
    byte-order mark) or latin1 (invalid UTF-8)."""
    a = _bytes(path, 8192)
    n = len(a)
    if n >= 2:
        if a[:2] == b"\xff\xfe":
            return "utf-16le"
        if a[:2] == b"\xfe\xff":
            return "utf-16be"
    if n >= 3 and a[:3] == b"\xef\xbb\xbf":
        return "utf-8"
    if n >= 4:
        z1 = sum(1 for p in range(2, n + 1, 2) if a[p - 1] == 0)
        z2 = sum(1 for p in range(1, n, 2) if a[p - 1] == 0)
        if z1 > n / 8 and z1 > 3 * z2:
            return "utf-16le"
        if z2 > n / 8 and z2 > 3 * z1:
            return "utf-16be"
    # invalid UTF-8 means latin1; a character cut at the end of a sample of
    # 8192 bytes is left out
    k = n
    if n == 8192:
        while k > 1 and 128 <= a[k - 1] < 192 and n - k < 3:
            k -= 1
        if a[k - 1] >= 192:
            k -= 1
    if k:
        try:
            a[:k].decode("utf-8")
        except UnicodeDecodeError:
            return "latin1"
    return "utf-8"


_PYENC = {"utf-8": "utf-8", "utf8": "utf-8", "latin1": "latin-1",
          "utf-16le": "utf-16-le", "utf-16be": "utf-16-be"}


def _decode(b: bytes, enc: str) -> str:
    name = _PYENC.get(enc.lower(), enc) if enc else "utf-8"
    try:
        codecs.lookup(name)
    except LookupError:
        raise PanelImportError(f"encoding {enc} not found", 198) from None
    s = b.decode(name, errors="replace")
    return s[1:] if s.startswith("﻿") else s


def _ntok(line: str, d: str) -> int:
    # Mata's tokens(line, d) returns the pieces and the parsing characters;
    # the count of d is used only when there are two or more tokens
    n = line.count(d)
    pieces = sum(1 for p in line.split(d) if p != "")
    return n if n + pieces > 1 else 0


def detect_delimiter(path, enc: str) -> str:
    """``_xu_delim()``: the delimiter whose most common (nonzero) count per
    line is shared by the most lines (ties: tab, semicolon, pipe, comma)
    among the first 50 nonblank lines."""
    a = _bytes(path, 16384)
    if not a:
        return ","
    b = _decode(a, enc or "utf-8") if enc and enc != "utf-8" else            \
        a.decode("utf-8", errors="replace")
    b = re.sub(r'"[^"]*"', "", b)
    b = b.replace("\r", "")
    L = [x for x in b.split("\n") if x != "" and x.strip(" ") != ""][:50]
    if not L:
        return ","
    d = ("\t", ";", "|", ",")
    best, bj = 0, 3
    for j in range(4):
        c = [_ntok(x, d[j]) for x in L]
        c = [v for v in c if v > 0]
        if not c:
            continue
        k = max(Counter(c).values())
        if k > best:
            best, bj = k, j
    return "tab" if bj == 0 else d[bj]


# delimited text ----------------------------------------------------------
def parse_delimited(text: str, delims: str) -> list:
    """
    Split delimited text into rows of fields as Stata's ``import
    delimited, bindquote(strict)``: a field that starts with a quote is
    quoted (its closing quote before a delimiter or the end of the line is
    dropped); inside quotes, delimiters and line breaks do not split and
    a doubled quote is a quote; a quote elsewhere is kept and binds the
    text up to the next quote; empty lines are skipped.

    >>> parse_delimited('a,"b,c"\\n\\n"x""y",z\\n', ",")
    [['a', 'b,c'], ['x"y', 'z']]
    """
    dl  = "".join(re.escape(c) for c in delims)
    tok = re.findall(r'"|\r\n|\n|[' + dl + r']|[^"\r\n' + dl + r']+|\r',
                     text) if dl else                                         \
          re.findall(r'"|\r\n|\n|[^"\r\n]+|\r', text)
    rows, row, field = [], [], []
    start, inq, quoted, nline = True, False, False, 0
    n, i = len(tok), 0
    while i < n:
        t = tok[i]
        if t == '"':
            nxt = tok[i + 1] if i + 1 < n else None
            nline += 1
            if start:
                start, quoted, inq = False, True, True
            elif inq:
                if nxt == '"':
                    field.append('"')
                    nline += 1
                    i += 1
                else:
                    inq = False
                    if not (quoted and (nxt is None or nxt in ("\n", "\r\n")
                                        or (len(nxt) == 1 and nxt in delims))):
                        field.append('"')
            else:
                field.append('"')
                inq = True
        elif t in ("\n", "\r\n"):
            if inq:
                field.append(t)
                nline += len(t)
            else:
                if nline:
                    row.append("".join(field))
                    rows.append(row)
                row, field = [], []
                start, quoted, nline = True, False, 0
        elif len(t) == 1 and t in delims:
            nline += 1
            if inq:
                field.append(t)
            else:
                row.append("".join(field))
                field = []
                start, quoted = True, False
        else:
            nline += len(t)
            if start:
                start, quoted = False, False
            field.append(t)
        i += 1
    if nline:
        row.append("".join(field))
        rows.append(row)
    return rows


def read_delimited(path, enc: str, delims: str):
    """The grid of strings and the variable names v1, v2, ... of a
    delimited text file."""
    with open(path, "rb") as f:
        text = _decode(f.read(), enc)
    rows = parse_delimited(text, delims)
    k = max((len(r) for r in rows), default=0)
    G = [r + [""] * (k - len(r)) for r in rows]
    return G, [f"v{j + 1}" for j in range(k)]


def delimiter_chars(d: str) -> str:
    """The characters of a delimiter given as "tab", "\\t", "," etc."""
    if d.lower() in ("tab", "\\t"):
        return "\t"
    if d.lower() in ("whitespace", "space"):
        return " "
    return d


# Excel -------------------------------------------------------------------
def _letters(c: int) -> str:
    s = ""
    while c > 0:
        s = chr(65 + (c - 1) % 26) + s
        c = (c - 1) // 26
    return s


def _colnum(s: str) -> int:
    n = 0
    for ch in s.upper():
        n = n * 26 + ord(ch) - 64
    return n


def _cellrange(cr: str, first_row: int, first_col: int):
    s = cr.strip()
    if s.startswith(":"):
        s = f"{_letters(first_col)}{first_row}" + s
    m = re.fullmatch(r"([A-Za-z]{1,3})0*([0-9]{1,7})"
                     r"(?::([A-Za-z]{1,3})0*([0-9]{1,7}))?", s)
    if not m:
        raise PanelImportError(f"cellrange({cr}) invalid", 198)
    r0 = int(m.group(2))
    c0 = _colnum(m.group(1))
    r1 = int(m.group(4)) if m.group(4) else None
    c1 = _colnum(m.group(3)) if m.group(3) else None
    return r0, c0, r1, c1


def xlnum(x) -> str:
    """A number of an Excel cell as Stata's ``import excel, allstring``
    shows it (16 significant digits, no leading zero: 0.5 is .5)."""
    if isinstance(x, bool):
        return "1" if x else "0"
    if isinstance(x, int):
        return str(x)
    x = float(x)
    if not math.isfinite(x):
        return ""
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    if 1e-10 <= abs(x) < 1e15:
        s = np.format_float_positional(x, precision=16, unique=False,
                                       fractional=False, trim="-")
    else:
        s = "%.11e" % x
    if s.startswith("0."):
        s = s[1:]
    elif s.startswith("-0."):
        s = "-" + s[2:]
    return s


def xldate(d, fid) -> str:
    """A date cell as Stata's ``import excel, allstring`` shows it: the
    built-in formats as Excel (14 is 3/31/2020), other formats as %td
    (31mar2020)."""
    if not isinstance(d, _dt.datetime):
        d = _dt.datetime(d.year, d.month, d.day)
    mon = _ABB[d.month - 1]
    if fid == 14:
        return f"{d.month}/{d.day}/{d.year}"
    if fid == 15:
        return f"{d.day}-{mon}-{d.year % 100:02d}"
    if fid == 16:
        return f"{d.day}-{mon}"
    if fid == 17:
        return f"{mon}-{d.year % 100:02d}"
    if fid == 22:
        return f"{d.month}/{d.day}/{d.year} {d.hour}:{d.minute:02d}"
    s = f"{d.day:02d}{mon.lower()}{d.year}"
    if d.hour or d.minute or d.second:
        s += f" {d.hour:02d}:{d.minute:02d}:{d.second:02d}"
    return s


def _xlsx_value(c) -> str:
    v = c.value
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, (_dt.datetime, _dt.date)):
        st = getattr(c, "_style", None) or getattr(c, "style_array", None)
        return xldate(v, getattr(st, "numFmtId", None))
    if isinstance(v, _dt.time):
        return v.strftime("%H:%M:%S")
    if isinstance(v, _dt.timedelta):
        return str(v)
    if isinstance(v, (int, float)):
        return xlnum(v)
    return str(v)


class Workbook:
    """An Excel workbook (xlsx via openpyxl, xls via xlrd) read as grids
    of strings."""

    def __init__(self, path):
        with open(path, "rb") as f:
            data = f.read()
        self.zip = data[:4] == bytes((80, 75, 3, 4))
        if self.zip:
            import openpyxl
            self.wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
            self.names = [ws.title for ws in self.wb.worksheets]
        else:
            import xlrd
            try:
                self.wb = xlrd.open_workbook(file_contents=data,
                                             formatting_info=True)
            except NotImplementedError:
                self.wb = xlrd.open_workbook(file_contents=data)
            self.names = self.wb.sheet_names()

    def _cells(self, name):
        # {(row, col): string} of the nonempty cells (1-based)
        out = {}
        if self.zip:
            ws = self.wb[name]
            for row in ws.iter_rows():
                for c in row:
                    if c.value is not None and getattr(c, "row", None):
                        out[(c.row, c.column)] = _xlsx_value(c)
        else:
            import xlrd
            sh = self.wb.sheet_by_name(name)
            fm = getattr(self.wb, "format_map", {})
            for r in range(sh.nrows):
                for c in range(sh.ncols):
                    t = sh.cell_type(r, c)
                    if t in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                        continue
                    v = sh.cell_value(r, c)
                    if t == xlrd.XL_CELL_TEXT:
                        s = v
                    elif t == xlrd.XL_CELL_NUMBER:
                        s = xlnum(v)
                    elif t == xlrd.XL_CELL_DATE:
                        try:
                            d = xlrd.xldate.xldate_as_datetime(v,
                                                               self.wb.datemode)
                            fid = None
                            if fm:
                                xf = self.wb.xf_list[sh.cell_xf_index(r, c)]
                                fid = xf.format_key
                            s = xldate(d, fid)
                        except Exception:
                            s = xlnum(v)
                    elif t == xlrd.XL_CELL_BOOLEAN:
                        s = "1" if v else "0"
                    elif t == xlrd.XL_CELL_ERROR:
                        s = xlrd.error_text_from_code.get(v, "")
                    else:
                        s = str(v)
                    out[(r + 1, c + 1)] = s
        return out

    def grid(self, sheet=None, cellrange=None):
        """The grid of strings and the variable names (column letters) of
        a sheet (the first one by default)."""
        if sheet is None:
            if not self.names:
                raise PanelImportError("no worksheets found", 601)
            sheet = self.names[0]
        if sheet not in self.names:
            raise PanelImportError(f"worksheet {sheet} not found", 601)
        cells = {k: v for k, v in self._cells(sheet).items() if v != ""}
        if not cells and not cellrange:
            return [], []
        rows = [k[0] for k in cells]
        cols = [k[1] for k in cells]
        nr, nc = max(rows, default=0), max(cols, default=0)
        fr, fc = min(rows, default=1), min(cols, default=1)
        if cellrange:
            r0, c0, r1, c1 = _cellrange(cellrange, fr, fc)
            if r1 is None:
                r1, c1 = nr, nc
            if not (fr <= r0 <= r1 <= nr and fc <= c0 <= c1 <= nc):
                raise PanelImportError(f"cellrange({cellrange}) invalid", 198)
        else:
            r0, c0, r1, c1 = fr, fc, nr, nc
        G = [[cells.get((r, c), "") for c in range(c0, c1 + 1)]
             for r in range(r0, r1 + 1)]
        return G, [_letters(c) for c in range(c0, c1 + 1)]


# Stata datasets ------------------------------------------------------------
_MON = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
        "nov", "dec")


def g21(x) -> str:
    """A number as Stata's %21.0g format shows it (up to 19 significant
    digits, no leading zero)."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return ""
    x = float(x)
    if x == int(x) and abs(x) < 1e18:
        return str(int(x))
    if 1e-5 <= abs(x) < 1e18:
        s = np.format_float_positional(x, precision=19, unique=False,
                                       fractional=False, trim="-")
    else:
        s = "%.14e" % x
    if s.startswith("0."):
        s = s[1:]
    elif s.startswith("-0."):
        s = "-" + s[2:]
    return s


def _tfmt(x, fmt: str) -> str:
    # a value with a %t format as Stata shows it with the default display
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return ""
    m = re.match(r"%-?\d*t([cCdwmqhyb])", fmt)
    k = m.group(1)
    t = int(math.floor(x))
    if k in "cC":
        ms = int(x)
        d  = dofd(ms // 86400000)
        s  = (ms % 86400000) // 1000
        return (f"{d.day:02d}{_MON[d.month - 1]}{d.year} "
                f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}")
    if k == "d":
        d = dofd(t)
        return f"{d.day:02d}{_MON[d.month - 1]}{d.year}"
    if k == "y":
        return str(t)
    f = {"h": 2, "q": 4, "m": 12, "w": 52}.get(k)
    if f is None:
        return g21(x)
    return f"{t // f + 1960}{k}{t % f + 1}"


def read_dta(path):
    """The grid of strings and the variable names of a Stata dataset
    (numbers as %21.0g, values with a %t format as their dates)."""
    import pandas as pd
    with pd.io.stata.StataReader(path) as rdr:
        df = rdr.read(convert_dates=False, convert_categoricals=False)
        fmts = list(getattr(rdr, "_fmtlist", [""] * df.shape[1]))
    G = [[""] * df.shape[1] for _ in range(df.shape[0])]
    for j, col in enumerate(df.columns):
        v = df[col].tolist()
        f = fmts[j] if j < len(fmts) else ""
        if df[col].dtype == object or isinstance(df[col].dtype,
                                                 pd.StringDtype):
            s = ["" if (x is None or (isinstance(x, float) and x != x))
                 else str(x) for x in v]
        elif re.match(r"^%-?\d*t[cCdwmqhyb]", f or ""):
            s = [_tfmt(None if x != x else x, f) for x in v]
        else:
            s = [g21(None if x != x else x) for x in v]
        for i, x in enumerate(s):
            G[i][j] = x
    return G, [str(c) for c in df.columns]
