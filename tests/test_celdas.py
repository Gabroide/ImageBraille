"""Conversión entre máscaras y Unicode, BRF, BRA y bytes transparentes."""

import pytest

from imabraille.nucleo.braille import celdas
from imabraille.nucleo.braille.celdas import SALTO_LINEA, CeldaNoValida, VarianteBra

TODAS = list(range(64))


@pytest.mark.parametrize(("escribir", "leer"), [
    (celdas.a_unicode, celdas.desde_unicode),
    (celdas.a_brf, celdas.desde_brf),
    (celdas.a_transparente, celdas.desde_transparente),
])
def test_ida_y_vuelta_de_las_64(escribir, leer) -> None:
    escrito = escribir(TODAS)
    assert len(set(escrito)) == 64
    assert leer(escrito) == TODAS


@pytest.mark.parametrize("variante", VarianteBra)
def test_ida_y_vuelta_bra(variante: VarianteBra) -> None:
    escrito = celdas.a_bra(TODAS, variante)
    assert len(set(escrito)) == 64
    assert celdas.desde_bra(escrito, variante) == TODAS
    for codificacion in ("cp1252", "cp850"):
        assert escrito.encode(codificacion).decode(codificacion) == escrito


def test_vectores_transparentes() -> None:
    assert celdas.a_transparente([1, 7, 0, 63]) == bytes.fromhex("01070077")


def test_vectores_de_texto() -> None:
    assert celdas.a_unicode([1, 7]) == "⠁⠇"
    assert celdas.a_brf([1, 7, 0, 63]) == "AL ="
    assert celdas.a_bra([1, 7, 0, 55], VarianteBra.ES_NUEVA) == "al á"
    assert celdas.a_bra([1, 7, 0, 55], VarianteBra.ES_ANTIGUA) == "al ("


def test_brf_acepta_minusculas() -> None:
    assert celdas.desde_brf("abz`{|}~") == celdas.desde_brf("ABZ@[\\]^")


def test_saltos_de_linea() -> None:
    mascaras = [1, SALTO_LINEA, SALTO_LINEA, 3]
    assert celdas.a_brf(mascaras) == "A\n\nB"
    assert celdas.desde_brf("A\r\n\r\nB") == mascaras


def test_valores_no_validos() -> None:
    with pytest.raises(CeldaNoValida):
        celdas.a_unicode([64])
    with pytest.raises(CeldaNoValida):
        celdas.a_transparente([SALTO_LINEA])
    with pytest.raises(CeldaNoValida):
        celdas.desde_transparente(b"\x08")
    with pytest.raises(CeldaNoValida):
        celdas.desde_unicode("⡀")
    with pytest.raises(CeldaNoValida):
        celdas.desde_brf("ñ")
