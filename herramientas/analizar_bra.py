"""Averigua qué variante y página de códigos usan los `.bra` de una carpeta.

Uso, desde la raíz del proyecto: python -m herramientas.analizar_bra [carpeta o archivo]
Solo muestra recuentos, nunca el contenido.
"""

import re
import sys
from collections import Counter
from pathlib import Path

from imabraille.nucleo.braille.celdas import VarianteBra, desde_bra
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor

CODIFICACIONES = ("cp1252", "cp850")
FRECUENTES = frozenset("de la que el en y a los se del las un por con no una su para es al".split())
MAX_CARACTERES = 200_000


def resumir(datos: bytes, traductor: Traductor) -> list[str]:
    """Una línea por combinación: caracteres desconocidos y palabras reconocidas."""
    lineas = []
    for codificacion in CODIFICACIONES:
        texto = re.sub(r"[\r\f\x1a]", "", datos.decode(codificacion, "replace"))[:MAX_CARACTERES]
        for variante in VarianteBra:
            validos = set(variante.value) | {"\n"}
            ajenos = Counter(c for c in texto if c not in validos)
            limpio = "".join(c if c in validos else " " for c in texto)
            tinta = traductor.a_texto(desde_bra(limpio, variante), Tabla.ESPANOL)
            palabras = re.findall(r"\w+", tinta.lower())
            frecuentes = sum(palabra in FRECUENTES for palabra in palabras)
            lineas.append(
                f"{codificacion} {variante.name}: {ajenos.total()} desconocidos "
                f"{[f'{ord(c):02X}x{n}' for c, n in ajenos.most_common(5)]}, "
                f"{frecuentes} de {len(palabras)} palabras frecuentes"
            )
    return lineas


def recuento_distintivo(datos: bytes) -> str:
    """Recuento de los bytes que distinguen una variante de la otra."""
    recuento = Counter(datos)
    partes = []
    for nueva, antigua in zip(VarianteBra.ES_NUEVA.value, VarianteBra.ES_ANTIGUA.value):
        if nueva != antigua:
            cuentas = [recuento[nueva.encode(c)[0]] for c in CODIFICACIONES]
            partes.append(f"{nueva}={cuentas[0]}/{cuentas[1]} {antigua}={recuento[ord(antigua)]}")
    return "Nueva (cp1252/cp850) y antigua: " + "; ".join(partes)


def main() -> None:
    """Analiza juntos todos los `.bra` encontrados."""
    sys.stdout.reconfigure(encoding="utf-8")
    ruta = Path(sys.argv[1] if len(sys.argv) > 1 else "documentos")
    archivos = [ruta] if ruta.is_file() else sorted(ruta.rglob("*.bra"))
    if not archivos:
        sys.exit(f"No hay archivos .bra en {ruta}.")
    datos = b"\n".join(archivo.read_bytes() for archivo in archivos)
    print(f"{len(archivos)} archivos, {len(datos)} bytes, {sum(b > 127 for b in datos)} no ASCII")
    print("\n".join(resumir(datos, Traductor())))
    print(recuento_distintivo(datos))


if __name__ == "__main__":
    main()
