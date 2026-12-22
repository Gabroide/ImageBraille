"""Revisión de las imágenes: sus propuestas cambian los filtros, el tamaño y las tramas."""

from collections.abc import Callable
from dataclasses import replace

from imabraille.gui.dialogos_archivo import confirmar_perder_edicion
from imabraille.gui.historial import HistorialPropuestas
from imabraille.gui.revision import NoAplicable, Revisor
from imabraille.i18n import _
from imabraille.nucleo.ampliacion import ampliar
from imabraille.nucleo.filtros import OpcionesFiltro, Preajuste
from imabraille.nucleo.legibilidad.acciones import Accion, Ajustes, Aplicador, TipoAccion
from imabraille.nucleo.legibilidad.origen import Panel
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.regiones.modelo import Region, Trama


class RevisorImagen(Revisor):
    """El de la ventana principal. Control+Z deshace también los cambios de opciones."""

    def empezar(self) -> None:
        super().empezar()
        self._historial = HistorialPropuestas()
        self._editor.deshacer_propuesta = self._deshacer

    def mover(self, sentido: int) -> None:
        if self._principal.documento.visible:
            self._principal.avisar(
                _("Abra con Entrar una imagen del documento para recorrer sus hallazgos."))
        else:
            super().mover(sentido)

    def _motivo(self) -> str:
        ventana = self._principal
        if ventana.proceso is not None and not ventana.al_dia:
            return _("El cálculo no ha terminado. Espere un momento y repita la acción.")
        return super()._motivo()

    def _ajustar(self, accion: Accion) -> bool:
        ventana = self._principal
        if accion.tipo is TipoAccion.ABRIR:
            panel = ventana.rotulos if accion.panel is Panel.ROTULOS else ventana.regiones
            panel.lista.SetFocus()
            ventana.estado(panel.GetName())
            return False
        if accion.tipo is TipoAccion.ESCALAR:
            self._escalar(accion.factor)
            return True
        cambian = dict(accion.tramas)
        regiones = {
            r.identificador: r for r in ventana.resultado.texturas.regiones
            if r.identificador in cambian}
        aplicador = Aplicador(ventana.proceso.edicion, Ajustes(
            ventana.opciones.filtro(),
            tramas=tuple((i, r.trama) for i, r in regiones.items() if r.trama is not None)))
        aplicador.aplicar(accion)
        if accion.tipo is TipoAccion.SIMPLIFICAR:
            self._simplificar(aplicador)
        else:
            self._reasignar(aplicador, regiones)
        return True

    def _anotar(self, deshacer: Callable[[], None]) -> None:
        self._historial.anotar(self._principal.proceso.edicion, deshacer)

    def _deshacer(self) -> bool:
        """Deshace la última propuesta si es lo último que se ha hecho."""
        ventana = self._principal
        if not self._historial.deshacer(ventana.proceso.edicion):
            return False
        self.panel.avisar(_("Propuesta deshecha."))
        return True

    # Filtros.
    def _simplificar(self, aplicador: Aplicador) -> None:
        antes = self._principal.opciones.filtro()
        self._poner_simplificacion(aplicador.ajustes.filtro)
        if self._principal.opciones.filtro() == antes:
            raise NoAplicable(
                _("La simplificación y la longitud mínima ya están al máximo. Quite líneas a mano."))

        def deshacer() -> None:
            aplicador.deshacer()
            self._poner_simplificacion(aplicador.ajustes.filtro)

        self._anotar(deshacer)

    def _poner_simplificacion(self, filtro: OpcionesFiltro) -> None:
        """Solo cambia lo que cambia la propuesta: lo demás puede haberlo tocado el usuario."""
        opciones = self._principal.opciones
        opciones.aplicar_preajuste(Preajuste("", opciones.preproceso(), replace(
            opciones.filtro(),
            tolerancia_mm=min(filtro.tolerancia_mm, opciones.tolerancia.GetMax()),
            longitud_min_mm=min(filtro.longitud_min_mm, opciones.longitud.GetMax()))))

    # Tramas.
    def _reasignar(self, aplicador: Aplicador, regiones: dict[str, Region]) -> None:
        nuevas = dict(aplicador.ajustes.tramas)
        self._poner_tramas(regiones, nuevas)

        def deshacer() -> None:
            aplicador.deshacer()
            self._poner_tramas(regiones, dict(aplicador.ajustes.tramas))

        self._anotar(deshacer)

    def _poner_tramas(self, regiones: dict[str, Region], tramas: dict[str, Trama]) -> None:
        for identificador, region in regiones.items():
            self._principal.proceso.cambiar_region(region, trama=tramas.get(identificador))
        self._principal.recalcular()

    # Tamaño.
    def _escalar(self, factor: float) -> None:
        ventana, proceso = self._principal, self._principal.proceso
        if ventana.documento.editando is not None:
            raise NoAplicable(
                _("El tamaño de las imágenes de un documento no se cambia. Abra la imagen suelta."))
        if proceso.tamano_real:
            raise NoAplicable(
                _("El dibujo está a tamaño real. Quite esa opción en el panel de elementos "
                  "importados para poder cambiarlo."))
        nueva = ampliar(
            proceso.ampliacion, factor,
            [linea.puntos for linea in ventana.resultado.conservadas], proceso.ajustado,
            proceso.pagina)
        if nueva is None:
            raise NoAplicable(
                _("El dibujo ya ocupa toda la página y no se puede ampliar. "
                  "Use un papel más grande o quite elementos."))
        if not confirmar_perder_edicion(ventana, proceso.edicion):
            raise NoAplicable(_("No se ha cambiado nada."))
        self._cambiar_proceso(proceso.con_ampliacion(nueva))
        self._anotar(lambda: self._cambiar_proceso(proceso))

    def _cambiar_proceso(self, proceso: Proceso) -> None:
        historial = self._historial
        self._principal.poner_proceso(proceso)  # empieza de nuevo también la revisión
        self._historial = historial
        self._principal.recalcular()
