"""Importa un SVG: trazos como líneas, textos como rótulos y rellenos como regiones propuestas."""

import io
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import svgelements as se

from imabraille.i18n import M_, MN_
from imabraille.nucleo.imagen import LADO_MAX_PX, leer_archivo
from imabraille.nucleo.importacion.arbol_svg import SALTO, preparar
from imabraille.nucleo.importacion.dibujo import Texto, Trazo, componer
from imabraille.nucleo.importacion.modelo import ErrorImportacion, Importacion
from imabraille.nucleo.importacion.raster import Incrustada, leer_incrustada
from imabraille.nucleo.pagina import Pagina

SEGMENTO_MM = 0.5  # de las curvas, a la escala final
_INKSCAPE = "{http://www.inkscape.org/namespaces/inkscape}"
_FISICAS = re.compile(r"\s*[\d.]+(?:[eE][-+]?\d+)?\s*(mm|cm|in|pt|pc|Q)\s*")
_MM_POR_PX_CSS = 25.4 / 96  # `svgelements` da las medidas en píxeles de 1/96 de pulgada
# Ancho medio de una letra y alto de una línea, en tamaños de letra.
_ANCHO_LETRA, _ALTO_LINEA = 0.55, 1.2


@dataclass
class _Lectura:
    """Lo que se va encontrando, en píxeles del SVG."""

    formas: list[tuple[se.Path, se.Shape, str, str, str]] = field(default_factory=list)
    textos: list[Texto] = field(default_factory=list)
    incrustadas: list[Incrustada] = field(default_factory=list)
    ilegibles: int = 0
    discontinuas: int = 0
    fuera: int = 0
    fondo: bool = False


def importar_svg(ruta: str | Path, pagina: Pagina) -> Importacion:
    """Lee el archivo. Lanza `ErrorImportacion` o `ImagenNoValida` si no se puede."""
    return leer_svg(leer_archivo(ruta), Path(ruta).name, pagina)


def leer_svg(datos: bytes, nombre: str, pagina: Pagina) -> Importacion:
    """Como `importar_svg`, con los bytes del archivo; `nombre` solo se usa en los mensajes."""
    raiz, avisos = preparar(datos, nombre)
    try:
        svg = se.SVG.parse(io.BytesIO(ET.tostring(raiz)), reify=True)
        lectura = _leer(svg, _hoja(raiz, svg))
        cajas = [forma[0].bbox() for forma in lectura.formas]
        cajas += [t.caja for t in lectura.textos] + [i.caja for i in lectura.incrustadas]
        if not cajas:
            raise ErrorImportacion(M_(
                "«{nombre}» no tiene ninguna línea, texto ni imagen visible.", nombre=nombre))
        x0, y0 = np.min(cajas, axis=0)[:2].tolist()
        x1, y1 = np.max(cajas, axis=0)[2:].tolist()
        lado = max(x1 - x0, y1 - y0)
        if not (np.isfinite(lado) and lado > 0):
            raise ErrorImportacion(M_(
                "«{nombre}» no tiene ninguna línea, texto ni imagen visible.", nombre=nombre))
        escala = (LADO_MAX_PX - 1) / lado
        ancho, alto = (int(np.ceil(v * escala - 1e-6)) + 1 for v in (x1 - x0, y1 - y0))
        fisicas = all(_FISICAS.fullmatch(raiz.get(c, "")) for c in ("width", "height"))
        paso = SEGMENTO_MM / Importacion(
            np.empty((alto, ancho, 0)), ()).encajar(pagina).mm_por_px
        trazos = [
            _trazo(forma, (x0, y0), escala, paso) for forma in lectura.formas]
    except ErrorImportacion:
        raise
    except (ValueError, TypeError, AttributeError, LookupError, ArithmeticError,
            RecursionError) as error:
        raise ErrorImportacion(M_(
            "«{nombre}» tiene datos no válidos y no se puede importar. Ábralo con el programa de "
            "dibujo y guárdelo otra vez, mejor como SVG simple.", nombre=nombre)) from error
    return componer(
        (ancho, alto), (x0, y0), escala, trazos, lectura.textos, lectura.incrustadas,
        avisos + _avisos(lectura), _MM_POR_PX_CSS / escala if fisicas else None)


