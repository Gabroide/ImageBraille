"""Datos escritos por el usuario, como texto, y su paso a funciones y ventanas.

Se guardan así en los proyectos, para conservar lo que se escribió.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal

from sympy import Expr, oo

from imabraille.i18n import CASTELLANO, M_, N_, Contenido, unir
from imabraille.nucleo.pagina import Pagina

from .descripcion import describir_decimal, describir_expresion
from .expresiones import leer_numero
from .formula import condicion_escrita, tramo_escrito
from .modelo import ErrorFuncion, Funcion, Limite, Tramo
from .numeros import escribir_aproximado
from .operaciones import ErrorExpresion
from .textos import Escritura
from .tipos import TIPOS, ErrorParametro
from .ventana import Escala, Ventana, crear_ventana

INFERIOR, SUPERIOR = "inferior", "superior"
GENERAL = ""  # clave de los errores que no son de un solo campo
NOMBRES_VENTANA = {
    "x_min": M_("Valor mínimo de x"), "x_max": M_("Valor máximo de x"),
    "y_min": M_("Valor mínimo de y"), "y_max": M_("Valor máximo de y"),
    "paso_x": M_("Paso de las marcas del eje x"), "paso_y": M_("Paso de las marcas del eje y"),
}

INFINITOS = {  # el de cada límite
    Escritura.PALABRAS: {INFERIOR: N_("menos infinito"), SUPERIOR: N_("más infinito")},
    Escritura.SIGNOS: {INFERIOR: "-∞", SUPERIOR: "+∞"},
}

Errores = dict[str, str]  # campo → mensaje


class ErrorDatos(ValueError):
    """Datos no válidos, con un mensaje por campo."""

    def __init__(self, errores: Errores) -> None:
        super().__init__(unir(errores.values(), ". "))
        self.errores = errores


@dataclass(frozen=True)
class DatosLimite:
    """Límite de un tramo. Si es infinito, no cuentan ni el texto ni si está incluido."""

    infinito: bool = True
    texto: str = ""
    incluido: bool = False

    def construir(self, infinito: Expr) -> Limite:
        """Límite con el número leído, o el infinito dado."""
        if self.infinito:
            return Limite(infinito)
        return Limite(leer_numero(self.texto), self.incluido)


@dataclass(frozen=True)
class DatosTramo:
    """Tipo de función, sus parámetros como texto y los límites."""

    tipo: str = "lineal"
    parametros: dict[str, str] = field(default_factory=dict)  # los que faltan, por defecto
    inferior: DatosLimite = DatosLimite()
    superior: DatosLimite = DatosLimite()

    def __post_init__(self) -> None:
        if self.tipo not in TIPOS:
            raise ValueError(M_("Tipo de función desconocido: «{tipo}»", tipo=self.tipo))

    def con_tipo(self, tipo: str) -> "DatosTramo":
        """Con otro tipo se vuelve a los parámetros por defecto."""
        return self if tipo == self.tipo else replace(self, tipo=tipo, parametros={})

    def con_parametro(self, nombre: str, texto: str) -> "DatosTramo":
        return replace(self, parametros={**self.parametros, nombre: texto})

    def valor(self, nombre: str) -> str:
        """Texto del parámetro, escrito o por defecto."""
        defecto = next(p.defecto for p in TIPOS[self.tipo].parametros if p.nombre == nombre)
        return self.parametros.get(nombre, defecto)

    def expresion(self) -> Expr:
        """Fórmula. Lanza `ErrorDatos` con todos los parámetros que no son válidos."""
        tipo, errores = TIPOS[self.tipo], {}
        for parametro in tipo.parametros:
            try:
                parametro.valor(self.valor(parametro.nombre))
            except ErrorParametro as error:
                errores[parametro.nombre] = str(error)
        if errores:
            raise ErrorDatos(errores)
        try:
            return tipo.construir(self.parametros)
        except ErrorParametro as error:
            raise ErrorDatos({error.parametro: str(error)}) from error
        except ErrorExpresion as error:
            raise ErrorDatos({GENERAL: str(error)}) from error

    def construir(self) -> Tramo:
        """Tramo con sus límites. Lanza `ErrorDatos` con todos los campos no válidos."""
        errores: Errores = {}
        limites: dict[str, Limite] = {}
        try:
            expresion = self.expresion()
        except ErrorDatos as error:
            errores.update(error.errores)
        for clave, datos, infinito in (
            (INFERIOR, self.inferior, -oo), (SUPERIOR, self.superior, oo),
        ):
            try:
                limites[clave] = datos.construir(infinito)
            except (ErrorExpresion, ErrorFuncion) as error:
                errores[clave] = error_de_limite(clave, error)
        if errores:
            raise ErrorDatos(errores)
        tramo = Tramo(expresion, limites[INFERIOR], limites[SUPERIOR])
        try:
            Funcion((tramo,))
        except ErrorFuncion as error:
            clave = INFERIOR if self.superior.infinito else SUPERIOR
            raise ErrorDatos(
                {clave: M_("El límite inferior debe ser menor que el superior")}) from error
        return tramo

    def siguiente(self) -> "DatosTramo":
        """Datos iniciales del tramo que empieza donde acaba este."""
        if self.superior.infinito:
            return DatosTramo(self.tipo)
        return DatosTramo(
            self.tipo, inferior=replace(self.superior, incluido=not self.superior.incluido))


def error_de_limite(clave: str, error: Exception) -> str:
    """El error de un límite, con su nombre delante."""
    if clave == INFERIOR:
        return M_("Límite inferior: {error}", error=error)
    return M_("Límite superior: {error}", error=error)


def construir_funcion(tramos: Sequence[DatosTramo]) -> Funcion:
    """Función con todos los tramos. Lanza `ErrorDatos`."""
    try:
        return Funcion(tuple(t.construir() for t in tramos))
    except ErrorFuncion as error:
        raise ErrorDatos({GENERAL: str(error)}) from error


def texto_tramo(
    numero: int, tramo: Tramo, escritura: Escritura, idioma: Contenido = CASTELLANO
) -> str:
    """«Tramo 1: x al cuadrado, desde menos infinito, excluido, hasta 0, excluido».

    Con signos, «Tramo 1: f(x) = x², si x < 0».
    """
    if escritura is Escritura.SIGNOS:
        return idioma.t("Tramo {numero}: {formula}").format(
            numero=numero, formula=tramo_escrito(tramo, escritura, idioma))
    return idioma.t("Tramo {numero}: {formula}, desde {inferior}, hasta {superior}").format(
        numero=numero, formula=describir_expresion(tramo.expresion, idioma),
        inferior=_texto_limite(tramo.inferior, idioma),
        superior=_texto_limite(tramo.superior, idioma))


def _texto_limite(limite: Limite, idioma: Contenido) -> str:
    if limite.valor.is_infinite:
        valor = idioma.t(
            INFINITOS[Escritura.PALABRAS][SUPERIOR if limite.valor == oo else INFERIOR])
    else:
        valor = describir_expresion(limite.valor, idioma)
    frase = idioma.t("{valor}, incluido") if limite.incluido else idioma.t("{valor}, excluido")
    return frase.format(valor=valor)


@dataclass(frozen=True)
class DatosVentana:
    """Rango y paso de las marcas, como texto. Un paso vacío se calcula."""

    x_min: str
    x_max: str
    y_min: str
    y_max: str
    paso_x: str
    paso_y: str

    @classmethod
    def desde(cls, v: Ventana) -> "DatosVentana":
        """Textos de una ventana ya calculada."""
        return cls(*map(escribir_decimal, (v.x_min, v.x_max, v.y_min, v.y_max, v.paso_x, v.paso_y)))

    def construir(self, pagina: Pagina) -> Ventana:
        """Lanza `ErrorDatos` por campo, o `ErrorVentana` si el conjunto no es válido."""
        errores: Errores = {}
        numeros: dict[str, float | None] = {}
        for campo, nombre in NOMBRES_VENTANA.items():
            texto = getattr(self, campo)
            if campo.startswith("paso") and not texto.strip():
                numeros[campo] = None
                continue
            try:
                numeros[campo] = float(leer_numero(texto))
            except ErrorExpresion as error:
                errores[campo] = unir((nombre, error), ": ")
            except OverflowError:
                errores[campo] = M_("{campo}: el número es demasiado grande", campo=nombre)
        if errores:
            raise ErrorDatos(errores)
        return crear_ventana(pagina=pagina, **numeros)


def escribir_decimal(numero: float) -> str:
    """Con coma y sin exponente: «1e-5» se leería como una operación con el número e."""
    return format(Decimal(f"{numero:.10g}"), "f").replace(".", ",")


def texto_escala(
    escala: Escala, escritura: Escritura, idioma: Contenido = CASTELLANO
) -> str:
    """Rango, marcas y milímetros de cada eje en una línea, para la barra de estado."""
    def n(numero: float) -> str:
        if escritura is Escritura.SIGNOS:
            return escribir_aproximado(numero)
        return describir_decimal(numero, idioma)

    def rango(eje: str, desde: float, hasta: float) -> str:
        if escritura is Escritura.SIGNOS:
            return condicion_escrita(eje, n(desde), True, n(hasta), True)
        return idioma.t("{eje} de {desde} a {hasta}").format(
            eje=eje, desde=n(desde), hasta=n(hasta))

    v = escala.ventana
    ejes = (
        ("x", v.x_min, v.x_max, v.paso_x, escala.mm_por_unidad_x),
        ("y", v.y_min, v.y_max, v.paso_y, escala.mm_por_unidad_y),
    )
    marcas = idioma.t("{rango}, marcas cada {paso} ({mm} mm)")
    return idioma.t("Escala: {ejes}").format(ejes="; ".join(
        marcas.format(rango=rango(eje, desde, hasta), paso=n(paso), mm=n(round(paso * mm, 1)))
        for eje, desde, hasta, paso, mm in ejes))
