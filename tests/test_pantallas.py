"""Pantallas táctiles: perfiles, dibujo a su resolución, zoom, desplazamiento, marca y archivos."""

import io
import zipfile
from dataclasses import replace
from datetime import UTC, datetime
from xml.etree import ElementTree as ET

import cv2
import numpy as np
import pytest

from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import Bloque, Estilo, PaginaGrafica
from imabraille.nucleo.funciones.definicion import DatosTramo, DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion
from imabraille.nucleo.funciones.estado import EstadoGrafica, terminar
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.elementos import Poligono, Punto, TipoPoligono
from imabraille.nucleo.geometria.figura import Figura, dibujar_figura
from imabraille.nucleo.hojas.ajustes import OpcionesMontaje
from imabraille.nucleo.hojas.division import Cuadricula, PaginaGrande
from imabraille.nucleo.hojas.montaje import montar
from imabraille.nucleo.legibilidad.origen import MapaOrigen
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.pantallas.exportar import DatosEbraille, ErrorExportacion, a_ebraille, a_png
from imabraille.nucleo.pantallas.generacion import ZOOM_MAX, Pantalla, VistaPantalla
from imabraille.nucleo.pantallas.origenes import OrigenDibujo, OrigenGrafica
from imabraille.nucleo.pantallas.perfiles import PERFILES, FormatoPantalla, PerfilPantalla
from imabraille.nucleo.pantallas.zona import Unidad
from imabraille.nucleo.regiones.modelo import Region, Trama
from imabraille.nucleo.vectorial import TipoSimbolo, TipoTrazo, Vectores

PERFIL = PerfilPantalla("De prueba", 64, 40, 2.5)
PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)


def _estado(expresion: str = "x^2 - 4", **campos) -> EstadoGrafica:
    return EstadoGrafica(**{
        "funciones": (DatosFuncion((DatosTramo("libre", {"expresion": expresion}),)),),
        "regiones": (), "pagina": PAGINA, "ventana": DatosVentana("-5", "5", "-5", "5", "", ""),
        "opciones": OpcionesGrafica(), "tabla": Tabla.ESPANOL, **campos})


@pytest.fixture(scope="module")
def parabola() -> OrigenGrafica:
    return OrigenGrafica(terminar(_estado()))


def _hoja(vectores: Vectores, pagina: Pagina = PAGINA, puntos=()) -> PaginaGrafica:
    malla = MallaPuntos(pagina).con_puntos(puntos)
    return PaginaGrafica(malla, origen=MapaOrigen(vectorial=vectores.vectorial(malla)))


def _ver(vectores: Vectores) -> VistaPantalla:
    return Pantalla(OrigenDibujo(_hoja(vectores)), PERFIL).generar()


def _rectangulo(ancho: float, alto: float, x: float = 0, y: float = 0) -> np.ndarray:
    return np.array([(x, y), (x + ancho, y), (x + ancho, y + alto), (x, y + alto)])


# Perfiles.
def test_perfiles_del_archivo() -> None:
    monarch, dot = PERFILES["monarch"], PERFILES["dot_pad_320"]
    assert (monarch.pagina.columnas, monarch.pagina.filas, monarch.celdas_braille) == (96, 40, 0)
    assert (dot.pagina.columnas, dot.pagina.filas, dot.celdas_braille) == (60, 40, 20)
    assert monarch.formatos == (FormatoPantalla.PNG, FormatoPantalla.EBRAILLE)
    assert dot.formatos == (FormatoPantalla.PNG,)


def test_sin_confirmar_se_avisa(parabola: OrigenGrafica) -> None:
    dudoso = replace(PERFIL, sin_confirmar=("separacion_mm",))
    assert "no ha confirmado la distancia entre pines" in Pantalla(parabola, dudoso).generar().avisos[0]
    assert PERFIL.avisos == () and all(p.avisos for p in PERFILES.values())


@pytest.mark.parametrize("separacion", [2.0, 2.4, 2.54, 3.0])
def test_cualquier_separacion(separacion: float) -> None:
    pagina = replace(PERFIL, separacion_mm=separacion).pagina
    assert (pagina.columnas, pagina.filas) == (64, 40)


