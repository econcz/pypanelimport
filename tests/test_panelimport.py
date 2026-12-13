import datetime as dt
import pathlib

import numpy  as np
import pandas as pd
import pytest

import panelimport as pi
from panelimport import panelimport, PanelImportError
from panelimport.periods import per, perv, strtoreal, tdisplay, tlabel
from panelimport.readers import parse_delimited, xlnum, g21, Workbook
from panelimport.panelimport import _name, _dedup

# Examples of the help of Stata's xtimportu 2.0.2 (the files were created
# by the Stata code of the help in Stata 19, and the expected results are
# Stata's), the readers as Stata's import commands and the options.

DATA = pathlib.Path(__file__).parent / "data"
EX   = DATA / "examples"
IN   = DATA / "cases" / "in"


def run(path, **kw):
    return panelimport(path, quiet=True, **kw)


# examples of the help ------------------------------------------------------
def test_example1_wide_excel_float():
    df = run(EX / "grunfeld.xlsx", generate="invest", float=True)
    s  = df.attrs["panelimport"]
    assert (s["N"], s["N_g"], s["T"], s["header"]) == (200, 10, 20, 1)
    assert list(df.columns) == ["unit", "year", "invest"]
    assert df["invest"].dtype == np.float32
    assert df["unit"].dtype == np.int64
    assert df["year"].tolist()[:3] == [1935, 1936, 1937]
    np.testing.assert_allclose(df["invest"][:3], [317.6, 391.8, 410.6],
                               rtol=1e-6)


def test_example2_semicolons_decimal_commas(capsys):
    df = panelimport(EX / "gdp.csv", dpcomma=True)
    out = capsys.readouterr().out
    assert out == ("(wide table, header in row 2: 2 unit(s), 3 quarterly "
                   "period(s) 2020q1-2020q3, 1 variable(s), 6 "
                   "observations)\n")
    assert df["unit"].tolist() == ["Austria"] * 3 + ["Czechia"] * 3
    assert df["quarter"].tolist()[:3] == [pd.Timestamp("2020-01-01"),
                                          pd.Timestamp("2020-04-01"),
                                          pd.Timestamp("2020-07-01")]
    np.testing.assert_allclose(df["value"], [-2.4, -11.8, 11.3, -3.1, -8.9,
                                             np.nan])


def test_example3_two_row_header():
    df = run(EX / "quarters.xlsx")
    assert df.attrs["panelimport"]["first"] == "2020q1"
    assert df.attrs["panelimport"]["last"] == "2021q2"
    assert df["value"].tolist() == list(map(float, range(1, 13)))
    assert df["unit"].tolist() == ["North"] * 6 + ["South"] * 6


def test_example4_long_daily():
    df = run(EX / "sp500.csv")
    s  = df.attrs["panelimport"]
    assert (s["layout"], s["freq"], s["N"]) == ("long", "daily", 248)
    assert (s["first"], s["last"]) == ("02jan2001", "31dec2001")
    assert list(df.columns) == ["date", "open", "close"]
    assert df["date"][0] == pd.Timestamp("2001-01-02")
    np.testing.assert_allclose(df.loc[1, ["open", "close"]].astype(float),
                               [1283.27, 1347.5601])


def test_example5_weo_text_with_xls_extension(capsys):
    df = panelimport(EX / "weo.xls")
    assert "is a text file; it is read as delimited" in capsys.readouterr().out
    assert list(df.columns) == ["weocountrycode", "iso", "weosubjectcode",
                                "estimatesstartafter", "year", "value"]
    assert df.attrs["panelimport"]["panelvar"] == ["weocountrycode", "iso",
                                                   "weosubjectcode"]
    df = run(EX / "weo.xls", panel="iso", keep="country",
             series="weosubjectcode", labels=["subjectdescriptor", "units"])
    assert list(df.columns) == ["unit", "country", "year", "lur",
                                "ngdp_rpch"]
    assert df.attrs["labels"]["lur"] == ("Unemployment rate; Percent of "
                                         "total labor force")
    np.testing.assert_allclose(df["lur"], [2.6, 2.8, 6.7, np.nan])


