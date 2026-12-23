"""Página braille: tamaño del papel, márgenes y distancia entre puntos.

Todas las cuentas se hacen en centésimas de milímetro (enteros) para evitar
errores de coma flotante, por ejemplo en 188,4 / 2,0.
"""

from dataclasses import dataclass, field

from imabraille.i18n import M_
from imabraille.impresion.modelos import MODELO_PREDETERMINADO, buscar_modelo

# Formatos de papel en vertical: (ancho, alto) en mm.
FORMATOS: dict[str, tuple[float, float]] = {"A4": (210.0, 297.0), "A3": (297.0, 420.0)}

# Distancias entre puntos gráficos que admite la impresora (GD0, GD1, GD2).
DISTANCIAS_MM: tuple[float, ...] = (2.0, 2.5, 1.6)

# Holgura, en centésimas, que se descuenta del área útil antes de calcular la malla.
HOLGURA_MALLA = 160


def _centesimas(mm: float) -> int:
    """Convierte milímetros a centésimas de milímetro enteras."""
    return round(mm * 100)


class PaginaNoValida(ValueError):
    """La página no la admite el modelo de impresora o sus medidas son imposibles."""


@dataclass(frozen=True)
class Pagina:
    """Página inmutable con medidas en milímetros.

    `modelo` es la clave del perfil de impresora; no se guarda en los archivos, porque es de
    la impresora y no del trabajo: al leerlos vale el predeterminado.
    """

    ancho_mm: float
    alto_mm: float
    distancia_mm: float = 2.0
    margen_izquierdo_mm: float = 10.0
    margen_derecho_mm: float = 10.0
    margen_superior_mm: float = 10.0
    margen_inferior_mm: float = 10.0
    modelo: str = field(default=MODELO_PREDETERMINADO, metadata={"guardar": False})

    def __post_init__(self) -> None:
        self._comprobar_papel()
        self._comprobar_distancia()
        margenes = (
            self.margen_izquierdo_mm,
            self.margen_derecho_mm,
            self.margen_superior_mm,
            self.margen_inferior_mm,
        )
        if any(m < 0 for m in margenes):
            raise PaginaNoValida(M_("Los márgenes no pueden ser negativos."))
        if self.columnas < 2 or self.filas < 4:
            raise PaginaNoValida(M_("Los márgenes no dejan sitio para ninguna celda."))

    def _comprobar_papel(self) -> None:
        """Lanza `PaginaNoValida` si el modelo de impresora no admite el papel."""
        try:
            problema = buscar_modelo(self.modelo).problema_papel(self.ancho_mm, self.alto_mm)
        except ValueError as error:
            raise PaginaNoValida(str(error)) from error
        if problema is not None:
            raise PaginaNoValida(problema)

    def _comprobar_distancia(self) -> None:
        """Lanza `PaginaNoValida` si la impresora no tiene esa distancia."""
        if _centesimas(self.distancia_mm) not in {_centesimas(d) for d in DISTANCIAS_MM}:
            raise PaginaNoValida(M_(
                "Distancia entre puntos de {distancia} mm no admitida; use 1,6, 2,0 o 2,5 mm.",
                distancia=self.distancia_mm))

    @classmethod
    def desde_formato(
        cls,
        formato: str,
        horizontal: bool = False,
        distancia_mm: float = 2.0,
        margen_mm: float = 10.0,
        modelo: str = MODELO_PREDETERMINADO,
    ) -> "Pagina":
        """Crea una página A4 o A3, vertical u horizontal, con márgenes iguales."""
        if formato not in FORMATOS:
            raise PaginaNoValida(M_("Formato desconocido: {formato}.", formato=formato))
        ancho, alto = FORMATOS[formato]
        if horizontal:
            ancho, alto = alto, ancho
        return cls(ancho, alto, distancia_mm, margen_mm, margen_mm, margen_mm, margen_mm, modelo)

    @property
    def ancho_util_mm(self) -> float:
        """Ancho descontados los márgenes izquierdo y derecho."""
        return self._ancho_util / 100

    @property
    def alto_util_mm(self) -> float:
        """Alto descontados los márgenes superior e inferior."""
        return self._alto_util / 100

    @property
    def columnas(self) -> int:
        """Columnas de puntos de la malla (múltiplo de 2)."""
        cuenta = (self._ancho_util - HOLGURA_MALLA) // _centesimas(self.distancia_mm)
        return max(cuenta, 0) // 2 * 2

    @property
    def filas(self) -> int:
        """Filas de puntos de la malla (múltiplo de 4)."""
        cuenta = (self._alto_util - HOLGURA_MALLA) // _centesimas(self.distancia_mm)
        return max(cuenta, 0) // 4 * 4

    @property
    def caracteres_por_linea(self) -> int:
        """Parámetro CH de ESC D: suelo((ancho útil + 3,5) / 6), sin pasar del máximo del modelo."""
        return min((self._ancho_util + 350) // 600, buscar_modelo(self.modelo).celdas_max)

    @property
    def lineas_por_pagina(self) -> int:
        """Parámetro LP de ESC D: suelo((alto útil + 5) / 10)."""
        return (self._alto_util + 500) // 1000

    @property
    def _ancho_util(self) -> int:
        return (
            _centesimas(self.ancho_mm)
            - _centesimas(self.margen_izquierdo_mm)
            - _centesimas(self.margen_derecho_mm)
        )

    @property
    def _alto_util(self) -> int:
        return (
            _centesimas(self.alto_mm)
            - _centesimas(self.margen_superior_mm)
            - _centesimas(self.margen_inferior_mm)
        )
