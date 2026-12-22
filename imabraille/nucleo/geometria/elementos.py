"""Elementos de una figura, en unidades del plano y con los ángulos en grados antihorarios."""

from dataclasses import dataclass, field

from sympy import Expr

from imabraille.i18n import M_
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.regiones.modelo import Trama

from .contorno import comprobar_cruces, interiores
from .exactos import (
    ErrorGeometria, Numero, Vector, angulo_entre, coseno, cruz, es_cero, escrito, leer, longitud,
    positivo, reducir, resta, seno,
)
from .tipos import CON_CENTRO, TipoCircular, TipoConica, TipoLinea, TipoPoligono

MAX_TRAZOS = 3  # marcas de lados iguales


@dataclass(frozen=True)
class Punto:
    """Punto con sus coordenadas. Como elemento, se dibuja con un símbolo."""

    x: Expr
    y: Expr
    nombre: str = ""

    def __post_init__(self) -> None:
        _fijar(self, x=leer(self.x, M_("Coordenada x")), y=leer(self.y, M_("Coordenada y")))

    @property
    def xy(self) -> Vector:
        return self.x, self.y


@dataclass(frozen=True)
class Lineal:
    """Segmento, recta, semirrecta o vector que empieza en `inicio`.

    `iguales` es el número de trazos de la marca de lados iguales (0, sin marca).
    """

    tipo: TipoLinea
    inicio: Punto
    fin: Punto
    nombre: str = ""
    iguales: int = 0
    paralelo: bool = False
    marcar_puntos: bool = False
    largo: Expr | None = None  # se calcula si no se da
    estilo: Estilo = Estilo.CONTINUA

    def __post_init__(self) -> None:
        v = resta(self.fin.xy, self.inicio.xy)
        if es_cero(v[0]) and es_cero(v[1]):
            raise ErrorGeometria(M_("Los dos puntos deben ser distintos"))
        if self.tipo is not TipoLinea.SEGMENTO and self.iguales:
            raise ErrorGeometria(M_("Solo los segmentos llevan marcas de lados iguales"))
        _comprobar_trazos(self.iguales)
        _fijar(self, largo=longitud(v) if self.largo is None else self.largo)

    @property
    def infinita(self) -> bool:
        """Si sigue más allá de sus puntos."""
        return self.tipo in (TipoLinea.RECTA, TipoLinea.SEMIRRECTA)

    @classmethod
    def con_direccion(
        cls, tipo: TipoLinea, inicio: Punto, grados: Numero, largo: Numero, nombre_fin: str = ""
    ) -> "Lineal":
        """Desde un punto, con su ángulo respecto a la horizontal y su longitud."""
        largo, grados = positivo(largo, M_("Longitud")), leer(grados, M_("Dirección"))
        fin = Punto(
            inicio.x + largo * coseno(grados), inicio.y + largo * seno(grados), nombre_fin)
        return cls(tipo, inicio, fin, largo=largo)


