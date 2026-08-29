from __future__ import annotations

from typing import Any

from .utils import as_text


class ContextError(ValueError):
    pass


def normalize_treatment(value: Any) -> str:
    text = as_text(value).rstrip().rstrip(".").rstrip()
    return f"{text}." if text else ""


def quote_title(value: Any) -> str:
    text = as_text(value).strip()
    if len(text) >= 2 and ((text[0] == '"' and text[-1] == '"') or (text[0] == "“" and text[-1] == "”")):
        text = text[1:-1].strip()
    return f"“{text}”" if text else ""


def _author_grammar(count: int, gender: str) -> dict[str, str]:
    gender = gender.upper()
    if gender not in {"M", "F", "MIXTO"}:
        raise ContextError("genero_grupo debe ser M, F o MIXTO.")
    if count == 1:
        if gender == "MIXTO":
            raise ContextError("genero_grupo MIXTO no es válido para un solo autor.")
        female = gender == "F"
        return {
            "articulo_autor": "la" if female else "el",
            "contraccion_autor": "de la" if female else "del",
            "titulo_bachiller": "Bachiller",
            "condicion_autor": "egresada" if female else "egresado",
            "pronombre_autor": "quien", "verbo_solicitar": "solicita",
            "verbo_haber": "ha", "rol_sustentante": "sustentante",
            "posesivo_autor": "su",
            "concordancia_respectivos": "respectiva" if female else "respectivo",
            "palabra_expediente": "expediente",
        }
    female = gender == "F"
    return {
        "articulo_autor": "las" if female else "los",
        "contraccion_autor": "de las" if female else "de los",
        "titulo_bachiller": "Bachilleres",
        "condicion_autor": "egresadas" if female else "egresados",
        "pronombre_autor": "quienes", "verbo_solicitar": "solicitan",
        "verbo_haber": "han", "rol_sustentante": "sustentantes",
        "posesivo_autor": "sus",
        "concordancia_respectivos": "respectivas" if female else "respectivos",
        "palabra_expediente": "expedientes",
    }


def _person_grammar(record: dict[str, Any]) -> dict[str, str]:
    reviewer = as_text(record.get("genero_revisor")).upper()
    adviser = as_text(record.get("genero_asesor")).upper()
    if reviewer not in {"M", "F"}:
        raise ContextError("genero_revisor debe ser M o F.")
    if adviser not in {"M", "F"}:
        raise ContextError("genero_asesor debe ser M o F.")
    return {
        "rol_revisor": "revisora" if reviewer == "F" else "revisor",
        "rol_asesor": "asesora" if adviser == "F" else "asesor",
        "contraccion_asesor": "a la" if adviser == "F" else "al",
    }


def build_base_context(record: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    try:
        count = int(record.get("cantidad_autores"))
    except (TypeError, ValueError) as exc:
        raise ContextError("cantidad_autores debe ser un entero entre 1 y 3.") from exc
    if count not in {1, 2, 3}:
        raise ContextError("cantidad_autores debe estar entre 1 y 3.")

    authors = [as_text(record.get(f"autor{i}_nombre")) for i in range(1, 4)]
    missing = [str(i) for i in range(1, count + 1) if not authors[i - 1]]
    if missing:
        raise ContextError("Falta nombre de autor obligatorio: autor" + ", autor".join(missing) + "_nombre.")
    warnings = [f"autor{i}_nombre se ignoró porque cantidad_autores={count}." for i in range(count + 1, 4) if authors[i - 1]]
    active = authors[:count]
    if count == 1:
        authors_text = active[0]
    elif count == 2:
        authors_text = f"{active[0]} y {active[1]}"
    else:
        authors_text = f"{active[0]}, {active[1]} y {active[2]}"

    context = {key: as_text(value) for key, value in record.items() if not key.startswith("_")}
    for index in range(1, 4):
        context[f"autor{index}_nombre"] = authors[index - 1] if index <= count else ""
    context["autores_texto"] = authors_text
    context.update(_author_grammar(count, as_text(record.get("genero_grupo"))))
    context.update(_person_grammar(record))
    for key in ("revisor_tratamiento", "asesor_tratamiento", "jurado1_tratamiento", "jurado2_tratamiento", "jurado3_tratamiento"):
        context[key] = normalize_treatment(record.get(key))
    context["titulo_investigacion_citado"] = quote_title(record.get("titulo_investigacion"))
    context["rd_revision"] = as_text(record.get("num_res_revision"))
    context["rd_asignacion"] = as_text(record.get("num_res_asignacion"))
    return context, warnings


def build_context(record: dict[str, Any], modality: str, resolution_type: str) -> tuple[dict[str, str], list[str]]:
    context, warnings = build_base_context(record)
    mapping = {
        "revision": ("num_res_revision", "lugar_fecha_revision", None),
        "asignacion": ("num_res_asignacion", "lugar_fecha_asignacion", "fecha_informe_asignacion"),
        "designacion": ("num_res_designacion", "lugar_fecha_designacion", "fecha_informe_designacion"),
        "fecha": ("num_res_fecha", "lugar_fecha_sustentacion" if modality == "maestria" else "lugar_fecha_titulo", None),
    }
    if resolution_type not in mapping:
        raise ContextError(f"Tipo de resolución desconocido: {resolution_type}")
    number_key, date_key, report_key = mapping[resolution_type]
    context["numero_resolucion"] = as_text(record.get(number_key))
    context["lugar_fecha"] = as_text(record.get(date_key))
    if report_key:
        context["fecha_informe"] = as_text(record.get(report_key))
    return context, warnings
