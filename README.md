# pypanelimport — Import Time Series and Panel Data from Non-Trivial Spreadsheets and Text Files

**pypanelimport** imports time series and panel data from tables that `pandas.read_excel()` or `pandas.read_csv()` alone do not turn into a panel: tables with titles, notes and footers around the data, periods in the header ("wide" tables) or in a column ("long" tables), headers of two rows (years over quarters or months), merged cells, identifiers in several columns, several series in one table, missing-value codes such as `n/a` or `--`, thousands separators and decimal commas. The result has one row per unit and period: the identifiers (a single one is named `unit`), a time variable named `year`, `halfyear`, `quarter`, `month`, `week` or `date`, and one or more value variables, sorted by the units and the time. Its first aim is the export files of the IMF World Economic Outlook database (tab-delimited UTF-16 text with an .xls extension); the downloads of the World Bank, Eurostat (TSV and SDMX-CSV), the OECD, the ECB, the BIS, FRED, the Bank of England, the ONS, the ILO, Our World in Data, the EIA and the Czech National Bank are read without preparation.

Version 2.0.2 is the Python port of Stata's [`xtimportu`](https://github.com/econcz/stata-xtimportu) 2.0.2. The same importer is available in R ([rpanelimport](https://github.com/econcz/rpanelimport) 2.0.2), Julia ([PanelImport.jl](https://github.com/econcz/PanelImport.jl) 2.0.2) and MATLAB/GNU Octave ([mpanelimport](https://github.com/econcz/mpanelimport) 2.0.2), each with the function `panelimport()` and the same arguments (see [Correspondence with Stata, R, Julia and MATLAB](#correspondence-with-stata-r-julia-and-matlab)). They read the same files into the same units, periods, values and labels, and their READMEs and help files contain the same examples with their output. pypanelimport complements [pypanelauto](https://github.com/econcz/pypanelauto) and [pypanelrev](https://github.com/econcz/pypanelrev), which work on panels in long format. Changes between versions are listed in [CHANGELOG.md](https://github.com/econcz/pypanelimport/blob/main/CHANGELOG.md).

## Contents

