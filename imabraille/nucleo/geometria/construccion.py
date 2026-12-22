"""De los valores ya leídos de una forma a su elemento, con sus marcas."""

from collections.abc import Callable, Mapping
from dataclasses import replace

from imabraille.i18n import M_, unir
from imabraille.nucleo.funciones.definicion import ErrorDatos
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.regiones.modelo import Trama

from . import poligonos, triangulos
from .elementos import (
    MAX_TRAZOS, Angulo, Circular, Conica, Elemento, Elipse, Lineal, Poligono, Punto, Rotulo,
    TipoCircular, TipoConica, TipoLinea, TipoPoligono,
)
from .exactos import (
    ErrorGeometria, es_cero, escrito, longitud, orientacion, reducir, resta,
)
from .formas import SIN_TRAMA
from .lectura import Valor, lados_citados, vertices_citados
from .poligonos import Sitio
from .triangulos import Medidas

Valores = Mapping[str, Valor]


class DosSoluciones(ErrorDatos):
    """Con esos datos hay dos triángulos: hay que elegir uno. `opciones` los describe."""

    def __init__(self, medidas: tuple[Medidas, ...]) -> None:
        self.opciones = tuple(
            M_("Ángulo B de {b} grados, ángulo C de {c} grados y lado c de {lado}",
               b=escrito(m.angulos[1]), c=escrito(m.angulos[2]), lado=escrito(m.lados[2]))
            for m in medidas)
        super().__init__({"solucion": M_("Con esos datos hay dos triángulos. Elija uno.")})


def construir(forma: str, v: Valores) -> Elemento:
    """Elemento de esa forma. Lanza `ErrorGeometria`, o `ErrorDatos` si se sabe el campo."""
    if forma == "punto":
        return Punto(v["x"], v["y"], v["nombre"])
    if forma == "angulo":
        return Angulo(v["vertice"], v["uno"], v["otro"], v["nombre"], v["con_lados"])
    if forma == "rotulo":
        return Rotulo(v["texto"], v["x"], v["y"])
    if forma == "parabola":
        eje = resta(v["foco"].xy, v["vertice"].xy)
        if es_cero(eje[0]) and es_cero(eje[1]):
            raise ErrorGeometria(M_("Los dos puntos deben ser distintos"))
        return Conica(
            TipoConica.PARABOLA, v["vertice"], longitud(eje), giro=orientacion(eje),
            nombre=v["nombre"], estilo=_estilo(v))
    if forma == "hiperbola":
        return Conica(
            TipoConica.HIPERBOLA, v["centro"], v["semieje_a"], v["semieje_b"], v["giro"],
            v["nombre"], _estilo(v))
    if forma == "elipse":
        return Elipse(
            v["centro"], v["semieje_a"], v["semieje_b"], v["giro"], v["nombre"], _trama(v),
            v["marcar_centro"], _estilo(v))
    familia = forma.partition("_")[0]
    if familia in _LINEAS:
        return _lineal(forma, _LINEAS[familia], v)
    if familia in _CIRCULARES:
        return _circular(forma, _CIRCULARES[familia], v)
    return _con_marcas(_POLIGONOS[forma](v), v)


_LINEAS = {
    "segmento": TipoLinea.SEGMENTO, "altura": TipoLinea.SEGMENTO, "recta": TipoLinea.RECTA,
    "semirrecta": TipoLinea.SEMIRRECTA, "vector": TipoLinea.VECTOR}
_CIRCULARES = {t.value: t for t in TipoCircular}


def _trama(v: Valores) -> Trama | None:
    elegida = v.get("trama", SIN_TRAMA)
    return None if elegida == SIN_TRAMA else Trama(elegida)


def _estilo(v: Valores) -> Estilo:
    return Estilo(v["estilo"])


def _lineal(forma: str, tipo: TipoLinea, v: Valores) -> Lineal:
    if forma == "altura":
        linea = Lineal(tipo, v["desde"], _pie(v["desde"], v["p"], v["q"], v["pie"]))
    elif "direccion" in v:
        # En una recta, la longitud solo sitúa el segundo punto.
        linea = Lineal.con_direccion(
            tipo, v["inicio"], v["direccion"], v.get("largo", 1), v.get("nombre_fin", ""))
    else:
        linea = Lineal(tipo, v["inicio"], v["fin"])
    return replace(
        linea, nombre=v["nombre"], iguales=int(v.get("iguales", 0)), 
        paralelo=v.get("paralelo", False), marcar_puntos=v["marcar_puntos"], estilo=_estilo(v))


def _pie(desde: Punto, p: Punto, q: Punto, nombre: str) -> Punto:
    """Pie de la perpendicular desde un punto a la recta que pasa por `p` y `q`."""
    base, hasta = resta(q.xy, p.xy), resta(desde.xy, p.xy)
    cuadrado = reducir(base[0] ** 2 + base[1] ** 2)
    if es_cero(cuadrado):
        raise ErrorGeometria(M_("Los dos puntos de la base deben ser distintos"))
    parte = reducir((base[0] * hasta[0] + base[1] * hasta[1]) / cuadrado)
    pie = Punto(p.x + parte * base[0], p.y + parte * base[1], nombre)
    if es_cero(longitud(resta(pie.xy, desde.xy)), float(longitud(base))):
        raise ErrorGeometria(M_("El punto está en la recta de la base: la altura mide 0"))
    return pie


