"""Reconstrucción de párrafos, títulos y listas a partir de las líneas de una página escaneada.

Medidas en píxeles de la página, con la y hacia abajo.
"""

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from statistics import median

from imabraille.nucleo.rotulos.agrupacion import Palabra

# Proporciones de `docs/REFERENCIA_6.md`, en veces la altura de línea mediana.
PROPORCION_TITULO = 1.3
SALTO_MAX = 1.5
SANGRIA = 1.0
# Franja vacía mínima entre dos columnas, en fracción del ancho de la página.
HUECO_COLUMNAS = 0.04
CONFIANZA_MIN = 60.0  # por debajo, la palabra es dudosa (solo con Tesseract)
ALTURA_DUDOSA_PX = 10
_VINETAS = "-*•·‣▪●○◦"  # el guion y el asterisco, solo sueltos
_NUMERO = re.compile(r"^(?:\d{1,2}|[a-zA-Z])[.)]$")
_SIGNOS_NORMALES = set(".,:;-'()/ºª·°%¡!¿?«»\"“”‘’—–…")
_PUNTUACION = ".,;:!?¡¿«»\"“”()…"


@dataclass(frozen=True)
class Ficha:
    """Palabra del texto reconstruido y si conviene revisarla."""

    texto: str
    dudosa: bool
    corte: bool = False  # acaba en guion al final de una línea del mismo bloque


@dataclass
class BloqueOcr:
    """Párrafo, título o elemento de lista de una página, con su posición."""

    tipo: str  # «parrafo», «titulo» o «lista»
    proporcion: float  # altura de su primera línea entre la mediana de la página
    x0: int
    x1: int
    y: int  # arriba de la primera línea
    fichas: list[Ficha] = field(default_factory=list)


@dataclass(frozen=True)
class _Linea:
    palabras: tuple[Palabra, ...]
    x0: int
    y0: int
    x1: int
    y1: int

    @property
    def alto(self) -> int:
        return self.y1 - self.y0


def dudosa(palabra: Palabra) -> bool:
    """Confianza baja del motor o, si no la da, estimación por signos raros y altura."""
    if palabra.confianza is not None:
        return palabra.confianza < CONFIANZA_MIN
    texto = palabra.texto
    raros = any(not (c.isalnum() or c in _SIGNOS_NORMALES) for c in texto)
    mezcla = any(c.isalpha() for c in texto) and any(c.isdigit() for c in texto)
    letras = texto.strip(_PUNTUACION)
    mayuscula_dentro = any(c.isupper() for c in letras[1:]) and not letras.isupper()
    return raros or mezcla or mayuscula_dentro or palabra.rectangulo.alto < ALTURA_DUDOSA_PX


def bloques_de_pagina(lineas: Sequence[Sequence[Palabra]], ancho: int) -> list[BloqueOcr]:
    """Bloques de la página en el orden de lectura (con dos columnas, primero la izquierda)."""
    medidas = [_medir(linea) for linea in lineas if linea]
    if not medidas:
        return []
    altura = median(linea.alto for linea in medidas)
    bloques: list[BloqueOcr] = []
    anterior: _Linea | None = None
    for linea in _orden_de_lectura(medidas, ancho):
        proporcion = linea.alto / altura
        tipo = "titulo" if proporcion > PROPORCION_TITULO else "parrafo"
        fichas = [Ficha(p.texto, dudosa(p)) for p in linea.palabras]
        if tipo == "parrafo" and _es_lista(fichas):
            tipo, fichas = "lista", _sin_vineta(fichas)
        bloque = bloques[-1] if bloques else None
        if bloque is None or anterior is None or _nuevo(bloque, tipo, anterior, linea, altura):
            bloques.append(BloqueOcr(tipo, proporcion, linea.x0, linea.x1, linea.y0, fichas))
        else:
            _marcar_corte(bloque)
            bloque.fichas.extend(fichas)
            bloque.x0, bloque.x1 = min(bloque.x0, linea.x0), max(bloque.x1, linea.x1)
        anterior = linea
    return bloques


def _medir(palabras: Sequence[Palabra]) -> _Linea:
    ordenadas = tuple(sorted(palabras, key=lambda p: p.rectangulo.x))
    zonas = [p.rectangulo for p in ordenadas]
    return _Linea(ordenadas, min(z.x for z in zonas), min(z.y for z in zonas),
                  max(z.x + z.ancho for z in zonas), max(z.y + z.alto for z in zonas))


def _orden_de_lectura(lineas: list[_Linea], ancho: int) -> list[_Linea]:
    """De arriba abajo; si hay dos columnas, cada franja entre líneas que las cruzan, por columnas."""
    lineas = sorted(lineas, key=lambda linea: (linea.y0, linea.x0))
    hueco = _hueco_columnas(lineas, ancho)
    if hueco is None:
        return lineas
    inicio, fin = hueco
    orden: list[_Linea] = []
    izquierda: list[_Linea] = []
    derecha: list[_Linea] = []
    for linea in lineas:
        if linea.x0 < fin and linea.x1 > inicio:  # cruza el hueco: título o figura
            orden += izquierda + derecha + [linea]
            izquierda, derecha = [], []
        else:
            (izquierda if linea.x1 <= inicio else derecha).append(linea)
    return orden + izquierda + derecha


