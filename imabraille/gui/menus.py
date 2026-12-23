"""Creación de las barras de menús: la de la ventana principal y el menú Accesibilidad."""

import os
import subprocess
from collections.abc import Callable, Mapping, Sequence
from enum import Enum
from typing import TYPE_CHECKING, Any

import wx

from imabraille import __version__
from imabraille.gui.dialogo_idioma import elegir_idioma
from imabraille.gui.editor import Modo
from imabraille.gui.hojas import mover_hoja
from imabraille.gui.microcapsulado import exportar_dibujo, exportar_principal
from imabraille.gui.teclas import cambiar_panel
from imabraille.i18n import _, carpeta_programa, idioma_interfaz, ruta_manual

if TYPE_CHECKING:
    from imabraille.gui.aula.dialogo_guardar_biblioteca import Origen
    from imabraille.gui.ventana import Ventana
    from imabraille.gui.ventana_dibujo import VentanaDibujo

# Identificador, texto y acción. Con un texto como identificador, el elemento es una casilla;
# con un valor de una enumeración, una opción exclusiva. None es un separador.
Elemento = tuple[int | str | Enum, str, Callable[[wx.CommandEvent], Any]] | None


def poner_menus(
    ventana: wx.Frame, menus: Mapping[str, Sequence[Elemento]]
) -> dict[str | Enum, wx.MenuItem]:
    """Pone la barra de menús en la ventana y devuelve las casillas y las opciones por su identificador."""
    barra = wx.MenuBar()
    casillas: dict[str | Enum, wx.MenuItem] = {}
    for titulo, elementos in menus.items():
        menu = wx.Menu()
        for elemento in elementos:
            if elemento is None:
                menu.AppendSeparator()
                continue
            clave, texto, accion = elemento
            if isinstance(clave, str):
                item = casillas[clave] = menu.AppendCheckItem(wx.ID_ANY, texto)
            elif isinstance(clave, Enum):
                item = casillas[clave] = menu.AppendRadioItem(wx.ID_ANY, texto)
            else:
                item = menu.Append(clave, texto)
            ventana.Bind(wx.EVT_MENU, accion, item)
        barra.Append(menu, titulo)
    ventana.SetMenuBar(barra)
    return casillas


def menu_accesibilidad(
    elegir: Callable[[], None], idioma: Callable[[], None], cambiar_letra: Callable[[int], None]
) -> list[Elemento]:
    """Elementos del menú Accesibilidad."""
    return [
        (wx.ID_ANY, _("&Apariencia…"), lambda _e: elegir()),
        (wx.ID_ANY, _("&Idioma…"), lambda _e: idioma()),
        None,
        (wx.ID_ANY, _("Letra más &grande\tCtrl++"), lambda _e: cambiar_letra(1)),
        (wx.ID_ANY, _("Letra más &pequeña\tCtrl+-"), lambda _e: cambiar_letra(-1)),
        (wx.ID_ANY, _("&Tamaño de letra normal\tCtrl+0"), lambda _e: cambiar_letra(0)),
    ]


def menu_edicion(ventana: "Ventana | VentanaDibujo") -> list[Elemento]:
    """Elementos del menú Edición, que usan `ventana.editor`."""
    return [
        (wx.ID_UNDO, _("&Deshacer\tCtrl+Z"), lambda _e: ventana.editor.deshacer(True)),
        (wx.ID_REDO, _("&Rehacer\tCtrl+Y"), lambda _e: ventana.editor.deshacer(False)),
        None,
        (wx.ID_ANY, _("Borrar &trazo conectado\tCtrl+Del"), lambda _e: ventana.editor.borrar_trazo()),
        (wx.ID_ANY, _("Borrar puntos &aislados"), lambda _e: ventana.editor.borrar_aislados()),
        (wx.ID_ANY, _("&Leer entorno de 3 por 3\tCtrl+E"), lambda _e: ventana.editor.leer_entorno()),
        None,
    ] + [
        (modo, _("Ratón en modo {modo}").format(modo=_(modo.value)),
         lambda _e, m=modo: ventana.editor.poner_modo(m))
        for modo in Modo
    ]


