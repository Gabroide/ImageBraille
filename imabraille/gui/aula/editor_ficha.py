"""Editor de fichas de ejercicios: cabecera, lista de ejercicios, vista previa y copias."""

import random
from pathlib import Path
from typing import TYPE_CHECKING

import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.aula.controles import Lista, boton
from imabraille.gui.aula.controles_cabecera import ControlesCabecera
from imabraille.gui.aula.dialogo_ejercicio import DialogoEjercicio
from imabraille.gui.aula.dialogo_generar import DialogoGenerar
from imabraille.gui.aula.vista_previa import VistaPrevia
from imabraille.gui.dialogo_idioma import elegir_idioma
from imabraille.gui.dialogos_archivo import elegir_ruta, mostrar_error, preguntar_guardar
from imabraille.gui.menus import menu_accesibilidad, menu_guardar_biblioteca, poner_menus
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, interfaz
from imabraille.nucleo.biblioteca.entrada import Entrada
from imabraille.nucleo.biblioteca.propuesta import Trabajo
from imabraille.nucleo.fichas.filas import describir_material, fila_ejercicio
from imabraille.nucleo.fichas.formato import EXTENSION, guardar_ficha
from imabraille.nucleo.fichas.generacion import limpiar_nombre
from imabraille.nucleo.fichas.material import leer_material
from imabraille.nucleo.fichas.modelo import Ejercicio, ErrorFicha, Ficha, Material
from imabraille.nucleo.proyecto import leer_proyecto

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

TIPOS_FICHA = _("Ficha de ImaBraille ({patron})|{patron}").format(patron=f"*{EXTENSION}")


