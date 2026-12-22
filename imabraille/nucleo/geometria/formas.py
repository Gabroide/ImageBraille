"""Formas de definir cada elemento: qué datos pide cada una, sin leerlos."""

from dataclasses import dataclass
from enum import Enum

from imabraille.i18n import MN_, M_, N_
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.regiones.modelo import Trama

from .elementos import MAX_TRAZOS

SI, NO = "sí", "no"  # valores de las casillas, que no se muestran
SIN_TRAMA = N_("sin trama")
TODOS = N_("todos")


class Clase(Enum):
    """Qué se escribe en un campo."""

    NUMERO = "número"
    POSITIVO = "número mayor que 0"
    ENTERO = "número entero"
    PUNTO = "punto"
    PUNTOS = "un punto por línea"
    NOMBRE = "nombre de un punto nuevo"
    NOMBRES = "nombres de los vértices"
    TEXTO = "texto"
    LADOS = "lados del polígono"
    VERTICES = "vértices del polígono"
    CASILLA = "sí o no"
    OPCION = "una de las opciones"


@dataclass(frozen=True)
class CampoForma:
    """Dato que pide una forma. `cuantos` es el número de nombres que se proponen."""

    clave: str
    etiqueta: str
    clase: Clase
    defecto: str = ""
    opciones: tuple[str, ...] = ()
    cuantos: int = 0


@dataclass(frozen=True)
class Forma:
    """Elemento y una de sus definiciones. `marcas` son los campos opcionales del final."""

    elemento: str
    definicion: str
    datos: tuple[CampoForma, ...]
    marcas: tuple[CampoForma, ...] = ()

    @property
    def campos(self) -> tuple[CampoForma, ...]:
        return self.datos + self.marcas


def _numero(clave: str, etiqueta: str, defecto: str = "") -> CampoForma:
    return CampoForma(clave, etiqueta, Clase.NUMERO, defecto)


def _positivo(clave: str, etiqueta: str) -> CampoForma:
    return CampoForma(clave, etiqueta, Clase.POSITIVO)


def _punto(clave: str, etiqueta: str, defecto: str = "") -> CampoForma:
    return CampoForma(clave, etiqueta, Clase.PUNTO, defecto)


def _casilla(clave: str, etiqueta: str) -> CampoForma:
    return CampoForma(clave, etiqueta, Clase.CASILLA, NO)


_NOMBRE = CampoForma("nombre", M_("Nombre del elemento (opcional)"), Clase.TEXTO)
_TRAMA = CampoForma(
    "trama", M_("Relleno"), Clase.OPCION, SIN_TRAMA, (SIN_TRAMA, *(t.value for t in Trama)))
_ESTILO = CampoForma(
    "estilo", M_("Estilo de línea"), Clase.OPCION, Estilo.CONTINUA.value,
    tuple(e.value for e in Estilo))
_CENTRO = _punto("centro", M_("Centro"), "0; 0")
_MARCAR_CENTRO = _casilla("marcar_centro", M_("Marcar el centro"))
_PARALELO = _casilla("paralelo", M_("Marcar como paralelo, con flecha"))
_MARCAR_PUNTOS = _casilla("marcar_puntos", M_("Marcar los puntos"))
_MARCAS_SEGMENTO = (
    CampoForma(
        "iguales", M_("Trazos de la marca de lados iguales"), Clase.OPCION, "0",
        tuple(map(str, range(MAX_TRAZOS + 1)))),
    _PARALELO, _MARCAR_PUNTOS, _ESTILO, _NOMBRE)
_MARCAS_RECTA = (_PARALELO, _MARCAR_PUNTOS, _ESTILO, _NOMBRE)
_MARCAS_POLIGONO = (
    CampoForma("rectos", M_("Vértices con marca de ángulo recto"), Clase.VERTICES),
    *(CampoForma(
        f"iguales_{n}", MN_("Lados iguales, con {n} trazo", "Lados iguales, con {n} trazos", n),
        Clase.LADOS)
      for n in range(1, MAX_TRAZOS + 1)),
    CampoForma("paralelos", M_("Lados paralelos, con flecha"), Clase.LADOS),
    _casilla("marcar_vertices", M_("Marcar los vértices")), _TRAMA, _ESTILO, _NOMBRE)
_MARCAS_CON_CENTRO = (*_MARCAS_POLIGONO, _MARCAR_CENTRO)
_DOS_PUNTOS = (_punto("inicio", M_("Primer punto")), _punto("fin", M_("Segundo punto")))
_DIRECCION = (
    _punto("inicio", M_("Primer punto")),
    _numero("direccion", M_("Dirección, en grados desde la horizontal")))
_TRES_PUNTOS = (
    _punto("p", M_("Primer punto")), _punto("q", M_("Segundo punto")), _punto("r", M_("Tercer punto")),
    CampoForma("nombre_centro", M_("Nombre del centro (opcional)"), Clase.NOMBRE))