def menu_zoom(ventana: "Ventana | VentanaDibujo", tecla: str = "") -> list[Elemento]:
    """Elementos de zoom del menú Ver, que usan `ventana.vista`.

    `tecla` va delante de las de función, si la ventana las usa para otra cosa.
    """
    return [
        (wx.ID_ZOOM_IN, _("&Acercar\t{tecla}F8").format(tecla=tecla), lambda _e: ventana.vista.acercar()),
        (wx.ID_ZOOM_OUT, _("A&lejar\t{tecla}F7").format(tecla=tecla), lambda _e: ventana.vista.alejar()),
        (wx.ID_ZOOM_FIT, _("A&justar a la ventana\t{tecla}F9").format(tecla=tecla),
         lambda _e: ventana.vista.ajustar()),
    ]


def menu_hojas(ventana: "Ventana | VentanaDibujo") -> list[Elemento]:
    """Elementos que reparten el dibujo de `ventana` en hojas y las recorren."""
    return [
        (wx.ID_ANY, _("&Repartir en varias hojas…\tCtrl+H"), lambda _e: ventana.repartir()),
        (wx.ID_ANY, _("Hoja siguien&te\tCtrl+PgDn"), lambda _e: mover_hoja(ventana.editor, 1)),
        (wx.ID_ANY, _("H&oja anterior\tCtrl+PgUp"), lambda _e: mover_hoja(ventana.editor, -1)),
    ]


def menu_microcapsulado(exportar: Callable[[], None]) -> Elemento:
    """Elemento que exporta para papel microcapsulado."""
    return (wx.ID_ANY, _("Exportar para papel &microcapsulado…"), lambda _e: exportar())


def menu_guardar_biblioteca(
    ventana: wx.Window, principal: "Ventana", origen: "Origen | None" = None
) -> Elemento:
    """Elemento que guarda en la biblioteca el trabajo de la ventana o de `origen`."""
    # Ese diálogo abre ventanas que también usan este módulo para sus menús.
    from imabraille.gui.aula.dialogo_guardar_biblioteca import guardar_en_biblioteca

    return (wx.ID_ANY, _("Guardar en &la biblioteca…\tCtrl+Alt+G"),
            lambda _e: guardar_en_biblioteca(ventana, principal, origen))


def menu_revision(ventana: "Ventana | VentanaDibujo") -> list[Elemento]:
    """Elementos que recorren los hallazgos de `ventana.revision`."""
    return [
        (wx.ID_ANY, _("&Hallazgo siguiente\tF2"), lambda _e: ventana.revision.mover(1)),
        (wx.ID_ANY, _("Halla&zgo anterior\tShift+F2"), lambda _e: ventana.revision.mover(-1)),
    ]


def menu_linea_braille(ventana: "Ventana | VentanaDibujo", principal: "Ventana") -> Elemento:
    """Elemento que abre la ventana de línea braille de la vista de `ventana`."""
    # Esa ventana también usa este módulo para sus menús.
    from imabraille.gui.ventana_linea_braille import abrir_linea_braille

    return (wx.ID_ANY, _("Ver en línea &braille\tCtrl+L"),
            lambda _e: abrir_linea_braille(ventana, ventana.editor, principal))


def menu_pantalla(ventana: "Ventana | VentanaDibujo", principal: "Ventana") -> Elemento:
    """Elemento que lleva el dibujo de `ventana` a la pantalla táctil."""
    from imabraille.gui.panel_pantalla import abrir_pantalla

    return (wx.ID_ANY, _("Pantalla tá&ctil…\tCtrl+Shift+T"),
            lambda _e: abrir_pantalla(ventana, principal))


