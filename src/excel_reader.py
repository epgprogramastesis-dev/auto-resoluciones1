from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .utils import as_text


SHEET_NAME = "datos_resoluciones"
COMMON_REQUIRED_COLUMNS = {
    "expediente_id", "cantidad_autores", "genero_grupo", "genero_revisor",
    "genero_asesor", "numero_expediente", "programa", "grado_a_optar",
    "titulo_investigacion", "autor1_nombre", "autor2_nombre", "autor3_nombre",
    "revisor_nombre", "revisor_tratamiento", "asesor_nombre", "asesor_tratamiento",
    "jurado1_nombre", "jurado1_tratamiento", "jurado2_nombre", "jurado2_tratamiento",
    "jurado3_nombre", "jurado3_tratamiento", "num_res_revision",
    "lugar_fecha_revision", "num_res_asignacion", "lugar_fecha_asignacion",
    "fecha_informe_asignacion", "num_res_designacion", "lugar_fecha_designacion",
    "fecha_informe_designacion", "num_res_fecha",
}


class ExcelError(ValueError):
    pass


def detect_modality(path: str | Path) -> str:
    name = Path(path).name.lower()
    if "segunda_especialidad" in name:
        return "segunda_especialidad"
    if "maestria" in name or "maestría" in name:
        return "maestria"
    raise ExcelError("No se pudo detectar la modalidad a partir del nombre del Excel.")


def required_columns(modality: str) -> set[str]:
    columns = set(COMMON_REQUIRED_COLUMNS)
    if modality == "maestria":
        columns.update({"lugar_fecha_sustentacion", "fecha_sustentacion", "hora_sustentacion"})
    else:
        columns.add("lugar_fecha_titulo")
    return columns


def read_expedients(path: str | Path) -> tuple[str, list[dict[str, Any]], list[str]]:
    path = Path(path)
    if not path.is_file():
        raise ExcelError(f"No existe el archivo: {path}")
    modality = detect_modality(path)
    workbook = load_workbook(path, read_only=True, data_only=True)
    if SHEET_NAME not in workbook.sheetnames:
        raise ExcelError(f"No existe la hoja '{SHEET_NAME}'.")
    sheet = workbook[SHEET_NAME]
    rows = sheet.iter_rows(values_only=True)
    try:
        raw_headers = next(rows)
    except StopIteration as exc:
        raise ExcelError("La hoja de datos está vacía.") from exc
    headers = [as_text(value) for value in raw_headers]
    if not any(headers):
        raise ExcelError("La fila de encabezados está vacía.")
    duplicates = {h for h in headers if h and headers.count(h) > 1}
    if duplicates:
        raise ExcelError("Encabezados duplicados: " + ", ".join(sorted(duplicates)))
    missing = sorted(required_columns(modality) - set(headers))
    if missing:
        raise ExcelError("Faltan columnas obligatorias: " + ", ".join(missing))

    expedients: list[dict[str, Any]] = []
    warnings: list[str] = []
    seen_ids: set[str] = set()
    for row_number, values in enumerate(rows, start=2):
        if not any(value is not None and as_text(value) for value in values):
            continue
        record = dict(zip(headers, values))
        record["_row"] = row_number
        expedition_id = as_text(record.get("expediente_id"))
        if not expedition_id:
            warnings.append(f"Fila {row_number}: se omitió porque no tiene expediente_id.")
            continue
        if expedition_id in seen_ids:
            warnings.append(f"Fila {row_number}: expediente_id duplicado '{expedition_id}'.")
        seen_ids.add(expedition_id)
        expedients.append(record)
    workbook.close()
    return modality, expedients, warnings
