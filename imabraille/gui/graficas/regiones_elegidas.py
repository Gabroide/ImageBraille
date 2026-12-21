"""Lista de regiones del asistente y la que se está escribiendo, sin wx."""

from collections.abc import Sequence
from dataclasses import replace

from imabraille.i18n import interfaz
from imabraille.nucleo.funciones.cortes import CortesPar
from imabraille.nucleo.funciones.definicion_grafica import DatosRegion, texto_numero, texto_region
from imabraille.nucleo.funciones.regiones import TipoRegion, region_entre_cortes
from imabraille.nucleo.regiones.modelo import Trama
from imabraille.nucleo.regiones.tramas import ORDEN_AUTOMATICO


class RegionesElegidas:
    """`elegida` es el lugar en `lista` de la región `actual`, o None si es nueva."""

    def __init__(self) -> None:
        self.lista: list[DatosRegion] = []
        self.elegida: int | None = None
        self.actual = DatosRegion(TipoRegion.BAJO, 0, ORDEN_AUTOMATICO[0])
        self._claves: list[str] = []
        self._cortes: Sequence[CortesPar] = ()

    def poner_funciones(self, claves: list[str], cortes: Sequence[CortesPar]) -> None:
        """Claves de las funciones de la gráfica y sus cortes, para proponer los límites."""
        self._claves, self._cortes = claves, cortes

    def textos(self) -> list[str]:
        """Una línea por región, en el orden de la lista."""
        return [
            texto_region(n, r.construir(self._claves), interfaz())
            for n, r in enumerate(self.lista, 1)]

    def nueva(self) -> None:
        """Entre dos funciones, si las hay, con una trama que aún no se use."""
        usadas = {r.trama for r in self.lista}
        libre = next((t for t in ORDEN_AUTOMATICO if t not in usadas), ORDEN_AUTOMATICO[0])
        self.elegida = None
        self.actual = DatosRegion(TipoRegion.BAJO, 0, libre)
        if len(self._claves) > 1:
            self.cambiar(tipo=TipoRegion.ENTRE)

    def editar(self, indice: int) -> None:
        self.actual, self.elegida = self.lista[indice], indice

    def cambiar(self, **campos: TipoRegion | Trama | int | str | None) -> None:
        """Cambia la región actual, siempre con dos funciones distintas si va entre dos.

        Los límites propuestos, si no se han tocado, se ponen al día con las funciones.
        """
        antes = self.actual
        nueva = replace(antes, **campos)
        if nueva.tipo is not TipoRegion.ENTRE:
            nueva = replace(nueva, otra=None)
        elif nueva.otra in (None, nueva.funcion):
            nueva = replace(nueva, otra=next(
                i for i in range(len(self._claves)) if i != nueva.funcion))
        escritos = {"inferior", "superior"} & campos.keys()
        if not escritos and (antes.inferior, antes.superior) in (("", ""), self._limites(antes)):
            inferior, superior = self._limites(nueva)
            nueva = replace(nueva, inferior=inferior, superior=superior)
        self.actual = nueva

    def _limites(self, region: DatosRegion) -> tuple[str, str]:
        """Los dos primeros cortes de sus funciones, o vacíos si no los hay."""
        if region.otra is None:
            return "", ""
        claves = {self._claves[region.funcion], self._claves[region.otra]}
        for par in self._cortes:
            if set(par.claves) == claves and len(par.puntos) > 1:
                hallada = region_entre_cortes(par, 0, region.trama)
                return texto_numero(hallada.desde), texto_numero(hallada.hasta)
        return "", ""

    def comprobar(self) -> None:
        """Lanza `ErrorDatos` si la región actual no es válida."""
        self.actual.construir(self._claves)

    def guardar(self) -> None:
        """Pone la región actual en la lista. Lanza `ErrorDatos`."""
        self.comprobar()
        if self.elegida is None:
            self.elegida = len(self.lista)
            self.lista.append(self.actual)
        else:
            self.lista[self.elegida] = self.actual

    def eliminar(self, indice: int) -> None:
        """Quita la región y elige la que ocupa su lugar."""
        del self.lista[indice]
        self.elegida = min(indice, len(self.lista) - 1) if self.lista else None

    def quitar_funcion(self, indice: int) -> int:
        """Quita las regiones de una función eliminada y devuelve cuántas eran."""
        def lugar(i: int | None) -> int | None:
            return i if i is None or i < indice else i - 1

        quedan = [r for r in self.lista if indice not in (r.funcion, r.otra)]
        quitadas = len(self.lista) - len(quedan)
        self.lista = [replace(r, funcion=lugar(r.funcion), otra=lugar(r.otra)) for r in quedan]
        self.elegida = 0 if self.lista else None
        return quitadas
