"""Abre una gráfica, una figura o un gráfico estadístico en su ventana."""

from pathlib import Path
from typing import TYPE_CHECKING

from imabraille.gui.estadistica.ventana_estadistica import abrir_grafico
from imabraille.gui.geometria.ventana_figura import abrir_figura
from imabraille.gui.graficas.apertura import abrir_grafica
from imabraille.nucleo.biblioteca.entrada import Entrada
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.geometria.estado import EstadoFigura
from imabraille.nucleo.proyecto import EstadoDibujo

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


def abrir_dibujo(
    principal: "Ventana", estado: EstadoDibujo, ruta: Path | None, entrada: Entrada | None = None
) -> None:
    """`ruta` es la del proyecto y `entrada`, la de la biblioteca, si viene de ahí."""
    if isinstance(estado, EstadoGrafica):
        abrir_grafica(principal, estado, ruta, entrada)
    elif isinstance(estado, EstadoFigura):
        abrir_figura(principal, estado, ruta, entrada)
    else:
        abrir_grafico(principal, estado, ruta, entrada)
