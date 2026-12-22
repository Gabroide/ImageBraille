"""Objetos de geometría de GeoGebra → elementos de una figura."""

import math
import re
from collections.abc import Iterable, Mapping

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.funciones.definicion import ErrorDatos
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.geometria.definicion import DatosElemento, definir
from imabraille.nucleo.geometria.elementos import Punto
from imabraille.nucleo.importacion.geogebra_conicas import (
    CERO, XY, circunscrito, clasificar, direccion, texto_de,
)
from imabraille.nucleo.importacion.geogebra_expresiones import decimal
from imabraille.nucleo.importacion.geogebra_xml import Objeto, SinSoporte

_NOMBRE_PUNTO = re.compile(r"[^\W\d_][^\W_]*['′]*")
_COORDENADAS = re.compile(r"\(\s*(-?[\d.]+(?:E-?\d+)?)\s*,\s*(-?[\d.]+(?:E-?\d+)?)\s*\)")


class Geometria:
    """Reúne los elementos. `datos` está en orden: primero los puntos, que los demás citan."""

    def __init__(self, objetos: Iterable[Objeto], visibles: set[str]) -> None:
        self._objetos = {o.nombre: o for o in objetos}
        self._visibles = visibles
        self._coordenadas = {
            o.nombre: xy for o in self._objetos.values()
            if o.tipo == "point" and (xy := _de_punto(o)) is not None}
        self._puntos: dict[str, Punto] = {}
        self._nombres: dict[str, str] = {}  # etiqueta de GeoGebra → nombre en la figura
        self._en_poligono: set[str] = set()  # lados que ya dibuja su polígono
        self.datos: list[DatosElemento] = []
        self.avisos: list[str] = []

    def anadir(self, objeto: Objeto) -> None:
        """Traduce el objeto. Lanza `SinSoporte`; los puntos deben ser los primeros."""
        traducir = getattr(self, f"_{objeto.tipo}", None) if objeto.tipo in TIPOS else None
        if traducir is None:
            raise SinSoporte
        traducir(objeto)

    def anadir_rotulo(self, texto: str, xy: XY) -> None:
        """Texto en ese lugar del plano."""
        self.datos.append(DatosElemento(
            "rotulo", {"texto": texto, "x": decimal(xy[0]), "y": decimal(xy[1])}))

    def lugar(self, texto: str) -> XY | None:
        """Coordenadas de un punto por su etiqueta o escritas, «(1, 2)»."""
        escritas = _COORDENADAS.fullmatch(texto.strip())
        if escritas:
            return float(escritas[1]), float(escritas[2])
        return self._coordenadas.get(texto.strip())

    # Uno por tipo de objeto.
    def _point(self, o: Objeto) -> None:
        if o.nombre not in self._coordenadas:
            raise SinSoporte
        x, y = self._coordenadas[o.nombre]
        nombre = _limpio(o.nombre) if o.con_nombre else ""
        if not _NOMBRE_PUNTO.fullmatch(nombre) or nombre in self._puntos:
            nombre = ""
        if self._poner(o, "punto", {"x": decimal(x), "y": decimal(y), "nombre": nombre}) and nombre:
            self._nombres[o.nombre] = nombre

    def _segment(self, o: Objeto) -> None:
        if o.nombre in self._en_poligono:
            return
        if o.comando is None:
            raise SinSoporte
        puntos = self._puntos_de(o)
        if "Polygon" in o.comando.nombre:
            lados = self._lados(o)
            if len(lados) != len(puntos):
                raise SinSoporte
            i = lados.index(o.nombre)
            puntos = [puntos[i], puntos[(i + 1) % len(puntos)]]
        elif o.comando.nombre != "Segment" or len(puntos) != 2:
            raise SinSoporte
        self._linea(o, "segmento", {"inicio": puntos[0], "fin": puntos[1]})

    def _line(self, o: Objeto) -> None:
        puntos = self._puntos_de(o) if o.comando and o.comando.nombre == "Line" else []
        if len(puntos) != 2:
            a, b, c = _ecuacion(o)
            if abs(b) >= abs(a):
                puntos = [texto_de((0.0, -c / b)), texto_de((1.0, -(a + c) / b))]
            else:
                puntos = [texto_de((-c / a, 0.0)), texto_de((-(b + c) / a, 1.0))]
        self._linea(o, "recta", {"inicio": puntos[0], "fin": puntos[1]})

    def _ray(self, o: Objeto) -> None:
        puntos = self._puntos_de(o)
        if o.comando is None or o.comando.nombre != "Ray" or not puntos:
            raise SinSoporte
        if len(puntos) != 2:
            a, b, _ = _ecuacion(o)
            x, y = self.lugar(o.comando.entradas[0])
            largo = math.hypot(a, b)
            puntos = [puntos[0], texto_de((x + b / largo, y - a / largo))]
        self._linea(o, "semirrecta", {"inicio": puntos[0], "fin": puntos[1]})

    def _vector(self, o: Objeto) -> None:
        puntos = self._puntos_de(o) if o.comando and o.comando.nombre == "Vector" else []
        if len(puntos) == 1:
            puntos.insert(0, texto_de((0.0, 0.0)))
        if len(puntos) != 2:
            dx, dy = o.numero("coords", "x"), o.numero("coords", "y")
            if not (math.isfinite(dx) and math.isfinite(dy)):
                raise SinSoporte
            x, y = self.inicio(o) or (0.0, 0.0)
            puntos = [texto_de((x, y)), texto_de((x + dx, y + dy))]
        self._linea(o, "vector", {"inicio": puntos[0], "fin": puntos[1]})

    def _polygon(self, o: Objeto) -> None:
        """Si se ha ocultado alguno de sus lados, solo se dibujan los otros, como segmentos."""
        lados = self._lados(o)
        ocultos = [lado for lado in lados if lado not in self._visibles]
        if 0 < len(ocultos) < len(lados):
            return
        puntos = self._puntos_de(o)
        if len(puntos) < 3:
            raise SinSoporte
        if any(";" in p for p in puntos):  # nombres, en todos o en ninguno
            puntos = [texto_de(xy) for xy in self._lugares(o)]
        campos = {"vertices": "\n".join(puntos)}
        if len(puntos) == 3:
            campos = {f"v{i}": p for i, p in enumerate(puntos, 1)}
        if self._linea(o, "triangulo" if len(puntos) == 3 else "poligono", campos):
            self._en_poligono |= set(lados)

    def _angle(self, o: Objeto) -> None:
        puntos = self._puntos_de(o)
        grados = math.degrees(o.numero("value", "val"))
        # El programa marca siempre el ángulo menor: uno de más de 180° sería otro.
        if o.comando is None or o.comando.nombre != "Angle" or len(puntos) != 3 or grados > 180:
            raise SinSoporte
        campos = dict(zip(("uno", "vertice", "otro"), puntos))
        self._poner(o, "angulo", campos | self._nombre(o))

    def _conic(self, o: Objeto) -> None:
        a, b, c, d, e, f = (o.numero("matrix", f"A{i}") for i in range(6))
        forma, campos = clasificar(np.array([[a, d], [d, b]]), np.array([e, f]), c)
        clave = "vertice" if forma == "parabola" else "centro"
        campos[clave] = self._citar(campos[clave])
        self._linea(o, forma, campos)

    def _conicpart(self, o: Objeto) -> None:
        """Arcos y sectores, siempre en sentido antihorario."""
        comando = "" if o.comando is None else o.comando.nombre
        p = self._lugares(o)
        forma = "sector" if comando.endswith("Sector") else "arco"
        if comando == "Semicircle" and len(p) == 2:
            centro, desde, hasta = tuple(np.add(*p) / 2), p[1], p[0]
        elif comando in ("CircleArc", "CircleSector", "CircularArc", "CircularSector") and len(p) == 3:
            centro, desde, hasta = p
        elif comando.startswith("Circumc") and len(p) == 3:
            centro, desde, hasta = circunscrito(*p)
        else:
            raise SinSoporte
        inicio, fin = direccion(centro, desde), direccion(centro, hasta)
        campos = {
            "centro": self._citar(centro), "radio": decimal(math.dist(centro, desde)),
            "desde": decimal(inicio), "hasta": decimal(fin if fin > inicio else fin + 360)}
        self._linea(o, forma, campos)

    # Datos comunes.
    def inicio(self, o: Objeto) -> XY | None:
        """`startPoint`, por el nombre de un punto o con coordenadas homogéneas."""
        return self.lugar(o.atributo("startPoint", "exp")) or _homogeneas(o, "startPoint")

    def _lados(self, o: Objeto) -> list[str]:
        """Segmentos que crea el comando del polígono."""
        salidas = () if o.comando is None else o.comando.salidas
        return [s for s in salidas if s in self._objetos and self._objetos[s].tipo == "segment"]

    def _etiquetas(self, o: Objeto) -> list[str]:
        """Puntos que toma el comando y, detrás, los que crea: los vértices de un regular."""
        if o.comando is None:
            return []
        # Una entrada puede ser un punto, sus coordenadas o una lista, «{A, B, C}».
        entradas = [p for e in o.comando.entradas for p in re.findall(r"\([^()]*\)|[^,{}]+", e)]
        return [t.strip() for t in (*entradas, *o.comando.salidas) if self.lugar(t) is not None]

    def _lugares(self, o: Objeto) -> list[XY]:
        return [self.lugar(t) for t in self._etiquetas(o)]

    def _puntos_de(self, o: Objeto) -> list[str]:
        """Como los escribe el usuario: por su nombre, si se ve, o con sus coordenadas."""
        return [self._nombres.get(t) or texto_de(self.lugar(t)) for t in self._etiquetas(o)]

    def _citar(self, xy: XY) -> str:
        """El nombre del punto que está en ese lugar o, si no lo hay, las coordenadas."""
        margen = 1e-9 * max(1.0, abs(xy[0]), abs(xy[1]))
        return next((
            nombre for etiqueta, nombre in self._nombres.items()
            if math.dist(self._coordenadas[etiqueta], xy) <= margen), texto_de(xy))

    def _nombre(self, o: Objeto) -> dict[str, str]:
        return {"nombre": _limpio(o.nombre)} if o.con_nombre else {}

    def _linea(self, o: Objeto, forma: str, campos: Mapping[str, str]) -> bool:
        tipo = o.atributo("lineStyle", "type", "0")
        estilo = {} if tipo == "0" else {"estilo": Estilo.DISCONTINUA.value}
        return self._poner(o, forma, {**campos, **self._nombre(o), **estilo})

    def _poner(self, o: Objeto, forma: str, campos: dict[str, str]) -> bool:
        datos = DatosElemento(forma, campos)
        try:
            definir(datos, self._puntos)
        except ErrorDatos as error:
            self.avisos.append(M_(
                "No se importa {nombre}. {motivo}", nombre=o.nombre, motivo=error))
            return False
        self.datos.append(datos)
        return True


TIPOS = {"point", "segment", "line", "ray", "vector", "polygon", "angle", "conic", "conicpart"}


def _limpio(etiqueta: str) -> str:
    """Sin las marcas de los subíndices: «A_{12}» es «A12»."""
    return re.sub(r"[_{}]", "", etiqueta)


def _homogeneas(o: Objeto, parte: str) -> XY | None:
    x, y, z = (o.numero(parte, eje) for eje in "xyz")
    if not all(map(math.isfinite, (x, y, z))) or abs(z) < CERO:
        return None
    return x / z, y / z


def _de_punto(o: Objeto) -> XY | None:
    return _homogeneas(o, "coords")


def _ecuacion(o: Objeto) -> tuple[float, float, float]:
    """Coeficientes de a·x + b·y + c = 0."""
    a, b, c = (o.numero("coords", eje) for eje in "xyz")
    if not all(map(math.isfinite, (a, b, c))) or math.hypot(a, b) < CERO:
        raise SinSoporte
    return a, b, c
