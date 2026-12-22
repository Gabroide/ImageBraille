"""Página de texto con la clave de cada rótulo y las tramas, delante de la gráfica."""

from collections.abc import Iterable

from imabraille.nucleo.braille.maquetacion import Bloque, Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.legibilidad.origen import MapaOrigen
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.regiones.modelo import Region
from imabraille.nucleo.regiones.tramas import leyenda_tramas
from imabraille.nucleo.rotulos.modelo import Rotulo


def frase_de(rotulo: Rotulo) -> str:
    """Lo que dice la leyenda de un rótulo con clave."""
    return f"{rotulo.clave}: {rotulo.texto}"


def paginas_con_leyenda(
    malla: MallaPuntos, rotulos: Iterable[Rotulo], titulo: str, tabla: Tabla = Tabla.ESPANOL,
    regiones: Iterable[Region] = (), imagen: bytes = b"", encaje: Encaje | None = None,
    origen: MapaOrigen = MapaOrigen(),
) -> list[PaginaBraille]:
    """Leyenda («a: Río Ebro», «Rayado vertical: Francia») y gráfica.

    Solo la gráfica si ningún rótulo tiene clave y ninguna región tiene trama. `imagen` es el
    contenido del archivo original, para la copia en tinta, y `encaje`, su sitio en la malla.
    `origen` es el de los puntos, para la revisión de legibilidad.

    Lanza `ErrorTraduccion` si no se puede pasar a braille.
    """
    rotulos = tuple(rotulos)
    grafica = PaginaGrafica(malla, imagen, rotulos, encaje, origen)
    frases = [frase_de(r) for r in rotulos if r.clave]
    frases += leyenda_tramas(regiones)
    if not frases:
        return [grafica]
    traductor = Traductor()
    bloques = [Bloque(traductor.a_braille(titulo, tabla), Estilo.TITULO, titulo)]
    bloques += [Bloque(traductor.a_braille(frase, tabla), texto=frase) for frase in frases]
    pagina = malla.pagina
    return [
        *maquetar(bloques, pagina.caracteres_por_linea, pagina.lineas_por_pagina),
        grafica]
