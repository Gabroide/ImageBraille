"""Informe del estudio en los dos idiomas, páginas braille, imagen en tinta y orden `grafica`."""

import re
from functools import cache
from pathlib import Path

import cv2
import numpy as np
import pytest
from sympy import Integer, Rational, oo, pi

from imabraille.i18n import CASTELLANO, Contenido, contenido
from imabraille.__main__ import main
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.exportadores import Formato, exportar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.funciones.descripcion import describir_decimal, describir_valor
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.expresiones import interpretar
from imabraille.nucleo.funciones.grafica import GraficaTactil, OpcionesGrafica, dibujar
from imabraille.nucleo.funciones.informe import como_texto, redactar
from imabraille.nucleo.funciones.modelo import Funcion, Grafica, Limite, Tramo
from imabraille.nucleo.funciones.numeros import Valor, valor_exacto
from imabraille.nucleo.funciones.operaciones import X
from imabraille.nucleo.funciones.notacion import CON_PALABRAS
from imabraille.nucleo.funciones.paginas import componer, textos_grafica
from imabraille.nucleo.funciones.resultados import Estudio
from imabraille.nucleo.funciones.textos import TEXTOS, texto
from imabraille.nucleo.funciones.tinta import dibujar_tinta
from imabraille.nucleo.funciones.ventana import crear_ventana, ventana_automatica
from imabraille.nucleo.pagina import Pagina
from imabraille.orden_grafica import leer_tramo

PAGINA = Pagina.desde_formato("A4")
OPCIONES = OpcionesGrafica(cuadricula=True)
ES, CA = CASTELLANO, contenido("ca")
TROZOS = "trozos"
VARIADAS = ("x^3-3x", TROZOS, "2sen(x)", "(x^2+1)/(x-1)", "1/x", "abs(x)-1", "x*sen(x)", "e^x")


@cache
def caso(nombre: str) -> tuple[Funcion, Estudio]:
    if nombre == TROZOS:
        uno = Integer(1)
        funcion = Funcion((
            Tramo(interpretar("x^2"), Limite(-oo), Limite(uno, True)),
            Tramo(interpretar("x+2"), Limite(uno), Limite(Integer(4), True)),
        ))
    else:
        funcion = Funcion((Tramo(interpretar(nombre)),))
    return funcion, estudiar(funcion)


@cache
def grafica(nombre: str, rango: tuple[float, ...] = (-5, 5, -5, 5)) -> GraficaTactil:
    funcion, estudio = caso(nombre)
    ventana = crear_ventana(*rango, PAGINA)
    return dibujar(Grafica.de(funcion), (estudio,), ventana, OPCIONES, PAGINA)


def informe(nombre: str, idioma: Contenido = ES) -> str:
    return como_texto(redactar(*caso(nombre), idioma))


def todo(nombre: str, idioma: Contenido) -> str:
    """El informe y los textos que acompañan a la gráfica."""
    partes = textos_grafica(grafica(nombre), OPCIONES, idioma)
    return "\n".join([informe(nombre, idioma), *(f for t, fs in partes for f in (t, *fs))])


def en_orden(entero: str, *frases: str) -> None:
    posiciones = [entero.find(frase) for frase in frases]
    assert -1 not in posiciones, frases[posiciones.index(-1)]
    assert posiciones == sorted(posiciones)


def test_informe_cubica_en_orden() -> None:
    en_orden(
        informe("x^3-3x"),
        "f de x igual a x al cubo menos 3 por x.",
        "Dominio: todos los números reales.",
        "Recorrido: todos los números reales.",
        "Corta el eje x en x igual a raíz de 3 (aproximadamente 1,732).",
        "Signo",
        "Es continua en todo su dominio.",
        "Es decreciente para x mayor que menos 1 y menor que 1.",
        "Máximo relativo en x igual a menos 1, y igual a 2.",
        "Mínimo relativo en x igual a 1, y igual a menos 2.",
        "Concavidad hacia arriba para x mayor que 0.",
        "Punto de inflexión en x igual a 0, y igual a 0.",
        "No tiene asíntotas.",
        "Es impar: simétrica respecto al origen.",
        "No es periódica.",
    )


