"""Resume qué elementos, comandos y atributos usan los `.ggb` de una carpeta.

Uso, desde la raíz del proyecto: python -m herramientas.analizar_ggb [carpeta o archivo]
Solo muestra la estructura, en 30 líneas como máximo: nunca nombres, textos ni coordenadas.
"""

import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

MAX_LINEAS = 30
MAX_ANCHO = 220
MAX_XML = 50_000_000
CON_VALOR = {"show", "lineStyle", "fixed", "labelMode", "angleStyle", "coordStyle", "eqnStyle"}


class Resumen:
    """Recuentos de todos los archivos juntos."""

    def __init__(self) -> None:
        self.archivos: list[str] = []
        self.tipos: Counter[str] = Counter()
        self.partes: defaultdict[str, Counter[str]] = defaultdict(Counter)
        self.atributos: defaultdict[str, set[str]] = defaultdict(set)
        self.valores: Counter[str] = Counter()
        self.comandos: Counter[str] = Counter()
        self.vista: set[str] = set()
        self.expresiones: Counter[str] = Counter()
        self.funciones: Counter[str] = Counter()
        self.signos: Counter[str] = Counter()

    def anadir(self, raiz: ET.Element, numero: int) -> None:
        """Suma lo que hay en un `geogebra.xml`."""
        elementos = raiz.findall("construction//element")
        self.archivos.append(
            f"{numero}: formato {raiz.get('format', '?')}, aplicación {raiz.get('app', '?')}, "
            f"{len(elementos)} elementos, vistas {len(raiz.findall('euclidianView'))}")
        tipo_de = {e.get("label", ""): e.get("type", "?") for e in elementos}
        for elemento in elementos:
            self._elemento(elemento)
        for vista in raiz.findall("euclidianView"):
            self.vista |= {f"{h.tag}({' '.join(h.attrib)})" for h in vista}
        for comando in raiz.findall("construction//command"):
            self.comandos[_firma(comando, tipo_de)] += 1
        for expresion in raiz.findall("construction//expression"):
            tipo = tipo_de.get(expresion.get("label", ""), "sin elemento")
            self.expresiones[f"{tipo} ({' '.join(expresion.attrib)})"] += 1
            if tipo != "text":
                self._sintaxis(expresion.get("exp", ""))

    def _elemento(self, elemento: ET.Element) -> None:
        tipo = elemento.get("type", "?")
        self.tipos[tipo] += 1
        for hijo in elemento:
            self.partes[tipo][hijo.tag] += 1
            self.atributos[hijo.tag] |= set(hijo.attrib)
            if hijo.tag in CON_VALOR:
                valores = " ".join(f"{c}={v}" for c, v in hijo.attrib.items())
                self.valores[f"{hijo.tag} {valores}"] += 1

    def _sintaxis(self, texto: str) -> None:
        self.funciones.update(re.findall(r"[^\W\d_]{2,}(?=\s*[(\[])", texto))
        self.signos.update(c for c in texto if not c.isalnum() and not c.isspace() or c in "²³")

    def lineas(self) -> list[str]:
        """El resumen, con lo más frecuente primero."""
        comunes = set.intersection(*(set(p) for p in self.partes.values())) if self.partes else set()
        salida = [
            *self.archivos[:4],
            "Tipos: " + _lista(self.tipos),
            "Vista: " + ", ".join(sorted(self.vista)),
            "Partes comunes: " + ", ".join(sorted(comunes)),
            "Atributos: " + ", ".join(
                f"{c}({' '.join(sorted(a))})" for c, a in sorted(self.atributos.items())),
            "Valores: " + _lista(self.valores),
            "Expresiones: " + _lista(self.expresiones),
            "Funciones: " + _lista(self.funciones) + " | Signos: " + _lista(self.signos),
        ]
        salida += _repartir("Comandos: ", (f"{c} x{n}" for c, n in self.comandos.most_common()))
        salida += [
            f"{tipo}: " + ", ".join(sorted(set(self.partes[tipo]) - comunes))
            for tipo, _ in self.tipos.most_common()]
        if len(salida) > MAX_LINEAS:
            faltan = len(salida) - MAX_LINEAS + 1
            salida = [*salida[:MAX_LINEAS - 1], f"… y {faltan} líneas más"]
        return salida


def _firma(comando: ET.Element, tipo_de: dict[str, str]) -> str:
    """Comando con las clases de sus entradas y salidas: «Circle(point, número) → conic»."""
    entrada, salida = comando.find("input"), comando.find("output")
    datos = [] if entrada is None else [_clase(v, tipo_de) for v in entrada.attrib.values()]
    hechos = [] if salida is None else [tipo_de.get(v, "nada") for v in salida.attrib.values()]
    contados = ", ".join(f"{n} {t}" if n > 1 else t for t, n in Counter(hechos).items())
    return f"{comando.get('name', '?')}({', '.join(datos)}) → {contados}"


def _clase(texto: str, tipo_de: dict[str, str]) -> str:
    if texto in tipo_de:
        return tipo_de[texto]
    return "número" if re.fullmatch(r"-?[\d.]+°?", texto) else "expresión"


def _lista(recuento: Counter[str]) -> str:
    return ", ".join(f"{clave} x{n}" for clave, n in recuento.most_common()) or "nada"


def _repartir(titulo: str, partes: Iterable[str]) -> list[str]:
    """Las partes, separadas por «; », en líneas de `MAX_ANCHO` caracteres como mucho."""
    lineas = [titulo]
    for parte in partes:
        if len(lineas[-1]) + len(parte) > MAX_ANCHO:
            lineas.append("  ")
        lineas[-1] += parte + "; "
    return lineas


def leer(ruta: Path) -> ET.Element:
    """Raíz de `geogebra.xml`. Lanza `ValueError` si no es un `.ggb` válido."""
    try:
        with zipfile.ZipFile(ruta) as archivo:
            if archivo.getinfo("geogebra.xml").file_size > MAX_XML:
                raise ValueError("geogebra.xml es demasiado grande")
            datos = archivo.read("geogebra.xml")
        if b"<!DOCTYPE" in datos or b"<!ENTITY" in datos:
            raise ValueError("lleva DTD o entidades")
        return ET.fromstring(datos)
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as error:
        raise ValueError(f"no es un .ggb válido ({type(error).__name__})") from error


def main() -> None:
    """Analiza juntos todos los `.ggb` encontrados."""
    sys.stdout.reconfigure(encoding="utf-8")
    ruta = Path(sys.argv[1] if len(sys.argv) > 1 else "documentos/ggb")
    archivos = [ruta] if ruta.is_file() else sorted(ruta.rglob("*.ggb"))
    if not archivos:
        sys.exit(f"No hay archivos .ggb en {ruta}.")
    resumen = Resumen()
    for numero, archivo in enumerate(archivos, 1):
        try:
            resumen.anadir(leer(archivo), numero)
        except ValueError as error:
            resumen.archivos.append(f"{numero}: {error}")
    print("\n".join(resumen.lineas()))


if __name__ == "__main__":
    main()
