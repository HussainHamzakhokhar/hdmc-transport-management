"""Excel formula injection guard.

openpyxl stores any text starting with "=" as a live formula. A name, note or
address typed into a form as e.g. =HYPERLINK("http://evil","Click") would then
run when Jeevay Rana Brothers opens the export. Jeevay Rana Brothers exports never contain real formulas, so
every formula cell is turned back into plain text just before saving."""
from __future__ import annotations


def neutralize_formulas(wb) -> int:
    fixed = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if cell.data_type == "f" and isinstance(cell.value, str):
                    cell.value = "'" + cell.value  # shown as text, never evaluated
                    cell.data_type = "s"
                    fixed += 1
    return fixed
