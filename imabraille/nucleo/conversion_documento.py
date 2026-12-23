"""Conversión íntegra de un documento: texto a braille e imágenes a páginas gráficas."""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from imabraille.i18n import MN_, M_, unir
from imabraille.nucleo.braille.maquetacion import Bloque, Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.texto_matematico import a_bloque
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.cancelacion import Comprobar, seguir
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica, PaginaTexto
from imabraille.nucleo.edicion import Punto, comprobar_puntos
from imabraille.nucleo.filtros import PREAJUSTES, OpcionesFiltro
from imabraille.nucleo.imagen import decodificar_imagen
from imabraille.nucleo.lectura.modelo import Documento, Elemento_lista, Imagen, Titulo
from imabraille.nucleo.legibilidad.origen import MapaOrigen
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso, Resultado

_ESTILOS = {Titulo: Estilo.TITULO, Elemento_lista: Estilo.LISTA}


@dataclass(frozen=True)
class AjustesImagen:
    """Configuración y edición propias de una imagen del documento."""

    incluida: bool
    preproceso: OpcionesPreproceso
    filtro: OpcionesFiltro
    manuales: dict[str, bool] = field(default_factory=dict)
    borrados: frozenset[Punto] = frozenset()
    anadidos: frozenset[Punto] = frozenset()

    @classmethod
    def desde_preajuste(cls, nombre: str, incluida: bool = True) -> "AjustesImagen":
        """Ajustes sin ninguna edición."""
        preajuste = PREAJUSTES[nombre]
        return cls(incluida, preajuste.preproceso, preajuste.filtro)

    @property
    def editada(self) -> bool:
        """Si tiene puntos puestos o borrados a mano."""
        return bool(self.borrados or self.anadidos)

    @property
    def preajuste(self) -> str | None:
        """Nombre del preajuste con estas opciones, o None si se han cambiado."""
        return next(
            (nombre for nombre, p in PREAJUSTES.items()
             if (p.preproceso, p.filtro) == (self.preproceso, self.filtro)), None)

    def crear_proceso(
        self, imagen: Imagen, numero: int, pagina: Pagina, comprobar: Comprobar = seguir
    ) -> Proceso:
        """Proceso de la imagen con su edición. Lanza `ImagenNoValida`."""
        proceso = Proceso(
            decodificar_imagen(imagen.datos, M_("imagen {n}", n=numero)), pagina,
            comprobar=comprobar)
        proceso.edicion.borrados, proceso.edicion.anadidos = self.borrados, self.anadidos
        return proceso


@dataclass(frozen=True)
class EstadoDocumento:
    """Opciones del documento y de sus imágenes, en orden. Es lo que se guarda."""

    nombre: str
    tabla: Tabla
    pagina: Pagina
    preajuste: str
    imagenes: tuple[AjustesImagen, ...]

    def __post_init__(self) -> None:
        if self.preajuste not in PREAJUSTES:
            raise ValueError(M_("No existe el preajuste «{preajuste}».", preajuste=self.preajuste))
        for ajustes in self.imagenes:
            comprobar_puntos(ajustes.borrados | ajustes.anadidos, self.pagina)

    @classmethod
    def inicial(cls, documento: Documento, nombre: str, pagina: Pagina) -> "EstadoDocumento":
        """Estado de un documento recién cargado, con el primer preajuste."""
        preajuste = next(iter(PREAJUSTES))
        return cls(nombre, Tabla.ESPANOL, pagina, preajuste, tuple(
            AjustesImagen.desde_preajuste(preajuste, imagen.incluida)
            for imagen in imagenes_de(documento)))

    def con_imagen(self, indice: int, ajustes: AjustesImagen) -> "EstadoDocumento":
        """Cambia los ajustes de una imagen."""
        imagenes = list(self.imagenes)
        imagenes[indice] = ajustes
        return replace(self, imagenes=tuple(imagenes))

    def con_preajuste(self, nombre: str) -> "EstadoDocumento":
        """Cambia el preajuste por defecto y el de las imágenes que no se han tocado."""
        return replace(self, preajuste=nombre, imagenes=tuple(
            AjustesImagen.desde_preajuste(nombre, ajustes.incluida)
            if ajustes == AjustesImagen.desde_preajuste(self.preajuste, ajustes.incluida)
            else ajustes
            for ajustes in self.imagenes))

    def con_pagina(self, pagina: Pagina) -> "EstadoDocumento":
        """Cambia el papel. Los puntos editados a mano se pierden: la malla es otra."""
        return replace(self, pagina=pagina, imagenes=tuple(
            replace(ajustes, borrados=frozenset(), anadidos=frozenset())
            for ajustes in self.imagenes))


@dataclass(frozen=True)
class ResultadoDocumento:
    """Páginas en orden de lectura, imágenes omitidas y avisos para el usuario."""

    paginas: tuple[PaginaBraille, ...]
    omitidas: int
    avisos: tuple[str, ...]

    def resumen(self) -> str:
        """Recuento en el primer renglón y un renglón por aviso."""
        graficas = sum(isinstance(hoja, PaginaGrafica) for hoja in self.paginas)
        recuento = M_(
            "Páginas de texto: {texto}. Páginas gráficas: {graficas}. "
            "Imágenes omitidas: {omitidas}. Avisos: {avisos}.",
            texto=len(self.paginas) - graficas, graficas=graficas, omitidas=self.omitidas,
            avisos=len(self.avisos))
        return unir((recuento, *self.avisos), "\n")


