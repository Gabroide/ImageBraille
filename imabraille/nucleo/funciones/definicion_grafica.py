"""Funciones y regiones de una gráfica tal como las elige el usuario, con sus números como texto."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from sympy import sstr

from imabraille.i18n import CASTELLANO, M_, Contenido
from imabraille.nucleo.regiones.modelo import Trama

from .definicion import (
    GENERAL, INFERIOR, SUPERIOR, DatosTramo, ErrorDatos, Errores, construir_funcion,
    error_de_limite, escribir_decimal,
)
from .expresiones import leer_numero
from .formula import expresion_escrita
from .modelo import Curva, ErrorFuncion, Estilo, Grafica
from .numeros import Valor, mismo, valor_exacto
from .operaciones import ErrorExpresion
from .regiones import RegionFuncion, TipoRegion, describir_region
from .textos import Escritura

CON_LIMITES = (TipoRegion.BAJO, TipoRegion.ENTRE)  # en las demás son opcionales


@dataclass(frozen=True)
class DatosFuncion:
    """Tramos de una función y su estilo de línea. Su letra depende de su lugar en la gráfica.

    Si está `oculta`, no se dibuja en la versión del alumno de una ficha.
    """

    tramos: tuple[DatosTramo, ...]
    estilo: Estilo = Estilo.CONTINUA
    oculta: bool = False

    @property
    def a_trozos(self) -> bool:
        """Si tiene varios tramos o alguno con límites."""
        return len(self.tramos) > 1 or not all(
            t.inferior.infinito and t.superior.infinito for t in self.tramos)


@dataclass(frozen=True)
class DatosRegion:
    """Región con sus límites como texto. `funcion` y `otra` son posiciones, desde 0."""

    tipo: TipoRegion
    funcion: int
    trama: Trama
    otra: int | None = None
    inferior: str = ""
    superior: str = ""

    def construir(self, claves: Sequence[str]) -> RegionFuncion:
        """Región con las claves de sus funciones. Lanza `ErrorDatos` por campo."""
        usadas = [i for i in (self.funcion, self.otra) if i is not None]
        if not all(0 <= i < len(claves) for i in usadas):
            raise ErrorDatos({GENERAL: M_("La región usa una función que no está en la gráfica")})
        hacen_falta = self.tipo in CON_LIMITES or bool((self.inferior + self.superior).strip())
        errores: Errores = {}
        limites: dict[str, Valor | None] = {}
        for campo in (INFERIOR, SUPERIOR):
            try:
                limites[campo] = _leer_limite(getattr(self, campo)) if hacen_falta else None
            except ErrorExpresion as error:
                errores[campo] = error_de_limite(campo, error)
        if errores:
            raise ErrorDatos(errores)
        desde, hasta = limites[INFERIOR], limites[SUPERIOR]
        if desde and hasta and desde.aproximado >= hasta.aproximado:
            raise ErrorDatos({SUPERIOR: M_("El límite inferior debe ser menor que el superior")})
        otra = "" if self.otra is None else claves[self.otra]
        try:
            return RegionFuncion(
                self.tipo, claves[self.funcion], self.trama, otra, desde, hasta)
        except ErrorFuncion as error:
            raise ErrorDatos({GENERAL: str(error)}) from error


def _leer_limite(texto: str) -> Valor:
    try:
        return valor_exacto(leer_numero(texto))
    except ErrorExpresion:
        raise
    except (ValueError, OverflowError) as error:
        raise ErrorExpresion(M_("El número es demasiado grande")) from error


def construir_grafica(funciones: Sequence[DatosFuncion]) -> Grafica:
    """Gráfica con sus estilos: «f» si hay una función y, si no, a, b y c. Lanza `ErrorDatos`."""
    hechas = [construir_funcion(f.tramos) for f in funciones]
    try:
        return Grafica(tuple(
            replace(curva, estilo=datos.estilo)
            for curva, datos in zip(Grafica.de(*hechas).curvas, funciones)
        ))
    except ErrorFuncion as error:
        raise ErrorDatos({GENERAL: str(error)}) from error


def construir_regiones(
    regiones: Sequence[DatosRegion], grafica: Grafica
) -> tuple[RegionFuncion, ...]:
    """Lanza `ErrorDatos` si alguna no es válida en la gráfica."""
    claves = [c.clave for c in grafica.curvas]
    return tuple(r.construir(claves) for r in regiones)


def texto_funcion(
    curva: Curva, escritura: Escritura, idioma: Contenido = CASTELLANO
) -> str:
    """«Función b: x al cuadrado, discontinua»."""
    tramos = curva.funcion.tramos
    formula = "; ".join(expresion_escrita(t.expresion, escritura, idioma) for t in tramos)
    entera = tramos[0].inferior.valor.is_infinite and tramos[-1].superior.valor.is_infinite
    if len(tramos) > 1 or not entera:
        formula = idioma.t("a trozos, {formula}").format(formula=formula)
    return idioma.t("Función {clave}: {formula}, {estilo}").format(
        clave=curva.clave, formula=formula, estilo=idioma.t(curva.estilo.value))


def texto_region(
    numero: int, region: RegionFuncion, idioma: Contenido = CASTELLANO
) -> str:
    """«Región 1: entre las curvas a y b, de x igual a 0 a x igual a 2, rayado horizontal»."""
    return idioma.t("Región {numero}: {region}, {trama}").format(
        numero=numero, region=describir_region(region, idioma), trama=idioma.t(region.trama.value))


def texto_numero(valor: Valor) -> str:
    """Número finito como lo escribiría el usuario: exacto, «raiz(2)», o con decimales."""
    if valor.exacto is not None:
        exacto = sstr(valor.exacto).replace("**", "^")
        exacto = exacto.replace("sqrt(", "raiz(").replace("log(", "ln(")
        try:
            if mismo(valor_exacto(leer_numero(exacto)), valor):
                return exacto
        except ErrorExpresion:  # por ejemplo, un arco tangente
            pass
    return escribir_decimal(valor.aproximado)