def menus_dibujo(
    ventana: "VentanaDibujo", principal: "Ventana", propios: Mapping[str, Sequence[Elemento]],
    exportar: Sequence[Elemento],
) -> dict[str, Sequence[Elemento]]:
    """Menús de una ventana de dibujo, con los `propios` de cada una y sus órdenes de exportar."""
    return {
        _("&Archivo"): [
            (wx.ID_SAVE, _("&Guardar proyecto\tCtrl+S"), lambda _e: ventana.guardar()),
            (wx.ID_SAVEAS, _("Guardar proyecto &como…\tCtrl+Shift+S"),
             lambda _e: ventana.guardar(elegir=True)),
            menu_guardar_biblioteca(ventana, principal),
            None,
            (wx.ID_ANY, _("&Exportar…\tCtrl+Shift+X"), lambda _e: ventana.exportar()),
            (wx.ID_ANY, _("Exportar copia en ti&nta…\tCtrl+Shift+E"),
             lambda _e: ventana.exportar_copia()),
            menu_microcapsulado(lambda: exportar_dibujo(ventana, principal)), *exportar,
            None,
            (wx.ID_PRINT, _("&Imprimir…\tCtrl+P"), lambda _e: ventana.imprimir()),
            None,
            (wx.ID_CLOSE, _("Ce&rrar\tCtrl+W"), lambda _e: ventana.Close()),
        ],
        _("&Edición"): menu_edicion(ventana),
        _("&Ver"): [
            *menu_zoom(ventana, ventana.tecla_zoom), None, menu_linea_braille(ventana, principal),
            menu_pantalla(ventana, principal), None, *menu_revision(ventana), None, *menu_hojas(ventana), None,
            (wx.ID_ANY, _("Cambiar entre el dib&ujo y la revisión\tF6"),
             lambda _e: ventana.SetStatusText(
                 cambiar_panel((ventana.vista, ventana.revision.panel), 1).GetName()))],
        **propios,
        _("A&ccesibilidad"): menu_accesibilidad(
            lambda: principal.elegir_apariencia(ventana), lambda: elegir_idioma(ventana, principal),
            lambda pasos: ventana.avisar(principal.apariencia.cambiar_letra(pasos))),
    }


def _acerca_de(ventana: "Ventana") -> None:
    wx.MessageBox(
        _("ImaBraille {version}\nGráficos táctiles para la Index Everest-D V5.\n\n"
          "Usa liblouis 3.40.0 para traducir a braille, con licencia LGPL 2.1 o posterior. "
          "El sonido usa sounddevice y PortAudio y el reconocimiento de texto, pywinrt, con "
          "licencia MIT. Las hojas de cálculo se leen con openpyxl y los dibujos SVG, con "
          "svgelements, los dos con licencia MIT. La copia en tinta y el PDF para papel "
          "microcapsulado usan reportlab, con licencia BSD. Los avisos y las licencias están en la "
          "carpeta «licencias» del programa.").format(version=__version__)
        + "\n\n" + _("Las fórmulas en código matemático usan MathCAT y latex2mathml, los dos con "
                    "licencia MIT.")
        + "\n\n" + _("Funciona con Dot Pad, mediante el SDK de Dot Incorporation."),
        _("Acerca de ImaBraille"), wx.OK, ventana)


def abrir_manual(ventana: wx.Window) -> None:
    """Abre el manual del idioma de la interfaz con su programa o, si no tiene, con el Bloc de notas."""
    ruta = ruta_manual(idioma_interfaz(), carpeta_programa())
    try:
        os.startfile(ruta)
    except OSError:
        try:
            subprocess.Popen(["notepad.exe", str(ruta)])
        except OSError as error:
            wx.MessageBox(
                _("No se ha podido abrir el manual ({ruta}): {error}. "
                  "Ábralo desde la carpeta del programa.").format(ruta=ruta, error=error),
                _("Manual"), wx.OK | wx.ICON_ERROR, ventana)