def test_example6_regex_encode():
    df = run(EX / "weo.xls", regex="CZE|SVK", encode="Czechia|Slovakia",
             panel="iso", series="weosubjectcode")
    assert df["unit"].tolist() == ["Czechia", "Czechia", "Slovakia",
                                   "Slovakia"]
    s = df.attrs["panelimport"]
    assert (s["encoding"], s["delimiter"], s["varlist"]) ==                    \
           ("utf-8", "tab", ["lur", "ngdp_rpch"])


# readers -------------------------------------------------------------------
def test_quotes_as_stata_import_delimited():
    # the results of Stata 19's import delimited, bindquote(strict)
    text = ('h1,h2,h3\n"a"  ,b,c\n  "a",b,c\n"a""",b,c\n"",x,y\n'
            '"a"b"c",d,e\nab"c"d,e,f\n"a""b",x,y\nab""c,x,y\n'
            '"a"",b",x,y\n"a,b"c,d,e\n')
    first = [r[0] for r in parse_delimited(text, ",")]
    assert first == ["h1", 'a"  ', '  "a"', 'a"', "", 'a"b"c', 'ab"c"d',
                     'a"b', 'ab""c', 'a",b', 'a,b"c']
    # empty lines are skipped, blank lines are rows, quotes bind lines
    assert parse_delimited('a,b\n\n   \n"x\ny",z\r\n\r\n1,2', ",") ==         \
           [["a", "b"], ["   "], ["x\ny", "z"], ["1", "2"]]


def test_excel_cells_as_stata_import_excel():
    assert [xlnum(v) for v in (2019, 0.1, 1 / 3, -8.7, 0.000012345, True)] ==  \
           ["2019", ".1", ".3333333333333333", "-8.699999999999999",
            ".000012345", "1"]
    G, vn = Workbook(IN / "syn2" / "dates.xlsx").grid()
    assert G[2] == ["id", "3/31/2020", "6/30/2020", "9/30/2020"]
    assert vn == ["A", "B", "C", "D"]
    G, vn = Workbook(IN / "syn2" / "dates.xlsx").grid(cellrange="B3:D4")
    assert vn == ["B", "C", "D"] and G[1] == ["1", "2", "3"]


def test_dta_numbers_and_dates(tmp_path):
    assert g21(0.1) == ".1000000000000000056" and g21(-0.5) == "-.5"
    d = pd.DataFrame({"id": ["A", "A", "B", "B"],
                      "d": pd.to_datetime(["2020-01-01", "2020-04-01"] * 2),
                      "x": [1.5, 2.5, 3.5, 4.5]})
    f = tmp_path / "q.dta"
    d.to_stata(f, write_index=False, convert_dates={"d": "td"})
    df = run(f)
    s  = df.attrs["panelimport"]
    assert (s["layout"], s["freq"], s["header"]) == ("long", "quarterly", 0)
    assert df["x"].tolist() == [1.5, 2.5, 3.5, 4.5]


def test_encoding_and_delimiter_detection():
    df = run(IN / "syn2" / "latin1.csv")
    assert df.attrs["panelimport"]["encoding"] == "latin1"
    assert df.attrs["labels"]["unit"] == "país"
    df = run(IN / "syn2" / "utf16be_nobom.txt")
    assert (df.attrs["panelimport"]["encoding"],
            df.attrs["panelimport"]["delimiter"]) == ("utf-16be", "tab")
    # given options are used and not reported, as in Stata
    df = run(IN / "syn" / "semi.csv", delimiter=";", encoding="utf-8")
    assert (df.attrs["panelimport"]["encoding"],
            df.attrs["panelimport"]["delimiter"]) == ("", "")


