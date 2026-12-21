"""Páginas escaneadas de un PDF: elegir páginas y motor, progreso cancelable y revisión."""

import threading
from collections.abc import Sequence
from pathlib import Path

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.cancelacion import Cancelado, comprobar_bandera
from imabraille.nucleo.lectura.escaneado import PaginaReconocida, reconocer
from imabraille.nucleo.lectura.modelo import BloqueDocumento
from imabraille.nucleo.lectura.pdf import paginas_sin_texto
from imabraille.nucleo.lectura.revision import componer, leer_texto, mover
from imabraille.nucleo.rotulos.ocr import (
    ErrorOcr,
    ReconocedorTexto,
    ReconocedorWindows,
    idioma_ocr,
    idiomas_instalados,
)
from imabraille.nucleo.rotulos.tesseract import ReconocedorTesseract, tesseract_disponible

Motor = tuple[str, ReconocedorTexto | None, str]  # nombre, reconocedor (None si falta) y nota


def reconocer_escaneadas(
    padre: wx.Window, ruta: Path, idioma: str
) -> dict[int, list[BloqueDocumento]]:
    """Bloques revisados de cada página reconocida; vacío si no hay o no se quiere OCR."""
    try:
        numeros = paginas_sin_texto(ruta)
    except (OSError, ValueError, RuntimeError):
        return {}  # la carga explicará el error
    if not numeros:
        return {}
    with DialogoPaginas(padre, numeros, _motores(idioma)) as dialogo:
        if dialogo.ShowModal() != wx.ID_OK or not dialogo.elegidas():
            return {}
        elegidas, reconocedor = dialogo.elegidas(), dialogo.reconocedor()
    paginas = _reconocer(padre, ruta, elegidas, reconocedor)
    if not paginas:
        return {}
    with DialogoRevision(padre, paginas) as dialogo:
        return dialogo.resultado if dialogo.ShowModal() == wx.ID_OK else {}


def _motores(idioma: str) -> list[Motor]:
    try:
        codigo, aviso = idioma_ocr(idioma, idiomas_instalados())
        windows: Motor = (_("OCR de Windows"), ReconocedorWindows(codigo), traducir(aviso or ""))
    except ErrorOcr as error:
        windows = (_("OCR de Windows"), None, traducir(str(error)))
    tesseract: Motor = (
        ("Tesseract", ReconocedorTesseract(idioma), "") if tesseract_disponible() else
        ("Tesseract", None, _("Tesseract no está instalado: el manual explica cómo instalarlo.")))
    return [windows, tesseract]


