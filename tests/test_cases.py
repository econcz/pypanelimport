import contextlib
import csv
import io
import json
import math
import pathlib

import pandas as pd
import pytest

from panelimport import panelimport, PanelImportError

# The cases of the reference run of Stata's xtimportu 2.0.0 (Stata 19)
# whose input files are small enough to ship with the package: the inputs
# are in data/cases/in, Stata's results in data/cases/stata (<id>.meta:
# the stored results and the variables; <id>.csv: the data, the periods as
# 2020, 2020-Q1, 2020-M1, 2020-01-31, ...). The comparison is that of
# compare.py of the reference: the same results, names, types and labels,
# and the same cells up to a relative difference of 1e-10.

DATA  = pathlib.Path(__file__).parent / "data" / "cases"
CASES = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
KEYS  = ["N", "N_g", "T", "header", "nonnumeric", "duplicates", "first",
         "last", "freq", "layout", "varlist", "timevar", "panelvar", "keep",
         "encoding", "delimiter"]


def _meta(path):
    m, v = {}, []
    for line in path.read_text(encoding="utf-8").splitlines():
        p = line.split("\t")
        if p[0] == "var":
            p += [""] * (4 - len(p))
            v.append((p[1], "str" if p[2].startswith("str") else "num", p[3]))
        elif p:
            m[p[0]] = p[1] if len(p) > 1 else ""
    return m, v


def _label(v, freq):
    if isinstance(v, str):
        return v
    if freq == "yearly":
        return str(int(v))
    d = pd.Timestamp(v)
    if freq == "daily":
        return d.strftime("%Y-%m-%d")
    if freq == "half-yearly":
        return f"{d.year}-H{(d.month - 1) // 6 + 1}"
    if freq == "quarterly":
        return f"{d.year}-Q{(d.month - 1) // 3 + 1}"
    if freq == "monthly":
        return f"{d.year}-M{d.month}"
    return f"{d.year}-W{(d.day_of_year - 1) // 7 + 1}"


def _cell(v):
    if isinstance(v, str):
        return v
    if v is None or pd.isna(v):
        return ""
    return format(float(v), ".17g")


def _same(a, b):
    if a == b:
        return True
    try:
        x, y = float(a), float(b)
    except ValueError:
        return False
    if math.isnan(x) or math.isnan(y):
        return False
    return abs(x - y) <= 1e-10 * max(1.0, abs(x), abs(y))


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_case_agrees_with_stata(case):
    ref, rv = _meta(DATA / "stata" / (case["id"] + ".meta"))
    path = DATA / "in" / case["file"]
    if ref["rc"] != "0":
        with pytest.raises(PanelImportError) as e:
            with contextlib.redirect_stdout(io.StringIO()):
                panelimport(path, type=case["type"], **case["options"])
        assert str(e.value.code) == ref["rc"]
        return
    with contextlib.redirect_stdout(io.StringIO()):
        df = panelimport(path, type=case["type"], **case["options"])
    s = df.attrs["panelimport"]
    for k in KEYS:
        got = " ".join(s[k]) if isinstance(s[k], list) else str(s[k])
        assert got == ref.get(k, ""), k
    assert list(df.columns) == [v[0] for v in rv]
    for (name, typ, lab), col in zip(rv, df.columns):
        assert ("str" if df[col].dtype == object else "num") == typ, name
        assert df.attrs["labels"][col] == lab, name
    with open(DATA / "stata" / (case["id"] + ".csv"), encoding="utf-8",
              newline="") as f:
        rows = list(csv.reader(f))[1:]
    assert len(rows) == len(df)
    tv = s["timevar"]
    cols = [[_label(v, s["freq"]) for v in df[c]] if c == tv else
            [_cell(v) for v in df[c]] for c in df.columns]
    for i, (a, b) in enumerate(zip(rows, zip(*cols))):
        for j, (x, y) in enumerate(zip(a, b)):
            assert _same(x, y), (i, df.columns[j], x, y)
