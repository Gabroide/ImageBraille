"""Decodificador de trabajos Index: recupera parámetros y páginas de los bytes.

Sirve para comprobar sin impresora lo que genera `index_v5`.
"""

from dataclasses import dataclass

import numpy as np

from imabraille.i18n import _
from imabraille.impresion.index_v5 import (
    BYTE_VACIO,
    ENTRAR_GRAFICO,
    ESC_D,
    FIN_DOCUMENTO,
    FIN_FILA,
    IMPACTOS_MAX,
    IMPACTOS_MIN,
    SALIR_GRAFICO,
    SALTO_PAGINA,
    TEXTO_TRANSPARENTE,
    codigo_distancia,
)
from imabraille.nucleo.braille.celdas import CeldaNoValida, desde_transparente
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica, PaginaTexto
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import DISTANCIAS_MM, Pagina

# Parámetros fijos que debe llevar ESC D, con su valor.
_FIJOS = {"TM": 0, "BI": 0, "FO": 0, "TD": 0, "PN": 0, "LS": 50, "BT": 0}
# Códigos DP que genera `modelos.json`; a doble cara, 2 (hojas), 3 (Z) y 4 (cuadernillo).
_DP_VALIDOS = (1, 2, 3, 4, 5, 8)
_DP_DOBLE = (2, 3, 4)
_ORDEN = ["TM", "BI", "FO", "MC", "MI", "DP", "TD", "GD", "PN", "CH", "LP", "LS", "BT"]


class TrabajoNoValido(ValueError):
    """Los bytes no son un trabajo Index como los que genera ImaBraille."""


@dataclass(frozen=True)
class TrabajoDecodificado:
    """Parámetros y páginas recuperados de un trabajo.

    Cada página es un array de puntos (gráfica) o una `PaginaTexto`.
    """

    copias: int
    impactos: int
    distancia_mm: float
    caracteres_por_linea: int
    lineas_por_pagina: int
    doble_cara: bool
    paginas: tuple[np.ndarray | PaginaTexto, ...]
    dp: int = 1  # modo de caras y encuadernación tal como llegó

    @property
    def puntos(self) -> np.ndarray:
        """Puntos de un trabajo de una sola página gráfica."""
        if len(self.paginas) != 1 or isinstance(self.paginas[0], PaginaTexto):
            raise TrabajoNoValido(_("El trabajo no es una única página gráfica."))
        return self.paginas[0]

    def a_malla(self, pagina: Pagina) -> MallaPuntos:
        """Malla de un trabajo de una sola página gráfica; falla si no cuadra."""
        self._comprobar_papel(pagina)
        return _a_malla(self.puntos, pagina)

    def a_paginas(self, pagina: Pagina) -> list[PaginaBraille]:
        """Todas las páginas del trabajo; falla si no cuadran con el papel."""
        self._comprobar_papel(pagina)
        return [
            hoja if isinstance(hoja, PaginaTexto) else PaginaGrafica(_a_malla(hoja, pagina))
            for hoja in self.paginas
        ]

    def _comprobar_papel(self, pagina: Pagina) -> None:
        if codigo_distancia(pagina.distancia_mm) != codigo_distancia(self.distancia_mm):
            raise TrabajoNoValido(
                _("El trabajo usa {trabajo:g} mm entre puntos y la página "
                  "{pagina:g} mm.").format(trabajo=self.distancia_mm, pagina=pagina.distancia_mm)
            )
        if (self.caracteres_por_linea, self.lineas_por_pagina) != (
            pagina.caracteres_por_linea,
            pagina.lineas_por_pagina,
        ):
            raise TrabajoNoValido(
                _("El trabajo tiene CH{ch} y "
                  "LP{lp}; la página pide "
                  "CH{ch_pagina} y LP{lp_pagina}.").format(
                    ch=self.caracteres_por_linea, lp=self.lineas_por_pagina,
                    ch_pagina=pagina.caracteres_por_linea, lp_pagina=pagina.lineas_por_pagina)
            )


