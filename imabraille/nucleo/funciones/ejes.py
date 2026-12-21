"""Ejes con marcas y flecha, para las gráficas y las figuras."""

from imabraille.i18n import M_
from imabraille.nucleo.malla import MallaPuntos

from .simbolos import Posicion, poner_eje
from .ventana import Escala, marcas

CADA_LARGA = 5
EJE_X, EJE_Y = M_("el eje x"), M_("el eje y")


def dibujar_ejes(malla: MallaPuntos, escala: Escala) -> dict[str, list[Posicion]]:
    """Dibuja los ejes, en el borde si el 0 no está en la ventana. Devuelve sus líneas."""
    v, x_eje, y_eje = escala.ventana, escala.x_del_eje_y, escala.y_del_eje_x

    def punto(x: float, y: float) -> Posicion:
        return escala.a_punto(x, y, malla)

    fila, columna = punto(x_eje, y_eje)
    en_x = [
        (punto(k * v.paso_x, y_eje)[1], k % CADA_LARGA == 0)
        for k in marcas(v.x_min, v.x_max, v.paso_x)
    ]
    en_y = [
        (punto(x_eje, k * v.paso_y)[0], k % CADA_LARGA == 0)
        for k in marcas(v.y_min, v.y_max, v.paso_y)
    ]
    izquierda, abajo = punto(v.x_min, y_eje)[1], punto(x_eje, v.y_min)[0]
    return {
        EJE_X: poner_eje(
            malla, True, fila, izquierda, malla.columnas - 1, [m for m in en_x if m[0] != columna]),
        EJE_Y: poner_eje(malla, False, columna, abajo, 0, [m for m in en_y if m[0] != fila]),
    }