class EditorFicha(wx.Frame):
    """Usa la apariencia y la impresora de la ventana principal. `ruta` es la de su archivo."""

    def __init__(
        self, principal: "Ventana", ficha: Ficha | None = None, ruta: Path | None = None
    ) -> None:
        if ficha is not None:
            principal.opciones.papel.comprobar(ficha.pagina)
        super().__init__(principal, size=(900, 760))
        # Las órdenes de esta ventana no deben llegar a la principal.
        self.SetExtraStyle(self.GetExtraStyle() | wx.WS_EX_BLOCK_EVENTS)
        self._principal, self._ruta = principal, ruta
        self._entrada: Entrada | None = None  # la de la biblioteca de la que viene
        self._ejercicios = list(ficha.ejercicios) if ficha else []
        self._semilla = ficha.semilla if ficha else random.randrange(2**31)
        self._descripciones: dict[Material, str] = {}
        self._crear_menus()
        cuerpo = desplazable.ScrolledPanel(self)
        caja = wx.BoxSizer(wx.VERTICAL)
        self.cabecera = ControlesCabecera(
            cuerpo, caja, ficha, principal.pagina, principal.archivo.idiomas.tabla)
        self.lista = Lista(
            cuerpo, caja, _("Ejercici&os:"), 180, self.editar, self.eliminar, self.mover)
        botones = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        for texto, accion in (
            (_("Aña&dir…"), self.anadir), (_("Ed&itar…"), self.editar),
            (_("E&liminar"), self.eliminar), (_("Su&bir"), lambda: self.mover(-1)),
            (_("Ba&jar"), lambda: self.mover(1)), (_("&Vista previa…"), self.ver),
            (_("&Generar…"), self.generar),
        ):
            boton(cuerpo, botones, texto, accion)
        caja.Add(botones, 0, wx.EXPAND)
        cuerpo.SetSizer(caja)
        cuerpo.SetupScrolling()
        self.aviso = Aviso(self)
        exterior = wx.BoxSizer(wx.VERTICAL)
        exterior.Add(cuerpo, 1, wx.EXPAND)
        exterior.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(exterior)
        self.Bind(wx.EVT_CLOSE, self._al_cerrar)
        self._poner_lista(0)
        principal.apariencia.preparar(self)
        self._poner_titulo()
        self._guardado = self._estado()
        self.cabecera.titulo.SetFocus()

    # Construcción.
    def _crear_menus(self) -> None:
        principal = self._principal
        poner_menus(self, {
            _("&Archivo"): [
                (wx.ID_SAVE, _("&Guardar ficha\tCtrl+S"), lambda _e: self.guardar()),
                (wx.ID_SAVEAS, _("Guardar ficha &como…\tCtrl+Shift+S"),
                 lambda _e: self.guardar(elegir=True)),
                menu_guardar_biblioteca(self, principal),
                None,
                (wx.ID_ANY, _("&Vista previa…\tF5"), lambda _e: self.ver()),
                (wx.ID_PRINT, _("G&enerar, imprimir o exportar…\tCtrl+P"),
                 lambda _e: self.generar()),
                None,
                (wx.ID_CLOSE, _("Ce&rrar\tCtrl+W"), lambda _e: self.Close()),
            ],
            _("A&ccesibilidad"): menu_accesibilidad(
                lambda: principal.elegir_apariencia(self), lambda: elegir_idioma(self, principal),
                lambda pasos: self.avisar(principal.apariencia.cambiar_letra(pasos))),
        })

    # Ficha.
    def _estado(self) -> tuple[object, ...]:
        """Lo que hay en la ventana, para saber si ha cambiado."""
        return *self.cabecera.estado(), tuple(self._ejercicios)

    def ficha(self) -> Ficha:
        """La ficha escrita. Lanza `ErrorFicha` o `PaginaNoValida`."""
        return self.cabecera.ficha(tuple(self._ejercicios), self._semilla)

    def _ficha_o_aviso(self, con_ejercicios: bool = False) -> Ficha | None:
        try:
            ficha = self.ficha()
            if con_ejercicios and not ficha.ejercicios:
                raise ErrorFicha(_("La ficha no tiene ningún ejercicio. Use Añadir."))
        except ValueError as error:
            mostrar_error(self, _("La ficha no está completa"), error)
            titulo = self.cabecera.titulo
            (self.lista.control if titulo.GetValue().strip() else titulo).SetFocus()
            return None
        return ficha

    def avisar(self, texto: str) -> None:
        """Muestra y anuncia un mensaje, aunque se repita."""
        self.aviso.avisar("")
        self.aviso.avisar(texto)
        self.Layout()

    # Ejercicios.
    def _describir(self, material: Material) -> str:
        """Qué proyecto es. Se recuerda, porque leer un documento puede tardar."""
        if material not in self._descripciones:
            try:
                proyecto = leer_proyecto(leer_material(material), material.nombre)
                texto = describir_material(proyecto, self._principal.formulas, interfaz())
            except ValueError:
                texto = _("«{nombre}», que no se puede leer").format(nombre=material.nombre)
            self._descripciones[material] = texto
        return self._descripciones[material]

    def _filas(self) -> list[str]:
        return [
            fila_ejercicio(
                n, e, "" if e.material is None else self._describir(e.material), interfaz())
            for n, e in enumerate(self._ejercicios, 1)]

    def _poner_lista(self, elegido: int) -> None:
        self.lista.poner(self._filas(), elegido)

    def _pedir(
        self, ejercicio: Ejercicio | None, material: Material | None = None
    ) -> Ejercicio | None:
        try:
            pagina = self.cabecera.papel.pagina()
        except ValueError as error:
            mostrar_error(self, _("Papel no válido"), error)
            return None
        with DialogoEjercicio(
            self, self._principal, ejercicio, pagina, self._semilla, material
        ) as dialogo:
            nuevo = dialogo.ejercicio if dialogo.ShowModal() == wx.ID_OK else None
        self.lista.control.SetFocus()
        return nuevo

    def _elegido(self) -> int | None:
        if self.lista.elegido is None:
            self.avisar(_("No hay ningún ejercicio. Use Añadir."))
        return self.lista.elegido

    def anadir(self, material: Material | None = None) -> None:
        """Pide un ejercicio nuevo, que va al final, con el material ya puesto si se indica."""
        nuevo = self._pedir(None, material)
        if nuevo is not None:
            self._ejercicios.append(nuevo)
            self._poner_lista(len(self._ejercicios) - 1)
            self.avisar(_("Añadido el ejercicio {n}.").format(n=len(self._ejercicios)))

    def editar(self) -> None:
        """Abre el ejercicio elegido."""
        indice = self._elegido()
        nuevo = None if indice is None else self._pedir(self._ejercicios[indice])
        if nuevo is not None:
            self._descripciones.clear()  # el archivo puede haber cambiado
            self._ejercicios[indice] = nuevo
            self._poner_lista(indice)
            self.avisar(_("Cambiado el ejercicio {n}.").format(n=indice + 1))

    def eliminar(self) -> None:
        """Quita el ejercicio elegido, tras confirmarlo."""
        indice = self._elegido()
        if indice is None or wx.MessageBox(
            _("¿Eliminar el ejercicio {n}?").format(n=indice + 1), _("Eliminar ejercicio"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self) != wx.YES:
            return
        del self._ejercicios[indice]
        self._poner_lista(indice)
        self.lista.control.SetFocus()
        self.avisar(_("Eliminado el ejercicio {n}. Quedan: {quedan}.").format(
            n=indice + 1, quedan=len(self._ejercicios) or _("ninguno")))

    def mover(self, pasos: int) -> None:
        """Sube (-1) o baja (1) el ejercicio elegido."""
        indice = self._elegido()
        if indice is None:
            return
        destino = indice + pasos
        if not 0 <= destino < len(self._ejercicios):
            self.avisar(
                _("Ya es el primer ejercicio.") if pasos < 0 else _("Ya es el último ejercicio."))
            return
        self._ejercicios.insert(destino, self._ejercicios.pop(indice))
        self._poner_lista(destino)
        self.avisar(_("Ahora es el ejercicio {n} de {total}.").format(
            n=destino + 1, total=len(self._ejercicios)))

    # Copias.
    def ver(self) -> None:
        """Abre la vista previa."""
        ficha = self._ficha_o_aviso(con_ejercicios=True)
        if ficha is not None:
            with VistaPrevia(self, self._principal, ficha) as dialogo:
                dialogo.ShowModal()

    def generar(self) -> None:
        """Abre el diálogo que hace las copias."""
        ficha = self._ficha_o_aviso(con_ejercicios=True)
        if ficha is not None:
            with DialogoGenerar(
                self, self._principal, ficha, str(self._ruta or "")
            ) as dialogo:
                dialogo.ShowModal()

    # Archivo.
    def _poner_titulo(self) -> None:
        nombre = _("nueva")
        if self._ruta is not None or self._entrada is not None:
            nombre = self._entrada.datos.titulo if self._ruta is None else self._ruta.name
        self.SetTitle(_("Ficha: {nombre} - ImaBraille").format(nombre=nombre))

    def guardar(self, elegir: bool = False) -> bool:
        """Guarda la ficha y pide la ruta si no la hay. True si quedó guardada."""
        ficha = self._ficha_o_aviso()
        if ficha is None:
            return False
        ruta = self._ruta
        if ruta is None or elegir:
            ruta = elegir_ruta(
                self, _("Guardar ficha"), TIPOS_FICHA,
                limpiar_nombre(ficha.cabecera.titulo) + EXTENSION)
            if ruta is None:
                return False
        try:
            guardar_ficha(ficha, ruta)
        except (OSError, ValueError) as error:
            mostrar_error(self, _("No se pudo guardar la ficha"), error)
            return False
        self._ruta, self._guardado = ruta, self._estado()
        self._poner_titulo()
        self.avisar(_("Ficha guardada en {archivo}.").format(archivo=ruta.name))
        return True

    def trabajo(self) -> Trabajo | None:
        """La plantilla de la ficha, que es lo que se guarda en la biblioteca."""
        ficha = self._ficha_o_aviso(con_ejercicios=True)
        return None if ficha is None else Trabajo(ficha.cabecera.titulo, ficha, self._entrada)

    def poner_entrada(self, entrada: Entrada) -> None:
        """Recuerda de qué entrada de la biblioteca es; si no tiene archivo, ya está guardada."""
        self._entrada = entrada
        if self._ruta is None:
            self._guardado = self._estado()
        self._poner_titulo()

    def confirmar_cambios(self) -> bool:
        """Ofrece guardar los cambios. False si el usuario cancela o no se pudo guardar."""
        if self._estado() == self._guardado:
            return True
        respuesta = preguntar_guardar(
            self, _("Hay cambios sin guardar en la ficha. ¿Guardarlos?"))
        return respuesta == wx.ID_NO or (respuesta == wx.ID_YES and self.guardar())

    def _al_cerrar(self, evento: wx.CloseEvent) -> None:
        if evento.CanVeto() and not self.confirmar_cambios():
            evento.Veto()
            return
        self.Destroy()
