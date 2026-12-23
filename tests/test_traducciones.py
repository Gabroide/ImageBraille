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
_BIBLIOTECA = "Guardar en &la biblioteca…\tCtrl+Alt+G"
_BUSQUEDA = ("&Buscar:", "&Resultados:", "&Detalles:")
MENUS = {
    "barra principal": ("&Archivo", "&Edición", "&Ver", "&Texto", "&Matemáticas", "Au&la",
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
        "&Guardar proyecto\tCtrl+S", "Guardar proyecto &como…\tCtrl+Shift+S", _BIBLIOTECA,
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
    "Aula": ("&Alumnado…\tCtrl+Alt+A", "Nueva &ficha…\tCtrl+Alt+F", "A&brir ficha…",
             "B&iblioteca…\tCtrl+Alt+B", _BIBLIOTECA, "&Preferencias de la biblioteca…",
             "&Registro de impresiones…\tCtrl+Alt+R"),
    "ventana del registro": (
        "&Archivo", "A&ccesibilidad", "&Periodo:", "&Impresora:", "&Desde, por ejemplo 1/9/2026:",
        "&Hasta, por ejemplo 30/6/2027:", "A&lumno:", "&Grupo:", "A&signatura:",
        "I&mpresiones, primero las últimas:", "&Totales de hojas:", "&Reimprimir…",
        "Abrir el pro&yecto original", "E&xportar la lista…", "Pre&ferencias…"),
    "reimprimir": ("&Resumen:", "&Impresora:", "Reim&primir"),
    "preferencias del registro": (
        "&Guardar una copia exacta de lo que se imprime, para reimprimirlo",
        "&Meses que se conserva; lo anterior se borra al abrir el programa:",
        "Al empezar cada curso, el 1 de septiembre, borrar lo de c&ursos anteriores",
        "&Borrar ahora lo antiguo…"),
    "Archivo de la ficha": (
        "&Guardar ficha\tCtrl+S", "Guardar ficha &como…\tCtrl+Shift+S", _BIBLIOTECA,
        "&Vista previa…\tF5",
        "G&enerar, imprimir o exportar…\tCtrl+P", "Ce&rrar\tCtrl+W"),
    "botones de la ficha": (
        "Tít&ulo:", "A&signatura:", "Cu&rso:", "&Fecha:", "Ejercici&os:", "Aña&dir…", "Ed&itar…",
        "E&liminar", "Su&bir", "Ba&jar", "&Vista previa…", "&Generar…"),
    "ejercicio de la ficha": (
        "En&unciado:", "Se &trabaja con:", "&Material:", "Elegir &archivo…", "Crear &gráfica…",
        "Crear &figura…", "Crear gráfico &estadístico…", *_BUSQUEDA, "P&oner como material",
        "&Variantes…",
        "&Líneas en blanco para la respuesta:", "&Solución escrita, solo para el solucionario:"),
    "ventana de la biblioteca": (
        "&Archivo", "A&ccesibilidad", *_BUSQUEDA, "Abrir co&pia", "Usar en &ficha…", "&Imprimir…",
        "Duplicar &y editar", "B&orrar…", "E&xportar paquete…", "I&mportar paquete…"),
    "Archivo de la biblioteca": ("Ac&tualizar la lista\tF5", "Ce&rrar\tCtrl+W"),
    "guardar en la biblioteca": (
        "&Guardar como:", "Tít&ulo:", "&Descripción:", "Tomar la asignatura &y el curso del grupo:",
        "A&signatura:", "Cu&rso:", "&Tema:", "&Etiquetas, separadas por comas:", "&Autor:",
        "&Idioma:", "&Perfil de lector recomendado:", "Tabla &braille y legibilidad:"),
    "preferencias de la biblioteca": (
        "&Carpeta de la biblioteca, en este equipo o en la red del centro:", "E&xaminar…",
        "&Probar el acceso", "&Su nombre, que verán los demás docentes:"),
    "pauta de la ficha": (
        "En&unciado:", "Se &trabaja con:", "&Puntos en su orden, uno por línea (x; y):",
        "Unir también el último con el p&rimero", "Con e&jes",
        "&Líneas en blanco para la respuesta:", "&Solución escrita, solo para el solucionario:"),
    "variantes": (
        "Da&tos que cambian:", "Aña&dir…", "Ed&itar…", "E&liminar", "&Campos del proyecto:",
        "Ca&mbiar el campo…", "Con di&scriminante mayor que 0", "Con &raíces enteras", "&Probar"),
    "dato que cambia": (
        "&Nombre, por ejemplo a:", "&Desde:", "&Hasta:", "&Paso, de un valor al siguiente:",
        "O solo estos &valores, separados por punto y coma:", "Que no pueda ser &0"),
    "generar fichas": (
        "&Para:", "&Versión:", "&Doble cara (solo texto)", "&Numerar páginas",
        "Preparar y contar las &hojas", "&Resumen:", "&Formato de los archivos:",
        "&Carpeta de salida:", "E&xaminar…", "&Imprimir todo…", "&Exportar a la carpeta",
        "Exportar e i&mprimir…"),
    "vista previa": (
        "&Versión:", "&Contenido de la página:", "&Braille:", "Página &anterior",
        "Página &siguiente", "Ce&rrar"),
    "Accesibilidad": ("&Apariencia…", "&Idioma…", "Letra más &grande\tCtrl++",
                      "Letra más &pequeña\tCtrl+-", "&Tamaño de letra normal\tCtrl+0"),
    "Explorar": ("&Modo exploración\tF8", "&Repetir el anuncio\tCtrl+I",
                 "&Leer el resumen del estudio\tCtrl+R"),
    "Sonido": ("Barrido de la función &activa\tF9", "Barrido de &todas las funciones\tShift+F9",
               "&Parar (Escape)", "&Exportar a WAV la función activa…",
               "E&xportar a WAV todas las funciones…", "&Opciones de sonido…"),
    "Braille": ("&Convertir\tF5", "Modo &matemático\tCtrl+Shift+M", "&Ir a la página…\tCtrl+G", "Cambiar de &área\tF6"),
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