def test_pines_que_no_forman_celdas() -> None:
    with pytest.raises(ValueError, match="múltiplo de 4"):
        PerfilPantalla("Rara", 64, 39, 2.5)


# Gráfica de funciones.
def test_ejes_en_su_sitio(parabola: OrigenGrafica) -> None:
    vista = Pantalla(parabola, PERFIL).generar()
    puntos = vista.malla.matriz
    # 54 pines de ventana desde la columna 4 y 30 desde la fila 5: el origen queda en el medio.
    assert puntos.shape == (40, 64)
    assert puntos[20].sum() > 45 and puntos[:, 31].sum() > 25
    assert [f for f in range(40) if puntos[f].sum() > 40] == [20]
    assert [c for c in range(64) if puntos[:, c].sum() > 25] == [31]
    z = vista.zona
    assert (z.x_min, z.x_max, z.y_min, z.y_max) == (-5, 5, -5, 5)
    assert vista.unidad is Unidad.USUARIO


def test_zoom_centrado_en_el_minimo(parabola: OrigenGrafica) -> None:
    pantalla = Pantalla(parabola, PERFIL)
    pantalla.ampliar(2, (0, -4))
    vista = pantalla.generar()
    z = vista.zona
    assert (z.x_min, z.x_max, z.y_min, z.y_max) == (-2.5, 2.5, -6.5, -1.5)
    notable = vista.malla.matriz[19:22, 30:33]
    assert notable.tolist() == [[True, False, True], [False, True, False], [True, False, True]]
    assert (20, 31) in vista.marca(0, -4)
    # Se calcula otra vez: la curva es continua, sin los huecos de unos puntos separados.
    fila = {c: np.flatnonzero(vista.malla.matriz[5:, c]) for c in range(36, 45)}
    assert all(f.size for f in fila.values())


def test_desplazamiento_con_limites(parabola: OrigenGrafica) -> None:
    pantalla = Pantalla(parabola, PERFIL)
    assert not pantalla.desplazar(1, 1)  # entera, no hay adónde ir
    pantalla.ampliar(4)
    assert pantalla.desplazar(0.5, 0)
    assert pantalla.zona.centro == pytest.approx((1.25, 0))
    while pantalla.desplazar(0.5, 0.5):
        assert pantalla.zona.x_max <= 5 + 1e-9 and pantalla.zona.y_min >= -5 - 1e-9
    assert pantalla.zona.x_max == pytest.approx(5) and pantalla.zona.y_min == pytest.approx(-5)
    assert pantalla.desplazar(0, -100) and pantalla.zona.y_max == pytest.approx(5)


def test_centrar_cerca_del_limite_y_volver(parabola: OrigenGrafica) -> None:
    pantalla = Pantalla(parabola, PERFIL)
    pantalla.ampliar(2, (0, -4))
    assert not pantalla.desplazar(0, 1)  # ya se ve lo de fuera: no se aleja más
    assert pantalla.zona.centro == (0, -4)
    pantalla.ampliar(4)
    assert pantalla.zona.centro == (0, -4)
    pantalla.ampliar(2)  # al reducir vuelve hacia dentro
    assert pantalla.zona.y_min == pytest.approx(-5)
    pantalla.ampliar(3, (100, 100))
    assert pantalla.zona.centro == (5, 5)
    pantalla.ampliar(0.1)
    assert pantalla.zoom == 1 and pantalla.zona.centro == (0, 0)
    pantalla.ampliar(1000)
    assert pantalla.zoom == ZOOM_MAX


def test_marca_del_recorrido(parabola: OrigenGrafica) -> None:
    pantalla = Pantalla(parabola, PERFIL)
    vista = pantalla.generar()
    assert vista.marca(0, 0) == {(20, 31), (20, 32), (21, 31), (21, 32)}
    assert vista.marca(6, 0) == frozenset()
    for x, y in ((-5, -5), (5, 5), (-5, 5), (5, -5)):
        marca = vista.marca(x, y)
        assert len(marca) == 4
        vista.malla.con_puntos(marca)  # cabe en la malla
    pantalla.ampliar(4)
    assert pantalla.generar().marca(3, 0) == frozenset()


