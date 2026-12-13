# Changelog

All notable changes to this project are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [2.0.2] – 2026-12-13

The Python implementation of Stata's `xtimportu` 2.0.2, which corrects errors found by an independent test of the five language versions (Stata, Python, R, Julia and MATLAB/Octave). The preparation of version 2.0.2 was assisted by Claude (Anthropic), an AI assistant.

### Fixed

- Long tables use the header before filtering by frequency. A named `timevar` can be below row 20. The last matching header before the data wins, even if the name moves to another column. A data value cannot supply the name.
- A reported year, half year, quarter, or month takes precedence over daily observations for that unit and period. Days still contribute where no total is reported.
- Populated cells determine the worksheet bounds. Formatting alone does not extend them. Column letters refer to the original worksheet, and header rows are counted from the selected grid. For example, if the data occupy `C5:E8`, then `C5`, `:E8`, and `C5:E8` select the same range. Invalid, reversed, or out-of-bounds ranges give error 198.
- A time column without any period (e.g. text, or compact dates such as `20240228` or `1963/07/23` without `tformat`; with `tformat="YMD"` they are days) raises *no time periods found in the time column* (459) before any frequency selection; before, it gave a panel with missing dates.
- In the ONS reference file, the header is now row 8 for every frequency selection.
- Requests to convert weeks to years, half years, quarters or months give a clear error (459).

### Changed

- The errors carry Stata's return codes, and the text of a `PanelImportError` ends with the code as Stata shows it: `str(e)` gives *"message (r(code))"* (before, *"message [Code: code]"*); `e.message`, `e.code` and `e.as_dict()` are unchanged. The errors of the readers are mapped and no longer shown raw: a damaged workbook or a sheet that cannot be read 603, a missing worksheet or file 601, a .dta file that is not a Stata dataset 610.
- Quoted fields preserve CR, LF, and CR LF exactly, even in the same cell.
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