_SEMIEJES = (
    _CENTRO, _positivo("semieje_a", M_("Primer semieje")),
    _positivo("semieje_b", M_("Segundo semieje")), _numero("giro", M_("Giro, en grados"), "0"))


def _en_su_sitio(vertices: int, *medidas: CampoForma) -> tuple[CampoForma, ...]:
    """Las medidas, los nombres de los vértices, y dónde y cómo se coloca el polígono."""
    nombres = CampoForma(
        "nombres", M_("Nombres de los vértices"), Clase.NOMBRES, cuantos=vertices)
    donde = M_("Primer vértice") if vertices else M_("Centro")
    return (
        *medidas, nombres, _punto("sitio", donde, "0; 0"), _numero("giro", M_("Giro, en grados"), "0"))


def _arco(elemento: str, *marcas: CampoForma) -> Forma:
    return Forma(
        elemento, M_("centro, radio y ángulos"),
        (_CENTRO, _positivo("radio", M_("Radio")), _numero("desde", M_("Ángulo inicial, en grados"), "0"),
         _numero("hasta", M_("Ángulo final, en grados"))), (*marcas, _MARCAR_CENTRO, _ESTILO, _NOMBRE))


_A, _B, _C = (
    _positivo(n, M_("Lado {lado}, opuesto a {vertice}", lado=n, vertice=n.upper()))
    for n in "abc")
_ANGULO_A, _ANGULO_B = (
    _positivo(f"angulo_{n}", M_("Ángulo {vertice}, en grados", vertice=n.upper())) for n in "ab")
_RADIO = (_CENTRO, _positivo("radio", M_("Radio")))
_TRAPECIO = (
    _positivo("mayor", M_("Base mayor")), _positivo("menor", M_("Base menor")),
    _positivo("altura", M_("Altura")))
_LADOS = CampoForma("cuantos", M_("Número de lados"), Clase.ENTERO, "6")

