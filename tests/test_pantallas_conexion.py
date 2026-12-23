"""Pantallas táctiles: envío, sesión, anuncio y controlador del Dot Pad, sin aparato ni ventana."""

import numpy as np
import pytest

from imabraille.gui.observadores import Observadores
from imabraille.i18n import contenido
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.funciones.definicion import DatosTramo, DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion
from imabraille.nucleo.funciones.estado import EstadoGrafica, terminar
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.pantallas.controladores.catalogo import CONTROLADORES
from imabraille.nucleo.pantallas.controladores.dot_pad import DotPad, a_celdas, cargar_sdk
from imabraille.nucleo.pantallas.controladores.modelo import (
    Aparato, Boton, Conexion, ErrorPantalla, Suceso,
)
from imabraille.nucleo.pantallas.origenes import OrigenDibujo, OrigenGrafica, a_usuario
from imabraille.nucleo.pantallas.perfiles import PERFILES
from imabraille.nucleo.pantallas.sesion import Sesion, describir, dibujar

PERFIL = PERFILES["dot_pad_320"]
PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
ES = contenido("es")


class Falso:
    """Controlador que apunta lo que se le envía."""

    def __init__(self) -> None:
        self.conectado, self.enviadas = True, []

    def enviar(self, malla: MallaPuntos) -> None:
        self.enviadas.append(malla.matriz.copy())


@pytest.fixture(scope="module")
def parabola() -> OrigenGrafica:
    return OrigenGrafica(terminar(EstadoGrafica(
        (DatosFuncion((DatosTramo("libre", {"expresion": "x^2 - 4"}),)),), (), PAGINA,
        DatosVentana("-4", "4", "-4", "4", "", ""), OpcionesGrafica(), Tabla.ESPANOL)))


def _dibujo(*puntos: tuple[int, int]) -> OrigenDibujo:
    return OrigenDibujo(PaginaGrafica(MallaPuntos(PAGINA).con_puntos(puntos)))


def _sesion(origen: OrigenGrafica | OrigenDibujo) -> Sesion:
    sesion = Sesion(PERFIL)
    sesion.controlador = Falso()
    sesion.poner_origen(origen)
    return sesion


def _refrescar(sesion: Sesion) -> bool:
    return sesion.enviar(dibujar(*sesion.copia())[1])


# Envío.
def test_llega_la_malla_y_no_se_repite(parabola: OrigenGrafica) -> None:
    sesion = _sesion(parabola)
    assert _refrescar(sesion)
    enviada, = sesion.controlador.enviadas
    assert enviada.shape == (40, 60) and enviada.any()
    assert np.array_equal(enviada, sesion.pantalla.generar().malla.matriz)
    assert not _refrescar(sesion) and len(sesion.controlador.enviadas) == 1
    sesion.olvidar_envio()  # al conectar otra vez
    assert _refrescar(sesion)


def test_zoom_y_desplazamiento_cambian_lo_enviado(parabola: OrigenGrafica) -> None:
    sesion = _sesion(parabola)
    _refrescar(sesion)
    assert sesion.acercar() and _refrescar(sesion)
    assert sesion.desplazar(1, 0) and _refrescar(sesion)
    uno, dos, tres = sesion.controlador.enviadas
    assert not np.array_equal(uno, dos) and not np.array_equal(dos, tres)
    while sesion.desplazar(1, 0):
        pass
    _refrescar(sesion)
    veces = len(sesion.controlador.enviadas)
    assert not sesion.desplazar(1, 0) and not _refrescar(sesion)
    assert len(sesion.controlador.enviadas) == veces


def test_editar_puntos_envia_y_conserva_la_vista() -> None:
    puntos = [(20, c) for c in range(10, 60)] + [(60, c) for c in range(10, 60)]
    sesion = _sesion(_dibujo(*puntos))
    sesion.acercar()
    _refrescar(sesion)
    zona = sesion.pantalla.zona
    centro = _dibujo(*puntos, (40, 35), (40, 36), (40, 37))
    sesion.poner_origen(centro, conservar=True)
    assert sesion.pantalla.zoom == 2 and sesion.pantalla.zona == zona
    assert _refrescar(sesion)


def test_sin_conexion_no_se_envia(parabola: OrigenGrafica) -> None:
    sesion = _sesion(parabola)
    sesion.controlador.conectado = False
    assert not _refrescar(sesion)
    sesion.controlador = None
    assert not _refrescar(sesion)


def test_limites_del_zoom(parabola: OrigenGrafica) -> None:
    sesion = _sesion(parabola)
    assert not sesion.alejar()
    assert [sesion.acercar() for _ in range(5)] == [True] * 4 + [False]
    assert sesion.pantalla.zoom == 16


# Recorrido.
def test_la_marca_se_distingue_y_la_vista_la_sigue(parabola: OrigenGrafica) -> None:
    sesion = _sesion(parabola)
    sesion.marcar((2, 0))
    vista, malla = dibujar(*sesion.copia())
    pines = vista.marca(2, 0)
    assert len(pines) == 4 and all(malla.tiene(*p) for p in pines)
    fila, columna = min(pines)
    alrededor = malla.matriz[fila - 1:fila + 3, columna - 1:columna + 3]
    assert alrededor.sum() == 4
    _refrescar(sesion)
    sesion.marcar((2.5, 2.25))
    assert _refrescar(sesion)
    sesion.acercar()
    sesion.marcar((-3.5, 3.5))
    assert sesion.pantalla.zona.centro == pytest.approx((-3.5, 3.5))
    sesion.marcar(None)
    vista, malla = dibujar(*sesion.copia())
    assert malla is vista.malla


