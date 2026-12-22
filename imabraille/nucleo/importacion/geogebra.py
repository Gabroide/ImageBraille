"""Importación de GeoGebra (`.ggb`): una figura, una gráfica de funciones o las dos juntas."""

import math
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from imabraille.i18n import M_, Mensaje, unir
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.funciones.definicion import DatosVentana, ErrorDatos, construir_funcion
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.funciones.modelo import MAX_FUNCIONES, Estilo
from imabraille.nucleo.funciones.operaciones import ErrorExpresion
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.estado import DatosPlano, EstadoFigura
from imabraille.nucleo.imagen import leer_archivo
from imabraille.nucleo.importacion.geogebra_elementos import TIPOS, Geometria
from imabraille.nucleo.importacion.geogebra_expresiones import (
    Entorno, decimal, traducir_funcion,
)
from imabraille.nucleo.importacion.geogebra_xml import (
    Construccion, Objeto, SinSoporte, leer_construccion,
)
from imabraille.nucleo.importacion.modelo import ErrorImportacion
from imabraille.nucleo.pagina import Pagina

EXTENSION_GEOGEBRA = ".ggb"
_TEXTO = re.compile(r'\s*(?:["“”]([^"“”]*)["“”]|([^\W\d](?:_\{[^}]*\}|\w)*[\'′]*))\s*(?:\+|$)')
_LATEX = re.compile(r"[\\{}^_]")
_NOMBRES = {
    "boolean": M_("casilla"), "button": M_("botón"), "textfield": M_("campo de entrada"),
    "image": M_("imagen"), "locus": M_("lugar geométrico"), "text": M_("texto"),
    "function": M_("función"), "functionnvar": M_("función de varias variables"),
    "angle": M_("ángulo")}
_SIN_DIBUJO = {"numeric", "boolean", "button", "textfield"}  # controles y números


@dataclass(frozen=True)
class ImportacionGeogebra:
    """Lo que se ha podido leer, con la ventana de GeoGebra. Con funciones, es una gráfica."""

    elementos: tuple[DatosElemento, ...]
    funciones: tuple[DatosFuncion, ...]
    ventana: DatosVentana | None
    ejes: bool
    misma_escala: bool
    avisos: tuple[str, ...]

    def figura(self, pagina: Pagina, tabla: Tabla) -> EstadoFigura:
        """Si no hay funciones."""
        return EstadoFigura(
            self.elementos, DatosPlano(self.ejes, ventana=self.ventana), pagina, tabla)

    def grafica(self, pagina: Pagina, tabla: Tabla, ventana: DatosVentana) -> EstadoGrafica:
        """Con la geometría en los mismos ejes. `ventana` puede ser otra que la de GeoGebra."""
        return EstadoGrafica(
            self.funciones, (), pagina, ventana, OpcionesGrafica(misma_escala=self.misma_escala),
            tabla, elementos=self.elementos)


def importar_geogebra(ruta: str | Path) -> ImportacionGeogebra:
    """Lanza `OSError`, `ImagenNoValida` o `ErrorImportacion`."""
    return leer_geogebra(leer_archivo(ruta), Path(ruta).name)


def leer_geogebra(datos: bytes, nombre: str) -> ImportacionGeogebra:
    """Como `importar_geogebra`, con los bytes del archivo; `nombre` es para los mensajes."""
    importacion = _Importador(leer_construccion(datos, nombre)).importar()
    if not importacion.elementos and not importacion.funciones:
        raise ErrorImportacion(unir((
            M_("«{nombre}» no tiene nada visible que se pueda importar.", nombre=nombre),
            *importacion.avisos)))
    return importacion


