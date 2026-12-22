"""Preparación del XML de un SVG: lo que `svgelements` no resuelve, o no como hace falta.

Quita las definiciones que tomaría por dibujos, junta cada texto en un solo elemento, convierte
los SVG anidados en grupos y cuenta lo que no se puede importar.
"""

import re
import xml.etree.ElementTree as ET
from collections import Counter

from imabraille.i18n import M_, MN_
from imabraille.nucleo.importacion.modelo import ErrorImportacion

# Separa las líneas de un texto de varias líneas.
SALTO = "\n"
_DEFINICIONES = {"clipPath", "mask", "marker", "filter", "pattern"}
_SIN_SOPORTE = {"flowRoot", "foreignObject", "textPath"}
_MARCADORES = ("marker", "marker-start", "marker-mid", "marker-end")
_NUMERO = re.compile(r"\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(?:px)?\s*")
_LETRA = ("font", "font-size", "text-anchor")


def nombre_local(etiqueta: object) -> str:
    """Nombre sin espacio de nombres; vacío en los comentarios."""
    return etiqueta.rpartition("}")[2] if isinstance(etiqueta, str) else ""


def preparar(datos: bytes, nombre: str) -> tuple[ET.Element, list[str]]:
    """Árbol listo para `svgelements` y avisos de lo que se ignora. Lanza `ErrorImportacion`."""
    try:
        raiz = ET.fromstring(datos)
    except (ET.ParseError, ValueError, LookupError) as error:
        raise ErrorImportacion(M_(
            "«{nombre}» está dañado o no es un SVG. Ábralo con el programa de dibujo y guárdelo "
            "otra vez como SVG.", nombre=nombre)) from error
    if nombre_local(raiz.tag) != "svg":
        raise ErrorImportacion(M_("«{nombre}» no contiene un dibujo SVG.", nombre=nombre))
    ignorados: Counter[str] = Counter()
    _recorrer(raiz, ignorados)
    return raiz, _avisos(ignorados)


def _recorrer(padre: ET.Element, ignorados: Counter[str]) -> None:
    pendientes = [padre]
    while pendientes:
        elemento = pendientes.pop()
        _contar(elemento, ignorados)
        for hijo in list(elemento):
            tipo = nombre_local(hijo.tag)
            if tipo in _DEFINICIONES:
                elemento.remove(hijo)
            elif tipo in _SIN_SOPORTE:
                ignorados["texto"] += 1
                elemento.remove(hijo)
            elif tipo == "text":
                _contar(hijo, ignorados)
                _aplanar_texto(hijo, ignorados)
            else:
                if tipo == "svg":
                    _a_grupo(hijo)
                pendientes.append(hijo)


def _estilo(elemento: ET.Element) -> dict[str, str]:
    """Atributos y propiedades de `style`, que mandan sobre ellos."""
    propiedades = dict(elemento.attrib)
    for parte in elemento.get("style", "").split(";"):
        clave, signo, valor = parte.partition(":")
        if signo:
            propiedades[clave.strip()] = valor.strip()
    return propiedades


def _contar(elemento: ET.Element, ignorados: Counter[str]) -> None:
    propiedades = _estilo(elemento)

    def usa(*claves: str) -> bool:
        return any(propiedades.get(c, "none") not in ("none", "") for c in claves)

    ignorados["recorte"] += usa("clip-path")
    ignorados["mascara"] += usa("mask")
    ignorados["filtro"] += usa("filter")
    ignorados["marcador"] += usa(*_MARCADORES)


def _aplanar_texto(texto: ET.Element, ignorados: Counter[str]) -> None:
    """Deja en `texto` todo su contenido, con un salto donde empieza otra línea."""
    trozos: list[str] = [texto.text or ""]

    def anadir(elemento: ET.Element) -> None:
        for hijo in elemento:
            if nombre_local(hijo.tag) in _SIN_SOPORTE:
                ignorados["texto"] += 1
            elif nombre_local(hijo.tag):
                propiedades = _estilo(hijo)
                if propiedades.get("display") != "none":
                    if "y" in propiedades or propiedades.get("dy", "0") not in ("0", "0px"):
                        trozos.append(SALTO)
                    trozos.append(" ".join((hijo.text or "").split(SALTO)))
                    # La posición y la letra que falten son las del primer trozo que las tenga.
                    for clave in ("x", "y", *_LETRA):
                        if clave in propiedades and clave not in _estilo(texto):
                            texto.set(clave, propiedades[clave])
                    anadir(hijo)
            trozos.append(" ".join((hijo.tail or "").split(SALTO)))

    trozos[0] = " ".join(trozos[0].split(SALTO))
    anadir(texto)
    lineas = (" ".join(linea.split()) for linea in "".join(trozos).split(SALTO))
    texto[:] = []
    texto.text = SALTO.join(linea for linea in lineas if linea)
    for clave in ("x", "y"):  # con una posición por letra, vale la primera
        if clave in texto.attrib:
            texto.set(clave, (re.split(r"[\s,]+", texto.get(clave).strip()) or ["0"])[0])


def _a_grupo(svg: ET.Element) -> None:
    """Convierte un SVG anidado en un grupo con la transformación equivalente."""
    def numero(clave: str) -> float | None:
        encontrado = _NUMERO.fullmatch(svg.get(clave, ""))
        return float(encontrado[1]) if encontrado else None

    x, y, escala = numero("x") or 0.0, numero("y") or 0.0, 1.0
    ancho, alto = numero("width"), numero("height")
    vista = [float(v) for v in re.findall(r"[-+]?[\d.]+(?:[eE][-+]?\d+)?", svg.get("viewBox", ""))]
    if len(vista) == 4 and vista[2] > 0 and vista[3] > 0:
        if ancho and alto:
            escala = min(ancho / vista[2], alto / vista[3])
            x += (ancho - vista[2] * escala) / 2
            y += (alto - vista[3] * escala) / 2
        x, y = x - vista[0] * escala, y - vista[1] * escala
    svg.tag = svg.tag[:-len("svg")] + "g"
    for clave in ("x", "y", "width", "height", "viewBox"):
        svg.attrib.pop(clave, None)
    svg.set("transform", f"translate({x!r},{y!r}) scale({escala!r})")


def _avisos(ignorados: Counter[str]) -> list[str]:
    mensajes = {
        "recorte": lambda n: MN_("{n} recorte ignorado.", "{n} recortes ignorados.", n),
        "mascara": lambda n: MN_("{n} máscara ignorada.", "{n} máscaras ignoradas.", n),
        "filtro": lambda n: MN_("{n} filtro ignorado.", "{n} filtros ignorados.", n),
        "marcador": lambda n: MN_(
            "{n} línea sin sus flechas o marcadores.", "{n} líneas sin sus flechas o marcadores.", n),
        "texto": lambda n: MN_(
            "{n} texto especial no importado. Conviértalo en texto normal en el programa de dibujo.",
            "{n} textos especiales no importados. Conviértalos en texto normal en el programa de "
            "dibujo.", n),
    }
    return [mensaje(ignorados[clave]) for clave, mensaje in mensajes.items() if ignorados[clave]]