def test_grafica_con_geometria_y_misma_escala() -> None:
    circulo = DatosElemento("circunferencia", {"centro": "0; 0", "radio": "2"})
    estado = _estado("x", opciones=OpcionesGrafica(misma_escala=True), elementos=(circulo,))
    origen = OrigenGrafica(terminar(estado))
    pantalla = Pantalla(origen, PERFIL)
    assert pantalla.zona.ancho / 54 == pytest.approx(pantalla.zona.alto / 30)
    vista = pantalla.generar()
    # Un punto de la circunferencia lejos de la recta y de los ejes, y otro donde no hay nada.
    fila, columna = min(vista.marca(2**0.5, -(2**0.5)))
    assert vista.malla.matriz[fila - 1:fila + 3, columna - 1:columna + 3].any()
    fila, columna = min(vista.marca(4, -4))
    assert not vista.malla.matriz[fila - 1:fila + 3, columna - 1:columna + 3].any()


# Cualquier página dibujada.
def test_dibujo_ocupa_la_pantalla() -> None:
    vectores = Vectores()
    vectores.trazo(_rectangulo(100, 50, 20, 30), cerrado=True)
    vista = _ver(vectores)
    filas, columnas = np.nonzero(vista.malla.matriz)
    # Manda el alto: 39 distancias menos 2 de margen a cada lado; el ancho es el doble.
    assert np.ptp(filas) == 35 or np.ptp(columnas) == 59
    assert np.ptp(columnas) / np.ptp(filas) == pytest.approx(2, abs=0.1)
    assert min(filas.min(), 39 - filas.max(), columnas.min(), 63 - columnas.max()) >= 2
    assert vista.zona.centro == pytest.approx((70, 55)) and vista.unidad is Unidad.MM
    # Sin huecos; la conversión redondea las 4 esquinas.
    assert vista.malla.contar() == 2 * (np.ptp(filas) + np.ptp(columnas)) - 4


def test_dibujo_ampliado_se_dibuja_de_nuevo() -> None:
    vectores = Vectores()
    vectores.trazo(np.array([(0, 0), (150, 75)]))
    vectores.trazo(np.array([(75, 37.5), (75, 40)]))  # corto: solo se ve al ampliar
    pantalla = Pantalla(OrigenDibujo(_hoja(vectores)), PERFIL)
    lejos = pantalla.generar()
    pantalla.ampliar(8, (75, 37.5))
    cerca = pantalla.generar()
    assert cerca.zona.ancho == pytest.approx(lejos.zona.ancho / 8)
    diagonal = {c for c in range(64) if cerca.malla.matriz[:, c].any()}
    assert diagonal == set(range(64))  # continua, sin puntos separados
    centro = min(cerca.marca(75, 37.5))
    assert cerca.malla.matriz[centro[0]:, centro[1] - 1:centro[1] + 2].sum() > 5
    pantalla.ampliar(4)
    pantalla.desplazar(0, 100)
    assert pantalla.zona.y_max == pytest.approx(75)  # hacia abajo crecen los mm


def test_patrones_simbolos_claves_y_tramas() -> None:
    vectores = Vectores()
    vectores.trazo(_rectangulo(150, 80), cerrado=True)
    vectores.trazo(np.array([(10, 10), (140, 10)]), tipo=TipoTrazo.PUNTEADA)
    vectores.simbolo((30, 60), TipoSimbolo.INCLUIDO)
    vectores.simbolo((31, 60), TipoSimbolo.NOTABLE)  # no cabe junto al otro
    vectores.clave((75, 25), "a")
    region = Region("r", tuple(map(tuple, _rectangulo(60, 45, 80, 30))), trama=Trama.HORIZONTAL)
    vectores.region(region)
    vista = _ver(vectores)
    puntos = vista.malla.matriz

    def pin(x: float, y: float) -> tuple[int, int]:
        fila = round((y - vista.zona.y_min) / vista.zona.alto * 39)
        return fila, round((x - vista.zona.x_min) / vista.zona.ancho * 63)

    fila, inicio = pin(10, 10)
    assert puntos[fila, inicio:inicio + 8].tolist() == [True, False] * 4
    fila, columna = pin(30, 60)
    assert puntos[fila - 1:fila + 2, columna - 1:columna + 2].all()
    fila, columna = pin(75, 25)
    assert puntos[fila - 2:fila + 3, columna - 2:columna + 3].sum() == 1  # «a», un punto
    (f0, c0), (f1, c1) = pin(80, 30), pin(140, 75)
    assert puntos[f0 + 4:f1 - 3, c0 + 4:c1 - 3].any()
    assert len(vista.avisos) == 1 and "Símbolos que no caben" in vista.avisos[0]