class _Importador:
    def __init__(self, construccion: Construccion) -> None:
        objetos = construccion.objetos
        casillas = {
            o.nombre: o.atributo("value", "val") == "true" for o in objetos if o.tipo == "boolean"}
        vistos = [o for o in objetos if o.visible(casillas)]
        numero, fuera = _elegir_vista(vistos)
        self._objetos = objetos
        self._visibles = [o for o in vistos if o.en_vista(numero)]
        self._vista = construccion.vistas.get(numero)
        self._entorno = Entorno({
            o.nombre: valor for o in objetos if o.tipo in ("numeric", "angle")
            and math.isfinite(valor := o.numero("value", "val"))})
        self._geometria = Geometria(objetos, {o.nombre for o in self._visibles})
        self._funciones: list[DatosFuncion] = []
        self._sin_soporte: list[str] = []
        self._avisos: list[str] = []
        if fuera:
            self._avisos.append(M_(
                "Se importa la vista gráfica {numero} de GeoGebra. Solo están en la otra: "
                "{objetos}.", numero=numero, objetos=", ".join(o.nombre for o in fuera)))

    def importar(self) -> ImportacionGeogebra:
        nombres = {o.nombre for o in self._visibles}
        for objeto in sorted(self._visibles, key=lambda o: o.tipo != "point"):
            if objeto.tipo in TIPOS:
                self._probar(objeto, self._geometria.anadir)
        for objeto in self._objetos:  # también las ocultas, que otras pueden usar
            if objeto.tipo == "function":
                self._funcion(objeto, objeto.nombre in nombres)
        for objeto in self._visibles:
            if objeto.tipo == "text":
                self._probar(objeto, self._rotulo)
            elif objeto.tipo not in TIPOS and objeto.tipo != "function":
                if objeto.tipo != "numeric" or objeto.xml.find("slider") is None:
                    self._sin_soporte.append(_describir(objeto))
        return ImportacionGeogebra(
            tuple(self._geometria.datos), self._con_estilos(), *self._ventana(),
            (*self._avisos, *self._geometria.avisos, *self._finales(nombres)))

    def _probar(self, objeto: Objeto, traducir: Callable[[Objeto], None]) -> None:
        try:
            traducir(objeto)
        except SinSoporte:
            self._sin_soporte.append(_describir(objeto))

    def _funcion(self, o: Objeto, visible: bool) -> None:
        usados = set(self._entorno.usados)
        try:
            if not o.expresion:  # la da un comando, por ejemplo una derivada
                raise SinSoporte
            tramos = traducir_funcion(o.nombre, o.expresion, self._entorno)
            construir_funcion(tramos)
        except (SinSoporte, ErrorExpresion, ErrorDatos) as error:
            if visible and isinstance(error, SinSoporte):
                self._sin_soporte.append(_describir(o))
            elif visible:
                self._avisos.append(M_(
                    "No se importa la función {nombre}: {motivo}.", nombre=o.nombre,
                    motivo=error))
            visible = False
        if not visible:
            self._entorno.usados = usados
        elif len(self._funciones) == MAX_FUNCIONES:
            self._avisos.append(M_(
                "No se importa la función {nombre}: una gráfica lleva {maximo} como máximo.",
                nombre=o.nombre, maximo=MAX_FUNCIONES))
        else:
            continua = o.atributo("lineStyle", "type", "0") == "0"
            self._funciones.append(DatosFuncion(
                tramos, Estilo.CONTINUA if continua else Estilo.DISCONTINUA))

    def _con_estilos(self) -> tuple[DatosFuncion, ...]:
        """Cada función debe llevar un estilo distinto: la primera que lo pide lo conserva."""
        libres = [e for e in Estilo if e not in {f.estilo for f in self._funciones}]
        usados: set[Estilo] = set()
        hechas = []
        for funcion in self._funciones:
            if funcion.estilo in usados:
                funcion = replace(funcion, estilo=libres.pop(0))
            usados.add(funcion.estilo)
            hechas.append(funcion)
        if hechas != self._funciones:
            self._avisos.append(M_(
                "Se ha cambiado el estilo de línea de alguna función: cada una debe llevar uno "
                "distinto."))
        return tuple(hechas)

    def _rotulo(self, o: Objeto) -> None:
        texto = self._leer_texto(o)
        if not texto:
            return
        x, y = (o.numero("absoluteScreenLocation", eje) for eje in "xy")
        if math.isfinite(x) and math.isfinite(y) and self._vista is not None:
            lugar = self._vista.en_plano(x, y)
        else:
            lugar = self._geometria.inicio(o) or (0.0, 0.0)
        self._geometria.anadir_rotulo(texto, lugar)

    def _leer_texto(self, o: Objeto) -> str:
        """Textos entre comillas y valores de números, unidos con «+». Lanza `SinSoporte`."""
        partes, i, expresion = [], 0, o.expresion.strip()
        while i < len(expresion):
            parte = _TEXTO.match(expresion, i)
            if parte is None or (parte[2] and parte[2] not in self._entorno.numeros):
                raise SinSoporte
            if parte[2]:
                self._entorno.usados.add(parte[2])
                partes.append(decimal(round(self._entorno.numeros[parte[2]], 2)))
            else:
                partes.append(parte[1])
            i = parte.end()
        texto = " ".join("".join(partes).split())
        if o.atributo("isLaTeX", "val") == "true":
            texto = texto.strip("$ ")
            if _LATEX.search(texto):
                raise SinSoporte
        if not expresion:
            raise SinSoporte
        return texto

    def _ventana(self) -> tuple[DatosVentana | None, bool, bool]:
        """Ventana, si se ven los ejes y si las unidades miden igual en los dos."""
        v = self._vista
        if v is None:
            return None, False, False
        textos = [
            decimal(0.0 + round(n, 3 - math.floor(math.log10(hasta - desde))))
            for desde, hasta in (v.rango_x, v.rango_y) for n in (desde, hasta)]
        misma = math.isclose(v.escala_x, v.escala_y, rel_tol=0.01)
        return DatosVentana(*textos, "", ""), v.ejes, misma

    def _finales(self, visibles: set[str]) -> list[str]:
        avisos = [
            M_("Deslizador {nombre}: se usa su valor actual, {valor}.", nombre=o.nombre,
               valor=decimal(o.numero("value", "val")))
            for o in self._objetos if o.xml.find("slider") is not None
            and (o.nombre in visibles or o.nombre in self._entorno.usados)
            and math.isfinite(o.numero("value", "val"))]
        if self._sin_soporte:
            avisos.append(M_(
                "No se importan, por no tener equivalente: {objetos}.",
                objetos=unir(self._sin_soporte, ", ")))
        return avisos


def _elegir_vista(objetos: list[Objeto]) -> tuple[int, list[Objeto]]:
    """La vista con más cosas dibujadas, y las que solo están en la otra."""
    dibujos = [o for o in objetos if o.tipo not in _SIN_DIBUJO]
    en_una, en_otra = ({o.nombre for o in dibujos if o.en_vista(n)} for n in (1, 2))
    if len(en_otra) > len(en_una):
        return 2, [o for o in dibujos if o.nombre in en_una - en_otra]
    return 1, [o for o in dibujos if o.nombre in en_otra - en_una]


def _describir(o: Objeto) -> Mensaje:
    """«casilla b» o, si es de otro tipo, con el nombre interno de GeoGebra."""
    if "3d" in o.tipo.lower():
        tipo = M_("objeto 3D")
    elif o.comando is not None and o.tipo not in ("text", "angle"):
        tipo = M_("resultado de {comando}", comando=o.comando.nombre)
    else:
        tipo = _NOMBRES.get(o.tipo) or M_("objeto de tipo {tipo}", tipo=o.tipo)
    return unir((tipo, o.nombre))