FORMAS: dict[str, Forma] = {
    "punto": Forma(
        M_("Punto"), M_("coordenadas"),
        (_numero("x", M_("Coordenada x")), _numero("y", M_("Coordenada y")),
         CampoForma("nombre", M_("Nombre"), Clase.NOMBRE, cuantos=1))),
    "segmento": Forma(M_("Segmento"), M_("dos puntos"), _DOS_PUNTOS, _MARCAS_SEGMENTO),
    "segmento_direccion": Forma(
        M_("Segmento"), M_("un punto, dirección y longitud"),
        (*_DIRECCION, _positivo("largo", M_("Longitud")),
         CampoForma("nombre_fin", M_("Nombre del otro extremo (opcional)"), Clase.NOMBRE)),
        _MARCAS_SEGMENTO),
    "altura": Forma(
        M_("Segmento"), M_("altura, perpendicular desde un punto"),
        (_punto("desde", M_("Desde el punto")), _punto("p", M_("Primer punto de la base")),
         _punto("q", M_("Segundo punto de la base")),
         CampoForma("pie", M_("Nombre del pie de la altura"), Clase.NOMBRE, cuantos=1)),
        _MARCAS_SEGMENTO),
    "recta": Forma(M_("Recta"), M_("dos puntos"), _DOS_PUNTOS, _MARCAS_RECTA),
    "recta_direccion": Forma(M_("Recta"), M_("un punto y dirección"), _DIRECCION, _MARCAS_RECTA),
    "semirrecta": Forma(M_("Semirrecta"), M_("dos puntos"), _DOS_PUNTOS, _MARCAS_RECTA),
    "semirrecta_direccion": Forma(
        M_("Semirrecta"), M_("un punto y dirección"), _DIRECCION, _MARCAS_RECTA),
    "vector": Forma(
        M_("Vector"), M_("dos puntos"), _DOS_PUNTOS, (_MARCAR_PUNTOS, _ESTILO, _NOMBRE)),
    "triangulo_lados": Forma(
        M_("Triángulo"), M_("tres lados"), _en_su_sitio(3, _A, _B, _C), _MARCAS_POLIGONO),
    "triangulo_lal": Forma(
        M_("Triángulo"), M_("dos lados y el ángulo que forman"), _en_su_sitio(3, _B, _ANGULO_A, _C),
        _MARCAS_POLIGONO),
    "triangulo_ala": Forma(
        M_("Triángulo"), M_("un lado y sus dos ángulos"), _en_su_sitio(3, _ANGULO_A, _C, _ANGULO_B),
        _MARCAS_POLIGONO),
    "triangulo_lla": Forma(
        M_("Triángulo"), M_("dos lados y el ángulo opuesto al primero"),
        _en_su_sitio(3, _A, _B, _ANGULO_A, CampoForma(
            "solucion", M_("Solución, si hay dos"), Clase.OPCION, "", ("", "1", "2"))),
        _MARCAS_POLIGONO),
    "triangulo": Forma(
        M_("Triángulo"), M_("tres vértices"),
        tuple(_punto(f"v{i}", M_("Vértice {n}", n=i)) for i in (1, 2, 3)), _MARCAS_POLIGONO),
    "rectangulo": Forma(
        M_("Rectángulo"), M_("base y altura"),
        _en_su_sitio(4, _positivo("base", M_("Base")), _positivo("altura", M_("Altura"))),
        _MARCAS_CON_CENTRO),
    "cuadrado": Forma(
        M_("Cuadrado"), M_("lado"), _en_su_sitio(4, _positivo("lado", M_("Lado"))), _MARCAS_CON_CENTRO),
    "rombo": Forma(
        M_("Rombo"), M_("lado y ángulo"),
        _en_su_sitio(4, _positivo("lado", M_("Lado")), _positivo(
            "angulo", M_("Ángulo del primer vértice, en grados"))), _MARCAS_CON_CENTRO),
    "rombo_diagonales": Forma(
        M_("Rombo"), M_("dos diagonales"),
        _en_su_sitio(4, _positivo("una", M_("Primera diagonal")), _positivo("otra", M_("Segunda diagonal"))),
        _MARCAS_CON_CENTRO),
    "paralelogramo": Forma(
        M_("Paralelogramo"), M_("dos lados y el ángulo que forman"),
        _en_su_sitio(4, _positivo("uno", M_("Primer lado")), _positivo("otro", M_("Segundo lado")),
                     _positivo("angulo", M_("Ángulo del primer vértice, en grados"))),
        _MARCAS_CON_CENTRO),
    "trapecio": Forma(
        M_("Trapecio"), M_("isósceles, bases y altura"), _en_su_sitio(4, *_TRAPECIO), _MARCAS_POLIGONO),
    "trapecio_desplazado": Forma(
        M_("Trapecio"), M_("bases, altura y desplazamiento de la base menor"),
        _en_su_sitio(4, *_TRAPECIO, _numero(
            "desplazamiento", M_("Desplazamiento (0, trapecio rectángulo)"), "0")), _MARCAS_POLIGONO),
    "poligono": Forma(
        M_("Polígono"), M_("vértices"),
        (CampoForma("vertices", M_("Vértices en orden"), Clase.PUNTOS),), _MARCAS_POLIGONO),
    "regular_lado": Forma(
        M_("Polígono regular"), M_("número de lados y lado"),
        _en_su_sitio(0, _LADOS, _positivo("lado", M_("Lado"))), _MARCAS_CON_CENTRO),
    "regular_radio": Forma(
        M_("Polígono regular"), M_("número de lados y radio"),
        _en_su_sitio(0, _LADOS, _positivo("radio", M_("Radio"))), _MARCAS_CON_CENTRO),
    "circunferencia": Forma(
        M_("Circunferencia"), M_("centro y radio"), _RADIO, (_MARCAR_CENTRO, _ESTILO, _NOMBRE)),
    "circunferencia_puntos": Forma(
        M_("Circunferencia"), M_("tres puntos"), _TRES_PUNTOS,
        (_MARCAR_CENTRO, _ESTILO, _NOMBRE)),
    "circulo": Forma(M_("Círculo"), M_("centro y radio"), _RADIO,
        (_TRAMA, _MARCAR_CENTRO, _ESTILO, _NOMBRE)),
    "circulo_puntos": Forma(
        M_("Círculo"), M_("tres puntos"), _TRES_PUNTOS,
        (_TRAMA, _MARCAR_CENTRO, _ESTILO, _NOMBRE)),
    "arco": _arco(M_("Arco")),
    "sector": _arco(M_("Sector"), _TRAMA),
    "elipse": Forma(
        M_("Elipse"), M_("centro, semiejes y giro"), _SEMIEJES,
        (_TRAMA, _MARCAR_CENTRO, _ESTILO, _NOMBRE)),
    "parabola": Forma(
        M_("Parábola"), M_("vértice y foco"),
        (_punto("vertice", M_("Vértice")), _punto("foco", M_("Foco"))), (_ESTILO, _NOMBRE)),
    "hiperbola": Forma(
        M_("Hipérbola"), M_("centro, semiejes y giro"), _SEMIEJES, (_ESTILO, _NOMBRE)),
    "angulo": Forma(
        M_("Ángulo marcado"), M_("vértice y un punto de cada lado"),
        (_punto("vertice", M_("Vértice")), _punto("uno", M_("Punto de un lado")),
         _punto("otro", M_("Punto del otro lado"))),
        (_casilla("con_lados", M_("Dibujar también los lados")), _NOMBRE)),
    "rotulo": Forma(
        M_("Rótulo"), M_("texto y coordenadas"),
        (CampoForma("texto", M_("Texto"), Clase.TEXTO), _numero("x", M_("Coordenada x")),
         _numero("y", M_("Coordenada y")))),
}
