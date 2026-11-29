import pytest
from pypdf import PdfWriter

from src.ingesta import (
    fragmentar,
    fragmentos_de_capitulos,
    fragmentos_de_paginas,
    ingerir,
    limpiar,
)


def test_fragmentar_con_solape():
    texto = " ".join(str(i) for i in range(25))
    trozos = [t.split() for t in fragmentar(texto, tamano=10, solape=3)]
    assert all(len(t) <= 10 for t in trozos)
    assert trozos[0][-3:] == trozos[1][:3]
    assert trozos[-1][-1] == "24"


def test_fragmentar_vacio_y_solape_invalido():
    assert fragmentar("") == []
    with pytest.raises(ValueError):
        fragmentar("a b", tamano=5, solape=5)


def test_conserva_numero_de_pagina():
    fragmentos = fragmentos_de_paginas("Libro", ["uno", "", "tres"])
    assert [f.pagina for f in fragmentos] == [1, 3]


def test_limpiar_une_palabras_cortadas():
    assert limpiar("delimita-\ndores   útiles") == "delimitadores útiles"


def test_sin_pdfs(tmp_path):
    with pytest.raises(FileNotFoundError):
        ingerir(tmp_path, tmp_path / "salida.jsonl")


def test_pdf_sin_texto(tmp_path):
    pdf = PdfWriter()
    pdf.add_blank_page(width=200, height=200)
    pdf.write(tmp_path / "escaneado.pdf")
    with pytest.raises(ValueError, match="escaneado"):
        ingerir(tmp_path, tmp_path / "salida.jsonl")


def test_capitulos_en_orden_y_sin_referencias():
    texto = (
        "portada\nCapítulo 1. A\nuno\n[1] Referencia\nCapítulo 7. mencionado\nCapítulo 2. B\ndos"
    )
    fragmentos = fragmentos_de_capitulos("Libro", texto)
    assert [f.capitulo for f in fragmentos] == [1, 2]
    assert "Referencia" not in fragmentos[0].texto
    assert "portada" not in fragmentos[0].texto


def test_solo_procesa_los_libros_listados(tmp_path):
    (tmp_path / "a.md").write_text("Capítulo 1. A\ntexto", encoding="utf-8")
    (tmp_path / "b.md").write_text("sin capítulos", encoding="utf-8")
    (tmp_path / "libros.json").write_text('{"a.md": "A"}', encoding="utf-8")
    assert ingerir(tmp_path, tmp_path / "salida.jsonl") == 1
