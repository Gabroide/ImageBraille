"""Exportar, imprimir y calibrar desde cualquier ventana."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.caras import DialogoCaras
from imabraille.gui.dialogo_imprimir import DialogoImprimir
from imabraille.gui.resumen_impresion import avisos_resultado
from imabraille.gui.dialogo_tinta import DialogoTinta
from imabraille.gui.dialogos_archivo import elegir_exportacion, mostrar_error
from imabraille.i18n import _
from imabraille.impresion.calibracion import pagina_calibracion
from imabraille.impresion.canales import CanalArchivo, ErrorEnvio
from imabraille.impresion.exportadores import FORMATOS_IMAGEN, Formato, exportar
from imabraille.impresion.tinta_pdf import OpcionesTinta, exportar_tinta
from imabraille.nucleo.ajustes_tinta import AjustesTinta
from imabraille.nucleo.braille.tablas import tabla_de_idioma
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.caras import Reparto, hay_texto, repartir
from imabraille.nucleo.configuracion import OpcionesImpresion
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proceso import Resultado
from imabraille.nucleo.rotulos.leyenda import paginas_con_leyenda

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class Salida:
    """Recuerda en `opciones` la última impresora usada y en `tinta`, los ajustes de la copia."""

    def __init__(self, ventana: "Ventana") -> None:
        self._ventana = ventana
        self.opciones = OpcionesImpresion()
        self.tinta = AjustesTinta()

    def _resultado_listo(self) -> Resultado | None:
        """Resultado al día y con puntos, o None tras avisar del motivo."""
        ventana = self._ventana
        if ventana.proceso is None:
            ventana.avisar(_("No hay nada que imprimir. Abra una imagen con Control+O."))
        elif not ventana.al_dia or ventana.resultado is None:
            ventana.avisar(_("El cálculo no ha terminado. Espere o revise las opciones."))
        elif not ventana.resultado.malla.contar():
            ventana.avisar(_("No hay puntos que imprimir."))
        else:
            return ventana.resultado
        return None

    def _paginas_imagen(self, malla: MallaPuntos) -> list[PaginaBraille] | None:
        """Leyenda de los rótulos y las tramas, si los hay, y gráfica. None tras avisar de un error."""
        ventana = self._ventana
        try:
            return paginas_con_leyenda(
                malla, ventana.proceso.rotulos, f"Leyenda de {ventana.archivo.nombre_salida}",
                tabla_de_idioma(ventana.rotulos.opciones().idioma),
                ventana.resultado.texturas.regiones, ventana.archivo.imagen_original)
        except ErrorTraduccion as error:
            mostrar_error(ventana, _("No se puede escribir la leyenda"), error)
            return None

    def exportar(self) -> None:
        """Guarda el documento o la imagen como trabajo Index, BRF o BRA."""
        if self._ventana.documento.visible:
            self._ventana.documento.exportar()
            return
        resultado = self._resultado_listo()
        if resultado is None:
            return
        malla = resultado.malla
        paginas = self._paginas_imagen(malla)
        if paginas is None:
            return
        destino = self.exportar_paginas(
            self._ventana, _("Exportar imagen"), self._ventana.archivo.nombre_salida, paginas,
            malla.pagina, FORMATOS_IMAGEN)
        if destino is None:
            return
        ruta, formato, _total = destino
        detalle = (
            _("Impactos por punto: {n}.").format(n=self.opciones.impactos) if formato is Formato.IBE
            else _("El dibujo usa puntos de texto y tiene menos detalle.")
        )
        if len(paginas) > 1:
            detalle += " " + _("Lleva delante la leyenda.")
        exportado = _("Exportado a {archivo}.").format(archivo=ruta.name)
        self._ventana.avisar(f"{exportado} {detalle}")

    def exportar_paginas(
        self, padre: wx.Window, titulo: str, nombre: str, paginas: Sequence[PaginaBraille],
        pagina: Pagina, formatos: Sequence[Formato],
    ) -> tuple[Path, Formato, int] | None:
        """Pide la ruta y escribe el archivo. None si se cancela o falla, ya avisado.

        Al numerar puede haber más páginas: devuelve también las que se han escrito.
        """
        destino = elegir_exportacion(padre, titulo, nombre, formatos)
        if destino is None:
            return None
        ruta, formato = destino
        reparto = repartir([paginas], doble_cara=False)
        if formato is Formato.IBE and hay_texto([paginas]):
            reparto = self._elegir_caras(padre, paginas, pagina)
            if reparto is None:
                return None
        try:
            datos = exportar(
                reparto.caras, pagina, formato, self.opciones.impactos,
                doble_cara=reparto.doble_cara)
            CanalArchivo(ruta).enviar(datos, nombre)
        except (ErrorEnvio, ValueError) as error:
            mostrar_error(padre, _("No se pudo exportar"), error)
            return None
        return ruta, formato, len(reparto.paginas)

    def _elegir_caras(
        self, padre: wx.Window, paginas: Sequence[PaginaBraille], pagina: Pagina
    ) -> Reparto | None:
        """Pregunta por la doble cara y la numeración. None si se cancela."""
        with DialogoCaras(padre, paginas, pagina, self.opciones) as dialogo:
            self._ventana.apariencia.preparar(dialogo)
            if dialogo.ShowModal() != wx.ID_OK:
                return None
            self.opciones = dialogo.controles.recordar(self.opciones)
            reparto = dialogo.controles.reparto
        self._ventana.archivo.guardar_configuracion()
        return reparto

    def exportar_copia(self) -> None:
        """Guarda en PDF la copia en tinta del documento o de la imagen."""
        if self._ventana.documento.visible:
            self._ventana.documento.exportar_copia()
            return
        resultado = self._resultado_listo()
        paginas = self._paginas_imagen(resultado.malla) if resultado is not None else None
        if paginas is None:
            return
        mensaje = self.guardar_copia(
            self._ventana, self._ventana.archivo.nombre_salida, paginas, resultado.malla.pagina)
        if mensaje:
            self._ventana.avisar(mensaje)

    def guardar_copia(
        self, padre: wx.Window, nombre: str, paginas: Sequence[PaginaBraille], pagina: Pagina
    ) -> str:
        """Pide los ajustes y la ruta y escribe el PDF. Mensaje que anunciar; vacío si no se guardó."""
        modelo = self.opciones.modelo
        with DialogoTinta(padre, self.tinta, modelo) as dialogo:
            self._ventana.apariencia.preparar(dialogo)
            if dialogo.ShowModal() != wx.ID_OK:
                return ""
            self.tinta = dialogo.ajustes
        self._ventana.archivo.guardar_configuracion()
        destino = elegir_exportacion(padre, _("Exportar copia en tinta"), nombre, (Formato.PDF,))
        if destino is None:
            return ""
        try:
            with wx.BusyCursor():
                opciones = OpcionesTinta(replace(pagina, modelo=modelo), self.tinta)
                avisos = exportar_tinta(paginas, opciones, destino[0])
        except (OSError, ValueError) as error:
            mostrar_error(padre, _("No se pudo exportar la copia en tinta"), error)
            return ""
        return " ".join(
            (_("Copia en tinta guardada en {archivo}. Páginas: {n}.").format(
                archivo=destino[0].name, n=len(paginas)), *avisos))

    def imprimir(self) -> None:
        if self._ventana.documento.visible:
            self._ventana.documento.imprimir()
            return
        resultado = self._resultado_listo()
        paginas = self._paginas_imagen(resultado.malla) if resultado is not None else None
        if paginas is not None:
            self._imprimir(self._ventana.archivo.nombre_salida, paginas, resultado.malla.pagina, avisos_resultado(resultado))

    def calibrar(self) -> None:
        """Imprime la página de calibración con el papel y la distancia elegidos."""
        try:
            malla = pagina_calibracion(self._ventana.pagina)
        except ValueError as error:
            mostrar_error(self._ventana, _("No se puede calibrar"), error)
            return
        self._imprimir(_("calibración"), [PaginaGrafica(malla)], malla.pagina, [])

    def _imprimir(
        self, nombre: str, paginas: Sequence[PaginaBraille], pagina: Pagina, avisos: list[str]
    ) -> None:
        if self.imprimir_paginas(self._ventana, nombre, [paginas], pagina, avisos):
            self._ventana.estado(_("Trabajo enviado."))

    def imprimir_paginas(
        self, padre: wx.Window, nombre: str, documentos: Sequence[Sequence[PaginaBraille]],
        pagina: Pagina, avisos: list[str],
    ) -> bool:
        """Abre el diálogo de imprimir y recuerda la impresora. True si se envió.

        Cada documento se numera aparte y, a doble cara, empieza en una hoja nueva.
        """
        with DialogoImprimir(
            padre, nombre, documentos, pagina, avisos, self.opciones
        ) as dialogo:
            self._ventana.apariencia.preparar(dialogo)
            if dialogo.ShowModal() != wx.ID_OK:
                return False
            self.opciones = dialogo.opciones
        self._ventana.archivo.guardar_configuracion()
        return True
