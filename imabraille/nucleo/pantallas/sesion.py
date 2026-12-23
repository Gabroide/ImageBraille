"""Lo que se está viendo en una pantalla: cambia la vista y envía solo lo que ha cambiado."""

from copy import copy

import numpy as np

from imabraille.i18n import Contenido
from imabraille.nucleo.funciones.descripcion import describir_decimal
from imabraille.nucleo.funciones.numeros import escribir_aproximado
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.malla import MallaPuntos

from .controladores.modelo import ControladorPantalla
from .generacion import Pantalla, VistaPantalla
from .origenes import Origen
from .perfiles import PerfilPantalla
from .zona import Unidad

PASO_ZOOM = 2.0
PASO_VISTA = 0.5  # parte de la vista que se desplaza cada vez

Lugar = tuple[float, float]  # en la unidad del original


class Sesion:
    """Un original en un aparato. Sin controlador, solo sirve para verlo y exportarlo."""

    def __init__(self, perfil: PerfilPantalla) -> None:
        self.controlador: ControladorPantalla | None = None
        self.pantalla: Pantalla | None = None
        self.marca: Lugar | None = None  # punto del recorrido
        self._perfil, self._origen = perfil, None
        self._enviada: np.ndarray | None = None

    @property
    def perfil(self) -> PerfilPantalla:
        return self._perfil

    def poner_perfil(self, perfil: PerfilPantalla) -> None:
        """Cambia de aparato y muestra el original entero."""
        self._perfil, self._enviada = perfil, None
        self._empezar()

    def poner_origen(self, origen: Origen | None, conservar: bool = False) -> None:
        """Cambia el original. Con `conservar` se sigue viendo la misma parte, si está ampliada."""
        antes, self._origen = self.pantalla, origen
        self._empezar()
        if conservar and antes is not None and self.pantalla is not None and antes.zoom > 1:
            self.pantalla.ampliar(antes.zoom, antes.zona.centro)

    def _empezar(self) -> None:
        self.pantalla = None if self._origen is None else Pantalla(self._origen, self._perfil)

    def acercar(self) -> bool:
        """False si ya estaba en el límite, como en las demás órdenes."""
        return self._ampliar(PASO_ZOOM)

    def alejar(self) -> bool:
        return self._ampliar(1 / PASO_ZOOM)

    def _ampliar(self, factor: float) -> bool:
        antes = self.pantalla.zoom
        self.pantalla.ampliar(antes * factor)
        return self.pantalla.zoom != antes

    def desplazar(self, derecha: int, abajo: int) -> bool:
        """Mueve la vista media pantalla en cada sentido que no sea 0."""
        return self.pantalla.desplazar(derecha * PASO_VISTA, abajo * PASO_VISTA)

    def centrar(self, lugar: Lugar) -> None:
        self.pantalla.ampliar(self.pantalla.zoom, lugar)

    def marcar(self, lugar: Lugar | None) -> None:
        """Pone o quita la marca. Si no cae en la vista, la vista va hasta ella."""
        self.marca = lugar
        if lugar is None or self.pantalla is None:
            return
        zona = self.pantalla.zona
        if not (zona.x_min <= lugar[0] <= zona.x_max and zona.y_min <= lugar[1] <= zona.y_max):
            self.centrar(lugar)

    def copia(self) -> tuple[Pantalla, Lugar | None]:
        """Lo necesario para `dibujar` en otro hilo mientras aquí se sigue moviendo la vista."""
        return copy(self.pantalla), self.marca

    def enviar(self, malla: MallaPuntos) -> bool:
        """Envía la malla si es distinta de la última. Lanza `ErrorPantalla`."""
        if self.controlador is None or not self.controlador.conectado:
            return False
        if self._enviada is not None and np.array_equal(self._enviada, malla.matriz):
            return False
        self.controlador.enviar(malla)
        self._enviada = malla.matriz.copy()
        return True

    def olvidar_envio(self) -> None:
        """El aparato puede tener otra cosa: el siguiente dibujo se envía aunque sea igual."""
        self._enviada = None


def dibujar(pantalla: Pantalla, marca: Lugar | None) -> tuple[VistaPantalla, MallaPuntos]:
    """La vista y su malla con la marca. Lanza los errores del origen."""
    vista = pantalla.generar()
    pines = frozenset() if marca is None else vista.marca(*marca)
    if not pines:
        return vista, vista.malla
    malla = vista.malla.con_puntos(pines)
    # Un hueco alrededor la distingue de la curva sin que los pines tengan que parpadear.
    alrededor = {(f + i, c + j) for f, c in pines for i in (-1, 0, 1) for j in (-1, 0, 1)}
    for fila, columna in alrededor - pines:
        if 0 <= fila < malla.filas and 0 <= columna < malla.columnas:
            malla.quitar(fila, columna)
    return vista, malla


def describir(sesion: Sesion, idioma: Contenido, escritura: Escritura) -> str:
    """Qué parte se ve, por ejemplo «Se ve x de menos 2 a 2, y de menos 4 a 0. Zoom 2.»"""
    pantalla = sesion.pantalla
    zona, zoom = pantalla.zona, idioma.t("Zoom {zoom}.").format(
        zoom=escribir_aproximado(pantalla.zoom))
    if pantalla.unidad is Unidad.MM:
        if pantalla.zoom == 1:
            return f"{idioma.t('Se ve el dibujo entero.')} {zoom}"
        frase = idioma.t(
            "Se ve de {x_min} a {x_max} mm desde la izquierda, y de {y_min} a {y_max} mm desde "
            "arriba.")
    else:
        frase = idioma.t("Se ve x de {x_min} a {x_max}, y de {y_min} a {y_max}.")

    def escribir(numero: float, ancho: float) -> str:
        if pantalla.unidad is Unidad.MM:
            numero = max(numero, 0.0)  # el margen no es del dibujo
        # Centésimas de lo que se ve: más cifras no se notan y alargan el anuncio.
        numero = round(numero, max(0, 2 - int(np.floor(np.log10(ancho)))))
        if escritura is Escritura.SIGNOS:
            return escribir_aproximado(numero)
        return describir_decimal(numero, idioma)

    return " ".join((frase.format(
        x_min=escribir(zona.x_min, zona.ancho), x_max=escribir(zona.x_max, zona.ancho),
        y_min=escribir(zona.y_min, zona.alto), y_max=escribir(zona.y_max, zona.alto)), zoom))
