"""Pasos del asistente de gráficas con un archivo de GeoGebra ya leído, sin wx."""

from imabraille.gui.geometria.recorrido_figura import RecorridoFigura
from imabraille.gui.graficas.recorrido import Paso, Recorrido
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.importacion.geogebra import ImportacionGeogebra
from imabraille.nucleo.pagina import Pagina


class RecorridoImportado(Recorrido):
    """Empieza en la lista de funciones. Si hay geometría, tiene un paso para quitar elementos."""

    def __init__(
        self, importacion: ImportacionGeogebra, pagina: Pagina, formulas: Escritura
    ) -> None:
        self.geometria = RecorridoFigura(pagina, formulas, importacion=importacion)
        super().__init__(formulas)
        self._con_geometria = bool(importacion.elementos)
        self.funciones = list(importacion.funciones)
        self.editar_funcion(0)
        self.paso = Paso.FUNCIONES

    def elementos(self) -> tuple[DatosElemento, ...]:
        """Los que quedan."""
        return tuple(self.geometria.elementos)

    @property
    def formulas(self) -> Escritura:
        """Cómo se ven las fórmulas, también en la lista de geometría."""
        return self.geometria.formulas

    @formulas.setter
    def formulas(self, formulas: Escritura) -> None:
        self.geometria.formulas = formulas

    def _sobran(self) -> set[Paso]:
        return super()._sobran() - ({Paso.GEOMETRIA} if self._con_geometria else set())

    def _avanzar(self) -> None:
        if self.paso is Paso.GEOMETRIA:
            self.paso = Paso.VENTANA
        elif self.paso is Paso.REGIONES and self._con_geometria:
            self.paso = Paso.GEOMETRIA
        else:
            super()._avanzar()

    def volver(self) -> None:
        if self.paso is Paso.GEOMETRIA:
            self.paso = Paso.REGIONES
        elif self.paso is Paso.VENTANA and self._con_geometria:
            self.paso = Paso.GEOMETRIA
        else:
            super().volver()
