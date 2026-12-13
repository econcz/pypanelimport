class PanelImportError(Exception):
    """
    Exception class for panelimport-related errors.

    Represents the failures of the import of a table as a panel, with the
    message and the return code of Stata's ``xtimportu`` (e.g. 459 when no
    time periods are found, 2000 when there are no data, 198 for invalid
    options, 111 for a column that is not found, 601 for a file or a
    worksheet that does not exist, 603 for a workbook that cannot be read
    and 610 for an HTML or XML file). The text of the exception ends with
    the code as Stata shows it: "worksheet Sheet9 not found (r(601))".

    Parameters
    ----------
    message : str, optional
        Description of the error. Defaults to a generic message.

    code : int or str, optional
        Optional error code or identifier for downstream handling (Stata's
        return code).

    Usage
    -----
    raise PanelImportError("no data found", code=2000)
    """
    def __init__(self, message: str              = "An error occurred in "
                                                   "panelimport",
                 code:          int | str | None = None):
        self.message = message
        self.code    = code
        full_message = f"{message} (r({code}))" if code is not None           \
                                                 else message
        super().__init__(full_message)

    def __str__(self) -> str:
        return self.message if self.code is None                               \
                            else f"{self.message} (r({self.code}))"

    def as_dict(self) -> dict:
        return {"error": self.message, "code": self.code}