def menus_principales(ventana: "Ventana") -> dict[str, list[Elemento]]:
    """Menús de la ventana principal."""
    # Las ventanas que abren los asistentes también usan este módulo para sus menús.
    from imabraille.gui.aula.apertura import abrir_editor
    from imabraille.gui.aula.dialogo_alumnado import abrir_alumnado
    from imabraille.gui.aula.preferencias_biblioteca import elegir_biblioteca
    from imabraille.gui.aula.ventana_biblioteca import abrir_biblioteca
    from imabraille.gui.aula.ventana_registro import abrir_registro
    from imabraille.gui.dialogo_lote import convertir_lote
    from imabraille.gui.estadistica.asistente_estadistica import nuevo_grafico
    from imabraille.gui.geometria.asistente_figura import nueva_figura
    from imabraille.gui.graficas.asistente import nueva_grafica

    return {
        _("&Archivo"): [
            (wx.ID_OPEN, _("&Abrir imagen…\tCtrl+O"), lambda _e: ventana.archivo.abrir_imagen()),
            (wx.ID_ANY, _("Cargar &documento…\tCtrl+Shift+O"), lambda _e: ventana.archivo.cargar_documento()),
            (wx.ID_ANY, _("Abrir &proyecto…\tCtrl+Shift+P"), lambda _e: ventana.archivo.abrir_proyecto()),
            None,
            (wx.ID_SAVE, _("&Guardar proyecto\tCtrl+S"), lambda _e: ventana.archivo.guardar()),
            (wx.ID_SAVEAS, _("Guardar proyecto &como…\tCtrl+Shift+S"), lambda _e: ventana.archivo.guardar(True)),
            (wx.ID_ANY, _("Conver&tir documento\tF5"), lambda _e: ventana.documento.convertir()),
            # Sin atajo en el menú: Escape también quita la selección de la vista.
            (wx.ID_ANY, _("Vol&ver al documento (Escape)"), lambda _e: ventana.documento.volver()),
            (wx.ID_ANY, _("Convertir por &lotes…\tCtrl+B"), lambda _e: convertir_lote(ventana)),
            (wx.ID_ANY, _("&Exportar…\tCtrl+Shift+X"), lambda _e: ventana.salida.exportar()),
            (wx.ID_ANY, _("Exportar copia en ti&nta…\tCtrl+Shift+E"),
             lambda _e: ventana.salida.exportar_copia()),
            menu_microcapsulado(lambda: exportar_principal(ventana)),
            None,
            (wx.ID_PRINT, _("&Imprimir…\tCtrl+P"), lambda _e: ventana.salida.imprimir()),
            (wx.ID_ANY, _("Imprimir página de cali&bración…"), lambda _e: ventana.salida.calibrar()),
            None,
            (wx.ID_EXIT, _("&Salir\tCtrl+Q"), lambda _e: ventana.Close()),
        ],
        _("&Edición"): menu_edicion(ventana),
        _("&Ver"): [
            *menu_zoom(ventana),
            None,
            ("imagen", _("Mostrar &imagen\tCtrl+1"), ventana.cambiar_capas),
            ("puntos", _("Mostrar &puntos\tCtrl+2"), ventana.cambiar_capas),
            None,
            menu_linea_braille(ventana, ventana),
            menu_pantalla(ventana, ventana),
            None,
            *menu_revision(ventana),
            None,
            *menu_hojas(ventana),
            None,
            (wx.ID_FORWARD, _("&Siguiente panel\tF6"), lambda _e: ventana.cambiar_panel(1)),
            (wx.ID_BACKWARD, _("Panel ant&erior\tShift+F6"), lambda _e: ventana.cambiar_panel(-1)),
        ],
        _("&Texto"): [
            (wx.ID_ANY, _("&Tratamiento de textos…\tCtrl+T"), lambda _e: ventana.abrir_texto()),
        ],
        _("&Matemáticas"): [
            (wx.ID_ANY, _("&Nueva gráfica…\tCtrl+M"), lambda _e: nueva_grafica(ventana)),
            (wx.ID_ANY, _("Nueva &figura…\tCtrl+Shift+M"), lambda _e: nueva_figura(ventana)),
            (wx.ID_ANY, _("Nuevo gráfico &estadístico…\tCtrl+Alt+M"),
             lambda _e: nuevo_grafico(ventana)),
        ],
        _("Au&la"): [
            (wx.ID_ANY, _("&Alumnado…\tCtrl+Alt+A"), lambda _e: abrir_alumnado(ventana)),
            (wx.ID_ANY, _("Nueva &ficha…\tCtrl+Alt+F"), lambda _e: abrir_editor(ventana)),
            (wx.ID_ANY, _("A&brir ficha…"), lambda _e: abrir_editor(ventana, elegir=True)),
            None,
            (wx.ID_ANY, _("B&iblioteca…\tCtrl+Alt+B"), lambda _e: abrir_biblioteca(ventana)),
            menu_guardar_biblioteca(ventana, ventana, ventana.archivo),
            (wx.ID_ANY, _("&Preferencias de la biblioteca…"),
             lambda _e: elegir_biblioteca(ventana, ventana)),
            None,
            (wx.ID_ANY, _("&Registro de impresiones…\tCtrl+Alt+R"),
             lambda _e: abrir_registro(ventana)),
        ],
        _("A&ccesibilidad"): menu_accesibilidad(
            lambda: ventana.elegir_apariencia(ventana), lambda: elegir_idioma(ventana, ventana),
            lambda pasos: ventana.avisar(ventana.apariencia.cambiar_letra(pasos))),
        _("Ay&uda"): [
            (wx.ID_HELP, _("&Manual\tF1"), lambda _e: abrir_manual(ventana)),
            (wx.ID_ABOUT, _("&Acerca de ImaBraille"), lambda _e: _acerca_de(ventana)),
        ],
    }
