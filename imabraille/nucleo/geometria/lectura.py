"""Lectura de los datos escritos de un elemento: números, puntos, nombres y marcas."""

import re
from collections.abc import Callable, Mapping, Sequence

from sympy import Expr

from imabraille.i18n import IDIOMAS, M_, N_, contenido, unir
from imabraille.nucleo.funciones.expresiones import leer_numero
from imabraille.nucleo.funciones.operaciones import ErrorExpresion

from .elementos import Poligono, Punto
from .exactos import ErrorGeometria, es_cero, leer, positivo
from .formas import SI, TODOS, CampoForma, Clase
from .propiedades import nombre_lado, nombre_vertice

Valor = Expr | Punto | tuple[Punto, ...] | tuple[str, ...] | int | bool | str

_NOMBRE = re.compile(r"[^\W\d_][^\W_]*['′]*")
_LETRAS = re.compile(r"[^\W\d_]\d*['′]*")
_AYUDA = M_("Escriba el nombre de un punto ya definido, sus coordenadas, «2; 3», o «A = 2; 3»")
# Se guarda como se escribió: vale la palabra de cualquier idioma.
_TODOS = {contenido(idioma).t(TODOS) for idioma in IDIOMAS}


def leer_campo(campo: CampoForma, texto: str, puntos: Mapping[str, Punto]) -> Valor:
    """Valor del campo. `puntos` son los ya definidos. Lanza `ErrorGeometria`.

    Los lados y los vértices marcados se quedan como texto: hace falta el polígono.
    """
    texto = texto.strip()
    match campo.clase:
        case Clase.NUMERO | Clase.POSITIVO | Clase.ENTERO:
            return _numero(campo, texto)
        case Clase.PUNTO:
            return _con_nombre(campo, lambda: _punto(texto, puntos))
        case Clase.PUNTOS:
            lineas = [linea for linea in texto.splitlines() if linea.strip()]
            return _con_nombre(
                campo, lambda: tuple(_punto(linea.strip(), puntos) for linea in lineas))
        case Clase.NOMBRE:
            if texto and not _NOMBRE.fullmatch(texto):
                raise ErrorGeometria(M_(
                    "{campo}: use una letra y, si hace falta, más letras o números",
                    campo=campo.etiqueta))
            return texto
        case Clase.NOMBRES:
            return _nombres(campo, texto)
        case Clase.CASILLA:
            return texto == SI
        case Clase.OPCION if texto not in campo.opciones:
            raise ErrorGeometria(M_(
                "{campo}: opción desconocida, «{texto}»", campo=campo.etiqueta, texto=texto))
    return texto


def nombre_citado(texto: str) -> str | None:
    """El punto al que se refiere el texto, o None si da sus coordenadas."""
    texto = texto.strip()
    return texto if _NOMBRE.fullmatch(texto) else None


def lados_citados(texto: str, poligono: Poligono) -> tuple[int, ...]:
    """Lados escritos como «AB, CD», en cualquier sentido, por su número, o «todos»."""
    n = len(poligono.vertices)
    nombres = [nombre_lado(poligono, i) for i in range(n)]
    indices = {nombre: i for i, nombre in enumerate(nombres)}
    for i, v in enumerate(poligono.vertices):
        indices.setdefault(poligono.vertices[(i + 1) % n].nombre + v.nombre, i)
    return _citados(texto, indices, nombres, N_(
        "No hay ningún lado «{citado}». Los lados son: {nombres}"))


def vertices_citados(texto: str, poligono: Poligono) -> tuple[int, ...]:
    """Vértices escritos como «A, C», por su número, o «todos»."""
    nombres = [nombre_vertice(poligono, i) for i in range(len(poligono.vertices))]
    indices = {nombre: i for i, nombre in enumerate(nombres)}
    return _citados(texto, indices, nombres, N_(
        "No hay ningún vértice «{citado}». Los vértices son: {nombres}"))


def mismo_punto(p: Punto, q: Punto) -> bool:
    """Si están en el mismo sitio, con un margen para los aproximados."""
    escala = max(1.0, *(abs(float(v)) for v in (*p.xy, *q.xy)))
    return all(es_cero(a - b, escala) for a, b in zip(p.xy, q.xy))


def _citados(
    texto: str, indices: Mapping[str, int], nombres: Sequence[str], no_hay: str
) -> tuple[int, ...]:
    citados = [c for c in re.split(r"[\s,;]+", texto) if c]
    if len(citados) == 1 and citados[0].lower() in _TODOS:
        return tuple(range(len(nombres)))
    for citado in citados:
        if citado not in indices:
            raise ErrorGeometria(M_(no_hay, citado=citado, nombres=", ".join(nombres)))
    return tuple(sorted({indices[c] for c in citados}))


def _numero(campo: CampoForma, texto: str) -> Expr | int:
    try:
        numero = leer_numero(texto)
    except ErrorExpresion as error:
        raise ErrorGeometria(unir((campo.etiqueta, error), ": ")) from error
    if campo.clase is Clase.NUMERO:
        return leer(numero, campo.etiqueta)
    numero = positivo(numero, campo.etiqueta)
    if campo.clase is Clase.POSITIVO:
        return numero
    if not numero.is_Integer:
        raise ErrorGeometria(M_("{campo}: debe ser un número entero", campo=campo.etiqueta))
    return int(numero)


def _con_nombre(campo: CampoForma, leer_puntos: Callable[[], Valor]) -> Valor:
    """Añade el nombre del campo a los errores."""
    try:
        return leer_puntos()
    except (ErrorGeometria, ErrorExpresion) as error:
        raise ErrorGeometria(unir((campo.etiqueta, error), ": ")) from error


def _punto(texto: str, puntos: Mapping[str, Punto]) -> Punto:
    citado = nombre_citado(texto)
    if citado is not None:
        if citado not in puntos:
            ayuda = _AYUDA if not puntos else M_(
                "Puntos ya definidos: {puntos}", puntos=", ".join(puntos))
            raise ErrorGeometria(M_(
                "no hay ningún punto {citado} definido antes. {ayuda}",
                citado=citado, ayuda=ayuda))
        return puntos[citado]
    nombre, igual, resto = texto.rpartition("=")
    nombre, coordenadas = nombre.strip(), resto.split(";")
    if len(coordenadas) != 2 or (igual and not _NOMBRE.fullmatch(nombre)):
        raise ErrorGeometria(_AYUDA)
    x, y = map(leer_numero, coordenadas)
    return Punto(x, y, nombre)


def _nombres(campo: CampoForma, texto: str) -> tuple[str, ...]:
    """«ABC», «A B C» o «A, B, C»."""
    if re.search(r"[\s,;]", texto):
        nombres = tuple(n for n in re.split(r"[\s,;]+", texto) if n)
    else:
        nombres = tuple(_LETRAS.findall(texto))
    if not all(map(_NOMBRE.fullmatch, nombres)) or (
        "".join(nombres) != re.sub(r"[\s,;]", "", texto)
    ):
        raise ErrorGeometria(M_(
            "{campo}: escriba, por ejemplo, «ABC» o «A, B, C»", campo=campo.etiqueta))
    return nombres