def _a_malla(puntos: np.ndarray, pagina: Pagina) -> MallaPuntos:
    filas, columnas = puntos.shape
    if filas != pagina.filas or columnas > pagina.columnas:
        raise TrabajoNoValido(
            _("El trabajo ocupa {filas} filas y {columnas} columnas; la malla "
              "de la página tiene {filas_malla} filas y {columnas_malla} columnas.").format(
                filas=filas, columnas=columnas, filas_malla=pagina.filas, columnas_malla=pagina.columnas)
        )
    malla = MallaPuntos(pagina)
    for fila, columna in np.argwhere(puntos):
        malla.poner(int(fila), int(columna))
    return malla


def decodificar(datos: bytes) -> TrabajoDecodificado:
    """Lee un trabajo completo. Lanza TrabajoNoValido si algo no cuadra."""
    if not datos.startswith(ESC_D):
        raise TrabajoNoValido(_("El trabajo no empieza por ESC D (1B 44)."))
    fin_parametros = datos.find(b";")
    if fin_parametros < 0:
        raise TrabajoNoValido(_("Los parámetros de ESC D no terminan en «;»."))
    parametros = _leer_parametros(datos[len(ESC_D) : fin_parametros])
    resto = datos[fin_parametros + 1 :]
    if not resto.endswith(FIN_DOCUMENTO):
        raise TrabajoNoValido(_("El trabajo no termina en 1A (1B 06 1A si acaba en gráfico)."))
    return TrabajoDecodificado(
        copias=parametros.get("MC", 1),
        impactos=parametros["MI"],
        distancia_mm=DISTANCIAS_MM[parametros["GD"]],
        caracteres_por_linea=parametros["CH"],
        lineas_por_pagina=parametros["LP"],
        doble_cara=parametros["DP"] in _DP_DOBLE,
        paginas=tuple(_leer_paginas(resto, parametros["CH"], parametros["LP"])),
        dp=parametros["DP"],
    )


def _leer_paginas(datos: bytes, ancho: int, alto: int) -> list[np.ndarray | PaginaTexto]:
    """Recorre las páginas separadas por 0C hasta el 1A final."""
    paginas: list[np.ndarray | PaginaTexto] = []
    posicion = 0
    while True:
        if datos.startswith(ENTRAR_GRAFICO, posicion):
            posicion += len(ENTRAR_GRAFICO)
            fin = datos.find(SALIR_GRAFICO, posicion)
            if fin < 0:
                raise TrabajoNoValido(_("Falta la salida del modo gráfico (1B 06)."))
            paginas.append(_leer_puntos(datos[posicion:fin]))
            posicion = fin + len(SALIR_GRAFICO)
        else:
            hoja, posicion = _leer_texto(datos, posicion, ancho)
            if len(hoja.lineas) > alto:
                raise TrabajoNoValido(_("Una página tiene {n} líneas y LP es {maximo}.").format(
                    n=len(hoja.lineas), maximo=alto))
            paginas.append(hoja)
        if datos[posicion:] == FIN_DOCUMENTO:
            return paginas
        if not datos.startswith(SALTO_PAGINA, posicion):
            raise TrabajoNoValido(
                _("Bytes «{bytes}» inesperados: una página "
                  "empieza por 1B 07 (gráfico) o 1B 5C (texto) y termina en 0C o en el 1A final.").format(
                    bytes=datos[posicion:posicion + 2].hex(" ").upper())
            )
        posicion += len(SALTO_PAGINA)


def _leer_texto(datos: bytes, posicion: int, ancho: int) -> tuple[PaginaTexto, int]:
    """Lee líneas en modo transparente. Devuelve la página y dónde termina."""
    lineas: list[list[int]] = []
    while datos.startswith((TEXTO_TRANSPARENTE, FIN_FILA), posicion):
        linea: list[int] = []
        if datos.startswith(TEXTO_TRANSPARENTE, posicion):
            # La longitud puede valer 0C, 0D o 1A: hay que leer por posición.
            posicion += len(TEXTO_TRANSPARENTE)
            longitud = datos[posicion : posicion + 2]
            if longitud[1:] != b"\x00" or not 1 <= longitud[0] <= ancho:
                raise TrabajoNoValido(
                    _("Longitud de línea de texto no válida: {bytes}.").format(
                        bytes=longitud.hex(" ").upper())
                )
            posicion += 2
            try:
                linea = desde_transparente(datos[posicion : posicion + longitud[0]])
            except CeldaNoValida as error:
                raise TrabajoNoValido(str(error)) from None
            posicion += longitud[0]
        if not datos.startswith(FIN_FILA, posicion):
            raise TrabajoNoValido(_("Una línea de texto no termina en 0D 0A."))
        posicion += len(FIN_FILA)
        lineas.append(linea)
    return PaginaTexto.desde_lineas(lineas), posicion


