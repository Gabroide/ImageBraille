"""Recorte de las líneas de una figura con la parte del plano que se dibuja."""

import numpy as np

from imabraille.nucleo.funciones.muestreo import recortar
from imabraille.nucleo.funciones.ventana import Escala


class Recorte:
    """Rectángulo en mm de la malla, entre sus esquinas (x, y) menor y mayor."""

    def __init__(self, menor: np.ndarray, mayor: np.ndarray) -> None:
        self._menor, self._mayor = menor, mayor

    @classmethod
    def de_escala(cls, escala: Escala) -> "Recorte":
        """El de la ventana.

        Medio punto más ancho: al ajustar una figura, el origen se lleva a un punto de la malla.
        """
        v, holgura = escala.ventana, escala.pagina.distancia_mm / 2 + 1e-6
        esquinas = escala.a_mm(np.array([v.x_min, v.x_max]), np.array([v.y_max, v.y_min]))
        return cls(esquinas[0] - holgura, esquinas[1] + holgura)

    def dentro(self, mm: np.ndarray) -> bool:
        """Si todos los puntos (x, y) están en la ventana."""
        return bool(((mm >= self._menor) & (mm <= self._mayor)).all())

    def partes(self, mm: np.ndarray, cerrada: bool) -> list[tuple[np.ndarray, bool]]:
        """Trozos de la polilínea que quedan dentro, y si siguen siendo cerrados."""
        if self.dentro(mm):
            return [(mm, cerrada)]
        if cerrada:
            mm = np.vstack([mm, mm[:1]])
        en_y = recortar(mm[:, 0], mm[:, 1], self._menor[1], self._mayor[1])
        en_x = [
            parte for trozo in en_y
            for parte in recortar(trozo[:, 1], trozo[:, 0], self._menor[0], self._mayor[0])]
        return [(parte[:, ::-1], False) for parte in en_x]