# periods ---------------------------------------------------------------------
@pytest.mark.parametrize("cell,expected", [
    ("2020", (2020, 1)), ("2020e", (2020, 1)), ("2020*", (2020, 1)),
    ("2020.0", (2020, 1)), ("2020 (p)", (2020, 1)),
    ("2020H1", (120, 2)), ("S2 2020", (121, 2)), ("1H 2020", (120, 2)),
    ("2020Q1", (240, 4)), ("2020-Q2", (241, 4)), ("Q3 2020", (242, 4)),
    ("1Q2020", (240, 4)), ("2020K1", (240, 4)), ("2020T1", (240, 4)),
    ("I 2020", (240, 4)), ("2020 IV", (243, 4)),
    ("2020M01", (720, 12)), ("2020-01", (720, 12)), ("01/2020", (720, 12)),
    ("Jan 2020", (720, 12)), ("January 2020", (720, 12)),
    ("Jan-20", (720, 12)), ("2020 March", (722, 12)), ("Sept 2020", (728, 12)),
    ("2020W05", (3124, 52)), ("W5 2020", (3124, 52)), ("2020W53", (None, None)),
    ("2020-01-31", (21945, 365)), ("31/01/2020", (21945, 365)),
    ("1/31/2020", (21945, 365)), ("31.01.2020", (21945, 365)),
    ("31jan2020", (21945, 365)), ("January 31, 2020", (21945, 365)),
    ("2013/14", (2013, 1)), ("2000/01", (480, 12)), ("leden 2020", (None, None)),
    ("1599", (None, None)), ("Total", (None, None)),
])
def test_period_parser(cell, expected):
    assert per(cell, 0, "") == expected


def test_days_become_lower_frequencies():
    P = perv(["1/1/1991", "1/1/1992", "1/1/1993"], "", None)
    assert P == [(1991, 1), (1992, 1), (1993, 1)]
    P = perv(["3/31/2020", "6/30/2020", "9/30/2020"], "", None)
    assert [p[1] for p in P] == [4, 4, 4]
    P = perv(["2019/20", "2020/21"], "", None)              # fiscal years
    assert P == [(2019, 1), (2020, 1)]
    assert tdisplay(3124, 52) == "2020w5" and tlabel(3124, 52) == "2020-W5"
    assert tdisplay(21945, 365) == "31jan2020"


def test_strtoreal_as_stata():
    assert [strtoreal(s) for s in ("+5", " 5 ", "1e3", "1d3", ".5", "5.",
                                   "inf", "1_0", "0x10", "-.5e-2", "1e400",
                                   "١٢")] ==                                  \
           [5.0, 5.0, 1000.0, 1000.0, 0.5, 5.0, None, None, None, -0.005,
            None, None]


def test_names():
    assert _name("1 AUD", "v1") == "aud"
    assert _name("Country/Series-specific Notes", "v1") ==                    \
           "countryseriesspecificnotes"
    assert _name("2019", "v3") == "v3" and _name("if", "v2") == "v2"
    assert _name("str12", "v2") == "v2" and _name("Země", "v1") == "země"
    assert _dedup(["id", "id", "year"], []) == ["id", "id_2", "year"]


# options ---------------------------------------------------------------------
def test_tstring_and_postformat():
    df = run(IN / "syn" / "x1.xlsx", tstring=True,
             postformat=lambda d: d[d["unit"] != "Belgium"])
    assert df["year"].tolist()[:3] == ["2010", "2011", "2012"]
    assert df.attrs["panelimport"]["N"] == 9 and len(df) == 6
    df = run(IN / "syn" / "two.csv", tstring=True)
    assert df["quarter"].tolist()[:2] == ["2020-Q1", "2020-Q2"]


def test_preformat_and_positional_periods():
    df = run(IN / "syn" / "pos.csv", tfrequency="Q",
             preformat=lambda g: g.drop(columns="v6"))
    assert df["quarter"].tolist()[4] == pd.Timestamp("2021-01-01")
    with pytest.raises(PanelImportError) as e:
        run(IN / "syn" / "pos.csv", tfrequency="Q")
    assert e.value.code == 198 and "more than 4 columns for 2020" in        \
           e.value.message


