"""Del proyecto o la pauta de un ejercicio a sus páginas en el papel de la ficha."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import cached_property
from random import Random

from imabraille.i18n import M_
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.conversion_documento import ConversorDocumento
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.errores import explicar_archivo
from imabraille.nucleo.estadistica.estado import terminar_grafico
from imabraille.nucleo.estadistica.informe import frases_lectura as leer_grafico
from imabraille.nucleo.funciones.definicion import DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import construir_grafica
from imabraille.nucleo.funciones.estado import EstadoGrafica, terminar
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.modelo import Ocultos
from imabraille.nucleo.funciones.paginas import frases_lectura as leer_grafica
from imabraille.nucleo.funciones.resultados import Estudio
from imabraille.nucleo.funciones.ventana import ventana_automatica
from imabraille.nucleo.geometria.estado import EstadoFigura, terminar_figura
from imabraille.nucleo.geometria.informe import frases_lectura as leer_figura
from imabraille.nucleo.hojas.ajustes import pagina_del_dibujo
from imabraille.nucleo.hojas.montaje import montar_paginas
from imabraille.nucleo.imagen import codificar_png
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import EstadoDibujo, Proyecto, ProyectoDocumento, leer_proyecto
from imabraille.nucleo.regiones.tramas import leyenda_tramas
from imabraille.nucleo.rotulos.leyenda import frase_de

from .modelo import Ejercicio, ErrorFicha, Material, Version
from .pautas import Pauta, dibujar_pauta
from .soluciones import (
    Frase, ocultos_figura, ocultos_grafica, solucion_figura, solucion_grafica,
)
from .variantes import generar


@dataclass(frozen=True)
class Compuesto:
    """Lo que hace falta para leer el dibujo, que va con el enunciado, y sus páginas.

    `una_hoja` es falso si el gráfico se reparte en varias, que ya llevan su número. `solucion` es la
    calculada de una variante, solo para el solucionario.
    """

    lectura: tuple[str, ...]
    paginas: tuple[PaginaBraille, ...]
    una_hoja: bool = True
    solucion: tuple[Frase, ...] = ()


def leer_material(material: Material) -> bytes:
    """Contenido del proyecto. Lanza `ErrorFicha`."""
    try:
        return material.leer()
    except OSError as error:
        raise ErrorFicha(M_(
            "No se puede leer «{ruta}». {causa}", ruta=material.nombre,
            causa=explicar_archivo(error))) from error


def cargar(
    ejercicio: Ejercicio, version: Version, azar: Random
) -> "tuple[Ejercicio, MaterialCargado | PautaCargada | None]":
    """El ejercicio, con los datos de su variante ya puestos, y su dibujo o documento, si lo tiene.

    Lanza `ErrorFicha` o `ProyectoNoValido`.
    """
    if ejercicio.pauta is not None:
        return ejercicio, PautaCargada(ejercicio.pauta, version)
    if ejercicio.material is None:
        return ejercicio, None
    nombre = ejercicio.material.nombre
    proyecto = leer_proyecto(leer_material(ejercicio.material), nombre)
    if ejercicio.variantes is None:
        return ejercicio, MaterialCargado(nombre, proyecto, version)
    variante = generar(ejercicio.variantes, proyecto, azar)
    ejercicio = replace(
        ejercicio, enunciado=variante.poner(ejercicio.enunciado),
        solucion=variante.poner(ejercicio.solucion))
    return ejercicio, MaterialCargado(nombre, variante.estado, version, es_variante=True)


@dataclass(frozen=True)
class PautaCargada:
    """Una pauta en blanco, que se puede componer como un material."""

    pauta: Pauta
    version: Version
    ajustable = True

    def componer(self, pagina: Pagina, tabla: Tabla, titulo: str) -> Compuesto:
        """Lanza como `dibujar_pauta`."""
        lectura, grafica = dibujar_pauta(
            self.pauta, pagina, tabla, self.version is Version.SOLUCIONARIO)
        return Compuesto(tuple(lectura), (grafica,))


class MaterialCargado:
    """Un proyecto que se puede componer en varias páginas sin repetir el estudio de sus funciones.

    Si `es_variante`, el solucionario lleva su solución calculada.
    """

    def __init__(
        self, nombre: str, proyecto: Proyecto | ProyectoDocumento | EstadoDibujo,
        version: Version, es_variante: bool = False,
    ) -> None:
        self._nombre, self._proyecto = nombre, proyecto
        self._solucionario, self._es_variante = version is Version.SOLUCIONARIO, es_variante
        self._ocultos = Ocultos.DESTACADOS if self._solucionario else Ocultos.SIN_DIBUJAR

    @property
    def ajustable(self) -> bool:
        """Si es un solo dibujo que se puede hacer de nuevo en una página menor."""
        if isinstance(self._proyecto, ProyectoDocumento):
            return False
        return not self._editado and self._estado.hojas is None

    @property
    def _estado(self):
        proyecto = self._proyecto
        return proyecto if isinstance(proyecto, EstadoDibujo) else proyecto.estado

    @property
    def _editado(self) -> bool:
        """Si tiene puntos puestos o borrados a mano, que solo valen en su papel."""
        estado = self._estado
        if isinstance(self._proyecto, ProyectoDocumento):
            return any(ajustes.editada for ajustes in estado.imagenes)
        return bool(estado.borrados or estado.anadidos)

    @cached_property
    def _estudios(self) -> Sequence[Estudio]:
        return [estudiar(c.funcion) for c in construir_grafica(self._proyecto.funciones).curvas]

    def componer(self, pagina: Pagina, tabla: Tabla, titulo: str) -> Compuesto:
        """Lo pasa al papel y a la tabla de la ficha. `titulo` es el del montaje en varias hojas.

        Lanza `ErrorFicha`, otro `ValueError` si no se puede dibujar ahí o `ErrorTraduccion`.
        """
        estado = self._estado
        otro_papel = replace(estado.pagina, modelo=pagina.modelo) != pagina
        if otro_papel and self._editado:
            raise ErrorFicha(M_(
                "«{nombre}» tiene puntos editados a mano y está hecho para otro papel. Use en la "
                "ficha el mismo papel, márgenes y distancia entre puntos, o quite la edición.",
                nombre=self._nombre))
        if isinstance(self._proyecto, ProyectoDocumento):
            nuevo = estado.con_pagina(pagina) if otro_papel else replace(estado, pagina=pagina)
            convertido = ConversorDocumento(self._proyecto.documento).convertir(
                replace(nuevo, tabla=tabla))
            return Compuesto((), convertido.paginas)
        solucion: Sequence[Frase] = ()
        if isinstance(self._proyecto, Proyecto):
            lectura, grafica = _imagen(self._proyecto, pagina, otro_papel)
        else:
            lectura, grafica, solucion = self._dibujo(replace(estado, pagina=pagina, tabla=tabla))
        if grafica.malla.pagina == pagina:
            return Compuesto(tuple(lectura), (grafica,), solucion=tuple(solucion))
        hojas, _ = montar_paginas([grafica], estado.hojas.opciones, tabla, titulo)
        return Compuesto(tuple(lectura), tuple(hojas), len(hojas) == 1, tuple(solucion))

    def _dibujo(
        self, estado: EstadoDibujo
    ) -> tuple[Sequence[str], PaginaGrafica, Sequence[Frase]]:
        idioma, solucion = contenido_de(estado.tabla), []
        calcular = self._es_variante and self._solucionario
        if isinstance(estado, EstadoGrafica):
            terminada = terminar(self._con_ventana(estado), self._estudios, self._ocultos)
            dibujo, lectura = terminada.grafica, leer_grafica(terminada.grafica, idioma)
            if terminada.encima is not None:
                lectura += leer_figura(terminada.encima, idioma, con_escala=False)
            if self._solucionario:
                lectura += ocultos_grafica(terminada, idioma)
            solucion = solucion_grafica(terminada, idioma) if calcular else []
        elif isinstance(estado, EstadoFigura):
            figura = terminar_figura(estado, self._ocultos)
            dibujo, lectura = figura.dibujo, [*leer_figura(figura.dibujo, idioma)]
            if self._solucionario:
                lectura += ocultos_figura(figura, idioma)
            solucion = solucion_figura(figura, idioma) if calcular else []
        else:
            dibujo = terminar_grafico(estado).dibujo
            lectura = leer_grafico(dibujo, idioma)
        edicion = CapaEdicion()
        edicion.borrados, edicion.anadidos = estado.borrados, estado.anadidos
        return (
            lectura, PaginaGrafica(edicion.aplicar(dibujo.malla), origen=dibujo.origen), solucion)

    def _con_ventana(self, estado: EstadoGrafica) -> EstadoGrafica:
        """La de una variante se calcula: la del proyecto está pensada para otros datos.

        Con geometría se conserva, porque la automática no la tiene en cuenta.
        """
        if not self._es_variante or estado.elementos:
            return estado
        ventana = ventana_automatica(
            construir_grafica(estado.funciones), self._estudios,
            pagina_del_dibujo(estado.pagina, estado.hojas))
        return replace(estado, ventana=DatosVentana.desde(ventana))


def _imagen(
    proyecto: Proyecto, pagina: Pagina, otro_papel: bool
) -> tuple[Sequence[str], PaginaGrafica]:
    estado, proceso = proyecto.estado, proyecto.crear_proceso()
    if otro_papel:
        proceso = proceso.con_pagina(pagina)
    elif estado.pagina != pagina:  # solo cambia la impresora
        proceso = replace(proyecto, estado=replace(estado, pagina=pagina)).crear_proceso()
    resultado = proceso.ejecutar(estado.preproceso, estado.filtro, estado.manuales)
    lectura = [frase_de(r) for r in proceso.rotulos if r.clave]
    lectura += leyenda_tramas(resultado.texturas.regiones)
    original = (
        proyecto.datos_imagen if proceso.importacion is None else codificar_png(proceso.imagen))
    return lectura, PaginaGrafica(
        resultado.malla, original, proceso.rotulos, proceso.encaje, resultado.origen)