def _hueco_columnas(lineas: list[_Linea], ancho: int) -> tuple[int, int] | None:
    """Franja vertical vacía más ancha entre las líneas estrechas, si separa dos columnas."""
    izquierda = min(linea.x0 for linea in lineas)
    derecha = max(linea.x1 for linea in lineas)
    estrechas = [linea for linea in lineas if linea.x1 - linea.x0 < (derecha - izquierda) / 2]
    ocupado = [False] * (derecha - izquierda)
    for linea in estrechas:
        ocupado[linea.x0 - izquierda:linea.x1 - izquierda] = [True] * (linea.x1 - linea.x0)
    mejor: tuple[int, int] | None = None
    inicio = None
    for x, lleno in enumerate(ocupado):
        if not lleno and inicio is None:
            inicio = x
        elif lleno and inicio is not None:
            if inicio > 0 and (mejor is None or x - inicio > mejor[1] - mejor[0]):
                mejor = (inicio, x)
            inicio = None
    if mejor is None or mejor[1] - mejor[0] < HUECO_COLUMNAS * ancho:
        return None
    inicio, fin = mejor[0] + izquierda, mejor[1] + izquierda
    lados = Counter(linea.x1 <= inicio for linea in estrechas if linea.x1 <= inicio or linea.x0 >= fin)
    return (inicio, fin) if lados[True] >= 2 and lados[False] >= 2 else None


def _es_lista(fichas: Sequence[Ficha]) -> bool:
    """Viñeta o número suelto delante del texto, o viñeta pegada que no es un guion."""
    primera = fichas[0].texto
    if len(fichas) > 1 and (primera in _VINETAS or _NUMERO.match(primera)):
        return True
    return len(primera) > 1 and primera[0] in _VINETAS[2:]


def _sin_vineta(fichas: list[Ficha]) -> list[Ficha]:
    """Quita la viñeta; el número o la letra se conservan, como en los demás lectores."""
    primera = fichas[0]
    if _NUMERO.match(primera.texto):
        return fichas
    resto = primera.texto[1:].lstrip()
    return ([Ficha(resto, primera.dudosa)] if resto else []) + fichas[1:]


def _nuevo(bloque: BloqueOcr, tipo: str, anterior: _Linea, linea: _Linea, altura: float) -> bool:
    """Un elemento de lista o un cambio de tipo empiezan bloque; la lista sigue con párrafo."""
    if tipo == "lista" or tipo != bloque.tipo and not (bloque.tipo, tipo) == ("lista", "parrafo"):
        return True
    return _empieza(bloque, anterior, linea, altura)


def _empieza(bloque: BloqueOcr, anterior: _Linea, linea: _Linea, altura: float) -> bool:
    """La línea empieza un bloque nuevo: otra columna, salto grande o sangría."""
    if linea.x0 >= anterior.x1 or linea.x1 <= anterior.x0:
        return True
    paso = linea.y0 - anterior.y0
    if paso <= 0 or paso >= SALTO_MAX * max(altura, anterior.alto, linea.alto):
        return True
    if bloque.tipo == "lista":
        return linea.x0 - bloque.x0 < SANGRIA * altura / 2
    return linea.x0 - anterior.x0 > SANGRIA * altura


def _marcar_corte(bloque: BloqueOcr) -> None:
    ultima = bloque.fichas[-1] if bloque.fichas else None
    if ultima and len(ultima.texto) > 2 and ultima.texto.endswith("-") and ultima.texto[-2].isalpha():
        bloque.fichas[-1] = Ficha(ultima.texto, ultima.dudosa, corte=True)


def unir_guiones(paginas: Sequence[list[BloqueOcr]]) -> None:
    """Une «pala-» y «bra» si «palabra» es al menos tan frecuente en el documento como las partes.

    Sin pruebas en contra (ninguna aparece en otro sitio) se unen, que es lo habitual en un
    libro; también tiene que empezar en minúscula la segunda parte. Si no, queda «pala-bra».
    """
    bloques = [bloque for pagina in paginas for bloque in pagina]
    cuentas: Counter[str] = Counter()
    for bloque in bloques:
        for i, ficha in enumerate(bloque.fichas):
            if not ficha.corte and not (i and bloque.fichas[i - 1].corte):
                cuentas[_normal(ficha.texto)] += 1
    for bloque in bloques:
        fichas: list[Ficha] = []
        for ficha in bloque.fichas:
            previa = fichas[-1] if fichas else None
            if previa is None or not previa.corte:
                fichas.append(ficha)
                continue
            primera = previa.texto[:-1]
            unida = _normal(primera + ficha.texto)
            partes = cuentas[_normal(primera)] + cuentas[_normal(ficha.texto)] + cuentas[
                _normal(previa.texto + ficha.texto)]
            juntar = ficha.texto[:1].islower() and cuentas[unida] >= partes
            fichas[-1] = Ficha((primera if juntar else previa.texto) + ficha.texto,
                               previa.dudosa or ficha.dudosa)
        bloque.fichas = fichas


def _normal(palabra: str) -> str:
    return palabra.strip(_PUNTUACION).lower()


def niveles_de_titulo(paginas: Sequence[Sequence[BloqueOcr]]) -> dict[float, int]:
    """Nivel de cada proporción de título, redondeada a cuartos: la mayor es el nivel 1."""
    tamanos = sorted({_cuarto(b.proporcion) for p in paginas for b in p if b.tipo == "titulo"},
                     reverse=True)
    return {tamano: min(6, i + 1) for i, tamano in enumerate(tamanos)}


def nivel(bloque: BloqueOcr, niveles: dict[float, int]) -> int:
    """Nivel de título del bloque según `niveles_de_titulo`."""
    return niveles[_cuarto(bloque.proporcion)]


def _cuarto(valor: float) -> float:
    return round(valor * 4) / 4
