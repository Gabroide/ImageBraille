"""Lo que elige el usuario para repartir un gráfico en hojas. Se guarda en los proyectos."""

from dataclasses import dataclass

from imabraille.i18n import M_
from imabraille.nucleo.pagina import Pagina

from .division import Cuadricula, ErrorHojas, PaginaGrande

ESCALA_MIN, ESCALA_MAX = 100, 300  # en % del tamaño en una hoja


@dataclass(frozen=True)
class OpcionesMontaje:
    """Lo que se añade a las hojas. La esquina de orientación va siempre."""

    marcas: bool = True
    numeros: bool = True
    guia: bool = True


@dataclass(frozen=True)
class AjustesHojas:
    """Reparto por número de hojas o, si hay `escala_pct`, por tamaño.

    `ancho_mm` y `alto_mm` son lo que ocupa el dibujo ajustado a una sola hoja.
    """

    ancho_mm: float
    alto_mm: float
    escala_pct: int | None = None
    filas: int = 2
    columnas: int = 2
    solape_mm: float = 10.0
    opciones: OpcionesMontaje = OpcionesMontaje()

    def __post_init__(self) -> None:
        if not (self.ancho_mm >= 0 and self.alto_mm >= 0):
            raise ErrorHojas(M_("El tamaño del dibujo no es válido."))
        if self.escala_pct is not None and not ESCALA_MIN <= self.escala_pct <= ESCALA_MAX:
            raise ErrorHojas(M_(
                "La escala debe estar entre {minimo} y {maximo} %.",
                minimo=ESCALA_MIN, maximo=ESCALA_MAX))

    def pagina(self, hoja: Pagina) -> PaginaGrande:
        """La página con todo el dibujo. Lanza `ErrorHojas` si no se puede repartir así."""
        if self.escala_pct is None:
            return PaginaGrande.para_hojas(
                hoja, Cuadricula(self.filas, self.columnas), self.solape_mm)
        escala = self.escala_pct / 100
        return PaginaGrande.para_tamano(
            hoja, self.ancho_mm * escala, self.alto_mm * escala, self.solape_mm)


def pagina_del_dibujo(hoja: Pagina, hojas: AjustesHojas | None) -> Pagina:
    """La página en la que se dibuja: la hoja o, si se reparte en varias, la grande."""
    return hoja if hojas is None else hojas.pagina(hoja)


def tamano_util(pagina: Pagina) -> tuple[float, float]:
    """Ancho y alto de la malla, en mm."""
    return (
        (pagina.columnas - 1) * pagina.distancia_mm, (pagina.filas - 1) * pagina.distancia_mm)
