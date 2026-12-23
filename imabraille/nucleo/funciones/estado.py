"""Estado de una gráfica: lo que se guarda en un proyecto y lo que se calcula con ello."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from imabraille.i18n import M_
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.conversion import recorrido_de_mm
from imabraille.nucleo.edicion import comprobar_puntos
from imabraille.nucleo.geometria.definicion import DatosElemento, construir_elementos
from imabraille.nucleo.geometria.figura import Figura, FiguraTactil, dibujar_encima
from imabraille.nucleo.geometria.ocultos import estilos_visibles, repartir
from imabraille.nucleo.hojas.ajustes import AjustesHojas, pagina_del_dibujo
from imabraille.nucleo.legibilidad.origen import combinar
from imabraille.nucleo.pagina import Pagina

from .definicion import DatosVentana
from .definicion_grafica import DatosFuncion, DatosRegion, construir_grafica, construir_regiones
from .estudio import estudiar
from .grafica import GraficaTactil, OpcionesGrafica, dibujar
from .modelo import Grafica, Ocultos, estilo_libre
from .resultados import Estudio


@dataclass(frozen=True)
class EstadoGrafica:
    """Todo lo que ha elegido el usuario. Dos estados iguales no tienen cambios.

    `elementos` son los de geometría que se dibujan en los mismos ejes.

    Lanza `ErrorDatos` o `ErrorVentana` si las funciones, las regiones o la ventana no son válidas.
    """

    funciones: tuple[DatosFuncion, ...]
    regiones: tuple[DatosRegion, ...]
    pagina: Pagina
    ventana: DatosVentana
    opciones: OpcionesGrafica
    tabla: Tabla
    borrados: frozenset[tuple[int, int]] = frozenset()
    anadidos: frozenset[tuple[int, int]] = frozenset()
    elementos: tuple[DatosElemento, ...] = ()
    hojas: AjustesHojas | None = None  # si se reparte en varias

    def __post_init__(self) -> None:
        construir_regiones(self.regiones, construir_grafica(self.funciones))
        pagina = pagina_del_dibujo(self.pagina, self.hojas)
        self.ventana.construir(pagina)
        construir_elementos(self.elementos)
        comprobar_puntos(self.borrados | self.anadidos, pagina)


@dataclass(frozen=True)
class GraficaTerminada:
    """Estado y lo calculado con él. `grafica` no lleva los puntos editados a mano.

    `encima` es la geometría, si la hay; `grafica` ya la incluye en su malla y en sus avisos.
    """

    estado: EstadoGrafica
    estudios: tuple[Estudio, ...]
    grafica: GraficaTactil
    encima: FiguraTactil | None = None


def terminar(
    estado: EstadoGrafica, estudios: Sequence[Estudio] | None = None,
    ocultos: Ocultos = Ocultos.IGUAL,
) -> GraficaTerminada:
    """Dibuja la gráfica. Sin `estudios`, los hace, y puede tardar. Lanza `ErrorVentana`.

    `estudios` son los de todas las funciones; el resultado lleva los de las dibujadas. Con geometría, también `ErrorTraduccion` si no hay braille para sus claves.
    """
    completo = construir_grafica(estado.funciones)
    pagina = pagina_del_dibujo(estado.pagina, estado.hojas)
    if estudios is None:
        estudios = [estudiar(c.funcion) for c in completo.curvas]
    modelo, regiones = completo, construir_regiones(estado.regiones, completo)
    ocultas = {c.clave for c, d in zip(completo.curvas, estado.funciones) if d.oculta}
    if ocultas and ocultos is Ocultos.SIN_DIBUJAR:
        modelo = completo.sin(ocultas)
        estudios = [e for c, e in zip(completo.curvas, estudios) if c.clave not in ocultas]
        regiones = tuple(r for r in regiones if not {r.clave, r.otra} & ocultas)
    elif ocultos is Ocultos.DESTACADOS:
        modelo = _destacar(completo, ocultas, estado.elementos)
    grafica = dibujar(
        modelo, estudios, estado.ventana.construir(pagina), estado.opciones, pagina, regiones)
    elementos, _ = repartir(estado.elementos, ocultos, {c.estilo for c in modelo.curvas})
    if not elementos:
        return GraficaTerminada(estado, tuple(estudios), grafica)
    grafica, encima = poner_encima(grafica, Figura(elementos, ejes=True), len(completo.curvas))
    return GraficaTerminada(estado, tuple(estudios), grafica, encima)


def poner_encima(
    grafica: GraficaTactil, figura: Figura, funciones: int
) -> tuple[GraficaTactil, FiguraTactil]:
    """La gráfica con la figura en sus ejes, y la figura sola.

    Si hay varias `funciones`, contando las ocultas, sus claves siguen a las de ellas.
    """
    curvas = {M_("la curva"): [
        punto for trozo in grafica.curva for punto in recorrido_de_mm(trozo, grafica.malla)]}
    usadas = funciones if funciones > 1 else 0
    encima = dibujar_encima(figura, grafica.escala, grafica.malla, curvas, usadas)
    return replace(
        grafica, malla=encima.malla, avisos=(*grafica.avisos, *encima.avisos),
        origen=combinar(encima.malla, grafica.origen, encima.origen)), encima


def _destacar(
    grafica: Grafica, ocultas: set[str], elementos: Sequence[DatosElemento]
) -> Grafica:
    """Cambia el estilo de las curvas ocultas que lo comparten con la geometría a la vista."""
    curvas, geometria = list(grafica.curvas), estilos_visibles(elementos)
    for i, curva in enumerate(curvas):
        if curva.clave in ocultas:
            usados = geometria | {c.estilo for c in curvas if c is not curva}
            curvas[i] = replace(curva, estilo=estilo_libre(curva.estilo, usados))
    return Grafica(tuple(curvas))
