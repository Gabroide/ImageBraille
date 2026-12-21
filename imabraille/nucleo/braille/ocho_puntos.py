"""Malla en bloques de braille Unicode de 8 puntos, para leerla en una línea braille.

Cada carácter representa 2 columnas × 4 filas. Un bloque tiene el ancho de la línea
braille. El texto lleva todas las líneas de la malla y el ancho de un solo bloque; en
vertical, un bloque es un grupo de líneas de ese texto.
"""

from dataclasses import dataclass

from imabraille.i18n import CASTELLANO, Contenido
from imabraille.nucleo.malla import MallaPuntos

FILAS_CELDA, COLUMNAS_CELDA = 4, 2
CELDAS_MIN, CELDAS_MAX, CELDAS_PREDETERMINADAS = 8, 100, 40
LINEAS_BLOQUE = 10

Punto = tuple[int, int]


@dataclass(frozen=True)
class Bloques:
    """Reparto de una malla en bloques de `ancho` celdas. Todo se cuenta desde 0."""

    filas: int
    columnas: int
    ancho: int

    @property
    def lineas(self) -> int:
        """Líneas de texto de la malla entera."""
        return -(-self.filas // FILAS_CELDA)

    @property
    def celdas(self) -> int:
        """Celdas a lo ancho de la malla entera."""
        return -(-self.columnas // COLUMNAS_CELDA)

    @property
    def horizontales(self) -> int:
        return -(-self.celdas // self.ancho)

    @property
    def verticales(self) -> int:
        return -(-self.lineas // LINEAS_BLOQUE)

    def bloque(self, punto: Punto) -> tuple[int, int]:
        """Bloque (vertical, horizontal) en el que está el punto."""
        fila, columna = punto
        return fila // FILAS_CELDA // LINEAS_BLOQUE, columna // COLUMNAS_CELDA // self.ancho

    def posicion(self, punto: Punto) -> tuple[int, int]:
        """Línea y carácter del punto en el texto de su bloque horizontal."""
        fila, columna = punto
        return fila // FILAS_CELDA, columna // COLUMNAS_CELDA % self.ancho

    def punto(self, horizontal: int, linea: int, caracter: int) -> Punto:
        """Primer punto de la celda de esa posición del texto.

        El cursor puede estar detrás del último carácter de la línea: cuenta como el último.
        """
        ultima = min(self.ancho, self.celdas - horizontal * self.ancho) - 1
        celda = horizontal * self.ancho + min(caracter, ultima)
        return linea * FILAS_CELDA, celda * COLUMNAS_CELDA

    def desplazar(self, punto: Punto, vertical: int, horizontal: int) -> Punto | None:
        """Punto al que se llega al cambiar de bloque, o None si no hay más.

        En vertical se conserva la columna; en horizontal, la línea, desde su principio.
        """
        v, h = self.bloque(punto)
        if not (0 <= v + vertical < self.verticales and 0 <= h + horizontal < self.horizontales):
            return None
        linea, caracter = self.posicion(punto)
        linea = min(linea + vertical * LINEAS_BLOQUE, self.lineas - 1)
        return self.punto(h + horizontal, linea, 0 if horizontal else caracter)

    def descripcion(self, punto: Punto, idioma: Contenido = CASTELLANO) -> str:
        """«Filas 1 a 40 de 136, columnas 1 a 80 de 94», las del bloque del punto."""
        v, h = self.bloque(punto)
        alto, ancho = LINEAS_BLOQUE * FILAS_CELDA, self.ancho * COLUMNAS_CELDA
        return idioma.t(
            "Filas {fila} a {ultima_fila} de {filas}, "
            "columnas {columna} a {ultima_columna} de {columnas}").format(
            fila=v * alto + 1, ultima_fila=min((v + 1) * alto, self.filas), filas=self.filas,
            columna=h * ancho + 1, ultima_columna=min((h + 1) * ancho, self.columnas),
            columnas=self.columnas)


def bloques_de(malla: MallaPuntos, ancho: int) -> Bloques:
    """Reparto de esta malla para una línea braille de `ancho` celdas."""
    return Bloques(malla.filas, malla.columnas, ancho)


def texto_de_bloque(malla: MallaPuntos, ancho: int, horizontal: int) -> str:
    """Texto de un bloque horizontal: una línea por cada 4 filas de la malla."""
    inicio = horizontal * ancho
    return "\n".join(
        linea[inicio:inicio + ancho] for linea in malla.a_texto_braille().split("\n"))