- [Installation](#installation)
- [Quick Start](#quick-start)
- [How pypanelimport Works](#how-pypanelimport-works): [In Plain Terms](#in-plain-terms), [The Algorithm](#the-algorithm), [Names and Labels](#names-and-labels), [Notes and the Summary Line](#notes-and-the-summary-line)
- [Examples](#examples):
  [1. A Wide Excel Sheet](#1-a-wide-excel-sheet-one-column-per-year),
  [2. Decimal Commas, Titles and Notes](#2-a-semicolon-delimited-file-with-a-title-decimal-commas-and-a-note),
  [3. A Header of Two Rows](#3-a-header-of-two-rows-years-over-quarters),
  [4. A Long Table of Daily Data](#4-a-long-table-of-daily-data),
  [5. The IMF World Economic Outlook](#5-the-layout-of-the-imf-world-economic-outlook-database),
  [6. Selecting and Renaming Units](#6-selecting-and-renaming-units-and-the-stored-results),
  [7. Eurostat TSV](#7-a-eurostat-tsv-file),
  [8. Aggregation of a Long Table](#8-monthly-data-as-yearly-averages),
  [9. Periods as Strings](#9-periods-as-strings-tstring),
  [10. A Long SDMX-CSV Table](#10-a-long-sdmx-csv-table-with-several-units),
  [11. Messy Values](#11-titles-notes-and-messy-values),
  [12. Positional Periods and `preformat`](#12-positional-periods-tfrequency-and-preformat),
  [13. Daily Exchange Rates as Monthly Data](#13-daily-exchange-rates-as-monthly-data),
  [14. Errors and Unknown Period Labels](#14-errors-and-unknown-period-labels),
  [15. Reported Totals](#15-reported-totals-and-daily-observations),
  [16. Excel Ranges](#16-checking-an-excel-range)
- [User Reference](#user-reference): [`panelimport()`](#the-function-panelimport), [the result](#the-result), [the stored results](#the-stored-results-dfattrspanelimport), [`PanelImportError`](#the-exception-panelimporterror)
- [Warnings and Troubleshooting](#warnings-and-troubleshooting): [Notes](#notes), [Errors](#errors-panelimporterror)
- [Correspondence with Stata, R, Julia and MATLAB](#correspondence-with-stata-r-julia-and-matlab)
- [Agreement with Stata](#agreement-with-stata)
- [Limitations](#limitations)
- [What's New in 2.0.2](#whats-new-in-202) · [What's New in 2.0.0](#whats-new-in-200)
- [Citing](#citing)
- [Acknowledgments](#acknowledgments) · [License](#license)

## Installation

```bash
pip install pypanelimport
```

The package requires Python ≥ 3.11 (tested on Python 3.11, 3.12 and 3.13) and depends on NumPy ≥ 2.0, pandas ≥ 2.2, openpyxl ≥ 3.1 (.xlsx, .xlsm) and xlrd ≥ 2.0 (the old binary .xls), which are installed automatically. Stata datasets (.dta) are read with pandas.

The files of the examples are in the folder `tests/data` of the repository, which is not part of the installed package; clone the repository to run the examples as they are (the [Quick Start](#quick-start) creates its own file):

```bash
git clone https://github.com/econcz/pypanelimport
cd pypanelimport
python -m pip install . pytest
python -m pytest            # the tests, the reference cases and the docstring examples
```

## Quick Start

A semicolon-delimited file with a title, decimal commas, a missing-value code and a note below the data, imported as a panel of two countries and three quarters:

```python
import os
import tempfile
from panelimport import panelimport

f = os.path.join(tempfile.mkdtemp(), "gdp.csv")
with open(f, "w", encoding="utf-8") as h:
    h.write("Table 1. Real GDP growth, percent\n\n"
            "Country;2020Q1;2020Q2;2020Q3\n"
            "Austria;-2,4;-11,8;11,3\n"
            "Czechia;-3,1;-8,9;n/a\n\n"
            "Note: preliminary\n")

df = panelimport(f)
df
df.attrs["labels"]
df.attrs["panelimport"]
```

```text
(wide table, header in row 2: 2 unit(s), 3 quarterly period(s) 2020q1-2020q3, 1 variable(s), 6 observations)
note: commas were read as decimal separators (no cell has a decimal point)
      unit    quarter  value
0  Austria 2020-01-01   -2.4
1  Austria 2020-04-01  -11.8
2  Austria 2020-07-01   11.3
3  Czechia 2020-01-01   -3.1
4  Czechia 2020-04-01   -8.9
5  Czechia 2020-07-01    NaN
{'unit': 'Country', 'quarter': '', 'value': ''}
{'N': 6, 'N_g': 2, 'T': 3, 'header': 2, 'nonnumeric': 0, 'duplicates': 0, 'first': '2020q1', 'last': '2020q3', 'freq': 'quarterly', 'layout': 'wide', 'varlist': ['value'], 'timevar': 'quarter', 'panelvar': ['unit'], 'keep': [], 'encoding': 'utf-8', 'delimiter': ';'}
```

The title, the empty lines and the note are left out, the quarters `2020Q1`, ... become the first days of the quarters, `n/a` is a missing value, and the decimal commas are detected (the file is delimited by semicolons, and no number has a decimal point). The summary line and the notes are printed (`quiet=True` suppresses them); the original header `Country` is the label of `unit`, and the results that Stata's `xtimportu` stores in `r()` are in `df.attrs["panelimport"]`.

## How pypanelimport Works

### In Plain Terms

Statistical offices and international organizations publish tables for people, not for programs: a title above the table, the years across the top, the countries down the side, a footnote below, `n/a` or `..` for missing values, perhaps a second header row with the quarters of every year, or the series of several indicators stacked in one sheet. pypanelimport reads such a file as a grid of strings, as a person would look at it, finds the row with the time periods (or the column of dates of a long table), the identifiers to its left, the rows of data below it and the numbers in them, and returns a tidy panel in long format, ready for `groupby()`, `statsmodels` or a merge with other panels.

### The Algorithm

1. **Reading.** The file is read as a grid of strings: Excel as Stata's `import excel, allstring` (numbers with up to 16 significant digits, date cells as dates), delimited text as Stata's `import delimited` with all columns as strings, and a Stata dataset with its variable names as the first row. For delimited text, the encoding (UTF-8, UTF-16 with or without a byte-order mark, Latin-1) and the delimiter (tab, semicolon, pipe or comma) are detected unless `encoding` or `delimiter` is given; quoted cells may contain line breaks, which are kept as in the file (CR LF, LF or CR). A file with an Excel extension that is not a workbook is read as delimited text, and an HTML or XML file (e.g. an error page saved under the name of a data file) is rejected. Without `sheet`, a workbook whose first sheet has no periods (e.g. a README or contents sheet) is read from the next sheet that has them. Empty rows and columns are dropped.
2. **Periods.** A cell is a period if it reads as a year (`2020`, `2020e`, `2020*`, a fiscal year `2019/20`, which is its first year), a half year (`2020H1`, `2020S2`, `H1 2020`, `1H 2020`), a quarter (`2020Q1`, `2020-Q1`, `Q1 2020`, `1Q2020`, `2020K1`, `2020T1`, `I 2020`, `2020 IV`), a month (`2020M01`, `2020-01`, `01/2020`, `Jan 2020`, `January 2020`, `Jan-20`, `2020 March`), a week (`2020W05`, `W5 2020`) or a day (`2020-01-31`, `31/01/2020`, `1/31/2020`, `31.01.2020`, `31jan2020`, `January 31, 2020`, `21-Mar-76` as Excel shows `d-mmm-yy`, with the years 00–50 as 2000–2050). The order of day and month is taken from the cells that show it (a value above 12); otherwise day-month-year for dots and, for slashes or dashes, the order that makes every date the first of a month, then month-day-year. Days that are all first (or all last) days of months become months, quarters, half years or years (e.g. 1/1/1991, 1/1/1992, ... are years). With `tformat`, the cells are read with the mask instead; with `tfrequency`, days can be converted to years, half years, quarters or months.
3. **Layout.** Among the first 100 rows, the header is the row with the most distinct periods, or a row of years with a row of sub-periods below it (`Q1`, `H1`, `M01`, `Jan`, `I`–`IV`), where a year extends over the empty (merged) cells to its right. Among the first 500 rows, the time column is the column whose cells are mostly periods with the most distinct ones. The table is wide if the header has at least two periods and at least as many as the time column; otherwise it is long. `timevar` makes it long.
4. **Wide tables.** The columns of the chosen frequency are kept (columns of other frequencies, such as annual totals next to quarters, are left out). With `tfrequency="Q"` (or `"H"`, `"M"`) and a header of repeated or merged years, the sub-periods are given by the position within each year. The data rows are the rows below the header with at least one number (or missing code) under the periods; titles, notes, footers and repeated headers are left out. The other columns are identifiers named after the header (or the rows above it). A first column that joins several identifiers and the time dimension, as in Eurostat TSV files (`freq,unit,geo\TIME_PERIOD`), is split at the commas.
5. **Long tables.** The rows with a period of the chosen frequency are the data; the header is the row above the first period of any frequency, or the row above it that holds the name given in `timevar`. A time column without any period is an error. Columns that are mostly numbers become value variables; the other columns are identifiers, all of which are kept. With `tfrequency`, periods of a higher frequency (half years, quarters or months, e.g. months for `"Y"`) become periods of that frequency, and `aggregate` combines them. For each unit and period, a reported year, half year, quarter or month takes precedence over daily observations. Where no such row exists, days can be converted to the requested frequency before aggregation. Weeks cannot be converted to these periods, nor days to weeks (459). A named time column can occur at any depth. For a name, `timevar` considers rows with at least two nonempty cells and stops before the first such row containing a recognized period. The last matching header wins, with ties in a row resolved from the left. A name found only in the data gives error 111. Columns of whole numbers that are constant within each unit next to columns that vary (the decimals and the unit multiplier of SDMX files) are kept as identifiers.
6. **Units.** Without `panel`, the units are given by the shortest set of identifier columns that vary, from the left, that identifies the rows (with `series`, together with the series; in a long table, together with the period); constant identifiers, such as the frequency or the unit of an SDMX or Eurostat file, are kept as variables. A repeated row (a unit and period, or a unit, series and period, seen before) is left out, and the first one is kept; in a long table, `aggregate` combines the repeated rows instead. A wide table gives every unit all periods, with missing values where there are none.
7. **Values.** The default codes of missing values are an empty cell, `.`, `n/a`, `na`, `n.a.`, `nan`, `null`, `none`, `-`, `--`, `---`, en and em dashes, `..`, `...`, `x`, `:`, `ND` (no data) and the Excel errors (`#N/A`, `#VALUE!`, `#DIV/0!`, `#REF!`, `#NUM!`), regardless of case, plus those of `missing`. Blanks (also non-breaking), apostrophes and commas between groups of three digits are removed (`1,234.5`, `1 234.5`). Commas are decimal separators (`1,5`, `1.234,5`) under `dpcomma` or, with a note, when no number in the table has a decimal point and either some number can only be read so (`1,5`, `0,123`) or the file is delimited by semicolons or pipes, where `15,278` is 15.278. A Unicode minus is a minus, `(12)` is −12, a trailing `%` is dropped, and a flag of one to three letters after the value (`12.3 p`, as in Eurostat tables) or a trailing `*` is ignored. Any other text is a missing value, and the number of such cells is reported.
8. **Result.** Identifiers whose values are all numbers without leading zeros are numeric (whole numbers as `int64`), other identifiers are strings; the rows are sorted by the units and the time (missing periods last). The original headers are the variable labels, and the results stored by Stata in `r()` are in `df.attrs["panelimport"]`.

### Names and Labels

The names of the columns are created from the header as Stata's variable names: lower case, only letters, digits and underscores (blanks and punctuation are dropped: `WEO Subject Code` gives `weosubjectcode`), leading digits and underscores dropped before a letter (`1 AUD` gives `aud`), at most 32 characters. A header that gives no valid name (empty, a number, a reserved name of Stata such as `in`, `if` or `float`, or `str1`, `str2`, ...) is replaced by `v1`, `v2`, ... (the position of the column in the file). A name taken before gets the suffix `_2`, `_3`, ... (e.g. Eurostat's own `unit` becomes `unit_2` next to the unit variable `unit`). A single unit identifier is named `unit`; several keep their names. The value variable is `value` in a wide table (or `generate`), the column names in a long table, and the values of `series` (prefixed by `generate` if given) with `series`.

The original header of every column is its label in `df.attrs["labels"]` (at most 80 characters, as in Stata; the time variable has an empty label); with `series` and `labels`, the label of each series joins the values of the `labels` columns with `"; "`. Every option that names columns (`panel`, `keep`, `series`, `labels`, `timevar`) accepts the created name, the original header (e.g. `"WEO Subject Code"`), the Excel letter (`"A"`, `"B"`, ...) or `"v1"`, `"v2"`, ... (the position in the file).

### Notes and the Summary Line

Every call prints a summary line, e.g. `(wide table, header in row 2: 2 unit(s), 3 quarterly period(s) 2020q1-2020q3, 1 variable(s), 6 observations)`: the layout, the row of the header in the file (empty rows are not counted, as in Stata), the number of units, the number and range of the periods (in Stata's display: 2019, 2020h1, 1947q1, 2023m1, 2020w5, 01jan2020), the number of value variables and of observations. Notes (see [Notes](#notes)) report what was detected or left out; `quiet=True` suppresses both. The same information is stored in `df.attrs["panelimport"]`.

## Examples

Examples 1–6 are those of the help file of Stata's `xtimportu`; their files, created by the Stata code of the help, are in `tests/data/examples`. Examples 7–14 use files of the reference run in `tests/data/cases/in` (downloads of Eurostat, FRED and the Czech National Bank, and synthetic tables). Run them from the root folder of the repository (see [Installation](#installation)). The outputs below are those of pypanelimport 2.0.2 with pandas 3.1 (the display of data frames may differ slightly with other versions of pandas); Stata gives the same tables and summary lines, and the Stata commands of the reference cases are shown under the examples.

Run this import once before choosing a numbered example. Only Example 6
writes an output file; use a temporary directory for the Stata export.

```python
from panelimport import PanelImportError, panelimport
```

### 1. A Wide Excel Sheet, One Column per Year

Grunfeld's investment data of 10 firms, 1935–1954 (`company`, `1935`, `1936`, ..., `1954`):

```python
from panelimport import panelimport

df = panelimport("tests/data/examples/grunfeld.xlsx", generate="invest", float=True)
df.head(3)
```

```text
(wide table, header in row 1: 10 unit(s), 20 yearly period(s) 1935-1954, 1 variable(s), 200 observations)
   unit  year      invest
0     1  1935  317.600006
1     1  1936  391.799988
2     1  1937  410.600006
```

The values are stored in single precision (`float=True`, float32), as Stata's `float`; the firm numbers are a numeric identifier (`int64`).

Stata: `xtimportu excel grunfeld.xlsx, clear generate(invest) float`.

### 2. A Semicolon-Delimited File with a Title, Decimal Commas and a Note

```text
Table 1. Real GDP growth, percent

Country;2020Q1;2020Q2;2020Q3
Austria;-2,4;-11,8;11,3
Czechia;-3,1;-8,9;n/a

Note: preliminary
```

```python
panelimport("tests/data/examples/gdp.csv", dpcomma=True)
```

```text
(wide table, header in row 2: 2 unit(s), 3 quarterly period(s) 2020q1-2020q3, 1 variable(s), 6 observations)
      unit    quarter  value
0  Austria 2020-01-01   -2.4
1  Austria 2020-04-01  -11.8
2  Austria 2020-07-01   11.3
3  Czechia 2020-01-01   -3.1
4  Czechia 2020-04-01   -8.9
5  Czechia 2020-07-01    NaN
```

The header is in row 2 because the empty line is skipped, as in Stata. Without `dpcomma`, the decimal commas are detected (no number has a decimal point, and the file is delimited by semicolons), with the note *commas were read as decimal separators (no cell has a decimal point)* (see the [Quick Start](#quick-start)).

Stata: `xtimportu delimited gdp.csv, clear dpcomma`.

### 3. A Header of Two Rows, Years over Quarters

`Region | 2020 | | | | 2021 |` over `| Q1 | Q2 | Q3 | Q4 | Q1 | Q2`, with the years in merged cells:

```python
panelimport("tests/data/examples/quarters.xlsx")
```

```text
(wide table, header in row 1: 2 unit(s), 6 quarterly period(s) 2020q1-2021q2, 1 variable(s), 12 observations)
     unit    quarter  value
0   North 2020-01-01    1.0
1   North 2020-04-01    2.0
2   North 2020-07-01    3.0
3   North 2020-10-01    4.0
4   North 2021-01-01    5.0
5   North 2021-04-01    6.0
6   South 2020-01-01    7.0
7   South 2020-04-01    8.0
8   South 2020-07-01    9.0
9   South 2020-10-01   10.0
10  South 2021-01-01   11.0
11  South 2021-04-01   12.0
```

The quarters are the first days of the quarters (`datetime64`); `df["quarter"].dt.quarter` gives their numbers, and `tstring=True` gives strings (Example 9).

Stata: `xtimportu excel quarters.xlsx, clear`.

### 4. A Long Table of Daily Data

The S&P 500 of Stata's `sysuse sp500` (`date`, `open`, `close`):

```python
panelimport("tests/data/examples/sp500.csv").head(3)
```

```text
(long table, header in row 1: 1 unit(s), 248 daily period(s) 02jan2001-31dec2001, 2 variable(s), 248 observations)
        date       open      close
0 2001-01-02  1320.2800  1283.2700
1 2001-01-03  1283.2700  1347.5601
2 2001-01-04  1347.5601  1333.3400
```

A single series has no unit variable; the value variables keep the names of their columns.

Stata: `xtimportu delimited sp500.csv, clear`.

### 5. The Layout of the IMF World Economic Outlook Database

Tab-delimited text with an .xls extension, as the WEO exports (`WEO Country Code`, `ISO`, `WEO Subject Code`, `Country`, `Subject Descriptor`, `Units`, `2020`, `2021`, `Estimates Start After`, and a footer):

```python
panelimport("tests/data/examples/weo.xls")
```

```text
note: tests/data/examples/weo.xls is a text file; it is read as delimited
(wide table, header in row 1: 4 unit(s), 2 yearly period(s) 2020-2021, 1 variable(s), 8 observations)
   weocountrycode  iso weosubjectcode  estimatesstartafter  year  value
0             935  CZE            LUR                 2021  2020    2.6
1             935  CZE            LUR                 2021  2021    2.8
2             935  CZE      NGDP_RPCH                 2021  2020   -5.5
3             935  CZE      NGDP_RPCH                 2021  2021    3.5
4             936  SVK            LUR                 2021  2020    6.7
5             936  SVK            LUR                 2021  2021    NaN
6             936  SVK      NGDP_RPCH                 2021  2020   -3.3
7             936  SVK      NGDP_RPCH                 2021  2021    4.9
```

The units are `weocountrycode`, `iso` and `weosubjectcode` (the shortest set of varying identifiers, from the left, that identifies the rows), and the constant `estimatesstartafter` is kept. One variable per subject, labeled by the descriptor and the units, with the ISO code as the unit:

```python
df = panelimport("tests/data/examples/weo.xls", panel="iso", keep="country",
                 series="weosubjectcode", labels=["subjectdescriptor", "units"])
df
df.attrs["labels"]
```

```text
note: tests/data/examples/weo.xls is a text file; it is read as delimited
(wide table, header in row 1: 2 unit(s), 2 yearly period(s) 2020-2021, 2 variable(s), 4 observations)
  unit          country  year  lur  ngdp_rpch
0  CZE   Czech Republic  2020  2.6       -5.5
1  CZE   Czech Republic  2021  2.8        3.5
2  SVK  Slovak Republic  2020  6.7       -3.3
3  SVK  Slovak Republic  2021  NaN        4.9
{'unit': 'ISO', 'country': 'Country', 'year': '', 'lur': 'Unemployment rate; Percent of total labor force', 'ngdp_rpch': 'Gross domestic product, constant prices; Percent change'}
```

A full WEO export (`WEOOct2025all.xls`) is read in the same way: `panelimport("WEOOct2025all.xls", panel="iso", keep="country", series="weosubjectcode", labels=["subjectdescriptor", "units"])`. The column *Estimates Start After* can be kept with `keep=["country", "estimatesstartafter"]`, and download files of a selection of countries and subjects have the same layout.

Stata: `xtimportu excel weo.xls, clear` and `xtimportu excel weo.xls, clear panelvar(iso) keep(country) series(weosubjectcode) labels(subjectdescriptor units)`.

### 6. Selecting and Renaming Units, and the Stored Results

```python
df = panelimport("tests/data/examples/weo.xls", regex="CZE|SVK", encode="Czechia|Slovakia",
                 panel="iso", series="weosubjectcode", quiet=True)
df
df.attrs["panelimport"]
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as folder:
    df.to_stata(Path(folder) / "weo.dta", write_index=False)
```

```text
       unit  year  lur  ngdp_rpch
0   Czechia  2020  2.6       -5.5
1   Czechia  2021  2.8        3.5
2  Slovakia  2020  6.7       -3.3
3  Slovakia  2021  NaN        4.9
{'N': 4, 'N_g': 2, 'T': 2, 'header': 1, 'nonnumeric': 0, 'duplicates': 0, 'first': '2020', 'last': '2021', 'freq': 'yearly', 'layout': 'wide', 'varlist': ['lur', 'ngdp_rpch'], 'timevar': 'year', 'panelvar': ['unit'], 'keep': [], 'encoding': 'utf-8', 'delimiter': 'tab'}
```

`regex` keeps the rows whose identifiers match it, and `encode` replaces the identifiers matched by its first alternative (`CZE`) with `Czechia` and those of the second (`SVK`) with `Slovakia`.

Stata: `xtimportu excel weo.xls, regex("CZE|SVK") encode("Czechia|Slovakia") panelvar(iso) series(weosubjectcode) saving(weo.dta, replace)`.

### 7. A Eurostat TSV File

The first column joins the identifiers and the time dimension (`freq,unit,na_item,geo\TIME_PERIOD`) and some values carry flags (e.g. `4254930.0 p`, provisional), which are ignored:

```python
panelimport("tests/data/cases/in/es/gdp.tsv", noempty=True).head(3)
```

```text
note: the identifiers joined in column 1 are split at the commas
note: 76 observation(s) without values dropped
(wide table, header in row 1: 4 unit(s), 51 yearly period(s) 1991-2025, 1 variable(s), 128 observations)
  unit freq   unit_2 na_item  year     value
0   AT    A  CP_MEUR    B1GQ  1995  183629.2
1   AT    A  CP_MEUR    B1GQ  1996  185944.9
2   AT    A  CP_MEUR    B1GQ  1997  186913.0
```

The constant identifiers (`freq`, `unit`, `na_item`) are kept; the geographic unit is `unit`, and Eurostat's own `unit` becomes `unit_2`. As in Stata, `T` counts the periods of the header (51), while `first` and `last` are those of the remaining observations.

### 8. Monthly Data as Yearly Averages

A FRED download (`observation_date`, `UNRATE`) read with `tfrequency="Y"`: the months become years, and `aggregate` combines them (without it, the first month of every year is kept, with a note):

```python
panelimport("tests/data/cases/in/fred/z/monthly.csv", tfrequency="Y", aggregate="mean").head(3)
```

```text
note: 868 repeated row(s) combined by aggregate(mean)
(long table, header in row 1: 1 unit(s), 79 yearly period(s) 1948-2026, 1 variable(s), 79 observations)
   year    unrate
0  1948  3.750000
1  1949  6.050000
2  1950  5.208333
```

Stata (reference case `fred_m_ya`): `xtimportu delimited monthly.csv, clear tfrequency(Y) aggregate(mean)`.

### 9. Periods as Strings: `tstring`

```python
panelimport("tests/data/cases/in/syn/two.csv", tstring=True).head(5)
```

```text
(wide table, header in row 1: 2 unit(s), 8 quarterly period(s) 2020q1-2021q4, 1 variable(s), 16 observations)
    unit  quarter  value
0  North  2020-Q1    1.0
1  North  2020-Q2    2.0
2  North  2020-Q3    3.0
3  North  2020-Q4    4.0
4  North  2021-Q1    5.0
```

The strings are those of version 1 of `xtimportu` (`2020`, `2020-H1`, `2020-Q1`, `2020-M1`, `2020-W5`, `2020-01-31`); the rows stay in time order (`2020-M10` after `2020-M9`).

### 10. A Long SDMX-CSV Table with Several Units

An SDMX-CSV download of Eurostat (monthly unemployment rates of three countries: `DATAFLOW`, `LAST UPDATE`, `freq`, `s_adj`, `age`, `unit`, `sex`, `geo`, `TIME_PERIOD`, `OBS_VALUE`, `OBS_FLAG`, `CONF_STATUS`), one row per country and month. The country (`geo`) is the unit; the constant identifiers are kept:

```python
df = panelimport("tests/data/cases/in/es/une.csv", panel="geo", keep=["unit", "s_adj"])
df[["unit", "unit_2", "s_adj", "month", "obs_value"]].head(3)
df.groupby("unit")["obs_value"].mean()
```

```text
(long table, header in row 1: 3 unit(s), 58 monthly period(s) 2022m1-2026m10, 1 variable(s), 174 observations)
  unit  unit_2 s_adj      month  obs_value
0   CZ  PC_ACT    SA 2022-01-01        2.3
1   CZ  PC_ACT    SA 2022-02-01        2.5
2   CZ  PC_ACT    SA 2022-03-01        2.2
unit
CZ    2.741379
DE    3.437931
SK    5.693103
Name: obs_value, dtype: float64
```

The empty columns `OBS_FLAG` and `CONF_STATUS` are dropped, and `OBS_VALUE` is the only column of numbers, so it is the value variable. Without `panel`, the units are found automatically (here, `geo` again).

Stata (reference case `es_sdmx_p`): `xtimportu delimited une.csv, clear panelvar(geo) keep(unit s_adj)`.

### 11. Titles, Notes and Messy Values

```text
Table 1. GDP growth
Source: test

country,2019,2020,2021
A,"1,234.5",n/a,3
B,4,5,(6)

Note: something
```

```python
panelimport("tests/data/cases/in/syn/rag.csv")
```

```text
(wide table, header in row 3: 2 unit(s), 3 yearly period(s) 2019-2021, 1 variable(s), 6 observations)
  unit  year   value
0    A  2019  1234.5
1    A  2020     NaN
2    A  2021     3.0
3    B  2019     4.0
4    B  2020     5.0
5    B  2021    -6.0
```

The thousands separator of `1,234.5` is removed, `n/a` is a missing value and `(6)` is −6. A cell that cannot be read is set to missing and counted: in the file

```text
id,2019,2020
A,(1.5),12%
B,−2,"1 234,5"
```

`(1.5)` is −1.5, `12%` is 12, the Unicode minus of `−2` is a minus, but `1 234,5` (a decimal comma in a table with decimal points) is not a number:

```python
panelimport("tests/data/cases/in/syn2/negpct.csv")
panelimport("tests/data/cases/in/syn2/negpct.csv", percent=True, quiet=True)
```

```text
(wide table, header in row 1: 2 unit(s), 2 yearly period(s) 2019-2020, 1 variable(s), 4 observations)
note: 1 cell(s) not numeric, set to missing
  unit  year  value
0    A  2019   -1.5
1    A  2020   12.0
2    B  2019   -2.0
3    B  2020    NaN
  unit  year  value
0    A  2019 -0.015
1    A  2020  0.120
2    B  2019 -0.020
3    B  2020    NaN
```

`percent=True` divides the values by 100.

Stata (reference cases `syn_rag` and `e_negpct`): `xtimportu delimited rag.csv, clear` and `xtimportu delimited negpct.csv, clear`.

### 12. Positional Periods: `tfrequency` and `preformat`

A header of repeated years (`Region, 2020, 2020, 2020, 2020, 2021, 2021`) is read as years, and the repeated columns are left out with a note; with `tfrequency="Q"`, the columns under each year are its quarters, in order:

```python
panelimport("tests/data/cases/in/syn/pos4.csv", tfrequency="Q").head(6)
```

```text
(wide table, header in row 1: 2 unit(s), 6 quarterly period(s) 2020q1-2021q2, 1 variable(s), 12 observations)
    unit    quarter  value
0  North 2020-01-01    1.0
1  North 2020-04-01    2.0
2  North 2020-07-01    3.0
3  North 2020-10-01    4.0
4  North 2021-01-01    5.0
5  North 2021-04-01    6.0
```

If a year has a fifth column (e.g. an annual total: `Region, 2020, 2020, 2020, 2020, 2020, 2021, 2021`), the positions are ambiguous, and `preformat` drops the total from the grid of strings before it is parsed (the columns of delimited text are `v1`, `v2`, ..., those of Excel `A`, `B`, ...):

```python
from panelimport import PanelImportError

try:
    panelimport("tests/data/cases/in/syn/pos.csv", tfrequency="Q")
except PanelImportError as e:
    print(e.code, e.message)

panelimport("tests/data/cases/in/syn/pos.csv", tfrequency="Q",
            preformat=lambda g: g.drop(columns="v6")).head(6)
```

```text
198 more than 4 columns for 2020; use preformat() to drop totals
(wide table, header in row 1: 2 unit(s), 6 quarterly period(s) 2020q1-2021q2, 1 variable(s), 12 observations)
    unit    quarter  value
0  North 2020-01-01    1.0
1  North 2020-04-01    2.0
2  North 2020-07-01    3.0
3  North 2020-10-01    4.0
4  North 2021-01-01    5.0
5  North 2021-04-01    6.0
```

Stata (reference case `syn_pos_q`): `xtimportu delimited pos4.csv, clear tfrequency(Q)`; the second call is `xtimportu delimited pos.csv, clear tfrequency(Q) preformat(drop v6)`.

### 13. Daily Exchange Rates as Monthly Data

The yearly file of the exchange rates of the Czech National Bank (`Datum|1 AUD|1 BGN|...|100 JPY|...`, pipe-delimited, dates as `02.01.2024`, decimal commas), with the last rate of every month:

```python
df = panelimport("tests/data/cases/in/cnb/rok.txt", dpcomma=True, tfrequency="M",
                 aggregate="last")
df[["month", "eur", "usd", "jpy"]].head(3)
{k: df.attrs["labels"][k] for k in ["eur", "usd", "jpy"]}
```

```text
note: 240 repeated row(s) combined by aggregate(last)
(long table, header in row 1: 1 unit(s), 12 monthly period(s) 2024m1-2024m12, 31 variable(s), 12 observations)
       month     eur     usd     jpy
0 2024-01-01  24.885  22.935  15.528
1 2024-02-01  25.360  23.427  15.604
2 2024-03-01  25.305  23.413  15.476
{'eur': '1 EUR', 'usd': '1 USD', 'jpy': '100 JPY'}
```

The names drop the leading amounts (`1 EUR` gives `eur`, `100 JPY` gives `jpy`), which remain in the labels; the rate of `jpy` is that of 100 yen. Without `dpcomma`, the decimal commas are detected (a pipe-delimited file without decimal points), with a note.

Stata (reference case `cnb_m`): `xtimportu delimited rok.txt, clear dpcomma tfrequency(M) aggregate(last)`.

### 14. Errors and Unknown Period Labels

`panelimport()` raises a `PanelImportError` with Stata's message and return code (`e.code`; `e.as_dict()` gives both). An SDMX-ML message saved as .csv is rejected, and Czech month names (`id, leden 2020, únor 2020`) are not periods:

```python
for f in ["tests/data/cases/in/imf/ifs.csv", "tests/data/cases/in/syn2/czmon.csv"]:
    try:
        panelimport(f)
    except PanelImportError as e:
        print(e.as_dict())
```

```text
{'error': 'tests/data/cases/in/imf/ifs.csv is an HTML or XML file, not a table', 'code': 610}
{'error': 'no time periods found in the header or in a column', 'code': 459}
```

`preformat` brings the labels to a known form:

```python
cz = {"leden": "Jan", "únor": "Feb"}
panelimport("tests/data/cases/in/syn2/czmon.csv", preformat=lambda g: g.replace(cz, regex=True))
```

```text
(wide table, header in row 1: 1 unit(s), 2 monthly period(s) 2020m1-2020m2, 1 variable(s), 2 observations)
  unit      month  value
0    A 2020-01-01    1.0
1    A 2020-02-01    2.0
```

Stata (reference cases `imf_xml` and `e_czmon`): the same errors, r(610) and r(459).

### 15. Reported Totals and Daily Observations

Store X reports both daily sales and an annual total. Store Y reports
only daily sales. Simply summing the rows for X would count its sales
twice. Ask for annual observations and specify a sum for the stores
that need one.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as folder:
    f = Path(folder) / "sales.csv"
    f.write_text("id,obs,sales\nX,2024-02-28,2\nX,2024-02-29,3\nX,2024,5\n"
                 "Y,2024-02-28,4\nY,2024-02-29,7\n", encoding="utf-8")
    df = panelimport(str(f), timevar="obs", tfrequency="Y", aggregate="sum")

assert not df.duplicated(["unit", "year"]).any()
assert df["sales"].tolist() == [5, 11]
assert df.attrs["panelimport"]["duplicates"] == 1
print(df)
```

```text
  unit  year  sales
0    X  2024    5.0
1    Y  2024   11.0
```

X's reported total takes precedence. Y's two daily rows become one
annual observation, so `duplicates` counts one extra row. The importer
makes the choice separately for each unit and period. For a stock rather
than a flow, check the order of the rows and consider `aggregate="last"`.

### 16. Checking an Excel Range

Take the first two firms and the first two years from the Grunfeld
workbook. Include the header and the firm identifier in the selection.

```python
df = panelimport("tests/data/examples/grunfeld.xlsx",
                 cellrange="A1:C3", generate="invest")
m = df.attrs["panelimport"]
assert (m["header"], m["N_g"], m["T"], len(df)) == (1, 2, 2, 4)
print(df[["year", "invest"]].to_string(index=False, float_format="{:.1f}".format))
```

```text
 year  invest
 1935   317.6
 1936   391.8
 1935   209.9
 1936   355.3
```

For a table occupying `D5:F8`, `:F8` starts at D5. The first header row
then refers to worksheet row 5. Column letters remain D through F even
when the selection starts at D. Formatting alone does not extend the
populated rectangle. Starting at A1 gives code 198. Selecting only the
header gives 2000. A populated time column without recognized periods
gives 459; check the range before changing the date mask.

## User Reference

The docstring of `panelimport()` (`help(panelimport.panelimport)`) describes its arguments and result; this section describes them in full. The method is described in [How pypanelimport Works](#how-pypanelimport-works).

### The Function `panelimport()`

```python
panelimport(file, type="auto", panel=None, keep=None, series=None,
            labels=None, regex=None, encode=None, timevar=None,
            tformat=None, tfrequency=None, tstring=False, generate=None,
            float=False, ignore=None, percent=False, dpcomma=False,
            tostring=False, missing=None, noempty=False, aggregate=None,
            sheet=None, cellrange=None, encoding=None, delimiter=None,
            preformat=None, postformat=None, quiet=False) -> pandas.DataFrame
```

Imports time series and panel data from a non-trivial spreadsheet or text file as units, a time variable and values. All arguments but `file` are keywords in practice; the names are those of the options of Stata's `xtimportu` (`panel` for `panelvar()`, `delimiter` for `delimiters()`).

**Reading the file:**

`file` : *str* or *os.PathLike*<br>
an Excel workbook (.xls, .xlsx, .xlsm), delimited text (.csv, .tsv, .txt, ...) or a Stata dataset (.dta). A missing file raises a *PanelImportError* (601).

`type` : *str*, default = *"auto"*<br>
the reader: *"excel"* (Stata's `xtimportu excel`), *"delimited"* (`xtimportu delimited`) or *"dta"* (`xtimportu use`); *"auto"* chooses it by the extension (.xls, .xlsx and .xlsm are Excel, .dta a dataset, any other extension delimited text). A "spreadsheet" that is text, such as the .xls exports of the IMF World Economic Outlook, is read as delimited text with a note; an HTML or XML file is an error (610).

`sheet` : *str* or *None*, default = *None*<br>
the sheet of a workbook, by name; *None* reads the first sheet and, if it has no periods, the next one that has them, with a note. A sheet that does not exist raises an error (601).

`cellrange` : *str* or *None*, default = *None*<br>
the cells of the sheet, e.g. *"A3:D5"* (Stata's `cellrange()`); *"B2"* starts there, and *":D5"* ends at D5. Reversed or out-of-bounds ranges give error 198. Excel coordinates refer to the original sheet. If the used range is `C5:E8`, `C5`, `:E8` and `C5:E8` all select that range, with header row 1 if the header is at C5. An explicit start above or to the left of the used range gives error 198.

`encoding` : *str* or *None*, default = *None*<br>
the encoding of delimited text, any name of Python's codecs (e.g. *"latin1"*, *"utf-16le"*, *"cp1250"*); *None* detects UTF-8, UTF-16 (little or big endian, with or without a byte-order mark) or Latin-1. An unknown encoding raises an error (198).

`delimiter` : *str* or *None*, default = *None*<br>
the delimiter of delimited text: one or more characters (any of them delimits), *"tab"* (or *"\\t"*) for a tab, *"space"* for a blank; *None* detects a tab, semicolon, pipe or comma.

`preformat` : *callable* or *None*, default = *None*<br>
a function of the grid of strings returning the grid, applied before it is parsed (Stata's `preformat(commands)`): a *pandas.DataFrame* of strings with the columns `A`, `B`, ... of Excel, `v1`, `v2`, ... of delimited text or the variables of a dataset, one row per row of the file. Rows and columns may be dropped, cells changed and columns renamed, e.g. `lambda g: g.iloc[3:]` (drop the first three rows) or `lambda g: g.drop(columns="v6")` ([Example 12](#12-positional-periods-tfrequency-and-preformat)). It must return a data frame (198).

`postformat` : *callable* or *None*, default = *None*<br>
a function of the result returning the result (Stata's `postformat(commands)`), e.g. `lambda d: d[d["unit"] != "Total"]`; the labels and the stored results (which describe the import before `postformat`) are carried over if the function returns a data frame without its own `attrs`.

**Layout:**

`panel` : *str*, *list* of *str* or *None*, default = *None*<br>
the columns that identify the units (Stata's `panelvar()`); *None* takes the shortest set of varying identifier columns, from the left, that identifies the rows. A single unit column is named `unit`.

`keep` : *str*, *list* of *str* or *None*, default = *None*<br>
other identifier columns kept as variables, with one value per unit; the constant identifiers (and, in a long table, all identifiers) are kept without it.

`series` : *str* or *None*, default = *None*<br>
a column whose values name the series (e.g. the WEO Subject Code): every series becomes a variable, named after its value (with `generate` as a prefix). Requires a wide table (198).

`labels` : *str*, *list* of *str* or *None*, default = *None*<br>
columns whose values label the variables of `series` (e.g. the Subject Descriptor and the Units), joined by `"; "`.

`regex` : *str* or *None*, default = *None*<br>
a regular expression (Python's `re`, searched in every identifier cell) that keeps the rows whose identifiers match it; *"CZE|SVK"* keeps the rows of either code. An invalid expression raises an error (198), and no match an error (2000).

`encode` : *str* or *None*, default = *None*<br>
names, separated by `|`, that replace the identifiers matched by the alternatives of `regex`, in the same order ([Example 6](#6-selecting-and-renaming-units-and-the-stored-results)).

`timevar` : *str* or *None*, default = *None*<br>
the time column of a long table; *None* finds it, and a given column makes the table long. One column is required (198).

`tformat` : *str* or *None*, default = *None*<br>
a mask for the periods instead of the automatic recognition, as Stata's `date()`, `weekly()`, `monthly()`, `quarterly()`, `halfyearly()` and `yearly()` read it: the elements `D` (day), `W` (week), `M` (month, a number or an English month name), `Q` (quarter), `H` (half year) and `Y` (year) in the order of the cells, e.g. *"YQ"*, *"MY"*, *"DMY"* or *"YMD"*; digits before `Y` give the century of two-digit years (*"MD20Y"*), and a run of digits without separators (`20200131`) is split by the mask. The finest element gives the frequency (a mask with `D` reads days).

`tfrequency` : *str* or *None*, default = *None*<br>
the frequency: *"Y"* (yearly), *"H"* (half-yearly), *"Q"* (quarterly), *"M"* (monthly), *"W"* (weekly) or *"D"* (daily); *None* takes the most frequent one. In a wide table, columns of other frequencies are left out, and repeated or merged years give positional sub-periods ([Example 12](#12-positional-periods-tfrequency-and-preformat)); in a long table, periods of a higher frequency become periods of this one ([Example 8](#8-monthly-data-as-yearly-averages)). Another value raises an error (198).

`tstring` : *bool*, default = *False*<br>
stores the periods as strings: *"2020"*, *"2020-H1"*, *"2020-Q1"*, *"2020-M1"*, *"2020-W5"*, *"2020-01-31"* ([Example 9](#9-periods-as-strings-tstring)).

**Values:**

`generate` : *str* or *None*, default = *None*<br>
the name of the value variable; *None* gives *"value"* in a wide table and the column names in a long table. With `series` or several value columns, a prefix (e.g. `generate="x"` with the series `LUR` gives `xlur`).

`float` : *bool*, default = *False*<br>
stores the values in single precision (*float32*), as Stata's `float`.

`ignore` : *str* or *None*, default = *None*<br>
characters removed from the values before they are read, e.g. *"$€"*.

`percent` : *bool*, default = *False*<br>
divides the values by 100.

`dpcomma` : *bool*, default = *False*<br>
reads the values with a decimal comma (`1,5`, `1.234,5`); decimal commas are also detected without it (see [The Algorithm](#the-algorithm), step 7).

`tostring` : *bool*, default = *False*<br>
keeps the values as the strings of the file, as they are (missing-value codes included). It may not be combined with `float`, `ignore`, `percent`, `dpcomma` or `aggregate` (198).

`missing` : *str*, *list* of *str* or *None*, default = *None*<br>
further codes of missing values (a string of codes separated by blanks or a list), compared regardless of case; the default codes are listed in [The Algorithm](#the-algorithm), step 7.

`noempty` : *bool*, default = *False*<br>
drops the observations without any value, with a note ([Example 7](#7-a-eurostat-tsv-file)).

`aggregate` : *str* or *None*, default = *None*<br>
combines the repeated rows of a unit and period of a long table with *"mean"*, *"sum"*, *"first"*, *"last"*, *"min"* or *"max"* (missing values are skipped); *None* keeps the first row, with a note. Another value raises an error (198).

**Output:**

`quiet` : *bool*, default = *False*<br>
suppresses the notes and the summary line.

**Returns:**
*pandas.DataFrame*, see [The Result](#the-result).

**Raises:**
*PanelImportError* with Stata's message and return code, see [Errors](#errors-panelimporterror).

### The Result

A *pandas.DataFrame* with a default index and one row per unit and period, sorted by the units and the time, and the columns in Stata's order:

| Columns | Type | Content |
|---|---|---|
| the unit identifiers | *int64* (whole numbers), *float64* (other numbers) or *object* (strings) | a single one named `unit`, several by their names (`panel`) |
| the kept identifiers | the same | the constant identifiers, `keep`, and all other identifiers of a long table |
| the time variable | `year`: *int64*; `halfyear`, `quarter`, `month`, `week`: *datetime64* of the first day of the period; `date`: *datetime64*; *object* with `tstring` | the period; Stata's week *w* of a year starts on 1 January + 7(*w* − 1) |
| the value variables | *float64* (*float32* with `float`, *object* with `tostring`) | missing values as NaN |

A table without varying identifiers (a single series, e.g. [Example 4](#4-a-long-table-of-daily-data)) has no unit variable.

`df.attrs["labels"]` : *dict*<br>
the variable labels by column: the original headers (at most 80 characters), the labels of `series` from `labels`, and an empty string for the time variable.

`df.attrs["panelimport"]` : *dict*<br>
the stored results, see below.

### The Stored Results: `df.attrs["panelimport"]`

| Key | Stata | Content |
|---|---|---|
| `N` | `r(N)` | number of observations (rows of the result) |
| `N_g` | `r(N_g)` | number of units |
| `T` | `r(T)` | number of periods (in a wide table, those of the header, including periods whose observations `noempty` dropped; see [Example 7](#7-a-eurostat-tsv-file)) |
| `header` | `r(header)` | header row in the selected grid (0 if absent); skip empty lines in delimited text and count an Excel range from the first selected row |
| `nonnumeric` | `r(nonnumeric)` | number of non-numeric cells set to missing |
| `duplicates` | `r(duplicates)` | number of repeated rows left out or combined |
| `first`, `last` | `r(first)`, `r(last)` | first and last period of the observations, in Stata's display (*"2019"*, *"2020h1"*, *"1947q1"*, *"2023m1"*, *"2020w5"*, *"01jan2020"*) |
| `freq` | `r(freq)` | *"yearly"*, *"half-yearly"*, *"quarterly"*, *"monthly"*, *"weekly"* or *"daily"* |
| `layout` | `r(layout)` | *"wide"* or *"long"* |
| `varlist` | `r(varlist)` | names of the value variables (*list*) |
| `timevar` | `r(timevar)` | name of the time variable |
| `panelvar` | `r(panelvar)` | names of the unit identifiers (*list*; empty for a single series) |
| `keep` | `r(keep)` | names of the kept identifiers (*list*) |
| `encoding` | `r(encoding)` | detected encoding of delimited text (*"utf-8"*, *"utf-16le"*, *"utf-16be"*, *"latin1"*; empty for Excel, datasets and a given `encoding`) |
| `delimiter` | `r(delimiter)` | detected delimiter of delimited text (*"tab"*, *";"*, *"\|"*, *","*; empty for Excel, datasets and a given `delimiter`) |

### The Exception `PanelImportError`

```python
PanelImportError(message="An error occurred in panelimport", code=None)
```

The exception of `panelimport()` (`panelimport.PanelImportError`, a subclass of *Exception*). `e.message` is Stata's message and `e.code` Stata's return code (*int*); `str(e)` gives *"message (r(code))"*, as Stata shows the error (e.g. *"worksheet Sheet9 not found (r(601))"*), and `e.as_dict()` gives `{"error": message, "code": code}`.

## Warnings and Troubleshooting

pypanelimport reports in two ways:

- **Notes.** What was detected or left out is printed as a note, and the result is returned; `quiet=True` suppresses them. The counts are also stored in `df.attrs["panelimport"]` (`nonnumeric`, `duplicates`), which is the reliable way to check an import programmatically.
- **Errors.** A file that cannot be read as a panel, or invalid arguments, raise a *PanelImportError* with Stata's message and return code.

### Notes

| Note | Meaning | What to do |
|---|---|---|
| *... is a text file; it is read as delimited* | a file with an Excel extension is text (e.g. a WEO export). | Nothing. |
| *no time periods in sheet "..."; sheet "..." is read* | without `sheet`, the first sheet has no periods (e.g. a README sheet). | Check the sheet, or give `sheet`. |
| *the identifiers joined in column ... are split at the commas* | a Eurostat TSV header such as `freq,unit,geo\TIME_PERIOD`. | Nothing. |
| *commas were read as decimal separators (no cell has a decimal point)* | decimal commas were detected. | Give `dpcomma=True` to make it explicit, or check thousands separators. |
| *... column(s) of other frequencies (e.g. totals) left out* | the header of a wide table mixes frequencies (e.g. quarters and annual totals). | Give `tfrequency` for another frequency. |
| *... column(s) with a repeated period left out* | a period appears more than once in the header (the first column is kept). | For sub-periods under repeated years, give `tfrequency` ([Example 12](#12-positional-periods-tfrequency-and-preformat)). |
| *... row(s) of other frequencies left out* | the time column of a long table mixes frequencies. | Give `tfrequency`. |
| *... repeated row(s) left out*, *... repeated row(s) left out; aggregate() combines them* | rows with the same unit (and series) and period; the first is kept. | Check `panel`, or give `aggregate` in a long table. |
| *... repeated row(s) combined by aggregate(...)* | `aggregate` combined the rows of a unit and period. | Nothing. |
| *... column(s) of whole numbers constant within the units kept as identifiers* | e.g. the `DECIMALS` and `UNIT_MULT` columns of SDMX files. | Nothing. |
| *... observation(s) without values dropped* | `noempty=True`. | Nothing. |
| *... cell(s) not numeric, set to missing* | text that is not a number or a missing-value code. | Check for a missing `dpcomma`, `missing` or `ignore` ([Example 11](#11-titles-notes-and-messy-values)). |

If the header or the time column is not the intended one, `preformat` (e.g. `lambda g: g.iloc[3:]`), `cellrange`, `timevar`, `tformat` or `tfrequency` settle it. Several sheets or files are read one at a time and combined with `pandas.concat()` or `merge()`.

### Errors (*PanelImportError*)

| Message | Code | Cause and remedy |
|---|---|---|
| *no time periods found in the header or in a column* | 459 | the periods are not recognized; use `tformat`, or `preformat` to bring them to a known form ([Example 14](#14-errors-and-unknown-period-labels)). |
| *no time periods found in the time column* | 459 | no cell of the time column (e.g. of `timevar`) is a period; use `tformat`, e.g. `tformat="YMD"` for `20240229` or `1963/07/23`. |
| *no ... periods in the header*, *no ... periods in the time column* | 459 | no period of the frequency of `tfrequency`. |
| *weekly periods cannot be converted to yearly periods* | 459 | Weeks cannot be converted to years, half years, quarters or months. Days can, but cannot be converted to weeks. |
| *no value columns next to the time column* | 459 | a long table without numbers. |
| *more than 4 columns for 2020; use preformat() to drop totals* | 198 | a year repeated more often than the periods of `tfrequency`, e.g. quarters and an annual total under the same year ([Example 12](#12-positional-periods-tfrequency-and-preformat)). |
| *no data found*, *no data rows below the header* | 2000 | an empty file, a file with a header only, or no numbers under the periods. |
| *no rows match regex()* | 2000 | no identifier matches `regex`. |
| *no columns besides the time column* | 2000 | a long table of periods only. |
| *... is an HTML or XML file, not a table* | 610 | the download returned a web page or an XML message (e.g. SDMX-ML) instead of a table. |
| *file ... not found*, *worksheet ... not found*, *no worksheets found* | 601 | a wrong path or `sheet`. |
| *... could not be read as an Excel workbook (...)* | 603 | a damaged or protected workbook (also a sheet that cannot be read). |
| *... not Stata format (...)* | 610 | a .dta file that is not a Stata dataset. |
| *panelvar(): column ... not found* (also `keep()`, `series()`, `labels()`, `timevar()`) | 111 | see the names of the columns under [Names and Labels](#names-and-labels). |
| *series() requires a wide table*, *series(): one column required*, *timevar(): one column required* | 198 | invalid `series` or `timevar`. |
| *aggregate() must be mean, sum, first, last, min or max*, *tfrequency() must be Y, H, Q, M, W or D*, *type must be "auto", "excel", "delimited" or "dta"* | 198 | an invalid value. |
| *options float, ignore(), percent and dpcomma may not be combined with tostring*, *option aggregate() may not be combined with tostring* | 198 | conflicting options. |
| *regex(): ...*, *cellrange(...) invalid*, *encoding ... not found* | 198 | an invalid regular expression, cell range or encoding. |
| *preformat must be a function*, *postformat must be a function*, *preformat() must return a data frame* | 198 | invalid `preformat` or `postformat`. |

## Correspondence with Stata, R, Julia and MATLAB

The ports share the function `panelimport()` and the names of its arguments; they read the same files into the same units, periods, values and labels (see [Agreement with Stata](#agreement-with-stata)). The second call of Example 5 in each language:

```text
Stata:          xtimportu excel weo.xls, clear panelvar(iso) keep(country) series(weosubjectcode) labels(subjectdescriptor units)
R:              panelimport("weo.xls", panel = "iso", keep = "country", series = "weosubjectcode", labels = c("subjectdescriptor", "units"))
Python:         panelimport("weo.xls", panel="iso", keep="country", series="weosubjectcode", labels=["subjectdescriptor", "units"])
Julia:          panelimport("weo.xls"; panel="iso", keep="country", series="weosubjectcode", labels=["subjectdescriptor", "units"])
MATLAB/Octave:  panelimport('weo.xls', 'panel', 'iso', 'keep', 'country', 'series', 'weosubjectcode', 'labels', {'subjectdescriptor', 'units'})
```

| Stata ([xtimportu](https://github.com/econcz/stata-xtimportu) 2.0.2) | Python (pypanelimport 2.0.2) | R ([rpanelimport](https://github.com/econcz/rpanelimport)), Julia ([PanelImport.jl](https://github.com/econcz/PanelImport.jl)), MATLAB/Octave ([mpanelimport](https://github.com/econcz/mpanelimport)), 2.0.2 |
|---|---|---|
| `xtimportu excel` / `delimited` / `use` | `type="excel"` / `"delimited"` / `"dta"` (default `"auto"`) | `type` |
| `sheet()`, `cellrange()`, `encoding()`, `delimiters()` | `sheet`, `cellrange`, `encoding`, `delimiter` | the same |
| `preformat(commands)`, `postformat(commands)` | `preformat`, `postformat` (functions) | functions |
| `panelvar()`, `keep()`, `series()`, `labels()` | `panel`, `keep`, `series`, `labels` | the same |
| `regex()`, `encode()` | `regex` (Python `re`), `encode` | the language's regular expressions |
| `timevar()`, `tformat()`, `tfrequency()`, `tstring` | `timevar`, `tformat`, `tfrequency`, `tstring` | the same |
| `generate()`, `float`, `ignore()`, `percent`, `dpcomma`, `tostring`, `missing()`, `noempty`, `aggregate()` | the same names | the same |
| `clear`, `export()`, `saving()` | the returned `DataFrame` (`to_csv()`, `to_stata()`, ...) | the returned data frame / table |
| variable labels, `r()` | `df.attrs["labels"]`, `df.attrs["panelimport"]` | attribute or metadata `label`, `panelimport` |
| errors with return codes | `PanelImportError` with `code`; the text ends with ` (r(code))` | an error with the same message and code |

## Agreement with Stata

The reference run of the ports (97 cases: Excel and delimited exports of the IMF, World Bank, Eurostat, OECD, ECB, BIS, FRED, Bank of England, ONS, ILO, Our World in Data, EIA and the Czech National Bank, synthetic tables with titles, notes, two-row and merged headers, fiscal years, decimal commas, missing codes, encodings and delimiters, and eight error cases) gives **97 of 97 cases agreeing with Stata's `xtimportu` 2.0.2** (Stata 19): the same stored results, variable names, types and labels, the same rows in the same order and the same values up to a relative difference of 10⁻¹⁰, and the same error return codes. A second battery of 867 generated tables and option sets (layouts, period forms, frequencies, encodings, delimiters, missing codes and the options) also gives **867 of 867** cases agreeing with Stata, in all five languages, and a third battery of 251 cases of an independent test (tables with mixed frequencies, invalid dates, line breaks in quoted cells, damaged workbooks, the WEO 2026 exports and others) gives **251 of 251**. The 81 cases of the reference run whose input files are small are shipped in `tests/data/cases` and run by the test suite (`pytest`); the others (the World Bank, WEO, BIS, ECB, ILO and OWID files of 60 KB to 670 KB, and an HTML decoy) and the second battery belong to the reference run only. The examples above were checked against Stata's output of the help file. A fourth battery checks daily observations against reported totals, distant headers, Excel ranges and quoted line breaks. All 218 cases agree with Stata. A fifth battery adds 244 cases, including false headers and worksheets with blank margins. A sixth battery adds 286 cases, including Excel sheets with formatted but empty margins. All 1,963 cases agree with Stata. An independent audit checked 215 additional cases and found no discrepancies across the six runtimes.

## Limitations

- **One table per call.** Several tables stacked in one sheet are read as one, with the header of the first; `cellrange` or `preformat` selects one of them. Several sheets or files are read one at a time.
- **Ambiguous labels.** A header such as `2000/01` is read as a month (January 2000) unless the whole header is made of fiscal years; a number between 1600 and 2299 in the header is a year.
- **Languages.** Month names are recognized in English (and quarters in the forms `K`, `T` and Roman numerals); other languages need `preformat` ([Example 14](#14-errors-and-unknown-period-labels)).
- **Times of day.** Clock times are not periods; dates with a time keep the date.
- **Weeks.** A week can span two months or years. Converting weeks to months, quarters, half years or years gives error 459. Daily observations can be converted to these frequencies, but not to weeks.
- **Labels.** Variable labels are kept whole; Stata cuts them at 80 characters.
- **Masks.** `tformat` reads the cells with the masks of Stata's `date()`, `weekly()`, `monthly()`, `quarterly()`, `halfyearly()` and `yearly()` (`D`, `W`, `M`, `Q`, `H`, `Y`, a century such as `20Y`) in an approximation of Stata's rules.
- **Regular expressions.** `regex` uses Python's `re` instead of Stata's ICU engine (e.g. `\p{L}` is not available).
- **Readers.** Excel sheets start at their first nonempty cell; dates with the built-in Excel formats 14–17 and 22 are shown as Excel shows them, other dates as Stata's `%td`; values of a Stata dataset with a `%t` format are shown in the default display of their type (custom display formats are not applied). Stata's other `import` subcommands (SAS, SPSS, dBase) have no counterpart: read such files with pandas and save them as a Stata dataset (`to_stata()`), which `panelimport()` reads with its variable names as the header.
- **Notes of workbooks.** For a workbook without `sheet`, Stata's `xtimportu` runs the parser under `capture`, which silences its notes and summary line; pypanelimport prints them.
- **Representation.** Identifiers of whole numbers are `int64` (Stata: double); `generate=None` stands for Stata's default (no `generate()`).
- **Memory.** The whole sheet or file is read into memory as a grid of Python strings before it is parsed.

## What's New in 2.0.2

- Long tables use the header before filtering by frequency. A named `timevar` can be below row 20. The last matching header before the data wins, even if the name moves to another column. A data value cannot supply the name.
- A reported year, half year, quarter, or month takes precedence over daily observations for that unit and period. Days still contribute where no total is reported.
- Populated cells determine the worksheet bounds. Formatting alone does not extend them. Column letters refer to the original worksheet, and header rows are counted from the selected grid. For example, if the data occupy `C5:E8`, then `C5`, `:E8`, and `C5:E8` select the same range. Invalid, reversed, or out-of-bounds ranges give error 198.
- Quoted fields preserve CR, LF, and CR LF exactly, even in the same cell.
- A time column without recognizable periods and unsupported conversions from weeks give error 459. A blank selection inside a table or a header without observations gives error 2000.
- Error messages end in the Stata return code, for example ` (r(601))` for a missing worksheet. A damaged workbook gives error 603.
- `str(e)` now ends with ` (r(code))` instead of ` [Code: code]`. The `message` and `code` attributes and `as_dict()` are unchanged.

## What's New in 2.0.0

The first release: Stata's `xtimportu` 2.0.0 in Python.

- `panelimport()` and `PanelImportError`: the import of wide and long tables from Excel workbooks, delimited text and Stata datasets as units, a time variable and values, following the Mata functions of `xtimportu` one by one.
- The readers of Stata's `import excel, allstring`, `import delimited` (encoding and delimiter detection) and `use`.
- The result as a pandas `DataFrame` with the variable labels and the stored results in `df.attrs`.
- Tests against the results of `xtimportu` 2.0.0 in Stata 19 (81 reference cases, the examples of the help file, the readers and the options) and doctests.

See [CHANGELOG.md](https://github.com/econcz/pypanelimport/blob/main/CHANGELOG.md).

## Citing

If you use pypanelimport in your work, please cite the package and the version you used (`panelimport.__version__`):

Bolotov, I. (2026). *pypanelimport: Import Time Series and Panel Data from Non-Trivial Spreadsheets and Text Files*. Python package version 2.0.2. <https://github.com/econcz/pypanelimport>

and the Stata command that it ports:

Bolotov, I. (2020). XTIMPORTU: Stata module to import monthly, quarterly, half-yearly, or yearly time series and panel data as panelvar timevar valuevar from a supported file format to memory or a file. Statistical Software Components S458880, Boston College Department of Economics. <https://ideas.repec.org/c/boc/bocode/s458880.html>

```bibtex
@software{pypanelimport,
  author  = {Bolotov, I.},
  title   = {pypanelimport: Import Time Series and Panel Data from
             Non-Trivial Spreadsheets and Text Files},
  year    = {2026},
  version = {2.0.2},
  url     = {https://github.com/econcz/pypanelimport}
}

@misc{bolotov2020xtimportu,
  author       = {Bolotov, I.},
  title        = {{XTIMPORTU}: Stata module to import monthly, quarterly,
                  half-yearly, or yearly time series and panel data as
                  panelvar timevar valuevar from a supported file format to
                  memory or a file},
  year         = {2020},
  howpublished = {Statistical Software Components S458880, Boston College
                  Department of Economics},
  url          = {https://ideas.repec.org/c/boc/bocode/s458880.html}
}
```

## Acknowledgments

The port of `xtimportu` — code, tests and documentation — was prepared with the assistance of Claude (Anthropic), an AI assistant.

## License

MIT © Ilya Bolotov. See [LICENSE](LICENSE).
