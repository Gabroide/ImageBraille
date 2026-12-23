"""Ventana del registro de impresiones: consultar, sumar hojas, reimprimir y exportar."""

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.aula.apertura import abrir_editor
from imabraille.gui.aula.controles import Lista, agregar, boton
from imabraille.gui.aula.dialogo_reimprimir import DialogoReimprimir
from imabraille.gui.aula.filtros_registro import FiltrosRegistro
from imabraille.gui.aula.preferencias_registro import DialogoPreferenciasRegistro
from imabraille.gui.dialogo_idioma import elegir_idioma
from imabraille.gui.dialogos_archivo import elegir_ruta, mostrar_error
from imabraille.gui.menus import menu_accesibilidad, poner_menus
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, interfaz, traducir
from imabraille.impresion.reimpresion import Reimpresion
from imabraille.nucleo.aula.alumnado import leer_alumnos, leer_grupos
from imabraille.nucleo.aula.base_datos import ErrorAula, conectar
from imabraille.nucleo.aula.exportar_registro import exportar_csv, exportar_xlsx
from imabraille.nucleo.aula.filas_registro import (
    contar_anotaciones, describir_totales, fila_anotacion, resumir_totales,
)
from imabraille.nucleo.aula.registro import Anotacion, consultar
from imabraille.nucleo.fichas.formato import EXTENSION as EXTENSION_FICHA
from imabraille.nucleo.proyecto import EXTENSION

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

TIPOS_CSV = _("Tabla CSV (*.csv)|*.csv")
TIPOS_XLSX = _("Libro de Excel (*.xlsx)|*.xlsx")


def abrir_registro(principal: "Ventana") -> None:
    """Muestra la ventana o vuelve a la que ya está abierta."""
    for ventana in principal.GetChildren():
        if isinstance(ventana, VentanaRegistro):
            ventana.Iconize(False)
            ventana.Raise()
            ventana.actualizar()
            return
    ventana = VentanaRegistro(principal)
    ventana.Show()
    ventana.actualizar()


