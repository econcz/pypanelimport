"""pypanelimport: see README.md.

The Python port of Stata's xtimportu 2.0.3. The same importer is available
in R (rpanelimport), Julia (PanelImport.jl) and MATLAB/GNU Octave
(mpanelimport), each with the function panelimport() and the same
arguments.
"""

__version__ = "2.0.3"

from .errors      import PanelImportError
from .panelimport import panelimport

__all__ = [
    "PanelImportError",
    "panelimport",
    "__version__"
]
