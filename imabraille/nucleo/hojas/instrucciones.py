"""Página de texto que explica cómo se montan las hojas."""

from imabraille.i18n import N_, Contenido
from imabraille.nucleo.braille.maquetacion import Bloque, Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.claves_graficas import DISTANCIA_LETRAS_MM
from imabraille.nucleo.documento_braille import PaginaTexto

from .division import Division, Hoja, PaginaGrande
from .marcas import Marcas

TEXTOS: dict[str, str] = {
    "titulo": N_("Montaje del gráfico"),
    "titulo_de": N_("Montaje del gráfico: {titulo}"),
    "cuantas": N_("El gráfico ocupa {hojas} hojas, en {filas} y {columnas}."),
    "guia": N_(
        "Después de las instrucciones está la guía: el gráfico completo reducido, con los límites "
        "de cada hoja en línea discontinua y su número."),
    "orden": N_("Las hojas van por filas, de izquierda a derecha y de arriba abajo."),
    "esquina": N_("La esquina en forma de L marca la parte superior izquierda de cada hoja."),
    "numero": N_("El número de la hoja está dentro de esa esquina."),
    "puntos": N_("Dentro de esa esquina hay tantos puntos en fila como el número de la hoja."),
    "franja": N_("Las hojas vecinas repiten una franja de {mm} milímetros, que se superpone."),
    "sin_franja": N_("Las hojas vecinas no repiten nada: se unen borde con borde."),
    "marcas": N_(
        "Las marcas de unión son trazos cortos, perpendiculares al borde que comparten dos hojas."),
    "recorte_izquierdo": N_(
        "Hay que recortar el margen izquierdo de las hojas que tienen otra a su izquierda y pegar "
        "ese borde sobre ella."),
    "recorte_superior": N_(
        "Hay que recortar el margen superior de las hojas que tienen otra arriba y pegar ese borde "
        "sobre ella."),
    "derecha": N_("La hoja {hoja} va a la derecha de la hoja {izquierda}"),
    "debajo": N_("La hoja {hoja} va debajo de la hoja {arriba}"),
    "derecha_y_debajo": N_(
        "La hoja {hoja} va a la derecha de la hoja {izquierda} y debajo de la hoja {arriba}"),
    "coinciden": N_("{frase}; las marcas de unión coinciden."),
    "sin_marcas": N_("{frase}."),
}


def redactar_montaje(
    pagina: PaginaGrande, division: Division, marcas: Marcas, idioma: Contenido,
    con_numeros: bool = True, con_guia: bool = True,
) -> list[str]:
    """Frases de las instrucciones, sin el título."""
    def texto(clave: str, **datos: object) -> str:
        return idioma.t(TEXTOS[clave]).format(**datos)

    filas, columnas = division.cuadricula.filas, division.cuadricula.columnas
    frases = [texto(
        "cuantas", hojas=division.cuadricula.hojas,
        filas=idioma.nt("{n} fila", "{n} filas", filas).format(n=filas),
        columnas=idioma.nt("{n} columna", "{n} columnas", columnas).format(n=columnas))]
    if con_guia:
        frases.append(texto("guia"))
    frases += [texto("orden"), texto("esquina")]
    if con_numeros:
        frases.append(texto(
            "numero" if pagina.distancia_mm == DISTANCIA_LETRAS_MM else "puntos"))
        frases += [aviso.en(idioma) for aviso in marcas.sin_numero]
    frases.append(
        texto("franja", mm=f"{pagina.solape_mm:g}".replace(".", ",")) if division.solape
        else texto("sin_franja"))
    if marcas.unidas:
        frases.append(texto("marcas"))
    if columnas > 1:
        frases.append(texto("recorte_izquierdo"))
    if filas > 1:
        frases.append(texto("recorte_superior"))
    for hoja in division.hojas[1:]:
        izquierda = division.hoja(hoja.fila, hoja.columna - 1)
        arriba = division.hoja(hoja.fila - 1, hoja.columna)
        clave = "derecha" if arriba is None else "debajo" if izquierda is None else "derecha_y_debajo"
        frase = texto(
            clave, hoja=hoja.numero, izquierda=izquierda and izquierda.numero,
            arriba=arriba and arriba.numero)
        frases.append(texto(
            "coinciden" if _con_marcas(hoja, (izquierda, arriba), marcas) else "sin_marcas",
            frase=frase))
    return frases


def paginas_de_montaje(
    pagina: PaginaGrande, division: Division, marcas: Marcas, tabla: Tabla, titulo: str = "",
    con_numeros: bool = True, con_guia: bool = True,
) -> list[PaginaTexto]:
    """Instrucciones en el idioma de los contenidos. Lanza `ErrorTraduccion`."""
    traductor, idioma = Traductor(), contenido_de(tabla)
    encabezado = (
        idioma.t(TEXTOS["titulo_de"]).format(titulo=titulo) if titulo
        else idioma.t(TEXTOS["titulo"]))
    bloques = [Bloque(traductor.a_braille(encabezado, tabla), Estilo.TITULO, encabezado)]
    bloques += [
        Bloque(traductor.a_braille(frase, tabla), Estilo.LISTA, frase)
        for frase in redactar_montaje(pagina, division, marcas, idioma, con_numeros, con_guia)]
    return maquetar(bloques, pagina.caracteres_por_linea, pagina.lineas_por_pagina)


def _con_marcas(hoja: Hoja, vecinas: tuple[Hoja | None, ...], marcas: Marcas) -> bool:
    """Si la hoja tiene marcas en todos los bordes que comparte con las anteriores."""
    return all(
        (vecina.numero, hoja.numero) in marcas.unidas for vecina in vecinas if vecina is not None)
