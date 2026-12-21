"""Páginas escaneadas de un PDF: render, OCR, figuras y reconstrucción de bloques.

Las figuras siguen después el flujo normal de las imágenes de un documento.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium

from imabraille.nucleo.cancelacion import Comprobar
from imabraille.nucleo.lectura.modelo import (
    BloqueDocumento,
    Elemento_lista,
    Imagen,
    Parrafo,
    Titulo,
)
from imabraille.nucleo.lectura.parrafos_ocr import (
    BloqueOcr,
    bloques_de_pagina,
    nivel,
    niveles_de_titulo,
    unir_guiones,
)
from imabraille.nucleo.lectura.revision import Zona
from imabraille.nucleo.rotulos.modelo import Rectangulo
from imabraille.nucleo.rotulos.ocr import LineaOcr, ReconocedorTexto

PPP = 300
# Las páginas más altas se reconocen en franjas que se solapan.
LADO_MAX_PX = 4000
SOLAPE_PX = 200
# Una figura ocupa (su rectángulo) más de esta fracción de la página.
FIGURA_MIN = 0.03
# Fracción máxima de sus píxeles que puede caer en palabras reconocidas.
TEXTO_MAX_EN_FIGURA = 0.2
# Hechas y total; se llama antes de cada página y al terminar.
Avance = Callable[[int, int], None]


@dataclass(frozen=True)
class PaginaLeida:
    """Resultado del OCR de una página, sin la imagen, que ocupa mucho."""

    numero: int  # desde 1
    ancho: int
    lineas: tuple[LineaOcr, ...]  # sin las palabras de dentro de las figuras
    figuras: tuple[tuple[Rectangulo, bytes], ...]  # zona y PNG


@dataclass(frozen=True)
class PaginaReconocida:
    """Bloques de una página y, para cada uno, las zonas de sus palabras dudosas."""

    numero: int
    bloques: tuple[BloqueDocumento, ...]
    dudosas: tuple[tuple[Zona, ...], ...]

    @property
    def imagenes(self) -> tuple[Imagen, ...]:
        """Figuras de la página en orden."""
        return tuple(b for b in self.bloques if isinstance(b, Imagen))

    @property
    def total_dudosas(self) -> int:
        """Número de palabras dudosas."""
        return sum(len(zonas) for zonas in self.dudosas)


def reconocer(
    ruta: Path, numeros: Sequence[int], reconocedor: ReconocedorTexto,
    comprobar: Comprobar, avance: Avance,
) -> list[PaginaReconocida]:
    """Reconoce las páginas `numeros` (desde 1). Lanza `ErrorOcr` o `Cancelado`."""
    leidas = []
    with pdfium.PdfDocument(ruta) as pdf:
        for hechas, numero in enumerate(numeros):
            comprobar()
            avance(hechas, len(numeros))
            leidas.append(leer_pagina(numero, renderizar(pdf, numero - 1), reconocedor))
    avance(len(numeros), len(numeros))
    return reconstruir(leidas)


def renderizar(pdf: pdfium.PdfDocument, indice: int) -> np.ndarray:
    """Página a `PPP` puntos por pulgada, en BGR de 8 bits."""
    matriz = pdf[indice].render(scale=PPP / 72).to_numpy()
    return np.ascontiguousarray(matriz[:, :, :3]) if matriz.ndim == 3 else cv2.cvtColor(
        matriz, cv2.COLOR_GRAY2BGR)


def leer_pagina(numero: int, imagen: np.ndarray, reconocedor: ReconocedorTexto) -> PaginaLeida:
    """OCR de la página y sus figuras; quita las palabras que caen dentro de una figura."""
    lineas = reconocer_imagen(imagen, reconocedor)
    zonas = figuras(imagen, lineas)
    fuera = []
    for linea in lineas:
        resto = [p for p in linea if not any(_dentro(p.rectangulo, z) for z in zonas)]
        if resto:
            fuera.append(resto)
    recortes = tuple(
        (z, cv2.imencode(".png", imagen[z.y:z.y + z.alto, z.x:z.x + z.ancho])[1].tobytes())
        for z in zonas)
    return PaginaLeida(numero, imagen.shape[1], tuple(fuera), recortes)


def reconocer_imagen(imagen: np.ndarray, reconocedor: ReconocedorTexto) -> list[LineaOcr]:
    """Líneas de la imagen; si es muy alta, por franjas, y cada línea de la franja que la tiene
    más lejos del borde."""
    alto = imagen.shape[0]
    if alto <= LADO_MAX_PX:
        return reconocedor.reconocer(imagen)
    lineas: list[LineaOcr] = []
    inicio = 0
    while True:
        fin = min(alto, inicio + LADO_MAX_PX)
        desde = inicio + SOLAPE_PX // 2 if inicio else 0
        hasta = fin - SOLAPE_PX // 2 if fin < alto else alto
        for linea in reconocedor.reconocer(imagen[inicio:fin]):
            movida = [replace(p, rectangulo=replace(p.rectangulo, y=p.rectangulo.y + inicio))
                      for p in linea]
            centro = np.mean([p.rectangulo.y + p.rectangulo.alto / 2 for p in movida])
            if desde <= centro < hasta:
                lineas.append(movida)
        if fin == alto:
            return lineas
        inicio = fin - SOLAPE_PX


def figuras(imagen: np.ndarray, lineas: Sequence[LineaOcr]) -> list[Rectangulo]:
    """Zonas grandes sin texto: componentes conectados de más del 3 % de la página.

    Los que tocan el borde de la página se descartan: suelen ser sombras del escáner.
    """
    alto, ancho = imagen.shape[:2]
    gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
    _, binaria = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    lado = max(3, round(min(alto, ancho) * 0.01))
    cerrada = cv2.morphologyEx(binaria, cv2.MORPH_CLOSE, np.ones((lado, lado), np.uint8))
    cantidad, etiquetas, datos, _ = cv2.connectedComponentsWithStats(cerrada, connectivity=8)
    texto = np.zeros((alto, ancho), bool)
    for linea in lineas:
        for palabra in linea:
            r = palabra.rectangulo
            texto[max(0, r.y):r.y + r.alto, max(0, r.x):r.x + r.ancho] = True
    zonas = []
    for etiqueta in range(1, cantidad):
        x, y, w, h, _area = (int(v) for v in datos[etiqueta])
        if w * h <= FIGURA_MIN * alto * ancho or x == 0 or y == 0 or x + w == ancho or y + h == alto:
            continue
        propio = etiquetas[y:y + h, x:x + w] == etiqueta
        if np.count_nonzero(propio & texto[y:y + h, x:x + w]) <= TEXTO_MAX_EN_FIGURA * propio.sum():
            zonas.append(Rectangulo(x, y, w, h))
    return zonas


def _dentro(palabra: Rectangulo, zona: Rectangulo) -> bool:
    x, y = palabra.centro
    return zona.x <= x < zona.x + zona.ancho and zona.y <= y < zona.y + zona.alto


def reconstruir(paginas: Sequence[PaginaLeida]) -> list[PaginaReconocida]:
    """Bloques de cada página; guiones y niveles de título se deciden con todo el documento."""
    bloques = [bloques_de_pagina(pagina.lineas, pagina.ancho) for pagina in paginas]
    unir_guiones(bloques)
    niveles = niveles_de_titulo(bloques)
    resultado = []
    for pagina, propios in zip(paginas, bloques, strict=True):
        partes: list[tuple[BloqueDocumento, tuple[Zona, ...]]] = []
        for bloque in propios:
            if bloque.fichas:
                partes.append(_convertir(bloque, niveles))
        for zona, datos in sorted(pagina.figuras, key=lambda f: -f[0].y):
            posicion = _posicion_figura(propios, zona)
            partes.insert(posicion, (Imagen(datos), ()))
        resultado.append(PaginaReconocida(
            pagina.numero, tuple(p[0] for p in partes), tuple(p[1] for p in partes)))
    return resultado


def _convertir(bloque: BloqueOcr, niveles: dict[float, int]) -> tuple[BloqueDocumento, tuple[Zona, ...]]:
    zonas = []
    inicio = 0
    for ficha in bloque.fichas:
        if ficha.dudosa:
            zonas.append((inicio, inicio + len(ficha.texto)))
        inicio += len(ficha.texto) + 1
    texto = " ".join(f.texto for f in bloque.fichas)
    if bloque.tipo == "titulo":
        return Titulo(nivel(bloque, niveles), texto), tuple(zonas)
    if bloque.tipo == "lista":
        return Elemento_lista(1, texto), tuple(zonas)
    return Parrafo(texto), tuple(zonas)


def _posicion_figura(bloques: Sequence[BloqueOcr], zona: Rectangulo) -> int:
    """Índice del bloque ante el que va la figura: el primero de su columna que está debajo."""
    centro = zona.y + zona.alto / 2
    utiles = [b for b in bloques if b.fichas]
    debajo = [i for i, b in enumerate(utiles) if b.y > centro]
    en_columna = [i for i in debajo if utiles[i].x0 < zona.x + zona.ancho and utiles[i].x1 > zona.x]
    return min(en_columna or debajo, default=len(utiles))
