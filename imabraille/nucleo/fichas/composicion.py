"""De una ficha a sus páginas, para la impresora braille o para papel microcapsulado.

El texto y los gráficos no comparten página, salvo en papel microcapsulado.
"""

from collections.abc import Sequence
from dataclasses import replace

from imabraille.i18n import M_, N_
from imabraille.nucleo.aula.alumnado import Alumno
from imabraille.nucleo.braille.imagen_texto import PASO_VERTICAL
from imabraille.nucleo.braille.maquetacion import Bloque, Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.braille.traductor import ErrorTraduccion, Traductor
from imabraille.nucleo.documento_braille import (
    LineaBraille, PaginaBraille, PaginaGrafica, PaginaTexto,
)
from imabraille.nucleo.microcapsulado import PaginaMixta

from .identificador import identificar
from .material import MaterialCargado, PautaCargada, cargar
from .modelo import Cabecera, Ejercicio, ErrorFicha, Ficha, Version
from .soluciones import Frase
from .variantes import azar_de

TEXTOS: dict[str, str] = {
    "nombre": N_("Nombre:"),
    "solucionario": N_("Solucionario"),
    "solucionario_de": N_("Solucionario de {nombre}"),
    "solucion": N_("Solución: {solucion}"),
    "ejercicio": N_("Ejercicio {n}"),
}
# Parte de la página que debe quedar para el gráfico que va debajo de su enunciado.
PARTE_GRAFICO = 0.3
# Líneas de sobra para maquetar un texto sin repartirlo en páginas.
_SIN_LIMITE = 100_000

_Linea = tuple[LineaBraille, str]  # con su texto en tinta
_EN_BLANCO: _Linea = ((), "")


def tabla_de(ficha: Ficha, alumno: Alumno | None) -> Tabla:
    """La del alumno o, sin él, la de la ficha."""
    return ficha.tabla if alumno is None else alumno.tabla


def componer(
    ficha: Ficha, version: Version = Version.ALUMNO, alumno: Alumno | None = None
) -> list[PaginaBraille]:
    """Páginas de la ficha. El gráfico de cada ejercicio va detrás de la de su enunciado.

    Lanza `ErrorFicha` si falla un ejercicio y `ErrorTraduccion` si falta su braille.
    """
    return _Compositor(ficha, version, alumno, mixtas=False).componer()


def componer_microcapsulado(
    ficha: Ficha, version: Version = Version.ALUMNO, alumno: Alumno | None = None
) -> list[PaginaBraille | PaginaMixta]:
    """Como `componer`, con cada gráfico debajo de su enunciado si cabe ahí.

    Los que se reparten en varias hojas, tienen puntos editados a mano o son un documento
    conservan sus páginas.
    """
    return _Compositor(ficha, version, alumno, mixtas=True).componer()


