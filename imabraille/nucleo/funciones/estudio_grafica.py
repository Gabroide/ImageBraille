"""Estudio de todas las funciones de una gráfica, con sus cortes, para verlo en pantalla."""

from dataclasses import dataclass, replace

from imabraille.i18n import CASTELLANO, Contenido
from imabraille.nucleo.pagina import Pagina

from .cortes import CortesPar, hallar_cortes
from .descripcion import describir_decimal
from .estudio import estudiar
from .formula import condicion_escrita
from .informe import Seccion, redactar, redactar_cortes
from .modelo import Grafica
from .numeros import escribir_aproximado
from .resultados import Estudio
from .textos import Escritura, texto
from .ventana import Ventana, ventana_automatica


@dataclass(frozen=True)
class EstudioGrafica:
    """Estudio de cada función, ventana propuesta y cortes en el rango de x de esa ventana."""

    estudios: tuple[Estudio, ...]
    ventana: Ventana
    cortes: tuple[CortesPar, ...]


def estudiar_grafica(grafica: Grafica, pagina: Pagina) -> EstudioGrafica:
    """Puede tardar: conviene llamarla en un hilo."""
    estudios = tuple(estudiar(c.funcion) for c in grafica.curvas)
    ventana = ventana_automatica(grafica, estudios, pagina)
    return EstudioGrafica(
        estudios, ventana, hallar_cortes(grafica, ventana.x_min, ventana.x_max))


def redactar_grafica(
    grafica: Grafica, estudio: EstudioGrafica, escritura: Escritura,
    idioma: Contenido = CASTELLANO,
) -> tuple[tuple[Seccion, tuple[Seccion, ...]], ...]:
    """Nodos del estudio, cada uno con los que lleva dentro.

    Con una función, uno por apartado; con varias, uno por función y otro con los cortes.
    """
    informes = [
        redactar(c.funcion, e, idioma, escritura)
        for c, e in zip(grafica.curvas, estudio.estudios)
    ]
    if not grafica.varias:
        return tuple((seccion, ()) for seccion in informes[0])
    nodos = [
        (Seccion(texto(
            "funcion_varias", idioma, funcion=c.clave, estilo=idioma.t(c.estilo.value)), ()),
         informe)
        for c, informe in zip(grafica.curvas, informes)
    ]
    cortes = redactar_cortes(estudio.cortes, idioma, escritura)
    cortes = replace(cortes, frases=(*cortes.frases, _rango(estudio.ventana, escritura, idioma)))
    return (*nodos, (cortes, ()))


def _rango(v: Ventana, escritura: Escritura, idioma: Contenido) -> str:
    if escritura is Escritura.SIGNOS:
        donde = condicion_escrita(
            "x", escribir_aproximado(v.x_min), True, escribir_aproximado(v.x_max), True)
    else:
        desde, hasta = (describir_decimal(n, idioma) for n in (v.x_min, v.x_max))
        donde = idioma.t("{eje} de {desde} a {hasta}").format(eje="x", desde=desde, hasta=hasta)
    return idioma.t(
        "Se han buscado con {rango}, el rango que se propone para la gráfica.").format(rango=donde)
