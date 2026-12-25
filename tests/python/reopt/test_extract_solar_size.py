"""The workbook reader must return the solar size in kW, also when the cell is blank."""

from __future__ import annotations

import openpyxl
import pytest

from scripts.python.reopt import extract_excel_inputs


@pytest.mark.parametrize("cell, kw", [(None, 40_360.0), (40.36, 40_360.0), (40_360.0, 40_360.0)])
def test_solar_size_is_in_kw(cell, kw):
    sheet = openpyxl.Workbook().active
    sheet.cell(row=15, column=2, value=cell)

    assumptions = extract_excel_inputs.extract_assumption(sheet)

    assert assumptions["solar_kw_rated"] == pytest.approx(kw)