def test_region_pequena_se_avisa() -> None:
    vectores = Vectores()
    vectores.trazo(_rectangulo(170, 90), cerrado=True)
    vectores.region(
        Region("r", tuple(map(tuple, _rectangulo(15, 15, 80, 40))), trama=Trama.VERTICAL))
    pantalla = Pantalla(OrigenDibujo(_hoja(vectores)), PERFIL)
    assert any("no se nota la trama" in a for a in pantalla.generar().avisos)
    pantalla.ampliar(5, (87.5, 47.5))
    assert pantalla.generar().avisos == ()


def test_edicion_a_mano() -> None:
    paso = PAGINA.distancia_mm
    linea = [(10, c) for c in range(5, 45)]
    vectores = Vectores()
    vectores.trazo(np.array([(5 * paso, 10 * paso), (44 * paso, 10 * paso)]), linea)
    vectores.trazo(np.array([(5 * paso, 0), (44 * paso, 0)]), [(0, c) for c in range(5, 45)])
    hoja = _hoja(vectores, puntos=[*linea, *((0, c) for c in range(5, 45))])
    malla = MallaPuntos(PAGINA).con_puntos(
        [p for p in linea if not 20 <= p[1] < 30] + [(20, c) for c in range(5, 45)])
    vista = Pantalla(OrigenDibujo(replace(hoja, malla=malla)), PERFIL).generar()
    filas = [f for f in range(40) if vista.malla.matriz[f].any()]
    assert len(filas) == 2  # sin la línea borrada entera y con la añadida
    cortada, anadida = (vista.malla.matriz[f] for f in filas)
    assert anadida.sum() == np.ptp(np.flatnonzero(anadida)) + 1
    huecos = np.diff(np.flatnonzero(cortada))
    assert (huecos > 1).sum() == 1 and huecos.max() == pytest.approx(11 * 59 / 39, abs=2)


def test_dibujo_sin_geometria_y_vacio() -> None:
    malla = MallaPuntos(PAGINA).con_puntos((f, f) for f in range(10, 60))
    vista = Pantalla(OrigenDibujo(PaginaGrafica(malla)), PERFIL).generar()
    filas = np.flatnonzero(vista.malla.matriz.any(axis=1))
    assert np.array_equal(filas, np.arange(filas[0], filas[-1] + 1)) and filas.size == 36
    vacia = Pantalla(OrigenDibujo(PaginaGrafica(MallaPuntos(PAGINA))), PERFIL).generar()
    assert vacia.malla.contar() == 0


def test_figura_y_hoja_de_un_reparto() -> None:
    triangulo = Figura((Poligono(
        TipoPoligono.TRIANGULO, (Punto(0, 0, "A"), Punto(4, 0, "B"), Punto(0, 4, "C")),
        marcar_vertices=True, trama=Trama.VERTICAL),))
    dibujo = dibujar_figura(triangulo, PAGINA)
    vista = Pantalla(
        OrigenDibujo(PaginaGrafica(dibujo.malla, origen=dibujo.origen)), PERFILES["monarch"]
    ).generar()
    assert vista.malla.contar() > 100

    grande = PaginaGrande.para_hojas(PAGINA, Cuadricula(1, 2))
    dibujo = dibujar_figura(triangulo, grande)
    montaje = montar(
        PaginaGrafica(dibujo.malla, origen=dibujo.origen), OpcionesMontaje(), Tabla.ESPANOL)
    hojas = [h for h in montaje.paginas if isinstance(h, PaginaGrafica)]
    limites = ((PAGINA.columnas - 1) * 2.5, (PAGINA.filas - 1) * 2.5)
    for hoja in hojas[-2:]:
        origen = OrigenDibujo(hoja)
        zona = origen.contenido(PERFIL.pagina)
        assert zona.x_min >= -1e-6 and zona.y_min >= -1e-6
        assert zona.x_max <= limites[0] + 1e-6 and zona.y_max <= limites[1] + 1e-6
        assert Pantalla(origen, PERFIL).generar().malla.contar() > 50


