"""Reglas de la revisión: cada una recibe la malla, el origen de sus puntos y el perfil."""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from enum import Enum

import cv2
import numpy as np

from imabraille.i18n import MN_, M_, N_
from imabraille.nucleo.conversion import separaciones
from imabraille.nucleo.funciones.separacion import pegados
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.regiones.tramas import aviso_de_cantidad, reasignar_tramas

from .acciones import Accion, TipoAccion
from .angulos import angulos_de_union, juntas
from .origen import PUNTOS_ELEMENTO, Clase, Elemento, MapaOrigen, Panel, Punto, vecinos
from .perfiles import Perfil

# Lado, en puntos, de la ventana en la que se mide la densidad.
LADO_DENSIDAD = 10
# Lo que se amplía si no se sabe cuánto hace falta, y lo que se reduce si algo toca el borde.
AMPLIACION, REDUCCION = 1.25, 0.98
# Lo que suben los filtros de una imagen al simplificarla.
MAS_TOLERANCIA_MM, MAS_LONGITUD_MM = 0.5, 2.0


class Severidad(Enum):
    """De mayor a menor, con su nombre para el usuario."""

    ERROR = N_("error")
    AVISO = N_("aviso")
    SUGERENCIA = N_("sugerencia")


@dataclass(frozen=True)
class Zona:
    """Rectángulo de la malla, con sus bordes."""

    fila0: int
    columna0: int
    fila1: int
    columna1: int


@dataclass(frozen=True)
class Hallazgo:
    """Algo que cuesta leer al tacto, dónde está y qué se propone."""

    severidad: Severidad
    zona: Zona
    mensaje: str
    accion: Accion