def test_values_missing_ignore_percent_tostring(tmp_path):
    f = tmp_path / "v.csv"
    f.write_text('id,2019,2020,2021\nA,"$1,234.5",n.v.,12.3 p\nB,(2),5%,-\n',
                 encoding="utf-8")
    df = run(f, ignore="$", missing="n.v.", percent=True)
    np.testing.assert_allclose(df["value"], [12.345, np.nan, 0.123, -0.02,
                                             0.05, np.nan])
    assert df.attrs["panelimport"]["nonnumeric"] == 0
    df = run(f, tostring=True)
    assert df["value"].tolist()[:2] == ["$1,234.5", "n.v."]
    with pytest.raises(PanelImportError):
        run(f, tostring=True, percent=True)


def test_aggregate_and_tfrequency():
    a = run(IN / "fred" / "z" / "monthly.csv", tfrequency="Y",
            aggregate="mean")
    b = run(IN / "fred" / "z" / "monthly.csv", tfrequency="Y")
    assert a.attrs["panelimport"]["duplicates"] == 868
    assert a.columns.tolist() == b.columns.tolist()
    assert not np.allclose(a.iloc[:, 1], b.iloc[:, 1], equal_nan=True)
    with pytest.raises(PanelImportError):
        run(IN / "fred" / "z" / "monthly.csv", aggregate="median")


def test_timevar_panel_noempty_and_generate():
    df = run(IN / "ecb" / "eur.csv", panel="currency", timevar="time_period",
             generate="eur")
    assert df.attrs["panelimport"]["varlist"] == ["eur"]
    df = run(IN / "syn2" / "allmiss.csv", noempty=True)
    assert len(df) == 0 and df.attrs["panelimport"]["N_g"] == 2


def test_errors():
    with pytest.raises(PanelImportError) as e:
        run(IN / "imf" / "ifs.csv")
    assert e.value.code == 610
    with pytest.raises(PanelImportError) as e:
        run(IN / "syn2" / "czmon.csv")
    assert e.value.code == 459
    with pytest.raises(PanelImportError) as e:
        run(IN / "syn" / "r.csv", panel="nope")
    assert e.value.code == 111 and e.value.message ==                         \
           "panelvar(): column nope not found"
    with pytest.raises(PanelImportError) as e:
        run(IN / "syn" / "long.csv", series="iso")
    assert e.value.code == 198
    with pytest.raises(PanelImportError):
        run(IN / "syn" / "r.csv", tfrequency="X")


def test_columns_by_letter_position_and_header():
    a = run(IN / "syn" / "rx.csv", panel="a")
    b = run(IN / "syn" / "rx.csv", panel="v1")
    c = run(IN / "syn" / "rx.csv", panel="Country")
    assert a.equals(b) and b.equals(c)


def test_header_text_as_column_and_detected_decimal_commas(capsys):
    df = run(EX / "weo.xls", panel=["ISO"], series=["WEO Subject Code"])
    assert df.columns.tolist() == ["unit", "year", "lur", "ngdp_rpch"]
    df = panelimport(EX / "gdp.csv")
    assert capsys.readouterr().out.endswith(
        "note: commas were read as decimal separators (no cell has a "
        "decimal point)\n")
    assert df["value"].tolist()[:2] == [-2.4, -11.8]


# regressions of 2.0.2 (the cases of xtimportu 2.0.2 in Stata 19; the files
# are in data/regress) -------------------------------------------------------
RG = DATA / "regress"


@pytest.mark.parametrize("file,kw", [
    ("repro_no_dates.csv", dict(panel="id", timevar="obs")),
    ("repro_no_dates.csv", dict(timevar="obs", tfrequency="Y")),
    ("mask_ymd.csv", dict(timevar="obs")),
])
def test_time_column_without_periods(file, kw):
    with pytest.raises(PanelImportError) as e:
        run(RG / file, **kw)
    assert e.value.code == 459 and e.value.message ==                         \
           "no time periods found in the time column"
    assert str(e.value).endswith(" (r(459))")


