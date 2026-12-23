"""Variantes: datos distintos para cada alumno, siempre los mismos para el mismo."""

import hashlib
import random
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import Enum
from functools import partial

from sympy import Expr, Poly, Rational

from imabraille.i18n import M_, N_, unir
from imabraille.nucleo.aula.alumnado import Alumno
from imabraille.nucleo.funciones.definicion import escribir_decimal
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion, texto_numero
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.expresiones import leer_numero
from imabraille.nucleo.funciones.numeros import valor_exacto
from imabraille.nucleo.funciones.operaciones import X, ErrorExpresion
from imabraille.nucleo.funciones.tipos import TIPOS
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.estado import EstadoFigura
from imabraille.nucleo.geometria.formas import FORMAS, Clase

from .errores import ErrorFicha

MAX_INTENTOS = 200
MAX_VALORES = 1000
_NOMBRE = re.compile(r"[^\W\d_]\w*")
# Una fórmula LaTeX, donde las llaves también agrupan.
_FORMULA = re.compile(r"((?<!\\)\$(?:\\.|[^$\\\n])*\$)")
_MARCADOR = re.compile(r"\{([^\W\d_]\w*)\}")

EstadoVariable = EstadoGrafica | EstadoFigura


@dataclass(frozen=True)
class ParametroVariable:
    """Dato que cambia: uno de la `lista` o, sin ella, del rango, con sus dos extremos.

    Se cita entre llaves, «{a}», en los campos del proyecto, en el enunciado y en la solución.
    """

    nombre: str
    desde: str = ""
    hasta: str = ""
    paso: str = "1"
    lista: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not _NOMBRE.fullmatch(self.nombre):
            raise ErrorFicha(M_(
                "«{nombre}» no vale como nombre de un dato: use letras y, detrás, números.",
                nombre=self.nombre))
        self.valores()

    def valores(self) -> tuple[str, ...]:
        """Todos los que puede tomar, como los escribiría el usuario. Lanza `ErrorFicha`."""
        try:
            if self.lista:
                for texto in self.lista:
                    leer_numero(texto)
                return tuple(texto.strip() for texto in self.lista)
            desde, hasta, paso = map(leer_numero, (self.desde, self.hasta, self.paso))
        except (ErrorExpresion, OverflowError) as error:
            raise ErrorFicha(
                M_("Dato {nombre}: {error}.", nombre=self.nombre, error=error)) from error
        if not paso.is_positive or not (hasta - desde).is_nonnegative:
            raise ErrorFicha(M_(
                "Dato {nombre}: el paso debe ser mayor que 0 y el final del rango, mayor o igual "
                "que el principio.", nombre=self.nombre))
        cuantos = int((hasta - desde) / paso) + 1
        if cuantos > MAX_VALORES:
            raise ErrorFicha(M_(
                "Dato {nombre}: el rango tiene más de {maximo} valores. Use un paso mayor.",
                nombre=self.nombre, maximo=MAX_VALORES))
        return tuple(_escribir(desde + i * paso) for i in range(cuantos))


@dataclass(frozen=True)
class CampoVariable:
    """Campo del proyecto que cambia y su texto, con los datos entre llaves: «{a}» o «A = {a}; 0».

    `parte` es el número de la función o del elemento, y `tramo`, el de la función, desde 0.
    """

    parte: int
    campo: str
    texto: str
    tramo: int = 0


class TipoRestriccion(Enum):
    """Lo que deben cumplir los datos. Las dos últimas, los tramos de función que cambian."""

    NO_CERO = N_("distinto de 0")
    DISCRIMINANTE = N_("discriminante mayor que 0")
    RAICES_ENTERAS = N_("raíces enteras")


@dataclass(frozen=True)
class Restriccion:
    """`dato` es el nombre del que no puede ser 0."""

    tipo: TipoRestriccion
    dato: str = ""


