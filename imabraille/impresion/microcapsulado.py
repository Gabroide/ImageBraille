"""PDF para papel microcapsulado, que se hincha con calor donde hay tinta negra.

El gráfico se dibuja con vectores, a tamaño real y en negro puro. El blanco solo tapa. Las páginas
de texto salen con puntos braille en el mismo papel.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from reportlab.lib.units import mm as PUNTOS_POR_MM
from reportlab.pdfgen.canvas import Canvas

from imabraille.i18n import M_, Mensaje, unir
from imabraille.impresion.tinta_pdf import texto_para_helvetica
from imabraille.nucleo.ajustes_microcapsulado import AjustesMicrocapsulado, ModoRotulos
from imabraille.nucleo.braille.imagen_texto import (
    COLUMNAS_CELDA, FILAS_CELDA, PASO_HORIZONTAL, PASO_VERTICAL,
)
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.claves_graficas import DISTANCIA_LETRAS_MM
from imabraille.nucleo.documento_braille import (
    PaginaBraille, PaginaGrafica, PaginaTexto, comprobar_documento,
)
from imabraille.nucleo.microcapsulado import (
    DIAMETRO_BRAILLE_MM, DIAMETRO_TRAMA_MM, RADIO_BLANCO_MM, RADIO_SIMBOLO_MM,
    GraficoMicrocapsulado, HojaMixta, Mm, PaginaMixta, Segmento, componer, grafica_de,
    paginas_finales,
)
from imabraille.nucleo.pagina import FORMATOS, Pagina
from imabraille.nucleo.serializacion import escribir_seguro
from imabraille.nucleo.vectorial import SimboloVectorial, TipoSimbolo, TipoTrazo

GROSOR_RAYA_MM = 0.7
GROSOR_SIMBOLO_MM = 1.0
# Trazo y hueco de cada patrón, en mm.
PATRONES_MM: dict[TipoTrazo, tuple[float, ...]] = {
    TipoTrazo.CONTINUA: (), TipoTrazo.DISCONTINUA: (4, 2), TipoTrazo.PUNTEADA: (1, 1),
    TipoTrazo.ASINTOTA: (1, 3)}
_NEGRO, _BLANCO, _GRIS_TINTA = 0, 1, 0.85
_LETRA, _LETRA_MM = "Helvetica", 7 / PUNTOS_POR_MM
# De la primera fila de puntos de una celda a la base del texto en tinta, debajo de ella.
_BASE_TINTA_MM = 8.2
_EXTREMO_RECTO, _EXTREMO_REDONDO = 0, 1


class PapelNoValido(ValueError):
    """El dibujo no cabe a tamaño real en el papel elegido."""


@dataclass(frozen=True)
class OpcionesMicrocapsulado:
    """`pagina` es la del dibujo; `papel`, A4 o A3, el del PDF: sin él, el menor en el que cabe."""

    pagina: Pagina
    papel: str | None = None
    tabla: Tabla = Tabla.ESPANOL
    ajustes: AjustesMicrocapsulado = AjustesMicrocapsulado()


def papel_para(pagina: Pagina) -> str:
    """El menor papel en el que cabe la página, o el mayor si no cabe en ninguno."""
    for papel in FORMATOS:
        if _cabe(pagina, papel):
            return papel
    return list(FORMATOS)[-1]


def exportar_microcapsulado(
    origen: Sequence[PaginaBraille | PaginaMixta], opciones: OpcionesMicrocapsulado, ruta: Path
) -> tuple[Mensaje, ...]:
    """Guarda el PDF y devuelve los avisos. Lanza como `generar_microcapsulado`, u `OSError`."""
    datos, avisos = generar_microcapsulado(origen, opciones)
    escribir_seguro(ruta, datos)
    return avisos


def generar_microcapsulado(
    origen: Sequence[PaginaBraille | PaginaMixta], opciones: OpcionesMicrocapsulado
) -> tuple[bytes, tuple[Mensaje, ...]]:
    """Contenido del PDF, con una página por cada una de `origen`, y avisos.

    La leyenda pierde los rótulos que se escriben enteros dentro del gráfico. Lanza
    `PapelNoValido`, `DocumentoNoValido` o `ErrorTraduccion`.
    """
    pagina, ajustes = opciones.pagina, opciones.ajustes
    papel = opciones.papel or papel_para(pagina)
    if not _cabe(pagina, papel):
        raise PapelNoValido(M_(
            "El dibujo está hecho para una hoja de {ancho:g} × {alto:g} mm y no cabe a tamaño real "
            "en {papel}. Elija un papel mayor.",
            ancho=pagina.ancho_mm, alto=pagina.alto_mm, papel=papel))
    comprobar_documento(
        [hoja.texto if isinstance(hoja, PaginaMixta) else hoja for hoja in origen], pagina)
    completos = ajustes.rotulos is ModoRotulos.DENTRO
    graficos = {
        n: componer(grafica, opciones.tabla, ajustes.grosor_mm, completos)
        for n, grafica in enumerate(map(grafica_de, origen)) if grafica is not None}
    salida = BytesIO()
    lienzo = Canvas(salida)
    lienzo.setTitle("Papel microcapsulado")
    lienzo.setViewerPreference("PrintScaling", "None")
    for hoja in paginas_finales(origen, graficos, pagina, completos):
        dibujo = _Hoja(lienzo, pagina, papel, ajustes)
        if isinstance(hoja, PaginaTexto):
            dibujo.texto(hoja)
        elif isinstance(hoja, HojaMixta):
            dibujo.texto(hoja.texto)
            dibujo.grafico(hoja.grafico, hoja.desde_mm)
        else:
            dibujo.grafico(hoja)
        lienzo.showPage()
    lienzo.save()
    return salida.getvalue(), tuple(_avisos(origen, graficos, opciones))


def _medidas(pagina: Pagina, papel: str) -> tuple[float, float]:
    """Ancho y alto del papel, con la orientación de la página."""
    ancho, alto = FORMATOS[papel]
    return (alto, ancho) if pagina.ancho_mm > pagina.alto_mm else (ancho, alto)


def _cabe(pagina: Pagina, papel: str) -> bool:
    ancho, alto = _medidas(pagina, papel)
    return pagina.ancho_mm <= ancho and pagina.alto_mm <= alto


def _avisos(
    origen: Sequence[PaginaBraille | PaginaMixta], graficos: dict[int, GraficoMicrocapsulado],
    opciones: OpcionesMicrocapsulado,
) -> Iterable[Mensaje]:
    faltan = dict.fromkeys(clave for g in graficos.values() for clave in g.sin_sitio)
    if faltan:
        yield M_("No caben en el gráfico las claves {claves}.", claves=unir(faltan, ", "))
    resumidos = sorted(set().union(*(g.resumidos for g in graficos.values())) - set(faltan))
    if resumidos:
        yield M_(
            "No caben enteros los rótulos {claves}: llevan su clave y están en la leyenda.",
            claves=unir(resumidos, ", "))
    calculadas = any(g.textos and not grafica_de(origen[n]).rotulos for n, g in graficos.items())
    if calculadas and opciones.pagina.distancia_mm != DISTANCIA_LETRAS_MM:
        yield M_(
            "En este papel cada clave lleva sus letras, aunque las páginas de texto hablen de "
            "rombos.")
    if opciones.ajustes.tinta:
        yield M_("El texto en tinta, aunque es gris muy claro, puede hincharse algo.")


class _Hoja:
    """Dibuja una página. Las posiciones son mm desde el primer punto, con y hacia abajo."""

    def __init__(
        self, lienzo: Canvas, pagina: Pagina, papel: str, ajustes: AjustesMicrocapsulado
    ) -> None:
        self._lienzo, self._ajustes = lienzo, ajustes
        self._ancho, self._alto = _medidas(pagina, papel)
        self._x0 = (self._ancho - pagina.ancho_mm) / 2 + pagina.margen_izquierdo_mm
        self._y0 = (self._alto - pagina.alto_mm) / 2 + pagina.margen_superior_mm
        lienzo.setPageSize((self._ancho * PUNTOS_POR_MM, self._alto * PUNTOS_POR_MM))
        lienzo.scale(PUNTOS_POR_MM, PUNTOS_POR_MM)
        lienzo.setLineJoin(1)

    def texto(self, hoja: PaginaTexto) -> None:
        """Páginas de texto braille."""
        textos = hoja.tinta or ("",) * len(hoja.lineas)
        for fila, (linea, tinta) in enumerate(zip(hoja.lineas, textos, strict=True)):
            lugar = (0.0, fila * PASO_VERTICAL / 100)
            self._tinta(tinta, lugar)
            self._celdas(linea, lugar)

    def grafico(self, grafico: GraficoMicrocapsulado, desde_mm: float = 0.0) -> None:
        """A `desde_mm` del principio de la página. Cada parte tapa o cruza las anteriores."""
        self._y0 += desde_mm
        lienzo, vectorial = self._lienzo, grafico.vectorial
        for texto in grafico.textos:
            self._tinta(texto.tinta, texto.mm)
        lienzo.saveState()
        if vectorial.limites is not None:
            self._recortar(vectorial.limites)
        for trazo in vectorial.trazos:
            grosor = trazo.grosor_mm or self._ajustes.grosor_mm
            self._linea(trazo.mm.tolist(), grosor, PATRONES_MM[trazo.tipo], trazo.cerrado)
        for simbolo in vectorial.simbolos:
            self._simbolo(simbolo)
        for raya in grafico.rayas:
            self._linea(raya, GROSOR_RAYA_MM)
        for lugar in (*grafico.puntos_trama, *vectorial.sueltos):
            self._circulo(lugar, DIAMETRO_TRAMA_MM / 2)
        for segmento in grafico.tapados:
            self._tapar(segmento, grafico.ancho_tapado)
        lienzo.restoreState()
        for texto in grafico.textos:
            if texto.guia is not None:
                self._linea(texto.guia, GROSOR_RAYA_MM, PATRONES_MM[TipoTrazo.PUNTEADA])
            self._celdas(texto.mascaras, texto.mm)
        for lugar in grafico.anadidos:
            self._circulo(lugar, DIAMETRO_BRAILLE_MM / 2)

    def _en_hoja(self, lugar: Mm) -> Mm:
        return self._x0 + lugar[0], self._alto - self._y0 - lugar[1]

    def _recortar(self, limites: tuple[float, float, float, float]) -> None:
        """Solo se dibuja dentro, con sitio para el grosor de lo que está en el borde."""
        borde = self._ajustes.grosor_mm / 2
        x0, y0 = self._en_hoja((limites[0] - borde, limites[3] + borde))
        x1, y1 = self._en_hoja((limites[2] + borde, limites[1] - borde))
        camino = self._lienzo.beginPath()
        camino.rect(x0, y0, x1 - x0, y1 - y0)
        self._lienzo.clipPath(camino, stroke=0, fill=0)

    def _linea(
        self, lugares: Sequence[Mm], grosor: float, patron: tuple[float, ...] = (),
        cerrada: bool = False, gris: float = _NEGRO,
    ) -> None:
        # Con patrón, los extremos redondos taparían los huecos.
        self._lienzo.setLineCap(_EXTREMO_RECTO if patron else _EXTREMO_REDONDO)
        self._lienzo.setDash(patron)
        self._lienzo.setLineWidth(grosor)
        self._lienzo.setStrokeGray(gris)
        camino = self._lienzo.beginPath()
        camino.moveTo(*self._en_hoja(lugares[0]))
        for lugar in lugares[1:]:
            camino.lineTo(*self._en_hoja(lugar))
        if cerrada:
            camino.close()
        self._lienzo.drawPath(camino, stroke=1, fill=0)

    def _circulo(self, lugar: Mm, radio: float, gris: float = _NEGRO) -> None:
        self._lienzo.setFillGray(gris)
        self._lienzo.circle(*self._en_hoja(lugar), radio, stroke=0, fill=1)

    def _tapar(self, segmento: Segmento, ancho: float) -> None:
        inicio, fin = segmento
        if inicio == fin:
            self._circulo(inicio, ancho / 2, _BLANCO)
        else:
            self._linea(segmento, ancho, gris=_BLANCO)

    def _simbolo(self, simbolo: SimboloVectorial) -> None:
        (x, y), radio = simbolo.mm, RADIO_SIMBOLO_MM[simbolo.tipo]
        self._circulo(simbolo.mm, RADIO_BLANCO_MM[simbolo.tipo], _BLANCO)
        if simbolo.tipo is TipoSimbolo.NOTABLE:
            brazo = radio - GROSOR_SIMBOLO_MM / 2  # el extremo redondo llega al borde
            self._linea([(x - brazo, y - brazo), (x + brazo, y + brazo)], GROSOR_SIMBOLO_MM)
            self._linea([(x - brazo, y + brazo), (x + brazo, y - brazo)], GROSOR_SIMBOLO_MM)
            return
        self._circulo(simbolo.mm, radio)
        if simbolo.tipo is TipoSimbolo.EXCLUIDO:
            self._circulo(simbolo.mm, radio - GROSOR_SIMBOLO_MM, _BLANCO)

    def _celdas(self, mascaras: Sequence[int], lugar: Mm) -> None:
        """Celdas de 6 puntos desde el primer punto de la primera."""
        for celda, mascara in enumerate(mascaras):
            for punto in range(6):
                if mascara >> punto & 1:
                    columna, fila = divmod(punto, len(FILAS_CELDA))
                    self._circulo((
                        lugar[0] + (celda * PASO_HORIZONTAL + COLUMNAS_CELDA[columna]) / 100,
                        lugar[1] + FILAS_CELDA[fila] / 100), DIAMETRO_BRAILLE_MM / 2)

    def _tinta(self, texto: str, lugar: Mm) -> None:
        """Texto debajo de su braille, si se ha pedido."""
        if not self._ajustes.tinta or not texto:
            return
        texto = texto_para_helvetica(texto)
        x, y = self._en_hoja((lugar[0], lugar[1] + _BASE_TINTA_MM))
        ancho = self._lienzo.stringWidth(texto, _LETRA, _LETRA_MM)
        self._lienzo.setFillGray(_GRIS_TINTA)
        self._lienzo.setFont(_LETRA, _LETRA_MM)
        self._lienzo.drawString(max(min(x, self._ancho - ancho), 0), max(y, _LETRA_MM / 4), texto)