@dataclass(frozen=True)
class _Grafico:
    ajustes: AjustesImagen
    malla: MallaPuntos
    avisos: int
    origen: MapaOrigen


class ConversorDocumento:
    """Convierte el documento; solo repite el cálculo de las imágenes que cambian.

    `comprobar` se llama a menudo y puede lanzar `Cancelado`.
    """

    def __init__(self, documento: Documento, comprobar: Comprobar = seguir) -> None:
        self._comprobar = comprobar
        self.documento = documento
        self.imagenes = imagenes_de(documento)
        self._graficos: dict[int, _Grafico] = {}

    def recordar(self, indice: int, ajustes: AjustesImagen, resultado: Resultado) -> None:
        """Guarda un resultado ya calculado, por ejemplo en el editor de imagen."""
        self._graficos[indice] = _Grafico(
            replace(ajustes, incluida=True), resultado.malla, len(resultado.conversion.avisos),
            resultado.origen)

    def puntos(self, indice: int, estado: EstadoDocumento) -> int | None:
        """Puntos de la imagen, o None si no se ha calculado con estos ajustes."""
        grafico = self._vigente(indice, estado)
        return None if grafico is None else grafico.malla.contar()

    def _vigente(self, indice: int, estado: EstadoDocumento) -> _Grafico | None:
        grafico = self._graficos.get(indice)
        ajustes = replace(estado.imagenes[indice], incluida=True)
        if grafico and grafico.ajustes == ajustes and grafico.malla.pagina == estado.pagina:
            return grafico
        return None

    def _grafico(self, indice: int, estado: EstadoDocumento) -> _Grafico:
        grafico = self._vigente(indice, estado)
        if grafico is None:
            ajustes = estado.imagenes[indice]
            proceso = ajustes.crear_proceso(
                self.imagenes[indice], indice + 1, estado.pagina, self._comprobar)
            self.recordar(indice, ajustes, proceso.ejecutar(
                ajustes.preproceso, ajustes.filtro, ajustes.manuales))
            grafico = self._graficos[indice]
        return grafico

    def convertir(self, estado: EstadoDocumento) -> ResultadoDocumento:
        """Páginas del documento entero.

        Cada imagen incluida ocupa una página, tras la de texto que acaba con «Figura n»
        y su texto alternativo. Las figuras se numeran sin contar las omitidas.
        """
        traductor = Traductor()
        paginas: list[PaginaBraille] = []
        avisos = list(self.documento.avisos)
        pendientes: list[Bloque] = []
        indice = figura = 0
        for bloque in self.documento.bloques:
            self._comprobar()
            if not isinstance(bloque, Imagen):
                pendientes.append(a_bloque(
                    bloque.texto, estado.tabla, _ESTILOS.get(type(bloque), Estilo.PARRAFO),
                    avisos))
                continue
            if estado.imagenes[indice].incluida:
                figura += 1
                pie = f"Figura {figura}. {bloque.texto_alternativo}".strip()
                pendientes.append(Bloque(traductor.a_braille(pie, estado.tabla), texto=pie))
                paginas += _maquetar(pendientes, estado.pagina)
                pendientes = []
                grafico = self._grafico(indice, estado)
                paginas.append(PaginaGrafica(
                    grafico.malla, bloque.datos, origen=grafico.origen))
                avisos += _avisos_imagen(bloque, indice + 1, grafico)
            indice += 1
        paginas += _maquetar(pendientes, estado.pagina)
        omitidas = sum(not ajustes.incluida for ajustes in estado.imagenes)
        return ResultadoDocumento(tuple(paginas), omitidas, tuple(avisos))


def imagenes_de(documento: Documento) -> list[Imagen]:
    """Imágenes del documento, en orden."""
    return [bloque for bloque in documento.bloques if isinstance(bloque, Imagen)]


def _maquetar(bloques: Sequence[Bloque], pagina: Pagina) -> list[PaginaTexto]:
    return maquetar(bloques, pagina.caracteres_por_linea, pagina.lineas_por_pagina)


def _avisos_imagen(imagen: Imagen, numero: int, grafico: _Grafico) -> list[str]:
    avisos = []
    if not imagen.texto_alternativo:
        avisos.append(M_("Imagen {numero}: no tiene texto alternativo.", numero=numero))
    if not grafico.malla.contar():
        avisos.append(M_(
            "Imagen {numero}: no tiene ningún punto y su página saldrá en blanco. "
            "Cambie sus ajustes u omítala.", numero=numero))
    if grafico.avisos:
        avisos.append(MN_(
            "Imagen {numero}: tiene líneas demasiado juntas en {n} sitio.",
            "Imagen {numero}: tiene líneas demasiado juntas en {n} sitios.",
            grafico.avisos, numero=numero))
    return avisos
