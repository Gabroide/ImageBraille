"""Búsqueda en la biblioteca mientras se escribe, en un hilo y sin usar wx."""

from collections.abc import Callable
from dataclasses import dataclass

from imabraille.gui.tarea import ESPERA_S, Tarea
from imabraille.i18n import M_, Mensaje, unir
from imabraille.nucleo.biblioteca.almacen import Almacen
from imabraille.nucleo.biblioteca.busqueda import Filtros, Orden, buscar, valores
from imabraille.nucleo.biblioteca.entrada import Entrada, ErrorBiblioteca, TipoEntrada
from imabraille.nucleo.biblioteca.filas import contar_resultados
from imabraille.nucleo.biblioteca.indice import Indice


@dataclass(frozen=True)
class Resultado:
    """Entradas encontradas, lo que se puede elegir en cada filtro y lo que hay que anunciar."""

    entradas: tuple[Entrada, ...]
    valores: dict[str, tuple[str, ...]]
    aviso: Mensaje


class Buscador:
    """Busca cuando pasan `espera` segundos sin más cambios; solo llega el último resultado.

    La carpeta se lee la primera vez y cuando se pide. Si falla, se busca en la última lista leída.
    Con `solo_proyectos` no salen las fichas.
    """

    def __init__(
        self, almacen: Almacen, al_terminar: Callable[[Resultado], None],
        al_fallar: Callable[[Exception], None], llamar_en_gui: Callable[..., None],
        solo_proyectos: bool = False, espera: float = ESPERA_S,
    ) -> None:
        self._almacen, self._indice = almacen, Indice(almacen)
        self._solo_proyectos = solo_proyectos
        self._leer_carpeta = self._vaciar = True
        self._danadas = 0
        self._problema: ErrorBiblioteca | None = None
        self._tarea = Tarea(
            self._buscar, lambda: None, al_terminar, al_fallar, llamar_en_gui, espera)

    def pedir(
        self, texto: str, filtros: Filtros, orden: Orden, leer_carpeta: bool = False
    ) -> None:
        """Pide una búsqueda; la anterior, si no ha terminado, se descarta."""
        # Se recuerda aparte: otra petición puede anular esta antes de que lea la carpeta.
        self._leer_carpeta |= leer_carpeta
        self._tarea.pedir(texto, filtros, orden)

    def cancelar(self) -> None:
        """Descarta lo pendiente."""
        self._tarea.cancelar()

    def _actualizar(self) -> None:
        self._leer_carpeta = False
        try:
            self._danadas = len(self._indice.actualizar().danadas)
            if self._vaciar:
                self._almacen.vaciar_papelera()
            self._vaciar, self._problema = False, None
        except ErrorBiblioteca as error:
            self._problema = error

    def _buscar(self, texto: str, filtros: Filtros, orden: Orden) -> Resultado:
        if self._leer_carpeta:
            self._actualizar()
        todas = self._las_que_valen(self._indice.ultimas())
        entradas = self._las_que_valen(buscar(self._indice, texto, filtros, orden))
        aviso = contar_resultados(len(entradas), len(todas), self._danadas)
        if self._problema is not None:
            aviso = unir((aviso, M_(
                "Se ha buscado en la última lista leída, que puede no estar al día. {causa}",
                causa=self._problema)))
        return Resultado(entradas, valores(todas), aviso)

    def _las_que_valen(self, entradas: list[Entrada]) -> tuple[Entrada, ...]:
        return tuple(
            e for e in entradas if not self._solo_proyectos or e.tipo is TipoEntrada.PROYECTO)