def test_informe_a_trozos_lista_el_salto() -> None:
    en_orden(
        informe(TROZOS),
        "f de x igual a x al cuadrado, para x menor o igual que 1.",
        "Dominio: x menor o igual que 4.",
        "Discontinuidad en x igual a 1, de salto finito: por la izquierda tiende a 1; "
        "por la derecha tiende a 3; en ese punto vale 1.",
        "Mínimo absoluto 0, en x igual a 0.",
    )
    assert "Es continua en todo su dominio" not in informe(TROZOS)


def test_informe_asintotas_y_periodo() -> None:
    racional = informe("(x^2+1)/(x-1)")
    assert "Dominio: todos los números reales salvo 1." in racional
    assert "Asíntota vertical: x igual a 1." in racional
    assert "Asíntota oblicua hacia los dos lados: y igual a x más 1." in racional
    assert "No tiene máximo absoluto: no está acotada superiormente." in racional
    assert "Asíntota horizontal hacia la izquierda: y igual a 0." in informe("e^x")
    assert "se acerca a 0, pero no lo alcanza" in informe("e^x")
    seno = informe("2sen(x)")
    assert "Se repite cada 2 por pi (aproximadamente 6,283) hacia los dos lados." in seno
    assert "Es periódica, de periodo 2 por pi (aproximadamente 6,283)." in seno


def test_informe_avisa_de_lo_aproximado() -> None:
    oscilante = informe("x*sen(x)")
    assert "demasiados puntos" in oscilante
    assert texto("numerico", ES) in oscilante
    assert "aproximadamente 3,142" in oscilante
    assert texto("numerico", ES) not in informe("x^3-3x")


def test_informe_sin_dominio() -> None:
    secciones = redactar(*caso("raiz(-1-x^2)"), ES)
    assert [s.titulo for s in secciones] == ["Función", "Dominio y recorrido"]
    assert secciones[1].frases == ("No está definida para ningún número real.",)


def test_numeros_con_palabras() -> None:
    assert describir_valor(valor_exacto(Integer(-3) / 4), ES) == "menos 3 partido por 4 (menos 0,75)"
    assert describir_valor(valor_exacto(Integer(1) / 3), CA) == (
        "1 dividit per 3 (aproximadament 0,333)"
    )
    assert describir_valor(Valor(-0.7391), ES) == "aproximadamente menos 0,739"
    assert describir_valor(Valor(-np.inf, -oo), CA) == "menys infinit"
    assert describir_decimal(-0.00012, ES) == "menos 1,2 por 10 elevado a menos 4"
    assert describir_decimal(-0.0, ES) == "0"


def test_textos_completos_en_los_dos_idiomas() -> None:
    for clave, es in TEXTOS.items():
        ca = CA.t(es)
        assert sorted(re.findall(r"{\w+}", es)) == sorted(re.findall(r"{\w+}", ca)), clave


def _palabras(entero: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]+", entero.lower()))


@pytest.mark.parametrize("nombre", VARIADAS)
def test_catalan_sin_castellano(nombre: str) -> None:
    solo_es = _palabras(" ".join(TEXTOS.values())) - _palabras(
        " ".join(map(CA.t, TEXTOS.values()))
    )
    assert {"más", "menos", "raíz", "dominio", "izquierda"} <= solo_es
    assert not _palabras(todo(nombre, CA)) & solo_es
    assert not re.search(r"[\d)] y ", todo(nombre, CA))  # la «y» suelta solo es la variable


