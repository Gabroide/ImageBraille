"""Elementos como los escribe el usuario, y su paso a elementos de la figura.

Se guardan así en los proyectos. Un elemento puede usar, por su nombre, los puntos de los que
están antes en la lista.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from imabraille.i18n import M_, unir
from imabraille.nucleo.funciones.definicion import GENERAL, ErrorDatos, Errores

from .construccion import construir
from .elementos import (
    Angulo, Circular, Conica, Elemento, Elipse, Lineal, Poligono, Punto, Rotulo,
)
from .exactos import ErrorGeometria
from .formas import FORMAS, Clase
from .lectura import leer_campo, mismo_punto, nombre_citado


@dataclass(frozen=True)
class DatosElemento:
    """Forma de definirlo y el texto de sus campos; los que faltan, por defecto.

    Si está `oculto`, no se dibuja en la versión del alumno de una ficha.
    """

    forma: str
    campos: dict[str, str] = field(default_factory=dict)
    oculto: bool = False

    def __post_init__(self) -> None:
        if self.forma not in FORMAS:
            raise ValueError(M_("Elemento desconocido: «{forma}»", forma=self.forma))
        sobran = set(self.campos) - {c.clave for c in FORMAS[self.forma].campos}
        if sobran:
            raise ValueError(M_(
                "Datos desconocidos del elemento: {datos}", datos=", ".join(sorted(sobran))))

    def valor(self, clave: str) -> str:
        """Texto del campo, escrito o por defecto."""
        defecto = next(c.defecto for c in FORMAS[self.forma].campos if c.clave == clave)
        return self.campos.get(clave, defecto)

    def citados(self) -> list[str]:
        """Nombres de los puntos de otros elementos que usa."""
        textos: list[str] = []
        for campo in FORMAS[self.forma].campos:
            if campo.clase in (Clase.PUNTO, Clase.PUNTOS):
                textos += self.valor(campo.clave).splitlines()
        return [nombre for nombre in map(nombre_citado, textos) if nombre]

    def construir(self, puntos: Mapping[str, Punto]) -> Elemento:
        """Elemento, con los puntos ya definidos. Lanza `ErrorDatos` con los campos no válidos."""
        errores: Errores = {}
        valores = {}
        for campo in FORMAS[self.forma].campos:
            try:
                valores[campo.clave] = leer_campo(campo, self.valor(campo.clave), puntos)
            except ErrorGeometria as error:
                errores[campo.clave] = unir((error, "."), "")
        if errores:
            raise ErrorDatos(errores)
        try:
            return construir(self.forma, valores)
        except ErrorGeometria as error:
            raise ErrorDatos({GENERAL: unir((error, "."), "")}) from error


def puntos_de(elemento: Elemento) -> tuple[Punto, ...]:
    """Puntos con nombre del elemento, que pueden usar los siguientes."""
    if isinstance(elemento, Rotulo):
        puntos = ()
    elif isinstance(elemento, Punto):
        puntos = (elemento,)
    elif isinstance(elemento, Lineal):
        puntos = (elemento.inicio, elemento.fin)
    elif isinstance(elemento, Poligono):
        puntos = elemento.vertices
    elif isinstance(elemento, Circular | Elipse | Conica):
        puntos = (elemento.centro,)
    elif isinstance(elemento, Angulo):
        puntos = (elemento.vertice, elemento.uno, elemento.otro)
    return tuple(p for p in puntos if p.nombre)


def definir(datos: DatosElemento, puntos: dict[str, Punto]) -> Elemento:
    """Construye el elemento y añade los suyos a `puntos`. Lanza `ErrorDatos`."""
    elemento = datos.construir(puntos)
    nuevos = dict(puntos)
    for punto in puntos_de(elemento):
        anterior = nuevos.setdefault(punto.nombre, punto)
        if not mismo_punto(anterior, punto):
            raise ErrorDatos({GENERAL: M_(
                "Ya hay un punto {punto} en otro sitio. Use otro nombre o, si es el mismo "
                "punto, escriba solo {punto}, sin coordenadas.", punto=punto.nombre)})
    puntos.update(nuevos)
    return elemento


def construir_elementos(lista: Sequence[DatosElemento]) -> tuple[Elemento, ...]:
    """Todos, en orden. Lanza `ErrorDatos`, con el número del elemento que falla."""
    puntos: dict[str, Punto] = {}
    elementos = []
    for numero, datos in enumerate(lista, 1):
        try:
            elementos.append(definir(datos, puntos))
        except ErrorDatos as error:
            raise ErrorDatos({GENERAL: M_(
                "Elemento {numero}: {errores}", numero=numero,
                errores=unir(error.errores.values()))}) from error
    return tuple(elementos)
