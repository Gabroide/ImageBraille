"""Pasos del asistente de gráficos estadísticos, sin wx."""

from dataclasses import replace
from enum import Enum
from itertools import combinations

from imabraille.i18n import N_, _
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.estadistica.datos import Datos
from imabraille.nucleo.estadistica.entrada import DatosEscritos, describir_datos
from imabraille.nucleo.estadistica.estado import (
    DatosGrafico, EstadoEstadistica, GraficoTerminado, terminar_grafico,
)
from imabraille.nucleo.estadistica.graficos import DE_UNA_SERIE
from imabraille.nucleo.funciones.definicion import ErrorDatos, Errores
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.pagina import Pagina


class Paso(Enum):
    """Pasos, con su título."""

    DATOS = N_("Datos")
    GRAFICO = N_("Tipo de gráfico y opciones")
    RESUMEN = N_("Resumen estadístico")


class RecorridoEstadistica:
    """Estado del asistente. Los datos se leen al salir del primer paso."""

    def __init__(
        self, pagina: Pagina, formulas: Escritura = Escritura.PALABRAS,
        tabla: Tabla = Tabla.ESPANOL,
    ) -> None:
        self.formulas = formulas
        self.paso = Paso.DATOS
        self.escritos = DatosEscritos()
        self.grafico = DatosGrafico()
        self.con_tabla = True
        self.tabla = tabla
        self.terminado: GraficoTerminado | None = None
        self._pagina = pagina
        self._datos: Datos | None = None

    def titulo(self) -> str:
        """«Paso 2 de 3. Tipo de gráfico y opciones»."""
        return _("Paso {n} de {total}. {paso}").format(
            n=list(Paso).index(self.paso) + 1, total=len(Paso), paso=_(self.paso.value))

    @property
    def empezado(self) -> bool:
        """Si se perdería algo al salir."""
        return bool(self.escritos.texto.strip())

    @property
    def puede_volver(self) -> bool:
        return self.paso is not Paso.DATOS

    @property
    def ultimo(self) -> bool:
        return self.paso is Paso.RESUMEN

    def volver(self) -> None:
        if self.puede_volver:
            self.paso = list(Paso)[list(Paso).index(self.paso) - 1]

    def avanzar(self) -> Errores:
        """Pasa al paso siguiente, salvo si hay errores, que se devuelven.

        Al salir de las opciones dibuja el gráfico, que queda en `terminado`.
        """
        try:
            if self.paso is Paso.DATOS:
                self._datos = self.escritos.leer()
                self.elegir(self.grafico)
                self.paso = Paso.GRAFICO
            elif self.paso is Paso.GRAFICO:
                self.terminado = self._dibujar()
                self.paso = Paso.RESUMEN
        except ErrorDatos as error:
            return error.errores
        return {}

    def _dibujar(self) -> GraficoTerminado:
        estado = EstadoEstadistica(
            self.escritos, self.grafico, self.con_tabla, self._pagina, self.tabla)
        if self.terminado is not None and self.terminado.estado == estado:
            return self.terminado
        return terminar_grafico(estado)

    def resumen_leido(self) -> str:
        """«12 datos, 2 series: Chicos, Chicas». Lanza `ErrorDatos` si no se pueden leer."""
        return describir_datos(self.escritos.leer())

    def series_posibles(self) -> list[tuple[int, ...]]:
        """Grupos de series que admite el tipo elegido. Vacía, si no hay nada que elegir."""
        cuantas = len(self._datos.series)
        if cuantas < 2:
            return []
        if self.grafico.tipo in DE_UNA_SERIE:
            return [(i,) for i in range(cuantas)]
        return [(), *(
            grupo for n in range(cuantas - 1, 0, -1) for grupo in combinations(range(cuantas), n))]

    def nombre_series(self, grupo: tuple[int, ...]) -> str:
        """«todas» o los nombres de las del grupo."""
        if not grupo:
            return _("todas")
        return ", ".join(
            self._datos.series[i].nombre or _("serie {n}").format(n=i + 1) for i in grupo)

    def elegir(self, grafico: DatosGrafico) -> None:
        """Guarda las opciones. Si el tipo no admite las series elegidas, propone otras."""
        self.grafico = grafico
        posibles = self.series_posibles() or [()]
        if grafico.series not in posibles:
            self.grafico = replace(grafico, series=posibles[0])