def _circular(forma: str, tipo: TipoCircular, v: Valores) -> Circular:
    if forma.endswith("_puntos"):
        curva = Circular.por_tres_puntos(tipo, v["p"], v["q"], v["r"])
        curva = replace(curva, centro=replace(curva.centro, nombre=v["nombre_centro"]))
    else:
        curva = Circular(tipo, v["centro"], v["radio"], v.get("desde", 0), v.get("hasta", 360))
    return replace(
        curva, nombre=v["nombre"], trama=_trama(v), marcar_centro=v["marcar_centro"],
        estilo=_estilo(v))


def _sitio(v: Valores) -> Sitio:
    return Sitio(v["sitio"], v["giro"], v["nombres"])


def _lado_lado_angulo(v: Valores) -> Poligono:
    medidas = triangulos.lado_lado_angulo(v["a"], v["b"], v["angulo_a"])
    elegida = int(v["solucion"] or 1)
    if len(medidas) == 2 and not v["solucion"]:
        raise DosSoluciones(medidas)
    if elegida > len(medidas):
        raise ErrorDatos({"solucion": M_("Con esos datos solo hay un triángulo.")})
    return poligonos.triangulo(medidas[elegida - 1], _sitio(v))


_POLIGONOS: dict[str, Callable[[Valores], Poligono]] = {
    "triangulo_lados": lambda v: poligonos.triangulo(
        triangulos.lado_lado_lado(v["a"], v["b"], v["c"]), _sitio(v)),
    "triangulo_lal": lambda v: poligonos.triangulo(
        triangulos.lado_angulo_lado(v["b"], v["angulo_a"], v["c"]), _sitio(v)),
    "triangulo_ala": lambda v: poligonos.triangulo(
        triangulos.angulo_lado_angulo(v["angulo_a"], v["c"], v["angulo_b"]), _sitio(v)),
    "triangulo_lla": _lado_lado_angulo,
    "triangulo": lambda v: Poligono(TipoPoligono.TRIANGULO, (v["v1"], v["v2"], v["v3"])),
    "rectangulo": lambda v: poligonos.rectangulo(v["base"], v["altura"], _sitio(v)),
    "cuadrado": lambda v: poligonos.cuadrado(v["lado"], _sitio(v)),
    "rombo": lambda v: poligonos.rombo(v["lado"], v["angulo"], _sitio(v)),
    "rombo_diagonales": lambda v: poligonos.rombo_por_diagonales(v["una"], v["otra"], _sitio(v)),
    "paralelogramo": lambda v: poligonos.paralelogramo(v["uno"], v["otro"], v["angulo"], _sitio(v)),
    "trapecio": lambda v: poligonos.trapecio(v["mayor"], v["menor"], v["altura"], sitio=_sitio(v)),
    "trapecio_desplazado": lambda v: poligonos.trapecio(
        v["mayor"], v["menor"], v["altura"], v["desplazamiento"], _sitio(v)),
    "poligono": lambda v: Poligono(TipoPoligono.POLIGONO, v["vertices"]),
    "regular_lado": lambda v: poligonos.regular(v["cuantos"], lado=v["lado"], sitio=_sitio(v)),
    "regular_radio": lambda v: poligonos.regular(v["cuantos"], radio=v["radio"], sitio=_sitio(v)),
}


def _con_marcas(poligono: Poligono, v: Valores) -> Poligono:
    """Añade las marcas escritas. Lanza `ErrorDatos` con el campo que no es válido."""
    iguales = [0] * len(poligono.vertices)
    campos = {"nombre": v["nombre"], "trama": _trama(v), "marcar_vertices": v["marcar_vertices"],
              "marcar_centro": v.get("marcar_centro", False), "estilo": _estilo(v)}
    errores = {}
    for trazos in range(1, MAX_TRAZOS + 1):
        try:
            for lado in lados_citados(v[f"iguales_{trazos}"], poligono):
                if iguales[lado]:
                    raise ErrorGeometria(M_("Un lado no puede llevar dos marcas de lados iguales"))
                iguales[lado] = trazos
        except ErrorGeometria as error:
            errores[f"iguales_{trazos}"] = unir((error, "."), "")
    for clave, leer in (("paralelos", lados_citados), ("rectos", vertices_citados)):
        try:
            campos[clave] = leer(v[clave], poligono)
            replace(poligono, **{clave: campos[clave]})  # comprueba que los rectos lo sean
        except ErrorGeometria as error:
            errores[clave] = unir((error, "."), "")
    if errores:
        raise ErrorDatos(errores)
    if any(iguales):
        campos["iguales"] = tuple(iguales)
    return replace(poligono, **campos)