# Archivos.
@pytest.mark.parametrize("pixeles", [1, 10])
def test_png_exacto(parabola: OrigenGrafica, pixeles: int) -> None:
    malla = Pantalla(parabola, PERFIL).generar().malla
    imagen = cv2.imdecode(np.frombuffer(a_png(malla, pixeles), np.uint8), cv2.IMREAD_UNCHANGED)
    assert imagen.shape == (40 * pixeles, 64 * pixeles)
    assert set(np.unique(imagen).tolist()) == {0, 255}
    mitad = pixeles // 2
    assert np.array_equal(imagen[mitad::pixeles, mitad::pixeles] == 0, malla.matriz)
    assert (imagen == 0).sum() == malla.contar() * pixeles**2


def test_ebraille(parabola: OrigenGrafica) -> None:
    malla = Pantalla(parabola, PERFILES["monarch"]).generar().malla
    datos = DatosEbraille(
        "Parábola & recta", "Ana", "Centro", Tabla.CATALAN,
        momento=datetime(2026, 12, 23, 10, 5, 0, tzinfo=UTC), identificador="urn:uuid:1")
    partes = [
        Bloque((1, 0, 3), Estilo.TITULO), Bloque((1,), Estilo.LISTA), Bloque((3,), Estilo.LISTA),
        malla, Bloque((9,)), malla]
    contenido = a_ebraille(datos, partes)
    assert contenido[30:58] == b"mimetypeapplication/epub+zip"  # el primero y sin comprimir
    with zipfile.ZipFile(io.BytesIO(contenido)) as archivo:
        nombres = set(archivo.namelist())
        xml = {n: ET.fromstring(archivo.read(n)) for n in nombres if n[-3:] in ("xml", "opf", "tml")}
        assert archivo.read("ebraille/grafico-1.png") == a_png(malla)
    opf = {"o": "http://www.idpf.org/2007/opf", "dc": "http://purl.org/dc/elements/1.1/"}
    paquete = xml["package.opf"]
    declarados = {e.get("href") for e in paquete.iterfind(".//o:item", opf)}
    assert declarados == nombres - {"mimetype", "META-INF/container.xml", "package.opf"}
    metas = {e.get("property"): e.text for e in paquete.iterfind(".//o:meta", opf)}
    assert metas == {
        "dcterms:dateCopyrighted": "2026", "dcterms:modified": "2026-12-23T10:05:00Z",
        "a11y:brailleCellType": "6", "a11y:brailleSystem": "Catalan grade1",
        "a11y:completeTranscription": "true", "a11y:producer": "Centro",
        "a11y:tactileGraphics": "PNG"}
    assert paquete.find(".//dc:format", opf).text == "eBraille 1.0"
    assert paquete.find(".//dc:language", opf).text == "ca-Brai"
    assert paquete.find(".//dc:title", opf).text == "Parábola & recta"
    # El texto y las alternativas, solo en braille.
    for nombre in ("index.html", "ebraille/contenido.html"):
        visible = "".join(xml[nombre].itertext()) + "".join(
            e.get("alt", "") for e in xml[nombre].iter())
        assert visible.strip() and all(c.isspace() or 0x2800 < ord(c) <= 0x283F for c in visible)
    etiquetas = [e.tag.split("}")[1] for e in xml["ebraille/contenido.html"].iter()]
    assert etiquetas == [
        "html", "head", "title", "body", "h1", "ul", "li", "li", "p", "img", "p", "p", "img"]


def test_ebraille_necesita_sus_datos() -> None:
    with pytest.raises(ErrorExportacion):
        DatosEbraille("Parábola", " ", "Centro")
