from __future__ import annotations

import re
from pathlib import Path
from zipfile import BadZipFile, ZipFile


MARKER_RE = re.compile(r"{{\s*([^{}]+?)\s*}}")


class TemplateError(ValueError):
    pass


def _template_text(path: str | Path) -> str:
    path = Path(path)
    try:
        with ZipFile(path) as archive:
            xml_parts = []
            for name in archive.namelist():
                if name == "word/document.xml" or re.fullmatch(r"word/(header|footer)\d+\.xml", name):
                    xml_parts.append(archive.read(name).decode("utf-8"))
    except (FileNotFoundError, BadZipFile) as exc:
        raise TemplateError(f"Plantilla DOCX no válida: {path}") from exc
    # Se eliminan etiquetas, no se insertan separadores, para recomponer runs partidos.
    return "\n".join(re.sub(r"<[^>]+>", "", part) for part in xml_parts)


def extract_markers(path: str | Path) -> set[str]:
    """Extrae marcadores incluso si Word los dividió en varios runs XML."""
    return {match.strip() for match in MARKER_RE.findall(_template_text(path))}


def marker_followed_by_period(path: str | Path, marker: str) -> bool:
    pattern = re.compile(r"{{\s*" + re.escape(marker) + r"\s*}}\s*\.")
    return bool(pattern.search(_template_text(path)))


def missing_marker_values(markers: set[str], context: dict[str, str], allow_empty: set[str] | None = None) -> list[str]:
    allow_empty = allow_empty or set()
    return sorted(marker for marker in markers if marker not in context or (context[marker] == "" and marker not in allow_empty))


def remaining_markers(path: str | Path) -> set[str]:
    return extract_markers(path)
