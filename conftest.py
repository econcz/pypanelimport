import pandas as pd
import pytest


@pytest.fixture(autouse=True)
def _display_options():
    # the docstring examples show data frames with the default width of a
    # session that is not a terminal
    with pd.option_context("display.width", 80, "display.max_columns", 20):
        yield
