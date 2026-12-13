# Changelog

All notable changes to this project are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [2.0.4] – 2026-12-13

### Fixed

- `timevar` no longer treats a data value as a column name. It uses the last matching header before the data, even if an earlier match is in another column.
- Excel coordinates refer to the original sheet. If the used range is `C5:E8`, `C5`, `:E8` and `C5:E8` all select that range, with header row 1 if the header is at C5. An explicit start above or to the left of the used range gives error 198.

## [2.0.3] – 2026-12-13

### Fixed

- In a long table, a reported year, half year, quarter or month takes precedence over daily observations for that unit and period. The importer drops the overlapping days before counting duplicates or aggregating, regardless of row order. It keeps days for other units and periods.
- `timevar` now finds a named column even when its header is below row 20.
- Excel ranges must be ordered and within the worksheet's used bounds. Use `A1:C3`, `B2` (from B2 onward) or `:C3` (through C3). Invalid ranges, including `B2:`, give error 198.
- Quoted text preserves lone CR, LF and CR LF separately, including when they occur in the same cell.

## [2.0.2] – 2026-12-13

The Python implementation of Stata's `xtimportu` 2.0.2, which corrects errors found by an independent test of the five language versions (Stata, Python, R, Julia and MATLAB/Octave). The preparation of version 2.0.2 was assisted by Claude (Anthropic), an AI assistant.

### Fixed

- A time column without any period (e.g. text, or compact dates such as `20240228` or `1963/07/23` without `tformat`; with `tformat="YMD"` they are days) raises *no time periods found in the time column* (459) before any frequency selection; before, it gave a panel with missing dates.
- The header of a long table is found before the rows are selected by frequency: it is the row above the first period of any frequency or, with `timevar`, the last row above it that holds the name of `timevar`. A first row of another frequency (e.g. a year above months with `tfrequency="M"`) no longer takes the place of the header; the ONS file of the reference run (`ons/d7g7.csv`) now has its header in row 8 (before, 196 or 45).
- Requests to convert weeks to years, half years, quarters or months give a clear error (459).

### Changed

- The errors carry Stata's return codes, and the text of a `PanelImportError` ends with the code as Stata shows it: `str(e)` gives *"message (r(code))"* (before, *"message [Code: code]"*); `e.message`, `e.code` and `e.as_dict()` are unchanged. The errors of the readers are mapped and no longer shown raw: a damaged workbook or a sheet that cannot be read 603, a missing worksheet or file 601, a .dta file that is not a Stata dataset 610.
- Line breaks within quoted cells of text files are kept as in the file (CR LF or LF), as before; Stata's `xtimportu` 2.0.2 now does the same.
- The reference results of the ONS cases shipped in `tests/data/cases/stata` are those of `xtimportu` 2.0.2.

### Added

- Regression tests (files in `tests/data/regress`): a time column without periods, compact dates with and without `tformat`, the header of long tables with a first row of another frequency, mixed frequencies and invalid dates, weeks that cannot be converted, a wide table with a single selected period, line breaks (CR LF and LF) in quoted cells, a file with a header only, damaged .xlsx and .xls workbooks, and the codes in the text of the errors.
- The README describes these behaviors (the algorithm, the errors, the limitations) and the third battery of 251 cases of the independent test, which agrees with Stata.

## [2.0.0] – 2026-12-12

The first release: the Python implementation of Stata's `xtimportu` 2.0.0, with the same function and arguments as the R package rpanelimport, the Julia package PanelImport.jl and the MATLAB/Octave package mpanelimport (2.0.0). The preparation of version 2.0.0 — code, tests and documentation — was assisted by Claude (Anthropic), an AI assistant.

### Added

- `panelimport()` and `PanelImportError`: the import of time series and panel data from Excel workbooks (.xlsx via openpyxl, .xls via xlrd), delimited text and Stata datasets as units, a time variable and values, following the Mata functions of `xtimportu` one by one: the period parser (years, fiscal years, half years, quarters, months, weeks and days in many forms, Excel dates, days that are first or last days of months), the header search (one or two rows, merged years, positional periods with `tfrequency`), the time column of long tables, the Eurostat TSV split, the decimal-comma scan, the cleaning of values (missing-value codes, flags, thousands separators, parentheses, percent signs), the identifiers (`panel`, `keep`, `series`, `labels`, `regex`, `encode`), the names and labels, `aggregate`, `noempty`, the notes, the summary line, the stored results and the errors with Stata's messages and return codes.
- A delimited-text reader as Stata's `import delimited, varnames(nonames) stringcols(_all) bindquote(strict)` (encoding and delimiter detection as `xtimportu`, the quoting and empty-line rules of Stata 19), an Excel reader as `import excel, allstring` (numbers with 16 significant digits, built-in date formats as Excel, other dates as `%td`), and a reader of Stata datasets (numbers as `%21.0g`, `%t` values as their dates).
- The result as a pandas `DataFrame` in Stata's column and row order, with the variable labels in `df.attrs["labels"]` and the stored results in `df.attrs["panelimport"]`; the time variable as integers (years), the first day of the period (half years, quarters, months, weeks) or dates (days), or as strings with `tstring`.
- Tests against the results of `xtimportu` 2.0.0 in Stata 19: 81 of the 97 reference cases whose input files are small are shipped and run by the test suite (all 97 agree with Stata in the reference run), the examples of the help file of `xtimportu` (with the files created by its Stata code), the readers and the options; doctests of the examples in the docstrings. A second battery of 867 generated tables and option sets also agrees with Stata in the reference run.
- GitHub Actions workflows: the tests of the built wheel on Python 3.11, 3.12 and 3.13 on every push and pull request (`tests.yml`), and the tests, the build and the upload to PyPI on a published release (`pypi.yml`).
- The README: a quick start, the method, 14 examples with their output (the examples of the help file of `xtimportu` and reference files of Eurostat, FRED and the Czech National Bank), the reference of every argument, of the result and of the stored results, the notes and the errors, the correspondence with Stata, R, Julia and MATLAB/Octave, the agreement with Stata, the limitations and how to cite the package.
