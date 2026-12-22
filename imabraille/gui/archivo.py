"""Acciones del menú Archivo: abrir y guardar imágenes, documentos y proyectos, y configuración."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import TIPOS_PROYECTO, elegir_ruta, mostrar_error
from imabraille.gui.estadistica.ventana_estadistica import abrir_grafico
from imabraille.gui.geometria.ventana_figura import abrir_figura
from imabraille.gui.graficas.apertura import abrir_grafica
from imabraille.gui.importar_geogebra import abrir_geogebra
from imabraille.gui.revision_ocr import reconocer_escaneadas
from imabraille.gui.sonido import reproductor
from imabraille.i18n import _, traducir
from imabraille.nucleo.braille.ocho_puntos import CELDAS_PREDETERMINADAS
from imabraille.nucleo.braille.tablas import IGUAL_QUE_TABLA, elegir_contenidos
from imabraille.nucleo.configuracion import (
    Configuracion,
    OpcionesIdioma,
    cargar_configuracion,
    guardar_configuracion,
    ruta_configuracion,
)
from imabraille.nucleo.conversion_documento import EstadoDocumento, imagenes_de
from imabraille.nucleo.estadistica.estado import EstadoEstadistica
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.geometria.estado import EstadoFigura
from imabraille.nucleo.imagen import EXTENSIONES_IMAGEN, codificar_png
from imabraille.nucleo.importacion.geogebra import EXTENSION_GEOGEBRA
from imabraille.nucleo.importacion.modelo import EXTENSIONES_VECTORIALES
from imabraille.nucleo.lectura.carga import EXTENSIONES
from imabraille.nucleo.lectura.carga import cargar as cargar_documento
from imabraille.nucleo.lectura.modelo import Documento
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.proyecto import (
    EXTENSION,
    EstadoProyecto,
    Proyecto,
    ProyectoDocumento,
    abrir_proyecto,
    guardar_proyecto,
)
from imabraille.nucleo.rotulos.modelo import Rotulo

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_PATRON_IMAGEN = ";".join(
    f"*{e}" for e in (*EXTENSIONES_IMAGEN, *EXTENSIONES_VECTORIALES, EXTENSION_GEOGEBRA))
_TIPOS_IMAGEN = _("Imágenes ({patron})|{patron}|Todos los archivos (*.*)|*.*").format(
    patron=_PATRON_IMAGEN)
_PATRON = ";".join(f"*{e}" for e in EXTENSIONES)
_TIPOS_DOCUMENTO = _("Documentos ({patron})|{patron}").format(patron=_PATRON)


class Archivo:
    """Guarda el archivo original, la ruta del proyecto y el último estado guardado."""

    def __init__(self, ventana: "Ventana") -> None:
        self._ventana = ventana
        self._nombre = ""
        self._datos = b""  # imagen o documento original
        self._ruta: Path | None = None
        self._guardado: EstadoProyecto | EstadoDocumento | None = None
        self.celdas_linea = CELDAS_PREDETERMINADAS  # de la línea braille del usuario
        self.idiomas = OpcionesIdioma()

    # Configuración.
    def cargar_configuracion(self) -> None:
        """Pone en la ventana las últimas opciones usadas."""
        configuracion = cargar_configuracion(ruta_configuracion())
        self._ventana.salida.opciones = configuracion.impresion
        self._ventana.salida.tinta = configuracion.tinta
        self._ventana.salida.microcapsulado = configuracion.microcapsulado
        self._ventana.salida.poner_perfil(configuracion.perfil)
        self._ventana.apariencia.poner(configuracion.apariencia)
        self._ventana.formulas = configuracion.formulas
        self._ventana.rotulos.poner_opciones(configuracion.rotulos)
        reproductor.opciones = configuracion.sonido
        self.celdas_linea = configuracion.celdas_linea
        self.idiomas = configuracion.idiomas
        elegir_contenidos(self.idiomas.contenidos)
        try:
            self._ventana.poner_opciones(
                configuracion.pagina, configuracion.preproceso, configuracion.filtro)
        except ValueError as error:
            self._ventana.estado(_("No se recuperan las últimas opciones: {error}").format(
                error=traducir(error)))

    def guardar_configuracion(self) -> None:
        """Recuerda las opciones actuales y la última impresora."""
        opciones = self._ventana.opciones
        try:
            configuracion = Configuracion(
                opciones.pagina(), opciones.preproceso(), opciones.filtro(), self._ventana.salida.opciones,
                self._ventana.apariencia.actual, self._ventana.formulas, self._ventana.rotulos.opciones(),
                reproductor.opciones, self.celdas_linea, self._ventana.salida.tinta,
                self.idiomas, self._ventana.salida.perfil, self._ventana.salida.microcapsulado)
            guardar_configuracion(configuracion, ruta_configuracion())
        except (OSError, ValueError) as error:
            mostrar_error(self._ventana, _("No se pueden recordar las opciones"), error)

    # Cambios sin guardar.
    def _estado(self) -> EstadoProyecto | EstadoDocumento:
        """Estado actual. Lanza `ValueError` si alguna opción no es válida."""
        ventana = self._ventana
        if ventana.documento.abierto:
            return ventana.documento.estado()
        edicion = ventana.proceso.edicion
        return EstadoProyecto(
            self._nombre, ventana.proceso.hoja, ventana.opciones.preproceso(),
            ventana.opciones.filtro(), dict(ventana.lineas.manuales),
            edicion.borrados, edicion.anadidos, ventana.proceso.rotulos,
            ventana.proceso.elecciones, ventana.importados.capas_ocultas,
            ventana.proceso.tamano_real, ventana.proceso.ampliacion, ventana.proceso.hojas)

    def _hay_trabajo(self) -> bool:
        return self._ventana.proceso is not None or self._ventana.documento.abierto

    def hay_cambios(self) -> bool:
        """Si el trabajo difiere del guardado, o del inicial si no se ha guardado."""
        if not self._hay_trabajo():
            return False
        try:
            return self._estado() != self._guardado
        except ValueError:
            return True

    def confirmar_cambios(self) -> bool:
        """Ofrece guardar los cambios. False si el usuario cancela o no se pudo guardar."""
        if not self.hay_cambios():
            return True
        with wx.MessageDialog(
            self._ventana, _("Hay cambios sin guardar en «{nombre}». ¿Guardarlos?").format(
                nombre=self._nombre),
            _("Cambios sin guardar"), wx.YES_NO | wx.CANCEL | wx.ICON_WARNING,
        ) as dialogo:
            dialogo.SetYesNoCancelLabels(_("&Guardar"), _("&No guardar"), _("&Cancelar"))
            respuesta = dialogo.ShowModal()
        if respuesta == wx.ID_YES:
            return self.guardar()
        return respuesta == wx.ID_NO

    # Abrir y guardar.
    def abrir_imagen(self) -> None:
        if not self.confirmar_cambios():
            return
        ruta = elegir_ruta(self._ventana, _("Abrir imagen"), _TIPOS_IMAGEN)
        if ruta is None:
            return
        if ruta.suffix.lower() == EXTENSION_GEOGEBRA:  # en su ventana, como los proyectos de gráfica
            abrir_geogebra(self._ventana, ruta)
            return
        try:
            datos = ruta.read_bytes()
            proceso = Proceso.desde_datos(
                datos, ruta, self._ventana.pagina, self._ventana.rotulos.reconocedor())
        except (OSError, ValueError) as error:
            mostrar_error(self._ventana, _("No se puede abrir la imagen"), error)
            return
        self._mostrar(proceso, ruta.name, datos, None, {})

    def cargar_documento(self) -> None:
        if not self.confirmar_cambios():
            return
        ruta = elegir_ruta(self._ventana, _("Cargar documento"), _TIPOS_DOCUMENTO)
        if ruta is None:
            return
        reconocidas = {}
        if ruta.suffix.lower() == ".pdf":
            contenidos = self.idiomas.contenidos
            reconocidas = reconocer_escaneadas(self._ventana, ruta, self.idiomas.tabla.idioma
                                               if contenidos == IGUAL_QUE_TABLA else contenidos)
        try:
            with wx.BusyCursor():
                datos, documento = ruta.read_bytes(), cargar_documento(ruta, reconocidas)
        except (OSError, ValueError) as error:
            mostrar_error(self._ventana, _("No se puede cargar el documento"), error)
            return
        estado = replace(
            EstadoDocumento.inicial(documento, ruta.name, self._ventana.pagina),
            tabla=self.idiomas.tabla)
        self._mostrar_documento(documento, estado, datos, None)

    def abrir_proyecto(self) -> None:
        if not self.confirmar_cambios():
            return
        ruta = elegir_ruta(self._ventana, _("Abrir proyecto"), TIPOS_PROYECTO)
        if ruta is None:
            return
        try:
            proyecto = abrir_proyecto(ruta)
            if isinstance(proyecto, EstadoGrafica):  # en su ventana, sin cerrar lo que haya aquí
                abrir_grafica(self._ventana, proyecto, ruta)
                return
            if isinstance(proyecto, EstadoFigura):
                abrir_figura(self._ventana, proyecto, ruta)
                return
            if isinstance(proyecto, EstadoEstadistica):
                abrir_grafico(self._ventana, proyecto, ruta)
                return
            if isinstance(proyecto, ProyectoDocumento):
                for ajustes in proyecto.estado.imagenes:
                    self._ventana.opciones.comprobar(proyecto.estado.pagina, ajustes.preproceso)
                self._mostrar_documento(
                    proyecto.documento, proyecto.estado, proyecto.datos_documento, ruta)
                return
            estado, proceso = proyecto.estado, proyecto.crear_proceso()
            self._ventana.poner_opciones(estado.pagina, estado.preproceso, estado.filtro)
        except ValueError as error:
            mostrar_error(self._ventana, _("No se puede abrir el proyecto"), error)
            return
        self._mostrar(proceso, estado.nombre_imagen, proyecto.datos_imagen, ruta, estado.manuales, estado.capas_ocultas)

    def _mostrar(
        self, proceso: Proceso, nombre: str, datos: bytes, ruta: Path | None,
        manuales: dict[str, bool], capas_ocultas: frozenset[str] = frozenset(),
    ) -> None:
        self._nombre, self._datos, self._ruta = nombre, datos, ruta
        self._ventana.documento.cerrar()
        self._ventana.mostrar_proceso(proceso, manuales, capas_ocultas)
        self._recordar_inicio()

    def _mostrar_documento(
        self, documento: Documento, estado: EstadoDocumento, datos: bytes, ruta: Path | None
    ) -> None:
        self._nombre, self._datos, self._ruta = estado.nombre, datos, ruta
        self._ventana.documento.mostrar(documento, estado)
        self._recordar_inicio()

    def _recordar_inicio(self) -> None:
        self.poner_titulo()
        try:
            self._guardado = self._estado()
        except ValueError:
            self._guardado = None

    def recordar_rotulos(self, rotulos: tuple[Rotulo, ...]) -> None:
        """Los rótulos encontrados al abrir una imagen no cuentan como cambios del usuario."""
        if self._ruta is None and isinstance(self._guardado, EstadoProyecto):
            self._guardado = replace(self._guardado, rotulos=rotulos)

    def poner_titulo(self) -> None:
        """Nombre del trabajo y, si se edita una imagen de un documento, cuál es."""
        editando = self._ventana.documento.editando
        nombre = self._ruta.name if self._ruta else self._nombre
        if editando is not None:
            nombre = _("Imagen {n} de {nombre}").format(n=editando + 1, nombre=nombre)
        self._ventana.SetTitle(f"{nombre} - ImaBraille")

    @property
    def nombre_salida(self) -> str:
        """Nombre propuesto al exportar o imprimir la imagen."""
        editando = self._ventana.documento.editando
        return Path(self._nombre).stem + ("" if editando is None else f"-imagen-{editando + 1}")

    @property
    def imagen_original(self) -> bytes:
        """Archivo de la imagen que se ve en el editor, también si es de un documento.

        De un dibujo importado, su vista previa.
        """
        documento, proceso = self._ventana.documento, self._ventana.proceso
        if proceso.importacion is not None:
            return codificar_png(proceso.imagen)
        if documento.editando is None:
            return self._datos
        return imagenes_de(documento.contenido)[documento.editando].datos

    def guardar(self, elegir: bool = False) -> bool:
        """Guarda el proyecto y pide la ruta si no la hay. True si quedó guardado."""
        if not self._hay_trabajo():
            self._ventana.avisar(_("No hay nada que guardar. Abra una imagen con Control+O."))
            return False
        ruta = self._ruta
        if ruta is None or elegir:
            ruta = elegir_ruta(
                self._ventana, _("Guardar proyecto"), TIPOS_PROYECTO,
                Path(self._nombre).stem + EXTENSION)
            if ruta is None:
                return False
        try:
            estado = self._estado()
            if isinstance(estado, EstadoDocumento):
                contenido = self._ventana.documento.contenido
                guardar_proyecto(ProyectoDocumento(self._datos, contenido, estado), ruta)
            else:
                guardar_proyecto(Proyecto(self._datos, estado), ruta)
        except (OSError, ValueError) as error:
            mostrar_error(self._ventana, _("No se pudo guardar el proyecto"), error)
            return False
        self._ruta, self._guardado = ruta, estado
        self.poner_titulo()
        self._ventana.avisar(_("Proyecto guardado en {archivo}.").format(archivo=ruta.name))
        return True