@pytest.mark.parametrize("tabla, idioma", [(Tabla.ESPANOL, ES), (Tabla.CATALAN, CA)])
def test_letras_de_la_tabla(tabla: Tabla, idioma: Contenido) -> None:
    """Ningún texto tiene letras que liblouis no conozca: las escribe con un código."""
    letras = sorted(set("".join(idioma.t(es) for es in TEXTOS.values())) - set("{}_\n"))
    traductor = Traductor()
    for letra in letras:
        assert len(traductor.a_braille(letra, tabla)) <= 2, letra


@pytest.mark.parametrize("nombre", VARIADAS)
@pytest.mark.parametrize("tabla", Tabla)
def test_paginas_por_el_decodificador(nombre: str, tabla: Tabla) -> None:
    paginas = componer(caso(nombre)[1:], grafica(nombre), OPCIONES, tabla)
    assert all(isinstance(p, PaginaTexto) for p in paginas[:-1]) and len(paginas) > 1
    assert isinstance(paginas[-1], PaginaGrafica)
    leidas = decodificar(exportar(paginas, PAGINA, Formato.IBE)).a_paginas(PAGINA)
    assert leidas[:-1] == paginas[:-1]
    assert np.array_equal(leidas[-1].malla.matriz, paginas[-1].malla.matriz)
    for formato in (Formato.BRF, Formato.BRA):
        assert exportar(paginas, PAGINA, formato)


def test_paginas_titulo_y_formula() -> None:
    paginas = componer(
        caso("x^3-3x")[1:], grafica("x^3-3x"), OPCIONES, Tabla.ESPANOL, titulo="Ejercicio 3",
        notacion=CON_PALABRAS)
    lineas = [Traductor().a_texto(linea, Tabla.ESPANOL) for linea in paginas[0].lineas]
    assert lineas[0] == "Ejercicio 3"
    assert lineas[2] == "Fórmula"
    assert lineas[4].strip().startswith("f de x igual a x al cubo")


def test_leyenda_y_puntos() -> None:
    (_, ventana), (_, simbolos), (_, puntos) = textos_grafica(grafica(TROZOS), OPCIONES, ES)
    assert "El eje x va de menos 5 a 5." in ventana
    assert any("Eje x: una marca cada 1, larga en los múltiplos de 5." in f for f in ventana)
    assert [s.split(":")[0] for s in simbolos] == [
        "Flecha", "Cuadrado relleno", "Cuadrado hueco", "Aspa", "Puntos sueltos"
    ]
    assert puntos == [
        "x igual a 0, y igual a 0: mínimo relativo, corte con el eje x; aspa.",
        "x igual a 1, y igual a 1: punto incluido; cuadrado relleno.",
        "x igual a 1, y igual a 3: punto excluido; cuadrado hueco.",
    ]


def test_leyenda_asintotas_y_eje_en_el_borde() -> None:
    simbolos = textos_grafica(grafica("1/x"), OPCIONES, ES)[1][1]
    assert "Una asíntota coincide con el eje x y no se dibuja aparte." in simbolos
    assert "Puntos muy espaciados: asíntota." not in simbolos
    simbolos = textos_grafica(grafica("(x^2+1)/(x-1)"), OPCIONES, ES)[1][1]
    assert "Puntos muy espaciados: asíntota." in simbolos
    ventana = textos_grafica(grafica("e^x", (1, 4, 2, 60)), OPCIONES, ES)[0][1]
    assert any(f.startswith("El eje x se dibuja en el borde, en y igual a 2") for f in ventana)