def test_coordenadas_del_cursor(parabola: OrigenGrafica) -> None:
    escala = parabola._terminada.grafica.escala
    mm = escala.a_mm(np.array([1.5]), np.array([-3.0]))[0]
    assert a_usuario(escala, *mm) == pytest.approx((1.5, -3.0))


# Anuncio.
def test_anuncio_de_una_grafica(parabola: OrigenGrafica) -> None:
    sesion = _sesion(parabola)
    sesion.acercar()
    sesion.centrar((0, -2))
    assert describir(sesion, ES, Escritura.SIGNOS) == "Se ve x de -2 a 2, y de -4 a 0. Zoom 2."
    assert describir(sesion, ES, Escritura.PALABRAS) == (
        "Se ve x de menos 2 a 2, y de menos 4 a 0. Zoom 2.")
    sesion.centrar((1 / 3, 0))
    assert "x de -1,67 a 2,33" in describir(sesion, ES, Escritura.SIGNOS)


def test_anuncio_de_un_dibujo() -> None:
    sesion = _sesion(_dibujo(*((f, c) for f in (0, 80) for c in range(70))))
    assert describir(sesion, ES, Escritura.PALABRAS) == "Se ve el dibujo entero. Zoom 1."
    sesion.acercar()
    sesion.centrar((0, 0))
    texto = describir(sesion, ES, Escritura.PALABRAS)
    assert texto.startswith("Se ve de 0 a ") and "mm desde la izquierda, y de 0 a " in texto


# Dot Pad.
class SdkFalso:
    """Apunta las llamadas y guarda las funciones que registra el controlador."""

    def __init__(self) -> None:
        self.llamadas, self.acepta = [], True

    def __getattr__(self, nombre: str):
        def llamar(*argumentos: object) -> bool:
            self.llamadas.append((nombre.removeprefix("DOT_PAD_"), *argumentos))
            return self.acepta
        return llamar

    def argumento(self, nombre: str) -> object:
        return next(ll[1] for ll in reversed(self.llamadas) if ll[0] == nombre)


@pytest.fixture
def dot() -> tuple[DotPad, SdkFalso, list]:
    sdk, avisos = SdkFalso(), []
    return DotPad(avisos.append, sdk), sdk, avisos


def test_orden_de_los_pines() -> None:
    """El ejemplo del fabricante, 0x35, son los pines 1, 3, 5 y 6 de una celda."""
    malla = MallaPuntos(PERFIL.pagina)
    primera = malla.con_puntos([(0, 0), (2, 0), (0, 1), (1, 1)])
    assert a_celdas(primera) == b"\x35" + bytes(299)
    assert a_celdas(malla.con_puntos([(3, 59)]))[29] == 0x80
    assert a_celdas(malla.con_puntos([(4, 0)]))[30] == 0x01
    assert a_celdas(malla.con_puntos([(39, 58)]))[299] == 0x08


def test_buscar_conectar_y_enviar(dot: tuple[DotPad, SdkFalso, list]) -> None:
    controlador, sdk, avisos = dot
    controlador.buscar()
    sdk.argumento("USB_SCAN")("COM3")
    sdk.argumento("BLE_SCAN")("DotPad320-1")
    usb, bluetooth = Aparato("COM3", Conexion.USB), Aparato("DotPad320-1", Conexion.BLUETOOTH)
    assert avisos == [usb, bluetooth]
    controlador.conectar(usb)
    assert sdk.llamadas[-3:] == [("USB_SCAN_STOP",), ("BLE_SCAN_STOP",), ("CONNECT_SERIAL", "COM3")]
    malla = MallaPuntos(PERFIL.pagina).con_puntos([(0, 0)])
    with pytest.raises(ErrorPantalla):  # aún no ha contestado
        controlador.enviar(malla)
    sdk.argumento("REGISTER_MESSAGE_CALLBACK")(77, 0, b"")
    assert controlador.conectado and avisos[-1] is Suceso.CONECTADO
    controlador.enviar(malla)
    assert sdk.llamadas[-1] == ("DISPLAY_DATA", b"\x01" + bytes(299), 300, 77)
    sdk.acepta = False
    with pytest.raises(ErrorPantalla):
        controlador.enviar(malla)
    sdk.argumento("REGISTER_MESSAGE_CALLBACK")(77, 1, None)
    assert not controlador.conectado and avisos[-1] is Suceso.DESCONECTADO
    controlador.conectar(bluetooth)
    assert sdk.llamadas[-1] == ("CONNECT_BLE", "DotPad320-1")
    controlador.desconectar()
    assert sdk.llamadas[-1] == ("DISCONNECT", None)


def test_botones(dot: tuple[DotPad, SdkFalso, list]) -> None:
    _, sdk, avisos = dot
    for tecla in (12, 13, 0, 1, 2, 3, 10, 14):  # las dos últimas no se usan
        sdk.argumento("REGISTER_KEY_CALLBACK")(77, tecla, b"")
    assert avisos == [
        Boton.IZQUIERDA, Boton.DERECHA, Boton.ARRIBA, Boton.ABAJO, Boton.ALEJAR, Boton.ACERCAR]


def test_sdk_incluido() -> None:
    """Se carga y tiene todas las funciones. No busca aparatos."""
    assert cargar_sdk() is cargar_sdk()
    assert set(CONTROLADORES) <= set(PERFILES)


def test_sdk_que_falta(tmp_path) -> None:
    with pytest.raises(ErrorPantalla, match="Vuelva a instalar"):
        cargar_sdk(tmp_path / "no.dll")


def test_observadores() -> None:
    avisos, observadores = [], Observadores()
    observadores()
    observadores += [lambda: avisos.append(1), lambda: avisos.append(2)]
    observadores()
    assert avisos == [1, 2]