@dataclass(frozen=True)
class Variantes:
    """Datos que cambian en un ejercicio, dónde se ponen y qué deben cumplir."""

    datos: tuple[ParametroVariable, ...]
    campos: tuple[CampoVariable, ...]
    restricciones: tuple[Restriccion, ...] = ()

    def __post_init__(self) -> None:
        nombres = [d.nombre for d in self.datos]
        if not nombres or len(set(nombres)) < len(nombres):
            raise ErrorFicha(M_("Las variantes necesitan al menos un dato, con nombres distintos."))
        citados = [n for c in self.campos for n in _MARCADOR.findall(c.texto)]
        citados += [r.dato for r in self.restricciones if r.tipo is TipoRestriccion.NO_CERO]
        for nombre in citados:
            if nombre not in nombres:
                raise ErrorFicha(M_("Las variantes no tienen el dato «{nombre}».", nombre=nombre))


@dataclass(frozen=True)
class Variante:
    """Proyecto con los datos que le han tocado a un alumno."""

    estado: EstadoVariable
    valores: Mapping[str, str]

    def poner(self, texto: str) -> str:
        """El enunciado o la solución con sus datos. Las demás llaves se quedan.

        Dentro de una fórmula el dato conserva las suyas: «\\frac{a}{b}» es «\\frac{12}{5}».
        """
        def dato(hallado: re.Match[str], forma: str) -> str:
            valor = self.valores.get(hallado[1])
            return hallado[0] if valor is None else forma.format(valor)

        return "".join(
            _MARCADOR.sub(partial(dato, forma="{{{}}}" if numero % 2 else "{}"), parte)
            for numero, parte in enumerate(_FORMULA.split(texto)))


def azar_de(semilla: int, alumno: Alumno | None) -> random.Random:
    """Generador de un alumno, que solo depende de él y de la semilla de la ficha."""
    quien = "" if alumno is None else alumno.nombre if alumno.id is None else alumno.id
    huella = hashlib.sha256(f"{semilla}|{quien}".encode()).digest()
    return random.Random(int.from_bytes(huella))


def generar(variantes: Variantes, estado: object, azar: random.Random) -> Variante:
    """Elige los datos y los pone en el proyecto. Lanza `ErrorFicha` si no hay ninguno válido."""
    if not isinstance(estado, EstadoVariable):
        raise ErrorFicha(M_(
            "Las variantes solo se pueden usar con gráficas de funciones y figuras geométricas."))
    if estado.borrados or estado.anadidos:
        raise ErrorFicha(M_(
            "El proyecto tiene puntos editados a mano, que no valen para otros datos. Quite la "
            "edición o las variantes."))
    _comprobar_campos(variantes, estado)
    opciones = {d.nombre: d.valores() for d in variantes.datos}
    causa = None
    for _ in range(MAX_INTENTOS):
        valores = {nombre: azar.choice(suyos) for nombre, suyos in opciones.items()}
        if any(leer_numero(valores[r.dato]).is_zero for r in variantes.restricciones
               if r.tipo is TipoRestriccion.NO_CERO):
            continue
        try:
            nuevo = _aplicar(variantes, estado, valores)
        except ValueError as error:  # por ejemplo, un triángulo imposible
            causa = error
            continue
        if _cumple(variantes, nuevo):
            return Variante(nuevo, valores)
    aviso = M_(
        "No hay ninguna variante válida en {n} intentos. Revise los rangos y las restricciones.",
        n=MAX_INTENTOS)
    raise ErrorFicha(aviso if causa is None else unir((aviso, causa)))


def _escribir(numero: Expr) -> str:
    """«0,5» si tiene pocos decimales y, si no, exacto: «1/3»."""
    exacto = texto_numero(valor_exacto(numero))
    if isinstance(numero, Rational):
        decimal = escribir_decimal(float(numero))
        return decimal if leer_numero(decimal) == numero else exacto
    return exacto