def test_compact_dates_with_tformat_are_days():
    df = run(RG / "mask_ymd.csv", timevar="obs", tformat="YMD")
    assert df.attrs["panelimport"]["freq"] == "daily"
    assert df["date"].tolist()[0] == pd.Timestamp("2024-02-28")


@pytest.mark.parametrize("file", ["repro_mid.csv", "repro_reverse.csv"])
def test_long_header_before_frequency_selection(file, capsys):
    df = panelimport(RG / file, panel="id", timevar="obs", tfrequency="M")
    out = capsys.readouterr().out
    assert out == ("note: 1 row(s) of other frequencies left out\n"
                   "(long table, header in row 1: 1 unit(s), 2 monthly "
                   "period(s) 2020m1-2020m2, 1 variable(s), 2 observations)"
                   "\n")
    assert df.columns.tolist() == ["unit", "month", "price"]
    assert df["unit"].tolist() == ["X", "X"]
    assert df["price"].tolist() == [2.0, 3.0]


@pytest.mark.parametrize("kw", [{}, dict(panel=["iso", "type"],
                                         timevar="when", tstring=True,
                                         noempty=True)])
def test_long_header_with_mixed_frequencies(kw):
    df = run(RG / "mixed_long.csv", **kw)
    s  = df.attrs["panelimport"]
    assert (s["N"], s["N_g"], s["T"], s["header"], s["duplicates"]) ==       \
           (4, 2, 2, 1, 2)
    assert (s["first"], s["last"], s["freq"]) == ("2020m2", "2020m10",
                                                  "monthly")
    assert df["sales"].tolist() == [4.0, 6.0, 2.0, 3.0]
    assert df["cost"].tolist() == [4.25, 6.5, 3.25, 5.5]


def test_long_header_with_invalid_dates():
    df = run(RG / "bad_date.csv", timevar="d", tformat="YMD")
    s  = df.attrs["panelimport"]
    assert (s["header"], s["first"], s["last"]) == (1, "28feb2023",
                                                    "29feb2024")
    assert df["flow"].tolist() == [2.0, 4.0]
    df = run(RG / "bad_date.csv", timevar="d", tstring=True)
    assert df.attrs["panelimport"]["header"] == 1
    assert df["unit"].tolist() == ["N", "N"]


@pytest.mark.parametrize("kw", [dict(tfrequency="Y"),
                                dict(tfrequency="Y", aggregate="sum"),
                                dict(tfrequency="Q")])
def test_weeks_cannot_become_lower_frequencies(kw):
    with pytest.raises(PanelImportError) as e:
        run(RG / "repro_week2y.csv", panel="id", timevar="obs", **kw)
    f = "yearly" if kw["tfrequency"] == "Y" else "quarterly"
    assert e.value.code == 459 and e.value.message ==                         \
           f"weekly periods cannot be converted to {f} periods"


def test_wide_table_with_one_selected_period():
    df = run(RG / "repro_year2.csv", tfrequency="Y")
    assert df["unit"].tolist() == ["E", "W"]
    assert df["year"].tolist() == [2021, 2021]
    assert df["value"].tolist() == [3.0, 9.0]


@pytest.mark.parametrize("file,eol", [("repro_crlfonly.csv", "\r\n"),
                                      ("repro_lfonly.csv", "\n")])
def test_line_breaks_in_quoted_cells_as_in_the_file(file, eol):
    df = run(RG / file, panel="id", keep="nm")
    assert df["nm"].tolist() == [f"a{eol}b"] * 2 + [f"c{eol}d"] * 2
    assert df["value"].tolist() == [1.0, 2.0, 3.0, 4.0]


def test_header_only_file():
    with pytest.raises(PanelImportError) as e:
        run(RG / "header.csv")
    assert e.value.code == 2000 and e.value.message ==                        \
           "no data rows below the header"


@pytest.mark.parametrize("file", ["corrupt.xlsx", "broken.xls"])
def test_corrupt_workbook(file):
    with pytest.raises(PanelImportError) as e:
        run(RG / file)
    assert e.value.code == 603 and str(e.value).endswith(" (r(603))")


