"""Catálogos del programa: completos, sin errores y con atajos únicos en cada menú."""

import pytest

from herramientas.traducciones import IDIOMAS_TRADUCIDOS, comprobar, leer, ruta_plantilla, ruta_po
from imabraille import i18n

# Textos de cada menú, como están en `gui/`. Las barras de menús también son menús.
_EDICION = ("&Deshacer\tCtrl+Z", "&Rehacer\tCtrl+Y", "Borrar &trazo conectado\tCtrl+Del",
            "Borrar puntos &aislados", "&Leer entorno de 3 por 3\tCtrl+E")
_ZOOM = ("&Acercar\t{tecla}F8", "A&lejar\t{tecla}F7", "A&justar a la ventana\t{tecla}F9")
_LINEA_BRAILLE = "Ver en línea &braille\tCtrl+L"
_REVISION = ("&Hallazgo siguiente\tF2", "Halla&zgo anterior\tShift+F2")
_HOJAS = ("&Repartir en varias hojas…\tCtrl+H", "Hoja siguien&te\tCtrl+PgDn",
          "H&oja anterior\tCtrl+PgUp")
MENUS = {
    "barra principal": ("&Archivo", "&Edición", "&Ver", "&Texto", "&Matemáticas",
                        "A&ccesibilidad", "Ay&uda"),
    "barra de la gráfica": ("&Archivo", "&Edición", "&Ver", "E&xplorar", "&Sonido",
                            "A&ccesibilidad"),
    "barra de textos": ("&Archivo", "&Braille", "A&ccesibilidad"),
    "barra de la línea braille": ("&Bloque", "A&ccesibilidad"),
    "Archivo principal": (
        "&Abrir imagen…\tCtrl+O", "Cargar &documento…\tCtrl+Shift+O",
        "Abrir &proyecto…\tCtrl+Shift+P", "&Guardar proyecto\tCtrl+S",
        "Guardar proyecto &como…\tCtrl+Shift+S", "Conver&tir documento\tF5",
        "Vol&ver al documento (Escape)", "Convertir por &lotes…\tCtrl+B",
        "&Exportar…\tCtrl+Shift+X", "Exportar copia en ti&nta…\tCtrl+Shift+E",
        "Exportar para papel &microcapsulado…",
        "&Imprimir…\tCtrl+P", "Imprimir página de cali&bración…", "&Salir\tCtrl+Q"),
    "Archivo de la gráfica": (
        "&Guardar proyecto\tCtrl+S", "Guardar proyecto &como…\tCtrl+Shift+S",
        "&Exportar…\tCtrl+Shift+X", "Exportar copia en ti&nta…\tCtrl+Shift+E",
        "Exportar para papel &microcapsulado…",
        "Exportar en &tinta (PNG)…", "&Imprimir…\tCtrl+P", "Ce&rrar\tCtrl+W"),
    "Archivo de textos": (
        "&Abrir…\tCtrl+O", "&Guardar texto\tCtrl+S", "Guardar texto &como…\tCtrl+Shift+S",
        "&Exportar braille…\tCtrl+Shift+X", "Exportar copia en ti&nta…\tCtrl+Shift+E",
        "&Imprimir braille…\tCtrl+P", "Ce&rrar\tCtrl+W"),
    "Edición": _EDICION,
    "Ver principal": (*_ZOOM, "Mostrar &imagen\tCtrl+1", "Mostrar &puntos\tCtrl+2",
                      _LINEA_BRAILLE, *_REVISION, *_HOJAS, "&Siguiente panel\tF6", "Panel ant&erior\tShift+F6"),
    "Ver de la gráfica": (*_ZOOM, _LINEA_BRAILLE, *_REVISION, *_HOJAS,
                          "Cambiar entre el dib&ujo y la revisión\tF6"),
    "Ayuda": ("&Manual\tF1", "&Acerca de ImaBraille"),
    "Matemáticas": ("&Nueva gráfica…\tCtrl+M", "Nueva &figura…\tCtrl+Shift+M",
                    "Nuevo gráfico &estadístico…\tCtrl+Alt+M"),
    "Accesibilidad": ("&Apariencia…", "&Idioma…", "Letra más &grande\tCtrl++",
                      "Letra más &pequeña\tCtrl+-", "&Tamaño de letra normal\tCtrl+0"),
    "Explorar": ("&Modo exploración\tF8", "&Repetir el anuncio\tCtrl+I",
                 "&Leer el resumen del estudio\tCtrl+R"),
    "Sonido": ("Barrido de la función &activa\tF9", "Barrido de &todas las funciones\tShift+F9",
               "&Parar (Escape)", "&Exportar a WAV la función activa…",
               "E&xportar a WAV todas las funciones…", "&Opciones de sonido…"),
    "Braille": ("&Convertir\tF5", "&Ir a la página…\tCtrl+G", "Cambiar de &área\tF6"),
    "Bloque": ("A la &derecha\tCtrl+Right", "A la &izquierda\tCtrl+Left", "A&bajo\tCtrl+Down",
               "&Arriba\tCtrl+Up", "&Cerrar la ventana\tCtrl+W"),
    "menú del editor": ("Borrar &trazo conectado\tCtrl+Supr", "&Borrar selección\tSupr",
                        "&Leer entorno\tCtrl+E"),
}


def _letra(texto: str) -> str:
    etiqueta = texto.split("\t")[0]
    posicion = etiqueta.index("&")
    return etiqueta[posicion + 1].lower()


def _traducciones(idioma: str) -> dict[str, str]:
    if idioma == i18n.ORIGINAL:
        return {}
    return {m.id: m.string for m in leer(ruta_po(i18n.CARPETA, idioma), idioma)
            if isinstance(m.id, str) and m.string and not m.fuzzy}


def test_los_menus_existen_en_la_plantilla() -> None:
    cadenas = {m.id for m in leer(ruta_plantilla(i18n.CARPETA))}
    for nombre, textos in MENUS.items():
        assert set(textos) <= cadenas, nombre


@pytest.mark.parametrize("idioma", [i18n.ORIGINAL, *IDIOMAS_TRADUCIDOS])
def test_atajos_unicos_en_cada_menu(idioma: str) -> None:
    traducciones = _traducciones(idioma)
    for nombre, textos in MENUS.items():
        letras = [_letra(traducciones.get(texto, texto)) for texto in textos]
        repetidas = {letra for letra in letras if letras.count(letra) > 1}
        assert not repetidas, f"{idioma}, {nombre}: {sorted(repetidas)}"


def test_catalogos_completos_y_sin_errores() -> None:
    assert comprobar() == []
    for idioma in IDIOMAS_TRADUCIDOS:
        for mensaje in leer(ruta_po(i18n.CARPETA, idioma), idioma):
            formas = (mensaje.string,) if isinstance(mensaje.string, str) else mensaje.string
            if mensaje.id and not mensaje.fuzzy:
                assert all(formas), f"{idioma}: «{mensaje.id}» sin traducir"


@pytest.mark.parametrize("idioma", IDIOMAS_TRADUCIDOS)
def test_cada_idioma_traduce_la_interfaz(idioma: str) -> None:
    try:
        i18n.activar(idioma)
        assert i18n._("&Archivo") not in ("", "&Archivo")
        assert i18n.ngettext("{n} imagen", "{n} imágenes", 3) != "{n} imágenes"
    finally:
        i18n.activar(i18n.ORIGINAL)
