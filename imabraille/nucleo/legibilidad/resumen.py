"""Resumen de la revisión de una o varias páginas, para los diálogos y el informe de lotes."""

from collections.abc import Iterable
from dataclasses import dataclass

from imabraille.i18n import MN_, M_, Mensaje, unir
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica

from .perfiles import Perfil
from .reglas import Severidad
from .revision import Revision, revisar


@dataclass(frozen=True)
class Legibilidad:
    """Puntuación del gráfico que peor se lee y hallazgos de todos."""

    puntuacion: int
    errores: int = 0
    avisos: int = 0
    sugerencias: int = 0

    @classmethod
    def de(cls, revision: Revision) -> "Legibilidad":
        """La de un solo gráfico."""
        return cls(revision.puntuacion, *map(revision.contar, Severidad))

    def texto(self) -> Mensaje:
        """«Legibilidad 72: 1 error, 3 avisos»."""
        partes = [
            mensaje for cuantos, mensaje in (
                (self.errores, MN_("{n} error", "{n} errores", self.errores)),
                (self.avisos, MN_("{n} aviso", "{n} avisos", self.avisos)),
                (self.sugerencias, MN_("{n} sugerencia", "{n} sugerencias", self.sugerencias)),
            ) if cuantos]
        return M_(
            "Legibilidad {puntuacion}: {hallazgos}", puntuacion=self.puntuacion,
            hallazgos=unir(partes, ", ") if partes else M_("sin hallazgos"))


def reunir(partes: Iterable[Legibilidad | None]) -> Legibilidad | None:
    """La peor puntuación y la suma de los hallazgos. None si no hay ningún gráfico."""
    graficos = [parte for parte in partes if parte is not None]
    if not graficos:
        return None
    return Legibilidad(
        min(g.puntuacion for g in graficos), sum(g.errores for g in graficos),
        sum(g.avisos for g in graficos), sum(g.sugerencias for g in graficos))


def resumir(paginas: Iterable[PaginaBraille], perfil: Perfil) -> Legibilidad | None:
    """Revisa los gráficos de las páginas. None si solo hay texto."""
    return reunir(
        Legibilidad.de(revisar(hoja, perfil)) for hoja in paginas
        if isinstance(hoja, PaginaGrafica))