def _leer_parametros(texto: bytes) -> dict[str, int]:
    """Valida los parámetros de ESC D y los devuelve como código → valor."""
    try:
        partes = texto.decode("ascii").split(",")
    except UnicodeDecodeError:
        raise TrabajoNoValido(_("Los parámetros de ESC D no son texto ASCII.")) from None
    parametros: dict[str, int] = {}
    for parte in partes:
        codigo, valor = parte[:2], parte[2:]
        if codigo not in _ORDEN or not valor.isdigit():
            raise TrabajoNoValido(_("Parámetro de ESC D desconocido: «{parametro}».").format(
                parametro=parte))
        if codigo in parametros:
            raise TrabajoNoValido(_("Parámetro de ESC D repetido: «{codigo}».").format(codigo=codigo))
        parametros[codigo] = int(valor)
    esperados = [c for c in _ORDEN if c != "MC" or "MC" in parametros]
    if list(parametros) != esperados:
        raise TrabajoNoValido(
            _("Los parámetros de ESC D no están completos o en el orden esperado: ")
            + ",".join(esperados)
            + "."
        )
    for codigo, valor in _FIJOS.items():
        if parametros[codigo] != valor:
            raise TrabajoNoValido(_("Se esperaba {codigo}{valor} y llegó {codigo}{recibido}.").format(
                valor=valor, codigo=codigo, recibido=parametros[codigo]))
    if parametros["DP"] not in _DP_VALIDOS:
        raise TrabajoNoValido(_(
            "DP{valor} no existe (1 y 2, hojas sueltas; 3 y 5, plegado en Z; "
            "4 y 8, cuadernillo).").format(valor=parametros["DP"]))
    if parametros.get("MC", 2) < 2:
        raise TrabajoNoValido(_("MC solo se envía con 2 copias o más."))
    if not IMPACTOS_MIN <= parametros["MI"] <= IMPACTOS_MAX:
        raise TrabajoNoValido(_("MI{valor} fuera de rango (1 a 3).").format(valor=parametros["MI"]))
    if parametros["GD"] >= len(DISTANCIAS_MM):
        raise TrabajoNoValido(_("GD{valor} no existe (0, 1 o 2).").format(valor=parametros["GD"]))
    return parametros


def _leer_puntos(cuerpo: bytes) -> np.ndarray:
    """Convierte las filas de celdas en un array booleano de puntos."""
    if cuerpo and not cuerpo.endswith(FIN_FILA):
        raise TrabajoNoValido(_("La última fila de celdas no termina en 0D 0A."))
    lineas = cuerpo.split(FIN_FILA)[:-1] if cuerpo else []
    ancho = max((len(linea) for linea in lineas), default=0)
    ancho += ancho % 2
    codigos = np.full((len(lineas), ancho), BYTE_VACIO, dtype=np.uint8)
    for numero, linea in enumerate(lineas):
        malos = [b for b in linea if not BYTE_VACIO <= b <= BYTE_VACIO + 15]
        if malos:
            raise TrabajoNoValido(
                _("Fila de celdas {n}: byte {byte:02X} fuera de 40–4F.").format(
                    n=numero + 1, byte=malos[0])
            )
        codigos[numero, : len(linea)] = np.frombuffer(linea, dtype=np.uint8)
    bits = (codigos - BYTE_VACIO)[:, None, :] >> np.arange(4, dtype=np.uint8)[None, :, None]
    return (bits & 1).astype(bool).reshape(len(lineas) * 4, ancho)