@dataclass(frozen=True)
class Poligono:
    """Polígono con los vértices en orden. El lado i va del vértice i al siguiente.

    `lados`, `angulos` y `area` se calculan si no se dan. Las marcas: `iguales`, trazos de cada
    lado (vacío, ninguno); `paralelos`, lados con flecha; `rectos`, vértices con ángulo recto.
    """

    tipo: TipoPoligono
    vertices: tuple[Punto, ...]
    lados: tuple[Expr, ...] = ()
    angulos: tuple[Expr, ...] = ()
    area: Expr | None = None
    nombre: str = ""
    trama: Trama | None = None
    iguales: tuple[int, ...] = ()
    paralelos: tuple[int, ...] = ()
    rectos: tuple[int, ...] = ()
    marcar_vertices: bool = False
    marcar_centro: bool = False
    estilo: Estilo = Estilo.CONTINUA

    def __post_init__(self) -> None:
        self._comprobar_vertices()
        puntos = [v.xy for v in self.vertices]
        lados = [resta(puntos[(i + 1) % len(puntos)], p) for i, p in enumerate(puntos)]
        largos = tuple(map(longitud, lados))
        if any(es_cero(largo) for largo in largos):
            raise ErrorGeometria(M_("Dos vértices seguidos no pueden estar en el mismo punto"))
        if all(es_cero(cruz(lados[0], v), float(largos[0] * w)) for v, w in zip(lados, largos)):
            raise ErrorGeometria(M_("Los vértices están alineados y no forman un polígono"))
        comprobar_cruces([(float(x), float(y)) for x, y in puntos])
        doble = reducir(sum(cruz(p, q) for p, q in zip(puntos, puntos[1:] + puntos[:1])))
        _fijar(
            self, lados=self.lados or largos,
            angulos=self.angulos or interiores(lados, 1 if doble > 0 else -1),
            area=reducir(abs(doble) / 2) if self.area is None else self.area)
        self._comprobar_marcas()

    @property
    def centro(self) -> Punto:
        """Centro de simetría, o la media de los vértices si no lo tiene."""
        n = len(self.vertices)
        return Punto(sum(v.x for v in self.vertices) / n, sum(v.y for v in self.vertices) / n)

    def _comprobar_vertices(self) -> None:
        if len(self.vertices) < 3:
            raise ErrorGeometria(M_("Un polígono necesita al menos 3 vértices"))
        nombres = [v.nombre for v in self.vertices if v.nombre]
        if nombres and len(nombres) < len(self.vertices):
            raise ErrorGeometria(M_("Dé nombre a todos los vértices o a ninguno"))
        if len(set(nombres)) < len(nombres):
            raise ErrorGeometria(M_("Hay dos vértices con el mismo nombre"))

    def _comprobar_marcas(self) -> None:
        n = len(self.vertices)
        if self.iguales and len(self.iguales) != n:
            raise ErrorGeometria(M_("Las marcas de lados iguales no corresponden a los lados"))
        for trazos in self.iguales:
            _comprobar_trazos(trazos)
        if not set(self.paralelos) | set(self.rectos) <= set(range(n)):
            raise ErrorGeometria(M_("Hay una marca en un lado o en un vértice que no existe"))
        for i in self.rectos:
            if not es_cero(self.angulos[i] - 90, 90):
                cual = self.vertices[i].nombre or str(i + 1)
                raise ErrorGeometria(M_(
                    "El ángulo del vértice {vertice} no es recto: mide {grados} grados",
                    vertice=cual, grados=escrito(self.angulos[i])))
        if self.marcar_centro and self.tipo not in CON_CENTRO:
            raise ErrorGeometria(M_("Este polígono no tiene centro que marcar"))


@dataclass(frozen=True)
class Circular:
    """Circunferencia, círculo, arco o sector. Los ángulos solo cuentan en los dos últimos.

    El centro se marca si tiene nombre o si lo dice `marcar_centro`.
    """

    tipo: TipoCircular
    centro: Punto
    radio: Expr
    inicio: Expr = 0
    fin: Expr = 360
    nombre: str = ""
    trama: Trama | None = None
    marcar_centro: bool = False
    estilo: Estilo = Estilo.CONTINUA

    def __post_init__(self) -> None:
        _fijar(
            self, radio=positivo(self.radio, M_("Radio")), inicio=leer(self.inicio, M_("Ángulo inicial")),
            fin=leer(self.fin, M_("Ángulo final")))
        if self.abierto and es_cero(self.amplitud % 360, 360):
            raise ErrorGeometria(M_("Los ángulos inicial y final deben ser distintos"))
        if self.trama and not self.rellenable:
            raise ErrorGeometria(M_("Para rellenar, elija un círculo o un sector"))

    @classmethod
    def por_tres_puntos(cls, tipo: TipoCircular, p: Punto, q: Punto, r: Punto) -> "Circular":
        """Circunferencia o círculo que pasa por los tres puntos."""
        u, v = resta(q.xy, p.xy), resta(r.xy, p.xy)
        doble = 2 * cruz(u, v)
        if es_cero(doble, float(longitud(u)) * float(longitud(v))):
            raise ErrorGeometria(M_(
                "Los tres puntos están alineados: no pasa ninguna circunferencia"))
        u2, v2 = reducir(u[0] ** 2 + u[1] ** 2), reducir(v[0] ** 2 + v[1] ** 2)
        x = reducir((v[1] * u2 - u[1] * v2) / doble)
        y = reducir((u[0] * v2 - v[0] * u2) / doble)
        return cls(tipo, Punto(p.x + x, p.y + y), longitud((x, y)))

    @property
    def abierto(self) -> bool:
        """Si es un arco o un sector."""
        return self.tipo in (TipoCircular.ARCO, TipoCircular.SECTOR)

    @property
    def rellenable(self) -> bool:
        """Si encierra una superficie: un círculo o un sector."""
        return self.tipo in (TipoCircular.CIRCULO, TipoCircular.SECTOR)

    @property
    def amplitud(self) -> Expr:
        """Grados que recorre, del ángulo inicial al final en sentido antihorario."""
        return reducir((self.fin - self.inicio) % 360) if self.abierto else leer(360, M_("Amplitud"))


