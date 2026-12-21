"""Lista de líneas detectadas con casillas para activarlas o desactivarlas a mano."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

import wx

from imabraille.i18n import N_, _, ngettext, pgettext, traducir
from imabraille.nucleo.filtros import OpcionesFiltro, motivo_descarte
from imabraille.nucleo.linea import Color, Linea
from imabraille.nucleo.preproceso import OpcionesPreproceso, Umbral
from imabraille.nucleo.proceso import Resultado
from imabraille.nucleo.trazado import ModoDeteccion

# Adjetivo de color concordado con «línea».
_COLORES = {
    Color.NEGRO_GRIS: pgettext("color de la línea", "negra o gris"),
    Color.ROJO: pgettext("color de la línea", "roja"),
    Color.VERDE: pgettext("color de la línea", "verde"),
    Color.AZUL: pgettext("color de la línea", "azul"),
    Color.AMARILLO: pgettext("color de la línea", "amarilla"),
    Color.OTROS: pgettext("color de la línea", "de otro color"),
}


class Orden(Enum):
    POSICION = N_("posición")
    LONGITUD = N_("longitud")


@dataclass(frozen=True)
class FilaLinea:
    """Una fila de la lista: número fijo de la línea, texto completo y estado."""

    numero: int
    identificador: str
    texto: str
    activada: bool


def _medida(mm: float) -> str:
    if mm >= 10:
        return f"{mm:.0f}"
    return f"{mm:.1f}".replace(".", ",")


def texto_fila(numero: int, linea: Linea, mm: float, motivo: str | None, manual: bool) -> str:
    """«Línea 12, horizontal, 45 milímetros, negra o gris, activada» y variantes."""
    if motivo is None:
        estado = _("activada a mano") if manual else _("activada")
    elif manual:
        estado = _("desactivada a mano")
    else:
        motivo = traducir(motivo)
        estado = _("desactivada, {motivo}").format(motivo=motivo[0].lower() + motivo[1:])
    return _("Línea {numero}, {orientacion}, {mm} milímetros, {color}, {estado}").format(
        numero=numero, orientacion=_(linea.orientacion.value), mm=_medida(mm),
        color=_COLORES[linea.color], estado=estado)


def filas_lista(
    lineas: list[Linea],
    filtro: OpcionesFiltro,
    escala: float,
    manuales: dict[str, bool],
    orden: Orden,
) -> list[FilaLinea]:
    """Filas de la lista. El número es la posición en la detección y no cambia al ordenar."""
    numeradas = list(enumerate(lineas, start=1))
    if orden is Orden.LONGITUD:
        numeradas.sort(key=lambda par: -par[1].longitud_px)
    filas = []
    for numero, linea in numeradas:
        motivo = motivo_descarte(linea, filtro, escala, manuales)
        manual = linea.identificador in manuales
        mm = linea.longitud_px * escala
        texto = texto_fila(numero, linea, mm, motivo, manual)
        filas.append(FilaLinea(numero, linea.identificador, texto, motivo is None))
    return filas


def consejo_sin_lineas(
    preproceso: OpcionesPreproceso, filtro: OpcionesFiltro, detectadas: int, conservadas: int
) -> str | None:
    """Qué ajuste probar cuando no sale ninguna línea, o None si alguna se convierte."""
    if conservadas:
        return None
    if detectadas:
        return (
            _("Se detectaron {n} líneas, pero los filtros las descartan todas. "
              "Pruebe a bajar la longitud mínima (ahora {longitud:g} mm) "
              "o el contraste mínimo (ahora {contraste:g}), "
              "o a marcar más orientaciones y colores.").format(
                n=detectadas, longitud=filtro.longitud_min_mm, contraste=filtro.contraste_min)
        )
    if preproceso.umbral is not Umbral.ADAPTATIVO:
        return _("No se detectó ninguna línea. Pruebe el umbral adaptativo o invertir colores.")
    if filtro.modo is not ModoDeteccion.BORDES_CANNY:
        return _("No se detectó ninguna línea. Pruebe la detección de bordes con Canny.")
    return _("No se detectó ninguna línea. Pruebe a bajar el suavizado o invertir colores.")


def texto_totales(resultado: Resultado) -> str:
    """Recuento de líneas, puntos y avisos para la barra de estado."""
    detectadas, conservadas = len(resultado.detectadas), len(resultado.conservadas)
    puntos, juntas = resultado.malla.contar(), len(resultado.conversion.avisos)
    return ", ".join((
        ngettext("{n} detectada", "{n} detectadas", detectadas).format(n=detectadas),
        ngettext("{n} convertida", "{n} convertidas", conservadas).format(n=conservadas),
        ngettext("{n} punto", "{n} puntos", puntos).format(n=puntos),
        ngettext("{n} aviso de líneas juntas", "{n} avisos de líneas juntas", juntas).format(n=juntas),
        _("{n} de claves").format(n=len(resultado.avisos_claves)),
        _("{n} de tramas").format(n=len(resultado.texturas.avisos))))


class PanelLineas(wx.Panel):
    """Lista con casillas, orden y botones para activar o desactivar todas."""

    def __init__(
        self,
        padre: wx.Window,
        al_cambiar_manuales: Callable[[], None],
        al_seleccionar: Callable[[str | None], None],
    ) -> None:
        super().__init__(padre, name=_("Panel de líneas"))
        self.manuales: dict[str, bool] = {}
        self._al_cambiar = al_cambiar_manuales
        self._al_seleccionar = al_seleccionar
        self._filas: list[FilaLinea] = []
        self._datos: tuple[list[Linea], OpcionesFiltro, float] | None = None

        caja = wx.StaticBoxSizer(wx.VERTICAL, self, pgettext("líneas de la imagen", "Líneas"))
        contenedor = caja.GetStaticBox()
        caja.Add(wx.StaticText(contenedor, label=_("&Ordenar por:")), 0, wx.ALL, 2)
        self.orden = wx.Choice(contenedor, choices=[_(o.value) for o in Orden])
        self.orden.SetSelection(0)
        caja.Add(self.orden, 0, wx.EXPAND | wx.ALL, 2)
        caja.Add(wx.StaticText(contenedor, label=_("&Lista de líneas:")), 0, wx.ALL, 2)
        self.lista = wx.CheckListBox(contenedor, size=(320, 150))
        caja.Add(self.lista, 1, wx.EXPAND | wx.ALL, 2)
        self.resumen = wx.StaticText(contenedor, label=_("Sin imagen."))
        caja.Add(self.resumen, 0, wx.ALL, 2)
        botones = (
            (_("&Activar todas"), lambda: self._todas(True)),
            (_("&Desactivar todas"), lambda: self._todas(False)),
            (_("&Quitar ajustes manuales"), self._quitar_manuales),
        )
        for etiqueta, accion in botones:
            boton = wx.Button(contenedor, label=etiqueta)
            boton.Bind(wx.EVT_BUTTON, lambda _e, a=accion: a())
            caja.Add(boton, 0, wx.EXPAND | wx.ALL, 2)
        self.SetSizer(caja)

        self.orden.Bind(wx.EVT_CHOICE, lambda _e: self._rellenar())
        self.lista.Bind(wx.EVT_CHECKLISTBOX, self._al_marcar)
        self.lista.Bind(wx.EVT_LISTBOX, self._al_elegir)

    def mostrar(self, lineas: list[Linea], filtro: OpcionesFiltro, escala: float) -> None:
        """Rellena la lista con el último resultado, conservando la fila elegida."""
        self._datos = (lineas, filtro, escala)
        self._rellenar()

    def vaciar(self) -> None:
        """Quita las líneas y los ajustes manuales (imagen nueva)."""
        self.manuales.clear()
        self._datos = None
        self._filas = []
        self.lista.Clear()
        self.resumen.SetLabel(_("Sin imagen."))

    def _rellenar(self) -> None:
        if self._datos is None:
            return
        elegida = self._elegida()
        orden = list(Orden)[self.orden.GetSelection()]
        self._filas = filas_lista(*self._datos, self.manuales, orden)
        self.lista.Set([f.texto for f in self._filas])
        for posicion, fila in enumerate(self._filas):
            self.lista.Check(posicion, fila.activada)
            if fila.identificador == elegida:
                self.lista.SetSelection(posicion)
        activadas = sum(f.activada for f in self._filas)
        self.resumen.SetLabel(_("{activadas} de {total} líneas activadas.").format(
            activadas=activadas, total=len(self._filas)))

    def _elegida(self) -> str | None:
        posicion = self.lista.GetSelection()
        if posicion == wx.NOT_FOUND or posicion >= len(self._filas):
            return None
        return self._filas[posicion].identificador

    def _al_marcar(self, evento: wx.CommandEvent) -> None:
        fila = self._filas[evento.GetInt()]
        self.manuales[fila.identificador] = self.lista.IsChecked(evento.GetInt())
        self._rellenar()
        self._al_cambiar()

    def _al_elegir(self, _evento: wx.CommandEvent) -> None:
        self._al_seleccionar(self._elegida())

    def _todas(self, activar: bool) -> None:
        for fila in self._filas:
            self.manuales[fila.identificador] = activar
        self._rellenar()
        self._al_cambiar()

    def _quitar_manuales(self) -> None:
        self.manuales.clear()
        self._rellenar()
        self._al_cambiar()
