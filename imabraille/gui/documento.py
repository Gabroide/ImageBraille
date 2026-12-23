"""Trabajo con un documento: opciones, edición de cada imagen, conversión y salida."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.errores import texto_inesperado
from imabraille.gui.panel_documento import PanelDocumento, filas_documento
from imabraille.gui.tarea import Tarea
from imabraille.i18n import _, ngettext, traducir
from imabraille.impresion.exportadores import FORMATOS_IMAGEN
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.conversion_documento import (
    AjustesImagen,
    ConversorDocumento,
    EstadoDocumento,
    ResultadoDocumento,
)
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.filtros import PREAJUSTES
from imabraille.nucleo.lectura.modelo import Documento
from imabraille.nucleo.legibilidad.perfiles import PERFILES
from imabraille.nucleo.legibilidad.revision import revisar
from imabraille.nucleo.pagina import PaginaNoValida

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

SIN_CONVERTIR = _("Sin convertir. Pulse F5.")


class TrabajoDocumento:
    """Une el panel de documento con el editor de imagen de la ventana principal."""

    def __init__(self, ventana: "Ventana") -> None:
        self._ventana = ventana
        self.panel = PanelDocumento(
            ventana, self.alternar, self.editar, self._al_cambiar_opciones, self.convertir)
        self.panel.Hide()
        self._conversor: ConversorDocumento | None = None
        self._estado: EstadoDocumento | None = None
        self._convertido: tuple[EstadoDocumento, ResultadoDocumento] | None = None
        self.editando: int | None = None  # imagen abierta en el editor
        self.tarea = Tarea(
            self._calcular, lambda: ventana.estado(_("Convirtiendo el documento…")),
            self._al_terminar, self._al_fallar, wx.CallAfter, espera=0)

    @property
    def abierto(self) -> bool:
        return self._conversor is not None

    @property
    def visible(self) -> bool:
        """Si se ve el panel de documento y no el editor de una de sus imágenes."""
        return self.abierto and self.editando is None

    @property
    def contenido(self) -> Documento:
        return self._conversor.documento

    def estado(self) -> EstadoDocumento:
        """Estado actual, con la imagen que se edita. Lanza `ValueError` si no es válida."""
        if self.editando is None:
            return self._estado
        return self._estado.con_imagen(self.editando, self._ajustes_editor())

    def _ajustes_editor(self) -> AjustesImagen:
        ventana, edicion = self._ventana, self._ventana.proceso.edicion
        return AjustesImagen(
            self._estado.imagenes[self.editando].incluida, ventana.opciones.preproceso(),
            ventana.opciones.filtro(), dict(ventana.lineas.manuales),
            edicion.borrados, edicion.anadidos)

    # Abrir y cerrar.
    def mostrar(self, documento: Documento, estado: EstadoDocumento) -> None:
        """Empieza a trabajar con otro documento."""
        self.cerrar()
        self._conversor, self._estado = ConversorDocumento(documento), estado
        self.panel.poner_documento(estado)
        self._ventana.poner_pagina(estado.pagina)
        self._ventana.quitar_proceso()
        self._actualizar()
        self._ventana.ver_documento(True)
        self.panel.lista.SetFocus()
        bloques, imagenes, avisos = map(
            len, (documento.bloques, estado.imagenes, documento.avisos))
        self._ventana.avisar(
            _("Documento cargado: {bloques}, {imagenes}, {avisos}. Pulse F5 para convertirlo.").format(
                bloques=ngettext("{n} bloque", "{n} bloques", bloques).format(n=bloques),
                imagenes=ngettext("{n} imagen", "{n} imágenes", imagenes).format(n=imagenes),
                avisos=ngettext("{n} aviso", "{n} avisos", avisos).format(n=avisos)))

    def cerrar(self) -> None:
        """Deja el documento y vuelve a los paneles de imagen."""
        self.tarea.cancelar()
        self._conversor = self._estado = self._convertido = self.editando = None
        self._ventana.opciones.papel.activar(True)
        self._ventana.ver_documento(False)

    def _actualizar(self) -> None:
        """Pone al día la lista y el resumen."""
        self.panel.poner_filas(filas_documento(
            self.contenido, self._estado, lambda i: self._conversor.puntos(i, self._estado)))
        resultado = self._resultado()
        self.panel.resumen.ChangeValue(traducir(resultado.resumen()) if resultado else "\n".join(
            [SIN_CONVERTIR, *map(traducir, self.contenido.avisos)]))

    def _resultado(self) -> ResultadoDocumento | None:
        """Resultado de la última conversión si nada ha cambiado desde entonces."""
        if self._convertido is None or self._convertido[0] != self._estado:
            return None
        return self._convertido[1]

    def _cambiar(self, estado: EstadoDocumento) -> None:
        if estado != self._estado:
            self.tarea.cancelar()
            self._estado = estado
        self._actualizar()

    # Opciones.
    def _al_cambiar_opciones(self) -> None:
        panel = self.panel
        try:
            pagina = panel.papel.pagina()
        except PaginaNoValida as error:
            panel.avisar(_("Papel no válido: {error}").format(error=traducir(error)))
            return
        estado = replace(self._estado, tabla=list(Tabla)[panel.tabla.GetSelection()])
        preajuste = list(PREAJUSTES)[panel.preajuste.GetSelection()]
        if preajuste != estado.preajuste:
            estado = estado.con_preajuste(preajuste)
        if pagina != estado.pagina:
            if any(ajustes.editada for ajustes in estado.imagenes) and wx.MessageBox(
                _("Cambiar el papel o la distancia borra los puntos editados a mano en las "
                  "imágenes. ¿Continuar?"), _("Confirmar"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self._ventana,
            ) != wx.YES:
                panel.papel.poner(estado.pagina)
            else:
                estado = estado.con_pagina(pagina)
                self._ventana.poner_pagina(pagina)
        self._cambiar(estado)

    def alternar(self, indice: int) -> None:
        """Incluye la imagen si estaba omitida, y al revés."""
        ajustes = self._estado.imagenes[indice]
        self._cambiar(self._estado.con_imagen(
            indice, replace(ajustes, incluida=not ajustes.incluida)))
        aviso = _("Imagen {n} omitida.") if ajustes.incluida else _("Imagen {n} incluida.")
        self._ventana.avisar(aviso.format(n=indice + 1))

    # Editor de imagen.
    def editar(self, indice: int) -> None:
        """Abre la imagen en el editor con sus ajustes."""
        ventana, ajustes = self._ventana, self._estado.imagenes[indice]
        try:
            proceso = ajustes.crear_proceso(
                self._conversor.imagenes[indice], indice + 1, self._estado.pagina)
            ventana.poner_opciones(self._estado.pagina, ajustes.preproceso, ajustes.filtro)
        except ValueError as error:
            mostrar_error(ventana, _("No se puede abrir la imagen"), error)
            return
        self.tarea.cancelar()
        self.editando = indice
        ventana.opciones.papel.activar(False)
        ventana.ver_documento(False)
        ventana.mostrar_proceso(proceso, ajustes.manuales)
        ventana.archivo.poner_titulo()
        ventana.vista.SetFocus()

    def volver(self) -> None:
        """Guarda los ajustes de la imagen y vuelve a la lista de bloques."""
        if self.editando is None:
            return
        ventana, indice = self._ventana, self.editando
        try:
            estado = self.estado()
        except ValueError as error:
            mostrar_error(ventana, _("Opciones de la imagen no válidas"), error)
            return
        if ventana.al_dia and ventana.resultado is not None:
            self._conversor.recordar(indice, estado.imagenes[indice], ventana.resultado)
        self.editando = None
        ventana.opciones.papel.activar(True)
        ventana.quitar_proceso()
        self._cambiar(estado)
        ventana.ver_documento(True)
        ventana.archivo.poner_titulo()
        self.panel.lista.SetFocus()
        ventana.avisar(_("Documento. Imagen {n} actualizada.").format(n=indice + 1))

    # Conversión y salida.
    def convertir(self) -> None:
        """Convierte el documento entero y lleva el foco al resumen al terminar."""
        self.volver()
        if not self.abierto:
            self._ventana.avisar(_("No hay ningún documento. Cárguelo con Control+Mayúsculas+O."))
        elif self.visible:
            self.tarea.pedir(self._conversor, self._estado)

    @staticmethod
    def _calcular(
        conversor: ConversorDocumento, estado: EstadoDocumento
    ) -> tuple[EstadoDocumento, ResultadoDocumento]:
        return estado, conversor.convertir(estado)

    def _al_terminar(self, convertido: tuple[EstadoDocumento, ResultadoDocumento]) -> None:
        self._convertido = convertido
        self._actualizar()
        self.panel.resumen.SetInsertionPoint(0)
        self.panel.resumen.SetFocus()
        self._ventana.avisar(_("Documento convertido."))

    def _al_fallar(self, error: Exception) -> None:
        self._ventana.estado(_("No se pudo convertir el documento."))
        if not isinstance(error, (ErrorTraduccion, ValueError)):
            anotar("Error al convertir el documento", error)
            error = RuntimeError(texto_inesperado())
        mostrar_error(self._ventana, _("No se pudo convertir"), error)

    def _resultado_listo(self) -> ResultadoDocumento | None:
        """Resultado al día y con páginas, o None tras avisar del motivo."""
        resultado = self._resultado()
        if resultado is None:
            self._ventana.avisar(_("El documento está sin convertir. Pulse F5 y espere a que termine."))
        elif not resultado.paginas:
            self._ventana.avisar(_("El documento no tiene ninguna página."))
            return None
        return resultado

    def revisar_peor(self) -> None:
        """Abre en el editor la imagen que peor se lee, en su primer hallazgo."""
        perfil = PERFILES[self._ventana.salida.perfil]
        incluidas = [n for n, ajustes in enumerate(self._estado.imagenes) if ajustes.incluida]
        graficas = [h for h in self._resultado().paginas if isinstance(h, PaginaGrafica)]
        with wx.BusyCursor():
            notas = [revisar(hoja, perfil).puntuacion for hoja in graficas]
        self.editar(incluidas[notas.index(min(notas))])
        if self.editando is not None:
            self._ventana.revision.ir_al_primero()

    def exportar(self) -> None:
        """Guarda el documento como trabajo Index, BRF o BRA."""
        resultado, estado = self._resultado_listo(), self._estado
        if resultado is None:
            return
        destino = self._ventana.salida.exportar_paginas(
            self._ventana, _("Exportar documento"), Path(estado.nombre).stem, resultado.paginas,
            estado.pagina, FORMATOS_IMAGEN, self.revisar_peor, self._ventana.archivo.ruta)
        if destino is not None:
            self._ventana.avisar(
                _("Exportado a {archivo}. Páginas: {n}.").format(
                    archivo=destino[0].name, n=destino[2]))

    def exportar_copia(self) -> None:
        """Guarda en PDF la copia en tinta del documento."""
        resultado, estado = self._resultado_listo(), self._estado
        if resultado is None:
            return
        mensaje = self._ventana.salida.guardar_copia(
            self._ventana, Path(estado.nombre).stem, resultado.paginas, estado.pagina)
        if mensaje:
            self._ventana.avisar(mensaje)

    def paginas_listas(self) -> tuple[tuple[PaginaBraille, ...], EstadoDocumento] | None:
        """Páginas del documento convertido y su estado, o None tras avisar del motivo."""
        resultado = self._resultado_listo()
        return None if resultado is None else (resultado.paginas, self._estado)

    def imprimir(self) -> None:
        """Imprime el documento con el diálogo común."""
        resultado, estado = self._resultado_listo(), self._estado
        if resultado is not None and self._ventana.salida.imprimir_paginas(
            self._ventana, Path(estado.nombre).stem, [resultado.paginas], estado.pagina,
            list(resultado.avisos), self._ventana.salida.legibilidad(resultado.paginas),
            self.revisar_peor, proyecto=self._ventana.archivo.ruta
        ):
            self._ventana.avisar(_("Documento enviado."))
