"""Páginas braille de un archivo de GeoGebra sin pasar por el asistente, para los lotes."""

from dataclasses import replace

from imabraille.i18n import M_, Mensaje
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.funciones.definicion import DatosVentana, ErrorDatos
from imabraille.nucleo.funciones.definicion_grafica import construir_grafica
from imabraille.nucleo.funciones.estado import terminar
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.paginas import componer
from imabraille.nucleo.funciones.ventana import ErrorVentana, ventana_automatica
from imabraille.nucleo.geometria.estado import terminar_figura
from imabraille.nucleo.geometria.informe import componer_figura, redactar_encima
from imabraille.nucleo.importacion.geogebra import ImportacionGeogebra
from imabraille.nucleo.pagina import Pagina


def paginas_de(
    importacion: ImportacionGeogebra, pagina: Pagina, tabla: Tabla
) -> tuple[tuple[PaginaBraille, ...], tuple[str, ...]]:
    """Texto y dibujo, con los avisos. Si la ventana de GeoGebra no sirve, usa la automática."""
    if not importacion.funciones:
        figura, avisos = importacion.figura(pagina, tabla), importacion.avisos
        try:
            dibujo = terminar_figura(figura).dibujo
        except ErrorDatos as error:
            avisos = (*avisos, _sin_ventana(error))
            plano = replace(figura.plano, ventana=None)
            dibujo = terminar_figura(replace(figura, plano=plano)).dibujo
        return tuple(componer_figura(dibujo, tabla)), (*avisos, *dibujo.avisos)
    modelo = construir_grafica(importacion.funciones)
    estudios = [estudiar(c.funcion) for c in modelo.curvas]
    avisos = importacion.avisos
    automatica = DatosVentana.desde(ventana_automatica(modelo, estudios, pagina))
    try:
        terminada = terminar(
            importacion.grafica(pagina, tabla, importacion.ventana or automatica), estudios)
    except (ErrorVentana, ErrorDatos) as error:
        avisos = (*avisos, _sin_ventana(error))
        terminada = terminar(importacion.grafica(pagina, tabla, automatica), estudios)
    geometria = () if terminada.encima is None else redactar_encima(
        terminada.encima, contenido_de(tabla))
    paginas = componer(
        estudios, terminada.grafica, terminada.estado.opciones, tabla, geometria=geometria)
    return tuple(paginas), (*avisos, *terminada.grafica.avisos)


def _sin_ventana(error: Exception) -> Mensaje:
    return M_("No se usa la ventana de GeoGebra: {motivo}", motivo=error)
