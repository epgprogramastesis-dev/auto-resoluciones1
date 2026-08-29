import pytest

from src.context_builder import ContextError, build_base_context, normalize_treatment, quote_title


def record(count=1, gender="M"):
    return {
        "cantidad_autores": count, "genero_grupo": gender,
        "genero_revisor": "M", "genero_asesor": "F",
        "autor1_nombre": "Ana", "autor2_nombre": "Bea" if count >= 2 else "",
        "autor3_nombre": "Carla" if count >= 3 else "",
        "titulo_investigacion": "Mi tesis",
    }


@pytest.mark.parametrize("count,gender,expected", [
    (1, "M", ("el", "egresado", "solicita")),
    (1, "F", ("la", "egresada", "solicita")),
    (2, "F", ("las", "egresadas", "solicitan")),
    (2, "MIXTO", ("los", "egresados", "solicitan")),
    (3, "F", ("las", "egresadas", "solicitan")),
    (3, "MIXTO", ("los", "egresados", "solicitan")),
])
def test_grammar(count, gender, expected):
    context, _ = build_base_context(record(count, gender))
    assert (context["articulo_autor"], context["condicion_autor"], context["verbo_solicitar"]) == expected


@pytest.mark.parametrize("count", [0, 4])
def test_invalid_author_count(count):
    with pytest.raises(ContextError):
        build_base_context(record(count))


def test_required_author_missing():
    item = record(2, "F")
    item["autor2_nombre"] = ""
    with pytest.raises(ContextError, match="autor2"):
        build_base_context(item)


def test_three_authors_text():
    context, _ = build_base_context(record(3, "MIXTO"))
    assert context["autores_texto"] == "Ana, Bea y Carla"


@pytest.mark.parametrize("raw,expected", [("Dr", "Dr."), ("Dr.", "Dr."), ("Mg...", "Mg.")])
def test_treatment(raw, expected):
    assert normalize_treatment(raw) == expected


@pytest.mark.parametrize("raw", ["Título", '"Título"', "“Título”"])
def test_title_has_one_pair_of_quotes(raw):
    assert quote_title(raw) == "“Título”"