def _hoja(raiz: ET.Element, svg: se.SVG) -> tuple[float, float] | None:
    """Ancho y alto de la página del SVG, si los indica."""
    if raiz.get("viewBox") or (raiz.get("width") and raiz.get("height")):
        return float(svg.width), float(svg.height)
    return None


def _elementos(grupo: se.Group, capa: str = "") -> Iterator[tuple[se.SVGElement, str]]:
    """Todos los elementos en orden, con el nombre de la capa de Inkscape más cercana."""
    for elemento in grupo:
        if isinstance(elemento, se.Group):
            propios = elemento.values.get("attributes", {})
            es_capa = propios.get(f"{_INKSCAPE}groupmode") == "layer"
            nombre = propios.get(f"{_INKSCAPE}label") or elemento.id or ""
            yield from _elementos(elemento, " ".join(nombre.split()) if es_capa else capa)
        else:
            yield elemento, capa


def _leer(svg: se.SVG, hoja: tuple[float, float] | None) -> _Lectura:
    lectura = _Lectura()
    for numero, (elemento, capa) in enumerate(_elementos(svg), 1):
        valores = elemento.values
        if valores.get("visibility") in ("hidden", "collapse") or _opacidad(valores) == 0:
            continue
        propios = valores.get("attributes", {})
        nombre = " ".join(propios.get(f"{_INKSCAPE}label", "").split())
        identificador = elemento.id or f"{propios.get('tag', '')}[{numero}]"
        if isinstance(elemento, se.Text):
            texto = _texto(elemento)
            if texto is not None:
                _guardar(lectura, lectura.textos, texto, texto.caja, hoja)
        elif isinstance(elemento, se.Image):
            incrustada = leer_incrustada(elemento, identificador, capa)
            if incrustada is None:
                lectura.ilegibles += 1
            else:
                _guardar(lectura, lectura.incrustadas, incrustada, incrustada.caja, hoja)
        elif isinstance(elemento, se.Shape):
            _leer_forma(lectura, elemento, identificador, nombre, capa, hoja)
    return lectura


def _leer_forma(
    lectura: _Lectura, forma: se.Shape, identificador: str, nombre: str, capa: str,
    hoja: tuple[float, float] | None,
) -> None:
    con_trazo = _visible(forma.stroke) and forma.implicit_stroke_width != 0
    camino = abs(se.Path(forma))
    caja = camino.bbox() if len(camino) else None
    if caja is None or not np.isfinite(caja).all() or not (
        con_trazo or (_visible(forma.fill) and caja[2] > caja[0] and caja[3] > caja[1])
    ):
        return
    if not con_trazo and hoja is not None and (
        caja[0] <= 0.5 and caja[1] <= 0.5 and caja[2] >= hoja[0] - 0.5 and caja[3] >= hoja[1] - 0.5
        and isinstance(forma, se.Rect)
    ):
        lectura.fondo = True
        return
    if _guardar(
        lectura, lectura.formas, (camino, forma, identificador, nombre, capa), caja, hoja
    ) and con_trazo:
        guiones = str(forma.values.get("stroke-dasharray") or "none").strip()
        lectura.discontinuas += guiones != "none"


def _guardar(
    lectura: _Lectura, lista: list, dato: object, caja: tuple[float, ...],
    hoja: tuple[float, float] | None,
) -> bool:
    """Lo añade, salvo si está entero fuera de la página del SVG."""
    if hoja is not None and (
        caja[2] < 0 or caja[3] < 0 or caja[0] > hoja[0] or caja[1] > hoja[1]
    ):
        lectura.fuera += 1
        return False
    lista.append(dato)
    return True


def _opacidad(valores: dict) -> float:
    try:
        return min(max(float(valores.get("opacity", 1)), 0.0), 1.0)
    except ValueError:  # en tanto por ciento
        return 1.0


def _visible(color: se.Color | None) -> bool:
    return color is not None and color.value is not None and color.alpha > 0


def _bgr(color: se.Color, opacidad: float) -> tuple[int, int, int]:
    """Color sobre fondo blanco."""
    alfa = color.alpha / 255 * opacidad
    return tuple(round(c * alfa + 255 * (1 - alfa)) for c in (color.blue, color.green, color.red))


