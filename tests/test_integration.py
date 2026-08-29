from pathlib import Path

import pytest
from docx import Document
from openpyxl import Workbook

from src.document_generator import find_templates, generate_expedient
from src.excel_reader import read_expedients
from src.validator import missing_marker_values, remaining_markers


COMMON = [
    "expediente_id", "cantidad_autores", "genero_grupo", "genero_revisor", "genero_asesor",
    "numero_expediente", "programa", "grado_a_optar", "titulo_investigacion", "autor1_nombre",
    "autor2_nombre", "autor3_nombre", "revisor_nombre", "revisor_tratamiento", "asesor_nombre",
    "asesor_tratamiento", "jurado1_nombre", "jurado1_tratamiento", "jurado2_nombre",
    "jurado2_tratamiento", "jurado3_nombre", "jurado3_tratamiento", "num_res_revision",
    "lugar_fecha_revision", "num_res_asignacion", "lugar_fecha_asignacion", "fecha_informe_asignacion",
    "num_res_designacion", "lugar_fecha_designacion", "fecha_informe_designacion", "num_res_fecha",
]


def create_case(tmp_path: Path, modality: str):
    extra = ["lugar_fecha_sustentacion", "fecha_sustentacion", "hora_sustentacion"] if modality == "maestria" else ["lugar_fecha_titulo"]
    headers = COMMON + extra
    values = {
        "expediente_id": "EXP:01", "cantidad_autores": 1, "genero_grupo": "F", "genero_revisor": "M",
        "genero_asesor": "F", "numero_expediente": "123", "programa": "Programa", "grado_a_optar": "Grado",
        "titulo_investigacion": "Tema", "autor1_nombre": "Ana", "autor2_nombre": "", "autor3_nombre": "",
        "revisor_nombre": "Rev", "revisor_tratamiento": "Dr", "asesor_nombre": "Ase", "asesor_tratamiento": "Dra.",
        "jurado1_nombre": "J1", "jurado1_tratamiento": "Dr", "jurado2_nombre": "J2", "jurado2_tratamiento": "Mg.",
        "jurado3_nombre": "J3", "jurado3_tratamiento": "Dr.", "num_res_revision": "R1", "lugar_fecha_revision": "L1",
        "num_res_asignacion": "R2", "lugar_fecha_asignacion": "L2", "fecha_informe_asignacion": "F2",
        "num_res_designacion": "R3", "lugar_fecha_designacion": "L3", "fecha_informe_designacion": "F3",
        "num_res_fecha": "R4", "lugar_fecha_sustentacion": "L4", "fecha_sustentacion": "Día",
        "hora_sustentacion": "10:00", "lugar_fecha_titulo": "L4",
    }
    excel = tmp_path / f"base_resoluciones_{modality}.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "datos_resoluciones"
    ws.append(headers)
    ws.append([values[h] for h in headers])
    wb.create_sheet("LEEME")
    wb.save(excel)
    template_dir = tmp_path / "plantillas" / modality
    template_dir.mkdir(parents=True)
    markers = {
        "01": "{{ numero_resolucion }} {{ lugar_fecha }} {{ autor1_nombre }} {{ autor2_nombre }} {{ autor3_nombre }} {{ titulo_investigacion_citado }}",
        "02": "{{ numero_resolucion }} {{ lugar_fecha }} {{ rd_revision }} {{ fecha_informe }} {{ asesor_tratamiento }}",
        "03": "{{ numero_resolucion }} {{ lugar_fecha }} {{ rd_asignacion }} {{ fecha_informe }} {{ jurado1_nombre }}",
        "04": "{{ numero_resolucion }} {{ lugar_fecha }} {{ rd_asignacion }}" + (" {{ fecha_sustentacion }} {{ hora_sustentacion }}" if modality == "maestria" else ""),
    }
    names = {"01": "revision", "02": "asignacion", "03": "designacion", "04": "fecha"}
    for number, text in markers.items():
        doc = Document()
        paragraph = doc.add_paragraph()
        # Marcador partido entre runs para probar la extracción y docxtpl.
        paragraph.add_run(text[:4])
        paragraph.add_run(text[4:])
        doc.save(template_dir / f"{number}_{modality}_{names[number]}_plantilla.docx")
    return excel, template_dir


@pytest.mark.parametrize("modality", ["maestria", "segunda_especialidad"])
def test_each_modality_generates_four_documents(tmp_path, modality):
    excel, template_dir = create_case(tmp_path, modality)
    detected, records, warnings = read_expedients(excel)
    assert detected == modality and not warnings
    results = generate_expedient(records[0], detected, find_templates(template_dir, detected), tmp_path / "salida")
    assert len(results) == 4
    assert all(result.status == "OK" and Path(result.file).exists() for result in results)
    assert all(not remaining_markers(result.file) for result in results)


def test_marker_without_value():
    assert missing_marker_values({"presente", "ausente"}, {"presente": "sí", "ausente": ""}) == ["ausente"]


def test_existing_documents_are_backed_up_before_replacement(tmp_path):
    excel, template_dir = create_case(tmp_path, "maestria")
    modality, records, _ = read_expedients(excel)
    templates = find_templates(template_dir, modality)
    output = tmp_path / "salida"
    first = generate_expedient(records[0], modality, templates, output)
    original_contents = {Path(item.file).name: Path(item.file).read_bytes() for item in first}
    second = generate_expedient(records[0], modality, templates, output)
    assert all("respaldado" in item.message for item in second)
    backups = list((output / "_respaldos").rglob("*.docx"))
    assert len(backups) == 4
    assert all(path.read_bytes() == original_contents[path.name] for path in backups)