@dataclass(frozen=True)
class Elipse:
    """Elipse. El giro es el ángulo del primer semieje con la horizontal."""

    centro: Punto
    semieje_a: Expr
    semieje_b: Expr
    giro: Expr = 0
    nombre: str = ""
    trama: Trama | None = None
    marcar_centro: bool = False
    estilo: Estilo = Estilo.CONTINUA

    def __post_init__(self) -> None:
        _fijar_semiejes(self)


@dataclass(frozen=True)
class Conica:
    """El giro es el de su eje. En la parábola, `centro` es el vértice y `semieje_a`, la distancia al foco."""

    tipo: TipoConica
    centro: Punto
    semieje_a: Expr
    semieje_b: Expr = 1
    giro: Expr = 0
    nombre: str = ""
    estilo: Estilo = Estilo.CONTINUA

    def __post_init__(self) -> None:
        _fijar_semiejes(self)


@dataclass(frozen=True)
class Rotulo:
    """Texto en un lugar del plano: se dibuja su clave."""

    texto: str
    x: Expr
    y: Expr

    def __post_init__(self) -> None:
        if not self.texto:
            raise ErrorGeometria(M_("Falta el texto del rótulo"))
        _fijar(self, x=leer(self.x, M_("Coordenada x")), y=leer(self.y, M_("Coordenada y")))


@dataclass(frozen=True)
class Angulo:
    """Ángulo marcado, el menor de los dos que forman `uno` y `otro` desde el vértice.

    `con_lados` dibuja también sus lados; no hace falta si ya son parte de la figura.
    """

    vertice: Punto
    uno: Punto
    otro: Punto
    nombre: str = ""
    con_lados: bool = False
    grados: Expr = field(init=False)

    def __post_init__(self) -> None:
        u, v = (resta(p.xy, self.vertice.xy) for p in (self.uno, self.otro))
        if any(es_cero(w[0]) and es_cero(w[1]) for w in (u, v)):
            raise ErrorGeometria(M_("Los puntos de los lados deben ser distintos del vértice"))
        _fijar(self, grados=angulo_entre(u, v))
        if es_cero(self.grados, 180):
            raise ErrorGeometria(M_("Los dos lados del ángulo tienen la misma dirección"))

    @property
    def recto(self) -> bool:
        return es_cero(self.grados - 90, 90)


Elemento = Punto | Lineal | Poligono | Circular | Elipse | Conica | Angulo | Rotulo


def _fijar(elemento: object, **campos: object) -> None:
    """Pone los campos ya comprobados en un elemento inmutable que se está creando."""
    for nombre, valor in campos.items():
        object.__setattr__(elemento, nombre, valor)


def _fijar_semiejes(curva: Elipse | Conica) -> None:
    _fijar(
        curva, semieje_a=positivo(curva.semieje_a, M_("Primer semieje")),
        semieje_b=positivo(curva.semieje_b, M_("Segundo semieje")), giro=leer(curva.giro, M_("Giro")))


def _comprobar_trazos(trazos: int) -> None:
    if not 0 <= trazos <= MAX_TRAZOS:
        raise ErrorGeometria(M_(
            "Los lados iguales se marcan con 1, 2 o {max_trazos} trazos", max_trazos=MAX_TRAZOS))
