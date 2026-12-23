"""Lo que el solucionario añade a un dibujo: qué estaba oculto y la solución de cada variante."""

from collections.abc import Sequence

from imabraille.i18n import N_, Contenido
from imabraille.nucleo.braille.maquetacion import Estilo
from imabraille.nucleo.funciones.estado import GraficaTerminada
from imabraille.nucleo.funciones.estudio_grafica import EstudioGrafica, redactar_grafica
from imabraille.nucleo.funciones.informe import Seccion
from imabraille.nucleo.funciones.modelo import Estilo as EstiloLinea
from imabraille.nucleo.funciones.notacion import notacion_por_defecto
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.estado import FiguraTerminada
from imabraille.nucleo.geometria.figura import FiguraTactil
from imabraille.nucleo.geometria.informe import redactar_elementos
from imabraille.nucleo.geometria.textos import nombrar_todos

Frase = tuple[str, Estilo]

TEXTOS = {
    "oculto": N_("No está en la versión del alumno: {que}."),
    "oculto_linea": N_("No está en la versión del alumno: {que}, con línea {estilo}."),
}


def ocultos_grafica(terminada: GraficaTerminada, idioma: Contenido) -> list[str]:
    """Una frase por cada función y cada elemento que no ve el alumno."""
    modelo = terminada.grafica.modelo
    frases = [
        _oculto(
            idioma.t("la curva {clave}").format(clave=curva.clave) if modelo.varias
            else idioma.t("la curva"), curva.estilo, idioma)
        for curva, datos in zip(modelo.curvas, terminada.estado.funciones) if datos.oculta]
    if terminada.encima is not None:
        frases += _elementos_ocultos(terminada.encima, terminada.estado.elementos, idioma)
    return frases


def ocultos_figura(terminada: FiguraTerminada, idioma: Contenido) -> list[str]:
    """Una frase por cada elemento que no ve el alumno."""
    return _elementos_ocultos(terminada.dibujo, terminada.estado.elementos, idioma)


def solucion_grafica(terminada: GraficaTerminada, idioma: Contenido) -> list[Frase]:
    """El estudio de las funciones y las propiedades de la geometría."""
    grafica, escritura = terminada.grafica, notacion_por_defecto().escritura
    estudio = EstudioGrafica(terminada.estudios, grafica.escala.ventana, grafica.cortes)
    secciones = [
        parte for seccion, dentro in redactar_grafica(
            grafica.modelo, estudio, escritura, idioma)
        for parte in (seccion, *dentro)]
    if terminada.encima is not None:
        secciones += redactar_elementos(terminada.encima, idioma, escritura)
    return _frases(secciones)


def solucion_figura(terminada: FiguraTerminada, idioma: Contenido) -> list[Frase]:
    """Las propiedades de cada elemento."""
    return _frases(
        redactar_elementos(terminada.dibujo, idioma, notacion_por_defecto().escritura))


def _frases(secciones: Sequence[Seccion]) -> list[Frase]:
    return [
        frase for seccion in secciones
        for frase in (
            (seccion.titulo, Estilo.PARRAFO), *((f, Estilo.LISTA) for f in seccion.frases))]


def _elementos_ocultos(
    dibujo: FiguraTactil, datos: Sequence[DatosElemento], idioma: Contenido
) -> list[str]:
    """Son los últimos del dibujo, como los deja `repartir`."""
    elementos = dibujo.figura.elementos
    primero = len(elementos) - sum(d.oculto for d in datos)
    return [
        _oculto(nombre, getattr(elemento, "estilo", None), idioma)
        for elemento, nombre in list(zip(elementos, nombrar_todos(elementos, idioma)))[primero:]]


def _oculto(que: str, estilo: EstiloLinea | None, idioma: Contenido) -> str:
    if estilo is None:
        return idioma.t(TEXTOS["oculto"]).format(que=que)
    return idioma.t(TEXTOS["oculto_linea"]).format(que=que, estilo=idioma.t(estilo.value))