def test_error_codes_in_the_text(tmp_path):
    with pytest.raises(PanelImportError) as e:
        run(EX / "grunfeld.xlsx", sheet="Not present")
    assert e.value.code == 601
    assert str(e.value) == "worksheet Not present not found (r(601))"
    with pytest.raises(PanelImportError) as e:
        run(tmp_path / "missing.csv")
    assert e.value.code == 601 and str(e.value).endswith(" (r(601))")
    f = tmp_path / "bad.dta"
    f.write_bytes(b"not a Stata dataset")
    with pytest.raises(PanelImportError) as e:
        run(f)
    assert e.value.code == 610
    assert e.value.as_dict()["code"] == 610


@pytest.mark.parametrize("total_first", [False, True])
def test_daily_fallback_by_unit_and_period(tmp_path, total_first):
    f = tmp_path / "overlap.csv"
    rows = ["X,2024-02-28,2", "X,2024-02-29,3", "X,2024,5"]
    if total_first:
        rows.reverse()
    rows.extend(["X,2025-03-04,8", "Y,2024-02-28,4", "Y,2024-02-29,7"])
    f.write_text("note,,\n" * 20 + "id,Obs.,price\n" + "\n".join(rows))
    opts = dict(panel="id", timevar="obs", tfrequency="Y")
    df = run(f, **opts, aggregate="sum")
    assert df.attrs["panelimport"]["header"] == 21
    assert df.attrs["panelimport"]["duplicates"] == 1
    assert df["price"].tolist() == [5, 8, 11]
    assert run(f, **opts)["price"].tolist() == [5, 8, 4]


@pytest.mark.parametrize("cr", ["A0", "B2:A2", "A1:Z9999", "A:C", "A1:"])
def test_bad_excel_range(cr):
    with pytest.raises(PanelImportError) as e:
        run(EX / "grunfeld.xlsx", cellrange=cr)
    assert e.value.code == 198


def test_mixed_breaks_in_one_cell(tmp_path):
    f = tmp_path / "breaks.csv"
    f.write_bytes(b'id,nm,2020,2021\nA,"a\rb\r\nc\nd",1,2\n')
    assert run(f, panel="id", keep="nm")["nm"].tolist() == ["a\rb\r\nc\nd"] * 2


@pytest.mark.parametrize("file", ["ghost_0_2021.csv", "ghost_22_memo.csv"])
def test_observation_is_not_a_header(file):
    with pytest.raises(PanelImportError) as e:
        run(RG / file, timevar="ghost")
    assert e.value.code == 111


def test_last_matching_header_across_columns():
    df = run(RG / "moved.csv", timevar="obs", panel="id")
    assert df.attrs["panelimport"]["header"] == 3
    assert df["year"].tolist() == [2024]
    assert df["price"].tolist() == [5]


@pytest.mark.parametrize("file", ["offset.xls", "offset.xlsx"])
def test_absolute_excel_coordinates(file):
    for opts in ({}, {"cellrange": ":E8"}, {"cellrange": "C5:E8"}):
        df = run(RG / file, panel="C", **opts)
        assert df.attrs["panelimport"]["header"] == 1
        assert df["value"].tolist() == [11, 12, 21, 22]
    for cr, code in [("B4:E8", 198), ("C5:E5", 2000)]:
        with pytest.raises(PanelImportError) as e:
            run(RG / file, cellrange=cr)
        assert e.value.code == code


def test_excel_blank_first_row():
    for cr in [":C3", "A2", "A2:C3"]:
        df = run(RG / "row2.xlsx", cellrange=cr)
        assert df.attrs["panelimport"]["header"] == 1
        assert df["value"].tolist() == [2, 3]
    with pytest.raises(PanelImportError) as e:
        run(RG / "row2.xlsx", cellrange="A1")
    assert e.value.code == 198


def test_version():
    assert pi.__version__ == "2.0.4"