def densidad(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Zonas con demasiados puntos. Las ventanas que se tocan son la misma."""
    lado = LADO_DENSIDAD
    ventanas = np.lib.stride_tricks.sliding_window_view(malla.matriz, (lado, lado))
    llenas = ventanas.sum(axis=(2, 3)) * 100 > perfil.densidad_max * lado * lado
    cantidad, etiquetas = cv2.connectedComponents(
        cv2.dilate(llenas.astype(np.uint8), np.ones((lado, lado), np.uint8)), connectivity=8)
    hallazgos = []
    for numero in range(1, cantidad):
        esquinas = np.argwhere(llenas & (etiquetas == numero))
        zona = _zona([*esquinas, *(esquinas + lado - 1)])
        hallazgos.append(Hallazgo(
            Severidad.ERROR, zona, M_("Zona saturada de puntos"),
            _simplificar() if origen.filtrable else _ampliar(AMPLIACION)))
    return hallazgos


def separacion(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Líneas distintas demasiado juntas, lejos de donde se cruzan, o pegadas a lo largo."""
    lineas = {e: camino for e, camino in origen.lineas().items() if not e.apartada}
    por_nombre = {e.identificador: e for e in lineas}
    avisos = separaciones(
        {e.identificador: list(camino) for e, camino in lineas.items()},
        malla.filas, malla.columnas, perfil.separacion_min)
    sitios = [
        (por_nombre[a.lineas[0]], por_nombre[a.lineas[1]], (a.fila, a.columna)) for a in avisos]
    for uno, otro in _en_contacto(lineas):
        a, b, (fila, columna) = juntas(lineas[uno], lineas[otro])
        # Un lado común no es un defecto: se dibuja una sola vez.
        sitios += [
            (uno, otro, (fila + f, columna + c)) for f, c in pegados(a & (1 - b), b)]
    propios: dict[Elemento, set[Punto]] = {}  # los puntos que no comparte con otro elemento
    for punto, suyos in origen.puntos.items():
        if len(suyos) == 1:
            propios.setdefault(next(iter(suyos)), set()).add(punto)
    return [
        Hallazgo(
            Severidad.ERROR, _zona([punto]),
            M_("Demasiado juntas: {uno} y {otro}", uno=uno.nombre, otro=otro.nombre),
            _separar(uno, otro, propios))
        for uno, otro, punto in sitios]


def angulo(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Líneas que se unen o se cruzan con un ángulo tan agudo que se confunden."""
    lineas = {e: camino for e, camino in origen.lineas().items() if not e.apartada}
    hallazgos = []
    for uno, otro in _en_contacto(lineas):
        a, b, esquina = juntas(lineas[uno], lineas[otro])
        hallazgos += [
            Hallazgo(
                Severidad.AVISO, _zona(puntos + esquina),
                M_("Ángulo de {grados:.0f} grados entre {uno} y {otro}",
                   grados=grados, uno=uno.nombre, otro=otro.nombre),
                _ampliar(AMPLIACION))
            for grados, puntos in angulos_de_union(a, b) if grados < perfil.angulo_min]
    return hallazgos


def fragmentos(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Un solo hallazgo, en el primero, para borrarlos todos a la vez."""
    sueltos = [g for g in _grupos(malla, origen) if len(g) < PUNTOS_ELEMENTO]
    if not sueltos:
        return []
    return [Hallazgo(
        Severidad.SUGERENCIA, _zona(sueltos[0]),
        MN_("{n} fragmento de 1 o 2 puntos", "{n} fragmentos de 1 o 2 puntos", len(sueltos)),
        _borrar(M_("borrar fragmentos"), (p for g in sueltos for p in g)))]


def pequenos(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Trazos sueltos demasiado cortos para reconocerlos."""
    hallazgos = []
    for grupo in _grupos(malla, origen):
        zona = _zona(grupo)
        tamano = malla.pagina.distancia_mm * float(
            np.hypot(zona.fila1 - zona.fila0, zona.columna1 - zona.columna0))
        if len(grupo) < PUNTOS_ELEMENTO or tamano >= perfil.tamano_min_mm:
            continue
        borrable = all(e.borrable for p in grupo for e in origen.puntos.get(p, ()))
        hallazgos.append(Hallazgo(
            Severidad.AVISO, zona,
            M_("Elemento de {mm:.0f} mm, demasiado pequeño", mm=tamano),
            _borrar(M_("borrar el elemento"), grupo) if borrable
            else _ampliar(perfil.tamano_min_mm / tamano)))
    return hallazgos


def tramas(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Más tramas distintas de las que se reconocen."""
    aviso = aviso_de_cantidad((e.trama for e in origen.elementos), perfil.tramas_max)
    if aviso is None:
        return []
    accion = _abrir(Panel.REGIONES)
    if origen.filtrable and origen.texturas is not None:
        nuevas = reasignar_tramas(origen.texturas, perfil.tramas_max)
        accion = Accion(
            TipoAccion.REASIGNAR, M_("reasignar las tramas"), tramas=tuple(nuevas.items()))
    return [Hallazgo(Severidad.AVISO, _pagina(malla), aviso, accion)]


def claves(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Más claves de las que se recuerdan."""
    cuantas = sum(e.clase is Clase.CLAVE for e in origen.elementos)
    if cuantas <= perfil.claves_max:
        return []
    return [Hallazgo(
        Severidad.AVISO, _pagina(malla),
        M_("Hay {cuantas} claves en la página y conviene que no pasen de {maximo}",
           cuantas=cuantas, maximo=perfil.claves_max), _dividir())]


def carga(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Demasiados elementos distintos, de cualquier clase."""
    cuantos = len(origen.elementos)
    if cuantos <= perfil.elementos_max:
        return []
    return [Hallazgo(
        Severidad.ERROR, _pagina(malla),
        M_("Hay {cuantos} elementos en la página y conviene que no pasen de {maximo}",
           cuantos=cuantos, maximo=perfil.elementos_max),
        _simplificar() if origen.filtrable else _dividir())]


def bordes(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Un solo hallazgo, en el primer lado con puntos: arriba, izquierda, derecha o abajo.

    No cuentan los puntos que solo son de un eje, porque su flecha llega siempre al borde, ni los que
    siguen en otra hoja.
    """
    puntos = np.array([
        p for p in np.argwhere(malla.matriz).tolist()
        if tuple(p) not in origen.en_borde and (
            not (suyos := origen.puntos.get(tuple(p))) or not all(e.eje for e in suyos))
    ], dtype=int).reshape(-1, 2)
    filas, columnas = puntos.T
    lados = [
        puntos[en_lado] for en_lado in (
            filas == 0, columnas == 0, columnas == malla.columnas - 1, filas == malla.filas - 1)
        if en_lado.any()]
    if not lados:
        return []
    cuantos = len(np.unique(np.concatenate(lados), axis=0))
    return [Hallazgo(
        Severidad.ERROR, _zona(lados[0]),
        MN_("{n} punto en el borde de la página, que se puede cortar",
            "{n} puntos en el borde de la página, que se pueden cortar", cuantos),
        Accion(TipoAccion.ESCALAR, M_("reducir un 2 %"), factor=REDUCCION))]


def pendientes(malla: MallaPuntos, origen: MapaOrigen, perfil: Perfil) -> list[Hallazgo]:
    """Lo que el dibujo ya avisó de sus claves y sus tramas."""
    return [
        Hallazgo(Severidad.SUGERENCIA, _pagina(malla), p.aviso, _abrir(p.panel))
        for p in origen.pendientes]


REGLAS: tuple[Callable[[MallaPuntos, MapaOrigen, Perfil], list[Hallazgo]], ...] = (
    densidad, separacion, angulo, fragmentos, pequenos, tramas, claves, carga, bordes, pendientes)


# Propuestas.
def _ampliar(factor: float) -> Accion:
    return Accion(TipoAccion.ESCALAR, M_("ampliar"), factor=factor)


def _simplificar() -> Accion:
    return Accion(
        TipoAccion.SIMPLIFICAR, M_("simplificar"), tolerancia_mm=MAS_TOLERANCIA_MM,
        longitud_mm=MAS_LONGITUD_MM)


def _dividir() -> Accion:
    return Accion(TipoAccion.DIVIDIR, M_("dividir en varias hojas"))


def _abrir(panel: Panel) -> Accion:
    textos = {
        Panel.ROTULOS: M_("abrir el panel de rótulos"),
        Panel.REGIONES: M_("abrir el panel de regiones")}
    return Accion(TipoAccion.ABRIR, textos[panel], panel=panel)


def _borrar(texto: str, puntos: Iterable[Punto]) -> Accion:
    return Accion(TipoAccion.BORRAR, texto, puntos=frozenset(puntos))


def _separar(uno: Elemento, otro: Elemento, propios: dict[Elemento, set[Punto]]) -> Accion:
    """Borrar la línea más corta que se pueda, sin los puntos de otras, o ampliar."""
    borrables = [e for e in (uno, otro) if e.borrable and e in propios]
    if not borrables:
        return _ampliar(AMPLIACION)
    elegida = min(borrables, key=lambda e: len(propios[e]))
    return _borrar(M_("borrar {linea}", linea=elegida.nombre), propios[elegida])


# Zonas y puntos.
def _zona(puntos: Sequence[Punto] | np.ndarray) -> Zona:
    posiciones = np.asarray(puntos)
    return Zona(*map(int, (*posiciones.min(axis=0), *posiciones.max(axis=0))))


def _pagina(malla: MallaPuntos) -> Zona:
    return Zona(0, 0, malla.filas - 1, malla.columnas - 1)


def _mascara(camino: Iterable[Punto], malla: MallaPuntos) -> np.ndarray:
    mascara = np.zeros((malla.filas, malla.columnas), np.uint8)
    mascara[tuple(zip(*camino))] = 1
    return mascara


def _grupos(malla: MallaPuntos, origen: MapaOrigen) -> list[list[Punto]]:
    """Puntos conectados que no tocan símbolos, tramas ni claves; los huecos también unen."""
    lineas = origen.lineas()
    unidos = malla.matriz.astype(np.uint8)
    for camino in lineas.values():
        unidos |= _mascara(camino, malla)
    etiquetas = cv2.connectedComponents(unidos, connectivity=8)[1]
    grupos: dict[int, list[Punto]] = {}
    for fila, columna in np.argwhere(malla.matriz).tolist():
        grupos.setdefault(int(etiquetas[fila, columna]), []).append((fila, columna))
    return [
        grupo for grupo in grupos.values()
        if all(e.clase is Clase.LINEA for p in grupo for e in origen.puntos.get(p, ()))]


def _en_contacto(lineas: dict[Elemento, set[Punto]]) -> list[tuple[Elemento, Elemento]]:
    """Pares de líneas que pasan por el mismo punto o por puntos vecinos."""
    en_punto: dict[Punto, list[int]] = {}
    for numero, camino in enumerate(lineas.values()):
        for punto in camino:
            en_punto.setdefault(punto, []).append(numero)
    pares = {
        (uno, otro) for punto, suyos in en_punto.items() for v in vecinos(punto)
        for otro in en_punto.get(v, ()) for uno in suyos if uno < otro}
    elementos = list(lineas)
    return [(elementos[uno], elementos[otro]) for uno, otro in sorted(pares)]