def _trazo(
    datos: tuple[se.Path, se.Shape, str, str, str], origen: tuple[float, float], escala: float,
    paso: float,
) -> Trazo:
    camino, forma, identificador, nombre, capa = datos
    opacidad = _opacidad(forma.values)
    con_trazo = _visible(forma.stroke) and forma.implicit_stroke_width != 0
    contornos = [
        ((puntos - origen) * escala, cerrado or not con_trazo)
        for puntos, cerrado in _contornos(camino, paso / escala)]
    return Trazo(
        identificador, nombre, capa, contornos,
        _bgr(forma.stroke, opacidad) if con_trazo else None,
        _bgr(forma.fill, opacidad) if _visible(forma.fill) else None,
        max(1.0, forma.implicit_stroke_width * escala) if con_trazo else 1.0)


def _contornos(camino: se.Path, paso: float) -> list[tuple[np.ndarray, bool]]:
    """Cada subtrazado, con las curvas en segmentos de `paso`, y si está cerrado."""
    contornos: list[tuple[np.ndarray, bool]] = []
    puntos: list[tuple[float, float]] = []

    def terminar(cerrado: bool) -> None:
        if len(puntos) > 1:
            cerrado = cerrado or (len(puntos) > 3 and np.allclose(puntos[0], puntos[-1]))
            contornos.append((np.array(puntos, float), bool(cerrado)))

    for segmento in camino:
        if isinstance(segmento, se.Move):
            terminar(False)
            puntos = [(segmento.end.x, segmento.end.y)]
        elif isinstance(segmento, se.Close):
            terminar(True)
            puntos = puntos[:1]
        elif isinstance(segmento, se.Line):
            puntos.append((segmento.end.x, segmento.end.y))
        else:
            if isinstance(segmento, se.Arc):
                largo = abs(segmento.sweep) * max(segmento.rx, segmento.ry)
            else:
                controles = [segmento.start, *(
                    (segmento.control,) if isinstance(segmento, se.QuadraticBezier)
                    else (segmento.control1, segmento.control2)), segmento.end]
                largo = sum(a.distance_to(b) for a, b in zip(controles, controles[1:]))
            trozos = max(1, int(np.ceil(largo / paso)))
            puntos += map(tuple, segmento.npoint(np.linspace(0, 1, trozos + 1))[1:].tolist())
    terminar(False)
    return contornos


def _texto(elemento: se.Text) -> Texto | None:
    """Texto y caja aproximada: el SVG no da el ancho de las letras."""
    lineas = [linea for linea in (elemento.text or "").split(SALTO) if linea.strip()]
    letra = float(elemento.font_size)
    if not lineas or letra <= 0:
        return None
    ancho = max(map(len, lineas)) * _ANCHO_LETRA * letra
    x = float(elemento.x) + float(elemento.dx or 0)
    y = float(elemento.y) + float(elemento.dy or 0)
    x -= {"middle": ancho / 2, "end": ancho}.get(elemento.anchor, 0)
    arriba, abajo = y - letra, y + (len(lineas) - 1) * _ALTO_LINEA * letra
    esquinas = np.array([
        elemento.transform.point_in_matrix_space(se.Point(px, py))
        for px in (x, x + ancho) for py in (arriba, abajo)], float)
    return Texto(" ".join(lineas), (*esquinas.min(axis=0), *esquinas.max(axis=0)))


def _avisos(lectura: _Lectura) -> list[str]:
    avisos = []
    if lectura.incrustadas:
        avisos.append(MN_(
            "{n} imagen incrustada: sus líneas se detectan como en cualquier imagen.",
            "{n} imágenes incrustadas: sus líneas se detectan como en cualquier imagen.",
            len(lectura.incrustadas)))
    if lectura.ilegibles:
        avisos.append(MN_(
            "{n} imagen no importada: no está dentro del archivo o no se puede leer.",
            "{n} imágenes no importadas: no están dentro del archivo o no se pueden leer.",
            lectura.ilegibles))
    if lectura.discontinuas:
        avisos.append(MN_(
            "{n} línea discontinua se dibuja continua.",
            "{n} líneas discontinuas se dibujan continuas.", lectura.discontinuas))
    if lectura.fuera:
        avisos.append(MN_(
            "{n} elemento fuera de la página, ignorado.",
            "{n} elementos fuera de la página, ignorados.", lectura.fuera))
    if lectura.fondo:
        avisos.append(M_("Fondo de la página ignorado."))
    return avisos
