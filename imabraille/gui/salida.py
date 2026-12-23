"""Exportar, imprimir y calibrar desde cualquier ventana."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.aula.selector import SelectorDestinatario, pedir_destinatarios
from imabraille.gui.caras import ID_REVISAR, DialogoExportar
from imabraille.gui.dialogo_imprimir import DialogoImprimir
from imabraille.gui.resumen_impresion import avisos_resultado
from imabraille.gui.dialogo_tinta import DialogoTinta
from imabraille.gui.dialogos_archivo import elegir_exportacion, mostrar_error
from imabraille.i18n import _, traducir
from imabraille.impresion.anotacion import registrar
from imabraille.impresion.calibracion import pagina_calibracion
from imabraille.impresion.canales import CanalArchivo, ErrorEnvio
from imabraille.impresion.exportadores import FORMATOS_IMAGEN, Formato, exportar
from imabraille.impresion.tinta_pdf import OpcionesTinta, exportar_tinta
from imabraille.nucleo.ajustes_microcapsulado import AjustesMicrocapsulado
from imabraille.nucleo.ajustes_tinta import AjustesTinta
from imabraille.nucleo.aula.alumnado import Alumno
from imabraille.nucleo.aula.registro import Procedencia
from imabraille.nucleo.braille.tablas import tabla_de_idioma
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.caras import hay_texto, repartir
from imabraille.nucleo.configuracion import OpcionesImpresion
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.hojas.montaje import montar_paginas
from imabraille.nucleo.legibilidad.perfiles import PERFIL_PREDETERMINADO, PERFILES
from imabraille.nucleo.legibilidad.resumen import Legibilidad, resumir
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proceso import Resultado
from imabraille.nucleo.rotulos.leyenda import paginas_con_leyenda

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class Salida:
    """Recuerda la última impresora en `opciones`, los ajustes de la copia en `tinta`, los del papel
    `microcapsulado` y el `perfil` del lector para el que se revisan los gráficos."""

    def __init__(self, ventana: "Ventana") -> None:
        self._ventana = ventana
        self.opciones = OpcionesImpresion()
        self.tinta = AjustesTinta()
        self.microcapsulado = AjustesMicrocapsulado()
        self.perfil = PERFIL_PREDETERMINADO

    # Legibilidad.
    def poner_perfil(self, perfil: str) -> None:
        """Cambia el perfil en todas las ventanas abiertas."""
        self.perfil = perfil
        for ventana in (self._ventana, *self._ventana.GetChildren()):
            if hasattr(ventana, "revision"):
                ventana.revision.poner_perfil(perfil)

    def legibilidad(self, paginas: Sequence[PaginaBraille]) -> Legibilidad | None:
        """Revisa los gráficos de las páginas. None si solo hay texto."""
        with wx.BusyCursor():
            return resumir(paginas, PERFILES[self.perfil])

    def _revisar(self, para: SelectorDestinatario, al_revisar: Callable[[], None]) -> None:
        """Lleva a los hallazgos, que se buscan con el perfil del alumno elegido."""
        if isinstance(para.elegido, Alumno):
            self.poner_perfil(para.elegido.perfil)
        wx.CallAfter(al_revisar)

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

    def _paginas_imagen(
        self, malla: MallaPuntos
    ) -> tuple[list[PaginaBraille], tuple[str, ...]] | None:
        """Leyenda de los rótulos y las tramas, si los hay, y gráfica, con los avisos del reparto.

        Si se reparte en varias hojas, en lugar de la gráfica van las instrucciones, la guía y las
        hojas. None tras avisar de un error.
        """
        ventana = self._ventana
        nombre, hojas = ventana.archivo.nombre_salida, ventana.proceso.hojas
        tabla = tabla_de_idioma(ventana.rotulos.opciones().idioma)
        try:
            paginas = paginas_con_leyenda(
                malla, ventana.proceso.rotulos, f"Leyenda de {nombre}", tabla,
                ventana.resultado.texturas.regiones, ventana.archivo.imagen_original,
                ventana.proceso.encaje, ventana.resultado.origen)
            if hojas is None:
                return paginas, ()
            with wx.BusyCursor():
                return montar_paginas(paginas, hojas.opciones, tabla, nombre)
        except ErrorTraduccion as error:
            titulo = (
                _("No se puede escribir la leyenda") if hojas is None
                else _("No se puede repartir en hojas"))
            mostrar_error(ventana, titulo, error)
            return None

    def paginas_listas(self) -> tuple[list[PaginaBraille], tuple[str, ...]] | None:
        """Las de la imagen, como `_paginas_imagen`. None tras avisar si no se puede exportar."""
        resultado = self._resultado_listo()
        return None if resultado is None else self._paginas_imagen(resultado.malla)

    def exportar(self) -> None:
        """Guarda el documento o la imagen como trabajo Index, BRF o BRA."""
        if self._ventana.documento.visible:
            self._ventana.documento.exportar()
            return
        resultado = self._resultado_listo()
        if resultado is None:
            return
        compuestas = self._paginas_imagen(resultado.malla)
        if compuestas is None:
            return
        (paginas, avisos), hojas = compuestas, self._ventana.proceso.hojas
        destino = self.exportar_paginas(
            self._ventana, _("Exportar imagen"), self._ventana.archivo.nombre_salida, paginas,
            self._ventana.proceso.hoja, FORMATOS_IMAGEN, self._ventana.revision.ir_al_primero,
            self._ventana.archivo.ruta)
        if destino is None:
            return
        ruta, formato = destino[:2]
        detalle = (
            _("Impactos por punto: {n}.").format(n=self.opciones.impactos) if formato is Formato.IBE
            else _("El dibujo usa puntos de texto y tiene menos detalle.")
        )
        if hojas is not None:
            detalle = " ".join((
                detalle, _("Repartido en varias hojas. Páginas: {n}.").format(n=destino[2]),
                *map(traducir, avisos)))
        elif len(paginas) > 1:
            detalle += " " + _("Lleva delante la leyenda.")
        exportado = _("Exportado a {archivo}.").format(archivo=ruta.name)
        self._ventana.avisar(f"{exportado} {detalle}")

    def exportar_paginas(
        self, padre: wx.Window, titulo: str, nombre: str, paginas: Sequence[PaginaBraille],
        pagina: Pagina, formatos: Sequence[Formato],
        al_revisar: Callable[[], None] | None = None, proyecto: Path | None = None,
    ) -> tuple[Path, Formato, int] | None:
        """Pide la ruta y escribe el archivo. None si se cancela o falla, ya avisado.

        Al numerar puede haber más páginas: devuelve también las que se han escrito. Si el usuario
        prefiere ver los hallazgos de la revisión, no exporta y llama a `al_revisar`. `proyecto`
        es el archivo del que sale, para el registro de impresiones.
        """
        destino = elegir_exportacion(padre, titulo, nombre, formatos)
        if destino is None:
            return None
        ruta, formato = destino
        reparto = repartir([paginas], doble_cara=False)
        con_caras = formato is Formato.IBE and hay_texto([paginas])
        legibilidad = self.legibilidad(paginas)
        destinatarios, elegido = pedir_destinatarios(padre), None
        if con_caras or legibilidad is not None or destinatarios:
            with DialogoExportar(
                padre, paginas, pagina, self.opciones, con_caras, legibilidad,
                al_revisar is not None, destinatarios,
            ) as dialogo:
                self._ventana.apariencia.preparar(dialogo)
                respuesta = dialogo.ShowModal()
                if respuesta == wx.ID_OK:
                    reparto, elegido = dialogo.reparto, dialogo.para.elegido
                    legibilidad = dialogo.para.legibilidad
                    if con_caras:
                        self.opciones = dialogo.controles.recordar(self.opciones)
                elif respuesta == ID_REVISAR:
                    self._revisar(dialogo.para, al_revisar)
            if respuesta != wx.ID_OK:
                return None
            self._ventana.archivo.guardar_configuracion()
        try:
            datos = exportar(
                reparto.caras, pagina, formato, self.opciones.impactos,
                doble_cara=reparto.doble_cara)
            CanalArchivo(ruta).enviar(datos, nombre)
        except (ErrorEnvio, ValueError) as error:
            mostrar_error(padre, _("No se pudo exportar"), error)
            return None
        if formato is Formato.IBE:
            procedencia = Procedencia.de(nombre, proyecto, legibilidad, elegido)
            aviso = registrar([datos], procedencia, pagina.modelo)
            if aviso is not None:
                mostrar_error(padre, _("Registro de impresiones"), aviso)
        return ruta, formato, len(reparto.paginas)

    def exportar_copia(self) -> None:
        """Guarda en PDF la copia en tinta del documento o de la imagen."""
        if self._ventana.documento.visible:
            self._ventana.documento.exportar_copia()
            return
        compuestas = self.paginas_listas()
        if compuestas is None:
            return
        mensaje = self.guardar_copia(
            self._ventana, self._ventana.archivo.nombre_salida, compuestas[0],
            self._ventana.proceso.hoja)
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
        compuestas = self._paginas_imagen(resultado.malla) if resultado is not None else None
        if compuestas is not None:
            paginas, avisos = compuestas
            self._imprimir(
                self._ventana.archivo.nombre_salida, paginas, self._ventana.proceso.hoja,
                [*avisos_resultado(resultado), *avisos], self.legibilidad(paginas),
                self._ventana.archivo.ruta)

    def calibrar(self) -> None:
        """Imprime la página de calibración con el papel y la distancia elegidos."""
        try:
            malla = pagina_calibracion(self._ventana.pagina)
        except ValueError as error:
            mostrar_error(self._ventana, _("No se puede calibrar"), error)
            return
        self._imprimir(_("calibración"), [PaginaGrafica(malla)], malla.pagina, [])

    def _imprimir(
        self, nombre: str, paginas: Sequence[PaginaBraille], pagina: Pagina, avisos: list[str],
        legibilidad: Legibilidad | None = None, proyecto: Path | None = None,
    ) -> None:
        if self.imprimir_paginas(
            self._ventana, nombre, [paginas], pagina, avisos, legibilidad,
            self._ventana.revision.ir_al_primero, proyecto=proyecto
        ):
            self._ventana.estado(_("Trabajo enviado."))

    def imprimir_paginas(
        self, padre: wx.Window, nombre: str, documentos: Sequence[Sequence[PaginaBraille]],
        pagina: Pagina, avisos: list[str], legibilidad: Legibilidad | None = None,
        al_revisar: Callable[[], None] | None = None, con_destinatario: bool = True,
        proyecto: Path | None = None, procedencias: Sequence[Procedencia] | None = None,
    ) -> bool:
        """Abre el diálogo de imprimir y recuerda la impresora. True si se envió.

        Cada documento se numera aparte y, a doble cara, empieza en una hoja nueva. `al_revisar`
        lleva a los hallazgos si el usuario lo pide en vez de imprimir. Sin `con_destinatario` no
        se pregunta para quién es. En el registro de impresiones se anota cada documento con su
        procedencia o, si es uno solo, con el nombre y el archivo del `proyecto`.
        """
        with DialogoImprimir(
            padre, nombre, documentos, pagina, avisos, self.opciones, legibilidad,
            al_revisar is not None, pedir_destinatarios(padre) if con_destinatario else None,
            procedencias or [Procedencia.de(nombre, proyecto, legibilidad)],
        ) as dialogo:
            self._ventana.apariencia.preparar(dialogo)
            respuesta = dialogo.ShowModal()
            if respuesta == ID_REVISAR:
                self._revisar(dialogo.para, al_revisar)
            if respuesta != wx.ID_OK:
                return False
            self.opciones = dialogo.opciones
        self._ventana.archivo.guardar_configuracion()
        return True