@pytest.mark.parametrize("nombre", ["x^3-3x", TROZOS, "(x^2+1)/(x-1)"])
@pytest.mark.parametrize("ancho, alto", [(1240, 1754), (900, 600), (200, 200)])
def test_tinta_con_el_tamano_pedido(nombre: str, ancho: int, alto: int) -> None:
    datos = dibujar_tinta(grafica(nombre), ancho, alto)
    imagen = cv2.imdecode(np.frombuffer(datos, np.uint8), cv2.IMREAD_COLOR)
    assert imagen.shape == (alto, ancho, 3)
    azules = (imagen[:, :, 0] > 120) & (imagen[:, :, 2] < 60)
    assert azules.sum() > ancho / 4  # está la curva
    rojos = (imagen[:, :, 2] > 120) & (imagen[:, :, 0] < 60)
    assert bool(rojos.any()) == (nombre == "(x^2+1)/(x-1)")  # solo esta tiene asíntotas
    borde = np.concatenate([imagen[0], imagen[-1], imagen[:, 0], imagen[:, -1]])
    assert (borde == 255).all()  # nada queda cortado


def test_tinta_demasiado_pequena() -> None:
    with pytest.raises(ValueError, match="200"):
        dibujar_tinta(grafica("x^3-3x"), 100, 500)


def test_orden_grafica(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    salida, tinta = tmp_path / "cúbica.ibe", tmp_path / "cúbica.png"
    orden = ["grafica", "x^3-3x", "--salida", str(salida), "--tinta", str(tinta)]
    assert main([*orden, "--rango", "-3", "3", "-5", "5"]) == 0
    paginas = decodificar(salida.read_bytes()).a_paginas(PAGINA)
    assert isinstance(paginas[-1], PaginaGrafica)
    assert tinta.read_bytes().startswith(b"\x89PNG")
    assert "la gráfica" in capsys.readouterr().out
    assert main(["grafica", "x+*2", "--salida", str(salida)]) == 2


def test_orden_grafica_para_pantalla_tactil(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    orden = ["grafica", "x^2-4", "--rango", "-5", "5", "-5", "5", "--salida",
             str(tmp_path / "a.ibe"), "--pantalla", str(tmp_path / "pines.png")]
    for aparato, columnas in ((None, 60), ("monarch", 96)):
        assert main(orden + (["--aparato", aparato] if aparato else [])) == 0
        pines = cv2.imdecode(
            np.frombuffer((tmp_path / "pines.png").read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
        assert pines.shape == (40, columnas) and set(np.unique(pines)) == {0, 255}
        # El eje horizontal, entero.
        assert ((pines == 0).sum(axis=1) > columnas * 0.6).sum() == 1
    assert "el fabricante no ha confirmado" in capsys.readouterr().out


def test_orden_grafica_a_trozos(tmp_path: Path) -> None:
    salida = tmp_path / "trozos.ibe"
    assert main(["grafica", "x^2 si x<0", "x+1 si x >= 0", "--salida", str(salida)]) == 0
    funcion = Funcion((
        Tramo(X**2, superior=Limite(Integer(0))), Tramo(X + 1, Limite(Integer(0), True))))
    modelo, estudios, opciones = Grafica.de(funcion), (estudiar(funcion),), OpcionesGrafica()
    ventana = ventana_automatica(modelo, estudios, PAGINA)
    esperadas = componer(
        estudios, dibujar(modelo, estudios, ventana, opciones, PAGINA), opciones,
        Tabla.ESPANOL)
    paginas = decodificar(salida.read_bytes()).a_paginas(PAGINA)
    assert paginas[:-1] == esperadas[:-1]
    assert np.array_equal(paginas[-1].malla.matriz, esperadas[-1].malla.matriz)
    assert main(["grafica", "x si x<1", "x si x<2", "--salida", str(salida)]) == 2


def test_condicion_de_un_tramo() -> None:
    assert leer_tramo("x si -1/2 <= x < pi") == Tramo(
        X, Limite(Rational(-1, 2), True), Limite(pi, False))
    assert leer_tramo("2 si x>3") == Tramo(Integer(2), Limite(Integer(3)))
    for texto in ("x si x", "x si 0>x", "x si x=2", "x si 1<x<", "x si 2>x>1"):
        with pytest.raises(ValueError):
            leer_tramo(texto)