class VentanaRegistro(wx.Frame):
    """Entrar en la lista reimprime. Los filtros valen para la lista, los totales y la exportación."""

    def __init__(self, principal: "Ventana") -> None:
        super().__init__(
            principal, title=_("Registro de impresiones - ImaBraille"), size=(960, 720))
        # Las órdenes de esta ventana no deben llegar a la principal.
        self.SetExtraStyle(self.GetExtraStyle() | wx.WS_EX_BLOCK_EVENTS)
        self._principal = principal
        self.anotaciones: list[Anotacion] = []
        poner_menus(self, {
            _("&Archivo"): [
                (wx.ID_REFRESH, _("Ac&tualizar la lista\tF5"), lambda _e: self.actualizar()),
                None,
                (wx.ID_CLOSE, _("Ce&rrar\tCtrl+W"), lambda _e: self.Close()),
            ],
            _("A&ccesibilidad"): menu_accesibilidad(
                lambda: principal.elegir_apariencia(self), lambda: elegir_idioma(self, principal),
                lambda pasos: self.avisar(principal.apariencia.cambiar_letra(pasos))),
        })
        fondo = wx.Panel(self)
        caja = wx.BoxSizer(wx.VERTICAL)
        self.filtros = FiltrosRegistro(fondo, self.actualizar)
        caja.Add(self.filtros, 0, wx.EXPAND | wx.ALL, 8)
        self.aviso = Aviso(fondo)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        pestanas = wx.Notebook(fondo)
        for titulo, llenar in (
            (_("Impresiones"), self._crear_lista), (_("Totales"), self._crear_totales)):
            hoja = wx.Panel(pestanas)
            dentro = wx.BoxSizer(wx.VERTICAL)
            llenar(hoja, dentro)
            hoja.SetSizer(dentro)
            pestanas.AddPage(hoja, titulo)
        caja.Add(pestanas, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        botones = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        boton(fondo, botones, _("&Reimprimir…"), self.reimprimir)
        boton(fondo, botones, _("Abrir el pro&yecto original"), self.abrir_proyecto)
        boton(fondo, botones, _("E&xportar la lista…"), self.exportar)
        boton(fondo, botones, _("Pre&ferencias…"), self.elegir_preferencias)
        caja.Add(botones, 0, wx.EXPAND | wx.ALL, 4)
        fondo.SetSizer(caja)
        principal.apariencia.preparar(self)
        self.lista.control.SetFocus()

    def _crear_lista(self, hoja: wx.Window, caja: wx.Sizer) -> None:
        self.lista = Lista(hoja, caja, _("I&mpresiones, primero las últimas:"), 300, self.reimprimir)

    def _crear_totales(self, hoja: wx.Window, caja: wx.Sizer) -> None:
        # Un texto de solo lectura se recorre por líneas y se puede copiar.
        self.totales = agregar(
            hoja, caja, _("&Totales de hojas:"), wx.TextCtrl, 1,
            style=wx.TE_MULTILINE | wx.TE_READONLY)

    def avisar(self, texto: object) -> None:
        """Muestra un mensaje y lo anuncia, aunque se repita."""
        self.aviso.avisar("")
        self.aviso.avisar(traducir(texto))
        self.aviso.Wrap(self.GetClientSize().width - self.FromDIP(32))
        self.aviso.GetParent().Layout()

    # Consulta.
    def actualizar(self) -> None:
        """Lee el registro con los filtros elegidos y anuncia cuánto hay y las hojas."""
        try:
            filtros = self.filtros.leer()
            with conectar() as base:
                alumnos, grupos = leer_alumnos(base), leer_grupos(base)
                impresoras = {a.impresora for a in consultar(base)}
                anotaciones = consultar(base, filtros)
        except (ErrorAula, OSError) as error:
            # Sin lista, para que no parezca el resultado de lo que se ha pedido.
            self._mostrar([])
            self.avisar(error if isinstance(error, ErrorAula) else _(
                "No se puede leer el registro. {error}").format(error=error))
            return
        self.filtros.poner(alumnos, grupos, impresoras)
        self._mostrar(anotaciones)
        resumen = traducir(resumir_totales(anotaciones, date.today()))
        self.avisar(
            f"{traducir(contar_anotaciones(len(anotaciones)))} {resumen}" if anotaciones else resumen)

    def _mostrar(self, anotaciones: list[Anotacion]) -> None:
        anterior, hoy = self._elegida(), date.today()
        ids = [a.id for a in anotaciones]
        lugar = ids.index(anterior.id) if anterior is not None and anterior.id in ids else 0
        self.anotaciones = anotaciones
        self.lista.poner([traducir(fila_anotacion(a, hoy)) for a in anotaciones], lugar)
        self.totales.ChangeValue(traducir(describir_totales(anotaciones, hoy)))

    def _elegida(self) -> Anotacion | None:
        lugar = self.lista.elegido
        return None if lugar is None else self.anotaciones[lugar]

    def _exigir_elegida(self) -> Anotacion | None:
        """La anotación elegida, o None tras avisar de que no hay ninguna."""
        anotacion = self._elegida()
        if anotacion is None:
            self.avisar(_("No hay ninguna impresión elegida."))
        return anotacion

    # Órdenes.
    def reimprimir(self) -> None:
        """Envía otra vez los mismos bytes, tras confirmarlo."""
        anotacion = self._exigir_elegida()
        if anotacion is None:
            return
        try:
            reimpresion = Reimpresion.de(anotacion)
            dialogo = DialogoReimprimir(self, self._principal, reimpresion)
        except (OSError, ValueError) as error:
            mostrar_error(self, _("No se puede reimprimir"), error)
            return
        with dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return
        self.actualizar()
        self.avisar(_("Trabajo enviado."))

    def abrir_proyecto(self) -> None:
        """Abre el archivo del que salió, tal como está ahora."""
        anotacion = self._exigir_elegida()
        if anotacion is None:
            return
        ruta = Path(anotacion.ruta)
        if not anotacion.ruta:
            self.avisar(_("Se imprimió sin guardar el proyecto: no hay archivo que abrir."))
        elif not ruta.is_file():
            self.avisar(_("El archivo ya no está en su sitio: {archivo}.").format(archivo=ruta))
        elif ruta.suffix.lower() == EXTENSION_FICHA:
            abrir_editor(self._principal, ruta=ruta)
        elif ruta.suffix.lower() == EXTENSION:
            self._principal.Raise()
            self._principal.archivo.abrir_proyecto(ruta)
        else:
            self.avisar(_(
                "Salió de un archivo que no es un proyecto. Ábralo desde el menú Archivo de la "
                "ventana principal: {archivo}.").format(archivo=ruta))

    def exportar(self) -> None:
        """Guarda la lista en CSV o XLSX. Se propone sin nombres."""
        if not self.anotaciones:
            self.avisar(_("No hay nada que exportar."))
            return
        modos = (
            (_("Excel (XLSX), sin nombres de alumnos ni de docentes"), True, True),
            (_("CSV, sin nombres de alumnos ni de docentes"), False, True),
            (_("Excel (XLSX), con los nombres"), True, False),
            (_("CSV, con los nombres"), False, False))
        with wx.SingleChoiceDialog(
            self, _("¿Cómo se exporta la lista?"), _("Exportar el registro"),
            [texto for texto, _excel, _anonimo in modos],
        ) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            _texto, excel, anonimo = modos[dialogo.GetSelection()]
        ruta = elegir_ruta(
            self, _("Exportar el registro"), TIPOS_XLSX if excel else TIPOS_CSV,
            _("registro") + (".xlsx" if excel else ".csv"))
        if ruta is None:
            return
        try:
            nombres = None
            if anonimo:
                with conectar() as base:
                    nombres = [alumno.nombre for alumno in leer_alumnos(base)]
            (exportar_xlsx if excel else exportar_csv)(self.anotaciones, ruta, nombres, interfaz())
        except (ErrorAula, OSError) as error:
            mostrar_error(self, _("No se pudo exportar"), error)
            return
        self.avisar(_("Exportado a {archivo}.").format(archivo=ruta.name))

    def elegir_preferencias(self) -> None:
        """Copias exactas, meses de conservación y borrado de lo antiguo."""
        with DialogoPreferenciasRegistro(self, self._principal) as dialogo:
            dialogo.ShowModal()
        self.actualizar()
