"""Utilidades comunes para los Excel que exporta la aplicación."""
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE


def excel_row(values) -> list:
    """Devuelve los valores listos para una fila de Excel.

    El texto que viene de los PDF o de los usuarios puede traer caracteres de control
    invisibles (por ejemplo, saltos de página) que Excel no admite: openpyxl rechaza
    la celda y la exportación entera fallaba. Se quitan; el resto del texto no cambia.
    """
    return [ILLEGAL_CHARACTERS_RE.sub("", value) if isinstance(value, str) else value for value in values]