class _Compositor:
    """Llena páginas de texto con los ejercicios e intercala sus gráficos."""

    def __init__(
        self, ficha: Ficha, version: Version, alumno: Alumno | None, mixtas: bool
    ) -> None:
        self._ficha, self._version, self._alumno = ficha, version, alumno
        self._mixtas, self._pagina = mixtas, ficha.pagina
        self._tabla = tabla_de(ficha, alumno)
        self._idioma, self._traductor = contenido_de(self._tabla), Traductor()
        self._alto = ficha.pagina.lineas_por_pagina
        self._azar = azar_de(ficha.semilla, alumno)  # igual en las dos versiones
        self._paginas: list[PaginaBraille | PaginaMixta] = []
        self._lineas: list[_Linea] = []  # de la página que se está llenando

    def componer(self) -> list[PaginaBraille | PaginaMixta]:
        """Cabecera y ejercicios, numerados desde el 1."""
        self._lineas = self._cabecera(self._ficha.cabecera)
        for numero, ejercicio in enumerate(self._ficha.ejercicios, 1):
            try:
                self._ejercicio(numero, ejercicio)
            except ErrorTraduccion:
                raise
            except ValueError as error:
                raise ErrorFicha(
                    M_("Ejercicio {n}: {error}", n=numero, error=error)) from error
        self._cerrar()
        return self._paginas

    # Textos.
    def _t(self, clave: str, **datos: object) -> str:
        return self._idioma.t(TEXTOS[clave]).format(**datos)

    def _maquetar(self, textos: Sequence[tuple[str, Estilo]]) -> list[_Linea]:
        bloques = [
            Bloque(self._traductor.a_braille(texto, self._tabla), estilo, texto)
            for texto, estilo in textos]
        hojas = maquetar(bloques, self._pagina.caracteres_por_linea, _SIN_LIMITE)
        return [linea for hoja in hojas for linea in zip(hoja.lineas, hoja.tinta, strict=True)]

    def _cabecera(self, cabecera: Cabecera) -> list[_Linea]:
        """Título, asignatura y curso, y fecha y nombre: una línea cada uno, si no son muy largos."""
        nombre = "" if self._alumno is None else self._alumno.nombre
        if self._version is Version.ALUMNO:
            final = f"{self._t('nombre')} {nombre}"
        elif nombre:
            final = self._t("solucionario_de", nombre=nombre)
        else:
            final = self._t("solucionario")
        lineas: list[_Linea] = []
        for texto in (
            cabecera.titulo, ", ".join(filter(None, (cabecera.asignatura, cabecera.curso))),
            f"{cabecera.fecha} {final}".strip()):
            lineas += self._maquetar([(texto, Estilo.TITULO)]) if texto else [_EN_BLANCO]
        return lineas

    def _texto(
        self, numero: int, ejercicio: Ejercicio, lectura: Sequence[str] = (),
        calculada: Sequence[Frase] = (),
    ) -> list[_Linea]:
        """Enunciado, lo necesario para leer el dibujo y sitio para responder, o la solución.

        La escrita va antes que la `calculada` de una variante.
        """
        textos = [(f"{numero}. {ejercicio.enunciado}", Estilo.PARRAFO)]
        textos += [(frase, Estilo.LISTA) for frase in lectura]
        if self._version is Version.ALUMNO:
            return self._maquetar(textos) + [_EN_BLANCO] * ejercicio.lineas_respuesta
        if ejercicio.solucion or calculada:
            solucion = self._t("solucion", solucion=ejercicio.solucion).strip()
            textos.append((solucion, Estilo.PARRAFO))
        return self._maquetar([*textos, *calculada])

    # Páginas.
    def _ejercicio(self, numero: int, ejercicio: Ejercicio) -> None:
        ejercicio, material = cargar(ejercicio, self._version, self._azar)
        if material is None:
            self._colocar(self._texto(numero, ejercicio))
            return
        if self._mixtas and material.ajustable and self._con_grafico(numero, ejercicio, material):
            return
        compuesto = material.componer(self._pagina, self._tabla, self._t("ejercicio", n=numero))
        self._colocar(self._texto(numero, ejercicio, compuesto.lectura, compuesto.solucion))
        self._cerrar()
        self._paginas += [
            identificar(hoja, numero, self._tabla)
            if isinstance(hoja, PaginaGrafica) and compuesto.una_hoja else hoja
            for hoja in compuesto.paginas]

    def _colocar(self, lineas: list[_Linea]) -> None:
        """Añade un ejercicio sin partirlo, si cabe entero en una página."""
        separadas = [_EN_BLANCO, *lineas] if self._lineas else lineas
        if len(self._lineas) + len(separadas) > self._alto and len(lineas) <= self._alto:
            self._cerrar()
            separadas = lineas
        for linea in separadas:
            if len(self._lineas) == self._alto:
                self._cerrar()
            self._lineas.append(linea)

    def _cerrar(self) -> None:
        """Termina la página de texto, si tiene algo."""
        if self._lineas:
            self._paginas.append(self._hoja(self._lineas))
        self._lineas = []

    @staticmethod
    def _hoja(lineas: Sequence[_Linea]) -> PaginaTexto:
        return PaginaTexto.desde_lineas(*zip(*lineas))

    def _con_grafico(
        self, numero: int, ejercicio: Ejercicio, material: MaterialCargado | PautaCargada
    ) -> bool:
        """Pone el gráfico debajo del enunciado, en esta página o en otra nueva, si hay sitio."""
        previas = [[*self._lineas, _EN_BLANCO]] if self._lineas else []
        for antes in (*previas, []):
            mixta = self._mixta(numero, ejercicio, material, antes)
            if mixta is not None:
                if not antes:
                    self._cerrar()
                self._lineas = []
                self._paginas.append(mixta)
                return True
        return False

    def _mixta(
        self, numero: int, ejercicio: Ejercicio, material: MaterialCargado | PautaCargada,
        antes: list[_Linea],
    ) -> PaginaMixta | None:
        """None si el texto no deja sitio o el dibujo no se puede hacer en el que queda.

        El texto dice la escala del dibujo, que depende del sitio: si con ella no cabe en las líneas
        previstas, se prueba con más.
        """
        ocupadas = len(antes) + len(self._texto(numero, ejercicio)) + 1
        while self._alto - ocupadas >= PARTE_GRAFICO * self._alto:
            margen_mm = self._pagina.margen_superior_mm + ocupadas * PASO_VERTICAL / 100
            try:
                compuesto = material.componer(
                    replace(self._pagina, margen_superior_mm=margen_mm), self._tabla, "")
            except ErrorFicha:
                raise
            except ValueError:
                return None
            lineas = [
                *antes, *self._texto(numero, ejercicio, compuesto.lectura, compuesto.solucion)]
            if len(lineas) < ocupadas:
                return PaginaMixta(self._hoja(lineas), *compuesto.paginas)
            ocupadas = len(lineas) + 1
        return None
