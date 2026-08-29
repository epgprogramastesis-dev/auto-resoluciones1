from __future__ import annotations

import csv
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable

from docxtpl import DocxTemplate

from .context_builder import ContextError, build_context
from .utils import as_text, safe_filename
from .validator import extract_markers, marker_followed_by_period, missing_marker_values, remaining_markers


RESOLUTION_TYPES = ("revision", "asignacion", "designacion", "fecha")
TREATMENT_FIELDS = ("revisor_tratamiento", "asesor_tratamiento", "jurado1_tratamiento", "jurado2_tratamiento", "jurado3_tratamiento")


@dataclass
class GenerationResult:
    expediente: str
    modality: str
    resolution_type: str
    file: str
    status: str
    message: str = ""


def find_templates(folder: str | Path, modality: str) -> dict[str, Path]:
    folder = Path(folder)
    found: dict[str, Path] = {}
    for path in folder.glob("*.docx"):
        lower = path.name.lower()
        if modality == "maestria" and "maestria" not in lower:
            continue
        if modality == "segunda_especialidad" and "segunda_especialidad" not in lower:
            continue
        if lower.startswith("01_"):
            found["revision"] = path
        elif lower.startswith("02_"):
            found["asignacion"] = path
        elif lower.startswith("03_"):
            found["designacion"] = path
        elif lower.startswith("04_"):
            found["fecha"] = path
    missing = [kind for kind in RESOLUTION_TYPES if kind not in found]
    if missing:
        raise ValueError("Faltan plantillas para: " + ", ".join(missing))
    return found


def context_for_template(context: dict[str, str], template_path: str | Path) -> dict[str, str]:
    """Adapta valores a defectos conocidos de puntuación/listado sin editar el DOCX."""
    rendered = dict(context)
    markers = extract_markers(template_path)
    if "autor1_nombre" in markers and "autores_texto" not in markers:
        rendered["autor1_nombre"] = context["autores_texto"]
        rendered["autor2_nombre"] = ""
        rendered["autor3_nombre"] = ""
    for field in TREATMENT_FIELDS:
        if field in markers and marker_followed_by_period(template_path, field):
            rendered[field] = rendered.get(field, "").rstrip(".")
    return rendered


def validate_expedient(record: dict[str, Any], modality: str, templates: dict[str, Path]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    for kind in RESOLUTION_TYPES:
        try:
            context, context_warnings = build_context(record, modality, kind)
            context = context_for_template(context, templates[kind])
            warnings.extend(context_warnings)
            missing = missing_marker_values(
                extract_markers(templates[kind]), context,
                allow_empty={"autor2_nombre", "autor3_nombre"},
            )
            if missing:
                errors.append(f"{kind}: marcadores sin valor: {', '.join(missing)}")
        except (ContextError, ValueError) as exc:
            errors.append(f"{kind}: {exc}")
    return list(dict.fromkeys(errors)), list(dict.fromkeys(warnings))


def generate_expedient(record: dict[str, Any], modality: str, templates: dict[str, Path], output_root: str | Path) -> list[GenerationResult]:
    expedition_id = as_text(record.get("expediente_id"))
    safe_id = safe_filename(expedition_id)
    output_dir = Path(output_root) / safe_id
    errors, warnings = validate_expedient(record, modality, templates)
    if errors:
        message = "; ".join(errors)
        return [GenerationResult(expedition_id, modality, kind, "", "ERROR", message) for kind in RESOLUTION_TYPES]
    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[GenerationResult] = []
    for kind in RESOLUTION_TYPES:
        output_file = output_dir / f"{safe_id}_{kind}.docx"
        temporary_file: Path | None = None
        try:
            context, _ = build_context(record, modality, kind)
            context = context_for_template(context, templates[kind])
            template = DocxTemplate(templates[kind])
            template.render(context, autoescape=True)
            with tempfile.NamedTemporaryFile(dir=output_dir, prefix=".generando_", suffix=".docx", delete=False) as handle:
                temporary_file = Path(handle.name)
            template.save(temporary_file)
            leftover = remaining_markers(temporary_file)
            if leftover:
                raise ValueError("Quedaron marcadores: " + ", ".join(sorted(leftover)))
            os.replace(temporary_file, output_file)
            temporary_file = None
            message = "; ".join(warnings)
            results.append(GenerationResult(expedition_id, modality, kind, str(output_file), "OK", message))
        except Exception as exc:
            results.append(GenerationResult(expedition_id, modality, kind, str(output_file), "ERROR", str(exc)))
        finally:
            if temporary_file is not None:
                temporary_file.unlink(missing_ok=True)
    return results


def write_report(results: Iterable[GenerationResult], output_root: str | Path) -> Path:
    report = Path(output_root) / "reporte_generacion.csv"
    report.parent.mkdir(parents=True, exist_ok=True)
    exists = report.exists() and report.stat().st_size > 0
    with report.open("a", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        if not exists:
            writer.writerow(["fecha_hora", "expediente", "modalidad", "tipo_resolucion", "archivo_generado", "estado", "mensaje_error"])
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for item in results:
            writer.writerow([now, item.expediente, item.modality, item.resolution_type, item.file, item.status, item.message])
    return report


def generate_many(records: Iterable[dict[str, Any]], modality: str, templates: dict[str, Path], output_root: str | Path, progress: Callable[[int, int], None] | None = None) -> list[GenerationResult]:
    records = list(records)
    all_results: list[GenerationResult] = []
    for index, record in enumerate(records, start=1):
        all_results.extend(generate_expedient(record, modality, templates, output_root))
        if progress:
            progress(index, len(records))
    write_report(all_results, output_root)
    return all_results