def _comprobar_campos(variantes: Variantes, estado: EstadoVariable) -> None:
    es_grafica = isinstance(estado, EstadoGrafica)
    partes = estado.funciones if es_grafica else estado.elementos
    for campo in variantes.campos:
        nombres: set[str] = set()
        if 0 <= campo.parte < len(partes):
            parte = partes[campo.parte]
            if not es_grafica:
                nombres = {c.clave for c in FORMAS[parte.forma].campos}
            elif 0 <= campo.tramo < len(parte.tramos):
                nombres = {p.nombre for p in TIPOS[parte.tramos[campo.tramo].tipo].parametros}
        if campo.campo not in nombres:
            raise ErrorFicha(M_(
                "El proyecto no tiene el campo «{campo}» que cambian las variantes.",
                campo=campo.campo))
    if not es_grafica and any(
        r.tipo is not TipoRestriccion.NO_CERO for r in variantes.restricciones):
        raise ErrorFicha(M_(
            "El discriminante y las raíces solo se pueden pedir en una gráfica de funciones."))


def _aplicar(
    variantes: Variantes, estado: EstadoVariable, valores: Mapping[str, str]
) -> EstadoVariable:
    if isinstance(estado, EstadoFigura):
        elementos = list(estado.elementos)
        for campo in variantes.campos:
            elementos[campo.parte] = _cambiar_elemento(elementos[campo.parte], campo, valores)
        return replace(estado, elementos=tuple(elementos))
    funciones = list(estado.funciones)
    for campo in variantes.campos:
        funciones[campo.parte] = _cambiar_funcion(funciones[campo.parte], campo, valores)
    return replace(estado, funciones=tuple(funciones))


def _cambiar_elemento(
    datos: DatosElemento, campo: CampoVariable, valores: Mapping[str, str]
) -> DatosElemento:
    clase = next(c.clase for c in FORMAS[datos.forma].campos if c.clave == campo.campo)
    texto = _sustituir(campo.texto, valores, "{}" if clase is Clase.TEXTO else "({})")
    return replace(datos, campos={**datos.campos, campo.campo: texto})


def _cambiar_funcion(
    datos: DatosFuncion, campo: CampoVariable, valores: Mapping[str, str]
) -> DatosFuncion:
    tramos = list(datos.tramos)
    tramos[campo.tramo] = tramos[campo.tramo].con_parametro(
        campo.campo, _sustituir(campo.texto, valores, "({})"))
    return replace(datos, tramos=tuple(tramos))


def _sustituir(texto: str, valores: Mapping[str, str], forma: str) -> str:
    """Entre paréntesis, «3{a}» con a = -2 es 3·(-2) y no 3 - 2."""
    return _MARCADOR.sub(lambda m: forma.format(valores[m[1]]), texto)


def _cumple(variantes: Variantes, estado: EstadoVariable) -> bool:
    """Las restricciones de las funciones, en cada tramo que cambia."""
    tipos = {r.tipo for r in variantes.restricciones} - {TipoRestriccion.NO_CERO}
    lugares = {(c.parte, c.tramo) for c in variantes.campos} if tipos else ()
    for parte, tramo in lugares:
        expresion = estado.funciones[parte].tramos[tramo].expresion()
        if not expresion.is_polynomial(X):
            return False
        polinomio = Poly(expresion, X)
        if TipoRestriccion.DISCRIMINANTE in tipos and not (
            polinomio.degree() == 2 and polinomio.discriminant().is_positive):
            return False
        if TipoRestriccion.RAICES_ENTERAS in tipos and not _raices_enteras(polinomio):
            return False
    return True


def _raices_enteras(polinomio: Poly) -> bool:
    """Si tiene alguna raíz real y todas son enteras."""
    if polinomio.degree() < 1 or not all(c.is_Rational for c in polinomio.all_coeffs()):
        return False
    raices = polinomio.real_roots()
    return bool(raices) and all(raiz.is_Integer for raiz in raices)