class DialogoPaginas(wx.Dialog):
    """Páginas que se reconocen (todas marcadas al empezar) y motor de reconocimiento."""

    def __init__(self, padre: wx.Window, numeros: Sequence[int], motores: list[Motor]) -> None:
        super().__init__(padre, title=_("Reconocer páginas escaneadas"))
        self._numeros, self._motores = list(numeros), motores
        caja = wx.BoxSizer(wx.VERTICAL)
        caja.Add(wx.StaticText(self, label=_(
            "Estas páginas no tienen texto. &Marque las que quiera reconocer con OCR:")),
            0, wx.ALL, 8)
        self._paginas = wx.CheckListBox(
            self, choices=[_("Página {n}").format(n=n) for n in numeros], size=(300, 150))
        self._paginas.SetCheckedItems(range(len(numeros)))
        caja.Add(self._paginas, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        self._motor = wx.RadioBox(
            self, label=_("Motor de reconocimiento"), choices=[m[0] for m in motores],
            style=wx.RA_SPECIFY_ROWS)
        for i, (_nombre, reconocedor, _nota) in enumerate(motores):
            self._motor.EnableItem(i, reconocedor is not None)
        disponibles = [i for i, m in enumerate(motores) if m[1] is not None]
        if disponibles:
            self._motor.SetSelection(disponibles[0])
        caja.Add(self._motor, 0, wx.EXPAND | wx.ALL, 8)
        notas = "\n".join(f"{m[0]}: {m[2]}" for m in motores if m[2])
        if notas:
            caja.Add(wx.StaticText(self, label=notas), 0, wx.LEFT | wx.RIGHT, 8)
        botones = wx.StdDialogButtonSizer()
        aceptar = wx.Button(self, wx.ID_OK, _("&Reconocer"))
        aceptar.Enable(bool(disponibles))
        botones.AddButton(aceptar)
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("&No reconocer")))
        botones.Realize()
        caja.Add(botones, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        self.SetSizerAndFit(caja)
        self._paginas.SetFocus()

    def elegidas(self) -> list[int]:
        """Números de las páginas marcadas."""
        return [self._numeros[i] for i in self._paginas.GetCheckedItems()]

    def reconocedor(self) -> ReconocedorTexto:
        """El del motor elegido, que siempre está disponible."""
        reconocedor = self._motores[self._motor.GetSelection()][1]
        assert reconocedor is not None
        return reconocedor


def _reconocer(
    padre: wx.Window, ruta: Path, numeros: list[int], reconocedor: ReconocedorTexto
) -> list[PaginaReconocida]:
    """Reconoce en un hilo con un diálogo de progreso; vacío si se cancela o falla."""
    cancelar = threading.Event()
    hechas = [0]
    salida: list[list[PaginaReconocida] | Exception] = []

    def trabajar() -> None:
        try:
            salida.append(reconocer(ruta, numeros, reconocedor, comprobar_bandera(
                cancelar.is_set), lambda hecho, _total: hechas.__setitem__(0, hecho)))
        except Exception as error:  # noqa: BLE001 (se trata en el hilo de la interfaz)
            salida.append(error)

    hilo = threading.Thread(target=trabajar, name="ocr-pdf", daemon=True)
    hilo.start()
    progreso = wx.ProgressDialog(
        _("Reconocimiento de texto"), _texto_progreso(numeros, 0), len(numeros), padre,
        wx.PD_APP_MODAL | wx.PD_CAN_ABORT | wx.PD_AUTO_HIDE | wx.PD_ELAPSED_TIME)
    try:
        while hilo.is_alive():
            hecho = min(hechas[0], len(numeros) - 1)
            if not progreso.Update(hecho, _texto_progreso(numeros, hecho))[0]:
                cancelar.set()
            wx.MilliSleep(100)
    finally:
        progreso.Destroy()
    resultado = salida[0]
    if isinstance(resultado, Cancelado):
        return []
    if isinstance(resultado, ErrorOcr):
        mostrar_error(padre, _("No se puede reconocer el texto"), resultado)
        return []
    if isinstance(resultado, Exception):
        raise resultado
    return resultado


def _texto_progreso(numeros: list[int], hechas: int) -> str:
    return _("Reconociendo la página {n} ({hechas} de {total} terminadas)…").format(
        n=numeros[hechas], hechas=hechas, total=len(numeros))


class DialogoRevision(wx.Dialog):
    """Texto de cada página, editable, con sus palabras dudosas; F7 y Mayús+F7 las recorren."""

    def __init__(self, padre: wx.Window, paginas: list[PaginaReconocida]) -> None:
        super().__init__(padre, title=_("Revisar el texto reconocido"),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.resultado: dict[int, list[BloqueDocumento]] = {}
        self._paginas, self._indice = paginas, 0
        self._texto_actual, self._zonas = "", []
        caja = wx.BoxSizer(wx.VERTICAL)
        self._etiqueta = wx.StaticText(self)
        self._texto = wx.TextCtrl(self, size=(640, 360), style=wx.TE_MULTILINE)
        etiqueta_lista = wx.StaticText(self, label=_("&Palabras dudosas:"))
        self._lista = wx.ListBox(self, size=(640, 110))
        ayuda = wx.StaticText(self, label=_(
            "F7: siguiente palabra dudosa; Mayús+F7: la anterior. Un párrafo por línea, «# » "
            "delante de un título y «- » delante de un elemento de lista."))
        ayuda.Wrap(640)
        self._aviso = Aviso(self)
        for control, proporcion in ((self._etiqueta, 0), (self._texto, 1), (etiqueta_lista, 0),
                                    (self._lista, 0), (ayuda, 0), (self._aviso, 0)):
            caja.Add(control, proporcion, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)
        botones = wx.StdDialogButtonSizer()
        botones.AddButton(wx.Button(self, wx.ID_OK, _("&Aceptar página")))
        botones.AddButton(wx.Button(self, wx.ID_CANCEL))
        botones.Realize()
        caja.Add(botones, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        self.SetSizerAndFit(caja)
        self._texto.Bind(wx.EVT_TEXT, self._al_cambiar)
        self._lista.Bind(wx.EVT_LISTBOX, lambda _e: self._ir(self._lista.GetSelection(), False))
        self._lista.Bind(wx.EVT_LISTBOX_DCLICK, lambda _e: self._ir(self._lista.GetSelection()))
        self.Bind(wx.EVT_CHAR_HOOK, self._tecla)
        self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
        self.Bind(wx.EVT_BUTTON, self._cancelar, id=wx.ID_CANCEL)
        self._mostrar()

    def _mostrar(self) -> None:
        pagina = self._paginas[self._indice]
        texto, self._zonas = componer(pagina.bloques, pagina.dudosas, _("Imagen"))
        self._texto_actual = texto
        self._etiqueta.SetLabel(_("&Texto de la página {n} ({i} de {total}):").format(
            n=pagina.numero, i=self._indice + 1, total=len(self._paginas)))
        self._texto.ChangeValue(texto)
        self._poner_lista()
        self._texto.SetInsertionPoint(0)
        self._texto.SetFocus()

    def _al_cambiar(self, _evento: wx.CommandEvent) -> None:
        nuevo = self._texto.GetValue()
        self._zonas = mover(self._texto_actual, nuevo, self._zonas)
        self._texto_actual = nuevo
        self._poner_lista()

    def _poner_lista(self) -> None:
        self._lista.Set([self._texto_actual[a:b] for a, b in self._zonas])

    def _tecla(self, evento: wx.KeyEvent) -> None:
        if evento.GetKeyCode() != wx.WXK_F7 or evento.ControlDown() or evento.AltDown():
            evento.Skip()
            return
        if not self._zonas:
            self._avisar(_("No quedan palabras dudosas en esta página."))
            return
        desde, hasta = (_logica(self._texto_actual, p) for p in self._texto.GetSelection())
        if evento.ShiftDown():
            anteriores = [i for i, (a, _b) in enumerate(self._zonas) if a < desde]
            self._ir(anteriores[-1] if anteriores else len(self._zonas) - 1)
        else:
            siguientes = [i for i, (a, _b) in enumerate(self._zonas) if a >= hasta]
            self._ir(siguientes[0] if siguientes else 0)

    def _ir(self, indice: int, foco: bool = True) -> None:
        """Selecciona la palabra dudosa en el texto y la anuncia."""
        if not 0 <= indice < len(self._zonas):
            return
        a, b = self._zonas[indice]
        self._texto.SetSelection(_fisica(self._texto_actual, a), _fisica(self._texto_actual, b))
        self._lista.SetSelection(indice)
        if foco:
            self._texto.SetFocus()
            self._avisar(_("«{palabra}», dudosa {i} de {total}.").format(
                palabra=self._texto_actual[a:b], i=indice + 1, total=len(self._zonas)))

    def _avisar(self, texto: str) -> None:
        # Un espacio al final hace que se repita el anuncio si el texto no cambia.
        self._aviso.avisar(texto + " " if texto == self._aviso.GetLabelText() else texto)

    def _aceptar(self, _evento: wx.CommandEvent) -> None:
        pagina = self._paginas[self._indice]
        self.resultado[pagina.numero] = leer_texto(self._texto_actual, pagina.imagenes)
        self._indice += 1
        if self._indice == len(self._paginas):
            self.EndModal(wx.ID_OK)
        else:
            self._mostrar()

    def _cancelar(self, _evento: wx.CommandEvent) -> None:
        if wx.MessageBox(
                _("¿Descartar el texto reconocido? El documento se cargará sin él."),
                _("Revisar el texto reconocido"), wx.YES_NO | wx.NO_DEFAULT, self) == wx.YES:
            self.EndModal(wx.ID_CANCEL)


def _fisica(texto: str, posicion: int) -> int:
    """Posición en el control: Windows cuenta cada salto de línea como dos caracteres."""
    return posicion + texto.count("\n", 0, posicion)


def _logica(texto: str, fisica: int) -> int:
    saltos = 0
    for i, letra in enumerate(texto):
        if i + saltos >= fisica:
            return i
        saltos += letra == "\n"
    return len(texto)
