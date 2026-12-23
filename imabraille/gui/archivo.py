"""Acciones del menú Archivo: abrir y guardar imágenes, documentos y proyectos."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.apertura import abrir_dibujo
from imabraille.gui.dialogos_archivo import (
    TIPOS_PROYECTO, elegir_ruta, mostrar_error, preguntar_guardar,
)
from imabraille.gui.importar_geogebra import abrir_geogebra
from imabraille.gui.preferencias import Preferencias
from imabraille.gui.revision_ocr import reconocer_escaneadas
from imabraille.i18n import _
from imabraille.nucleo.biblioteca.entrada import Entrada
from imabraille.nucleo.biblioteca.propuesta import Trabajo
from imabraille.nucleo.braille.tablas import IGUAL_QUE_TABLA
from imabraille.nucleo.conversion_documento import EstadoDocumento, imagenes_de
from imabraille.nucleo.imagen import EXTENSIONES_IMAGEN, codificar_png
from imabraille.nucleo.importacion.geogebra import EXTENSION_GEOGEBRA
from imabraille.nucleo.importacion.modelo import EXTENSIONES_VECTORIALES
from imabraille.nucleo.lectura.carga import EXTENSIONES
from imabraille.nucleo.lectura.carga import cargar as cargar_documento
from imabraille.nucleo.lectura.modelo import Documento
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.proyecto import (
    EXTENSION,
    EstadoDibujo,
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


class Archivo(Preferencias):
    """Guarda el archivo original, la ruta del proyecto y el último estado guardado."""

    def __init__(self, ventana: "Ventana") -> None:
        super().__init__(ventana)
        self._nombre = ""
        self._datos = b""  # imagen o documento original
        self._ruta: Path | None = None
        self._entrada: Entrada | None = None  # la de la biblioteca de la que viene
        self._guardado: EstadoProyecto | EstadoDocumento | None = None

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
        respuesta = preguntar_guardar(
            self._ventana, _("Hay cambios sin guardar en «{nombre}». ¿Guardarlos?").format(
                nombre=self._nombre))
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

    def abrir_proyecto(self, ruta: Path | None = None) -> None:
        """Abre ese proyecto o, sin `ruta`, el que elija el usuario."""
        if not self.confirmar_cambios():
            return
        ruta = ruta or elegir_ruta(self._ventana, _("Abrir proyecto"), TIPOS_PROYECTO)
        if ruta is None:
            return
        try:
            proyecto = abrir_proyecto(ruta)
        except ValueError as error:
            mostrar_error(self._ventana, _("No se puede abrir el proyecto"), error)
            return
        if isinstance(proyecto, EstadoDibujo):  # en su ventana, sin cerrar lo que haya aquí
            abrir_dibujo(self._ventana, proyecto, ruta)
        else:
            self._mostrar_proyecto(proyecto, ruta)

    def mostrar_copia(
        self, proyecto: Proyecto | ProyectoDocumento, entrada: Entrada | None
    ) -> None:
        """Abre un trabajo de la biblioteca; con `entrada`, para hacer su versión siguiente."""
        if self.confirmar_cambios() and self._mostrar_proyecto(proyecto, None):
            self._entrada = entrada
            self._ventana.Raise()

    def _mostrar_proyecto(
        self, proyecto: Proyecto | ProyectoDocumento, ruta: Path | None
    ) -> bool:
        """False, tras avisar, si no se puede."""
        ventana, estado = self._ventana, proyecto.estado
        try:
            if isinstance(proyecto, ProyectoDocumento):
                for ajustes in estado.imagenes:
                    ventana.opciones.comprobar(estado.pagina, ajustes.preproceso)
                self._mostrar_documento(
                    proyecto.documento, estado, proyecto.datos_documento, ruta)
                return True
            proceso = proyecto.crear_proceso()
            ventana.poner_opciones(estado.pagina, estado.preproceso, estado.filtro)
        except ValueError as error:
            mostrar_error(ventana, _("No se puede abrir el proyecto"), error)
            return False
        self._mostrar(
            proceso, estado.nombre_imagen, proyecto.datos_imagen, ruta, estado.manuales,
            estado.capas_ocultas)
        return True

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
        self._entrada = None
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
    def ruta(self) -> Path | None:
        """Archivo del proyecto, o None si no se ha guardado."""
        return self._ruta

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

    def _proyecto(self) -> Proyecto | ProyectoDocumento:
        """Lo que se guarda. Lanza `ValueError` si alguna opción no es válida."""
        estado = self._estado()
        if isinstance(estado, EstadoDocumento):
            return ProyectoDocumento(self._datos, self._ventana.documento.contenido, estado)
        return Proyecto(self._datos, estado)

    def trabajo(self) -> Trabajo | None:
        """Lo que se guarda en la biblioteca, o None tras avisar. Lanza `ValueError`."""
        if not self._hay_trabajo():
            self._ventana.avisar(_("No hay nada que guardar. Abra una imagen con Control+O."))
            return None
        return Trabajo((self._ruta or Path(self._nombre)).stem, self._proyecto(), self._entrada)

    def poner_entrada(self, entrada: Entrada) -> None:
        """Recuerda de qué entrada de la biblioteca es; si no tiene archivo, ya está guardado."""
        self._entrada = entrada
        if self._ruta is None:
            self._guardado = self._estado()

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
            proyecto = self._proyecto()
            guardar_proyecto(proyecto, ruta)
        except (OSError, ValueError) as error:
            mostrar_error(self._ventana, _("No se pudo guardar el proyecto"), error)
            return False
        self._ruta, self._guardado = ruta, proyecto.estado
        self.poner_titulo()
        self._ventana.avisar(_("Proyecto guardado en {archivo}.").format(archivo=ruta.name))
        return True
