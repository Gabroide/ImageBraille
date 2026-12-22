"""Flujo completo: imagen → preproceso → líneas → filtros → malla, claves y tramas → edición.

Un dibujo vectorial se salta la detección: sus líneas ya vienen en el archivo.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.ampliacion import Ampliacion
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.cancelacion import Comprobar, seguir
from imabraille.nucleo.claves_graficas import ClaveGrafica, ClavesDibujadas, dibujar_claves
from imabraille.nucleo.conversion import Conversion, convertir
from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.filtros import OpcionesFiltro, filtrar
from imabraille.nucleo.hojas.ajustes import AjustesHojas
from imabraille.nucleo.hojas.division import ErrorHojas
from imabraille.nucleo.imagen import Encaje, decodificar_imagen, encajar, leer_archivo
from imabraille.nucleo.importacion.incrustadas import lineas_incrustadas
from imabraille.nucleo.importacion.modelo import EXTENSIONES_VECTORIALES, Importacion
from imabraille.nucleo.importacion.svg import leer_svg
from imabraille.nucleo.legibilidad.origen import MapaOrigen
from imabraille.nucleo.linea import Linea, detectar_lineas
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.origen_imagen import origen_de_imagen
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso, preprocesar
from imabraille.nucleo.regiones.deteccion import detectar_regiones, recordar_region
from imabraille.nucleo.regiones.modelo import EleccionRegion, Region, Trama
from imabraille.nucleo.regiones.tramas import Texturas, crear_texturas
from imabraille.nucleo.rotulos.agrupacion import agrupar, combinar, poner_a_fondo, zonas_omitidas
from imabraille.nucleo.rotulos.claves import asignar_claves
from imabraille.nucleo.rotulos.modelo import Rectangulo, Rotulo
from imabraille.nucleo.rotulos.ocr import ErrorOcr, ReconocedorTexto
from imabraille.nucleo.trazado import ModoDeteccion

# Detecciones distintas que se guardan en memoria.
DETECCIONES_GUARDADAS = 4


@dataclass(frozen=True)
class Resultado:
    """Líneas detectadas y conservadas, conversión a la malla y malla final editada.

    La malla de `conversion` ya lleva las claves de los rótulos y las tramas de las regiones;
    `avisos_claves` dice qué claves no caben y `origen`, de qué es cada punto antes de editar.
    """

    detectadas: list[Linea]
    conservadas: list[Linea]
    conversion: Conversion
    malla: MallaPuntos
    avisos_claves: tuple[str, ...] = ()
    texturas: Texturas = Texturas()
    origen: MapaOrigen = MapaOrigen()


class Proceso:
    """Une el flujo para una imagen y una página; guarda las detecciones hechas.

    Con un reconocedor, el primer cálculo busca los rótulos de la imagen. Los que hay en
    `rotulos`, salvo los que se dibujan como líneas, quedan fuera de la detección.
    `comprobar` se llama a menudo durante el cálculo y puede lanzar `Cancelado`. Con una
    `importacion`, `imagen` es su vista previa y no se detecta nada en ella. La `ampliacion` cambia
    el tamaño ajustado a la página, no el real.
    """

    def __init__(
        self, imagen: np.ndarray, pagina: Pagina, reconocedor: ReconocedorTexto | None = None,
        comprobar: Comprobar = seguir, importacion: Importacion | None = None,
        tamano_real: bool = False, ampliacion: Ampliacion | None = None,
    ) -> None:
        self.imagen = imagen
        self.pagina = pagina
        self.importacion = importacion
        # Si a tamaño real no cabe en la página, se ajusta a ella.
        self.tamano_real = tamano_real and importacion is not None and importacion.cabe(pagina)
        self.encaje: Encaje = (
            encajar(imagen.shape[1], imagen.shape[0], pagina) if importacion is None
            else importacion.encajar(pagina, self.tamano_real))
        self.ajustado = self.encaje  # sin la ampliación
        self.ampliacion = None if self.tamano_real else ampliacion
        if self.ampliacion is not None:
            self.encaje = self.ampliacion.encajar(self.ajustado, pagina)
        self.hojas: AjustesHojas | None = None  # si `pagina` se reparte en varias
        self.edicion = CapaEdicion()
        self.rotulos: tuple[Rotulo, ...] = ()
        self.error_rotulos = ""  # por qué falló la última búsqueda de rótulos
        self.elecciones: tuple[EleccionRegion, ...] = ()  # nombres y tramas de las regiones
        self._reconocedor = reconocedor
        self._comprobar = comprobar
        self._detecciones: dict[
            tuple[OpcionesPreproceso, ModoDeteccion, tuple[Rectangulo, ...]], list[Linea]] = {}

    @classmethod
    def desde_archivo(
        cls, ruta: str | Path, pagina: Pagina, comprobar: Comprobar = seguir
    ) -> "Proceso":
        """Carga la imagen o el dibujo del archivo y prepara el flujo."""
        return cls.desde_datos(leer_archivo(ruta), Path(ruta), pagina, comprobar=comprobar)

    @classmethod
    def desde_datos(
        cls, datos: bytes, nombre: str | Path, pagina: Pagina,
        reconocedor: ReconocedorTexto | None = None, comprobar: Comprobar = seguir,
        tamano_real: bool = False, ampliacion: Ampliacion | None = None,
    ) -> "Proceso":
        """Con los bytes de un archivo; la extensión de `nombre` dice si es un dibujo vectorial.

        En un dibujo no se usa el reconocedor: los textos ya son rótulos. Lanza `ImagenNoValida`
        o `ErrorImportacion`.
        """
        if Path(nombre).suffix.lower() not in EXTENSIONES_VECTORIALES:
            return cls(
                decodificar_imagen(datos, nombre), pagina, reconocedor, comprobar,
                ampliacion=ampliacion)
        importacion = leer_svg(datos, Path(nombre).name, pagina)
        proceso = cls(
            importacion.imagen, pagina, None, comprobar, importacion, tamano_real, ampliacion)
        proceso.poner_rotulos(importacion.rotulos)
        return proceso

    def con_pagina(self, pagina: Pagina, tamano_real: bool | None = None) -> "Proceso":
        """La misma imagen, sus rótulos y sus tramas en otro papel, sin la edición manual ni la ampliación.

        Sigue repartida en varias hojas si se puede en ese papel.
        """
        real = self.tamano_real if tamano_real is None else tamano_real
        en_una = self._copia(pagina, real, None)
        if self.hojas is not None:
            ancho, alto = en_una.tamano_en_hoja
            try:
                return en_una.con_hojas(replace(self.hojas, ancho_mm=ancho, alto_mm=alto), real)
            except ErrorHojas:
                pass
        return en_una

    # Varias hojas.
    @property
    def hoja(self) -> Pagina:
        """El papel en el que se imprime; `pagina` es mayor si el dibujo se reparte en varias."""
        return self.pagina if self.hojas is None else self.pagina.hoja

    @property
    def tamano_en_hoja(self) -> tuple[float, float]:
        """Ancho y alto en mm del dibujo ajustado a una sola hoja."""
        alto, ancho = self.imagen.shape[:2]
        encaje = (
            encajar(ancho, alto, self.hoja) if self.importacion is None
            else self.importacion.encajar(self.hoja, False))
        return ancho * encaje.mm_por_px, alto * encaje.mm_por_px

    def con_hojas(
        self, hojas: AjustesHojas | None, tamano_real: bool = False,
        ampliacion: Ampliacion | None = None,
    ) -> "Proceso":
        """Lo mismo repartido en varias hojas, o en una sola, sin la edición manual.

        Lanza `ErrorHojas` si no se puede.
        """
        pagina = self.hoja if hojas is None else hojas.pagina(self.hoja)
        proceso = self._copia(pagina, tamano_real, ampliacion)
        proceso.hojas, proceso._detecciones = hojas, self._detecciones
        return proceso

    def con_ampliacion(self, ampliacion: Ampliacion) -> "Proceso":
        """Lo mismo con otro tamaño, sin la edición manual y con lo ya detectado."""
        proceso = self._copia(self.pagina, False, ampliacion)
        proceso.hojas, proceso._detecciones = self.hojas, self._detecciones
        return proceso

    def _copia(
        self, pagina: Pagina, tamano_real: bool, ampliacion: Ampliacion | None
    ) -> "Proceso":
        proceso = Proceso(
            self.imagen, pagina, self._reconocedor, self._comprobar, self.importacion,
            tamano_real, ampliacion)
        proceso.rotulos, proceso.error_rotulos = self.rotulos, self.error_rotulos
        proceso.elecciones = self.elecciones
        return proceso

    # Rótulos.
    @property
    def rotulos_pendientes(self) -> bool:
        """Si el próximo cálculo busca rótulos, o los está buscando."""
        return self._reconocedor is not None

    def pedir_rotulos(self, reconocedor: ReconocedorTexto) -> None:
        """Los busca otra vez en el próximo cálculo; conserva los del usuario."""
        self._reconocedor = reconocedor

    def poner_rotulos(self, rotulos: Iterable[Rotulo]) -> None:
        """Cambia los rótulos, los ordena y les da clave."""
        self.rotulos = asignar_claves(rotulos)

    def _buscar_rotulos(self) -> None:
        if self._reconocedor is None:
            return
        self.error_rotulos = ""
        try:
            self.poner_rotulos(
                combinar(self.rotulos, agrupar(self._reconocedor.reconocer(self.imagen))))
        except ErrorOcr as error:  # las líneas se detectan igual
            self.error_rotulos = str(error)
        finally:
            self._reconocedor = None

    # Regiones.
    def cambiar_region(self, region: Region, **cambios: str | Trama | None) -> None:
        """Cambia el `nombre` o la `trama` de una región; vacíos, vuelve a lo automático."""
        previas = {e.identificador: e for e in self.elecciones}
        eleccion = previas.get(region.identificador) or recordar_region(region, self.encaje)
        previas[region.identificador] = replace(eleccion, **cambios)
        self.elecciones = tuple(
            previas[i] for i in sorted(previas) if previas[i].nombre or previas[i].trama)

    def proponer_regiones(self) -> None:
        """Sustituye los nombres y las tramas por los que propone el dibujo importado."""
        self.elecciones = tuple(
            sorted(self.importacion.regiones, key=lambda eleccion: eleccion.identificador))

    def detectar(self, preproceso: OpcionesPreproceso, modo: ModoDeteccion) -> list[Linea]:
        """Líneas detectadas; solo se calculan la primera vez para cada opción, modo y rótulos.

        En un dibujo importado son las suyas y las detectadas en sus imágenes incrustadas.
        """
        if self.importacion is not None and not self.importacion.incrustadas:
            return list(self.importacion.lineas)
        zonas = zonas_omitidas(self.rotulos)
        clave = (preproceso, modo, zonas)
        if clave not in self._detecciones:
            if len(self._detecciones) >= DETECCIONES_GUARDADAS:
                del self._detecciones[next(iter(self._detecciones))]
            if self.importacion is not None:
                self._detecciones[clave] = [*self.importacion.lineas, *lineas_incrustadas(
                    self.importacion.incrustadas, preproceso, modo, zonas, self._comprobar)]
            else:
                resultado = poner_a_fondo(preprocesar(self.imagen, preproceso), zonas)
                self._detecciones[clave] = detectar_lineas(
                    self.imagen, resultado, modo, self._comprobar)
        return self._detecciones[clave]

    def ejecutar(
        self,
        preproceso: OpcionesPreproceso,
        filtro: OpcionesFiltro,
        manuales: dict[str, bool] | None = None,
    ) -> Resultado:
        """Busca rótulos si falta, detecta (o reutiliza), filtra, convierte, pone claves y tramas y edita."""
        self._buscar_rotulos()
        detectadas = self.detectar(preproceso, filtro.modo)
        conservadas = filtrar(detectadas, filtro, self.encaje.mm_por_px, manuales)
        self._comprobar()
        conversion = convertir(conservadas, self.encaje, self.pagina)
        self._comprobar()
        claves = self._dibujar_claves(conversion.malla)
        # Las claves se colocan antes para que la trama les deje sitio.
        texturas = crear_texturas(
            self._regiones(detectadas, conservadas), claves.malla, claves.zonas)
        malla = claves.malla.con_puntos(texturas.puntos)
        return Resultado(
            detectadas, conservadas, replace(conversion, malla=malla),
            self.edicion.aplicar(malla), claves.avisos, texturas,
            origen_de_imagen(
                detectadas, conversion, claves, texturas, malla, conservadas, self.encaje))

    def _regiones(
        self, detectadas: list[Linea], conservadas: list[Linea]
    ) -> tuple[Region, ...]:
        """Las que encierran las líneas conservadas, sin simplificar para que cierren bien."""
        usadas = {linea.identificador for linea in conservadas}
        alto, ancho = self.imagen.shape[:2]
        return detectar_regiones(
            (linea for linea in detectadas if linea.identificador in usadas), self.encaje,
            ancho, alto, 2 * self.pagina.distancia_mm, self.elecciones, self.rotulos)

    def _dibujar_claves(self, malla: MallaPuntos) -> ClavesDibujadas:
        """Claves en el centro de sus rótulos. Si falta liblouis, solo se avisa."""
        claves = []
        for rotulo in self.rotulos:
            if rotulo.clave:
                x, y = self.encaje.a_mm(*rotulo.rectangulo.centro)
                # Un rótulo del borde puede tener el centro algo fuera de la imagen.
                fila = min(max(round(y / self.pagina.distancia_mm), 0), malla.filas - 1)
                columna = min(max(round(x / self.pagina.distancia_mm), 0), malla.columnas - 1)
                claves.append(ClaveGrafica(rotulo.clave, fila, columna))
        try:
            return dibujar_claves(malla, claves)
        except ErrorTraduccion as error:
            aviso = M_("No se han dibujado las claves. {error}", error=error)
            return ClavesDibujadas(malla, (aviso,), np.zeros_like(malla.matriz))
