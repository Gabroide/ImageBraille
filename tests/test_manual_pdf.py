"""Manual en PDF: lectura del Markdown, capturas con texto alternativo e idioma del catálogo."""

import pytest

from herramientas.manual_pdf import LENGUAS, RAIZ, bloques, celdas, fijar_idioma, ruta_manual

EJEMPLO = """# Título

> **Nota** de revisión.

Un párrafo con `código`.

1. Uno
2. Dos

- Viñeta

| Tecla | Acción |
|---|---|
| a·\\|x\\| | Valor absoluto |

```powershell
orden uno
orden dos
```
![Texto alternativo](manual/capturas/es/idioma.png)
"""


def test_bloques_del_markdown():
    lista = bloques(EJEMPLO)
    assert [b.tipo for b in lista] == [
        "titulo", "cita", "parrafo", "numerada", "lista", "tabla", "codigo", "imagen"]
    assert lista[0].nivel == 1 and lista[0].lineas == ("Título",)
    assert lista[3].lineas == ("Uno", "Dos")
    assert lista[5].lineas[1:] == ("| a·\\|x\\| | Valor absoluto |",)
    assert lista[6].lineas == ("orden uno", "orden dos")
    assert lista[7].lineas == ("Texto alternativo",) and lista[7].ruta.endswith("idioma.png")


def test_celdas_con_barra_literal():
    assert celdas("| a·\\|x\\| | Valor absoluto |") == ["a·|x|", "Valor absoluto"]


@pytest.mark.parametrize("idioma", LENGUAS)
def test_cada_manual_lleva_sus_capturas_con_texto_alternativo(idioma):
    imagenes = [b for b in bloques(ruta_manual(idioma).read_text(encoding="utf-8"))
                if b.tipo == "imagen"]
    assert len(imagenes) == 10
    for imagen in imagenes:
        assert len(imagen.lineas[0]) > 80
        assert f"/{idioma}/" in imagen.ruta and (RAIZ / imagen.ruta).is_file()


def test_idioma_del_catalogo_sin_mover_bytes(tmp_path):
    ruta = tmp_path / "a.pdf"
    datos = b"%PDF-1.7\r\n1 0 obj\r\n<</Type/Catalog/Pages 2 0 R/Lang(es) /MarkInfo<<>>>>\r\n"
    ruta.write_bytes(datos)
    fijar_idioma(ruta, "eu")
    assert ruta.read_bytes() == datos.replace(b"(es)", b"(eu)")
    ruta.write_bytes(b"%PDF-1.7 sin catalogo")
    with pytest.raises(RuntimeError):
        fijar_idioma(ruta, "eu")
