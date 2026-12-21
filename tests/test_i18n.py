"""Traducción: respaldo al castellano, ajustes de idioma y comprobación de los catálogos."""

import json
import pickle
from pathlib import Path

import pytest

from herramientas.traducciones import (
    actualizar,
    comprobar,
    compilar,
    extraer,
    leer,
    resumen,
    ruta_plantilla,
    ruta_po,
)
from imabraille import i18n
from imabraille.i18n import CASTELLANO, M_, MN_, Contenido, contenido, traducir, unir
from imabraille.nucleo.braille.tablas import (
    IGUAL_QUE_TABLA,
    Tabla,
    contenido_de,
    elegir_contenidos,
)
from imabraille.nucleo.configuracion import (
    Configuracion,
    OpcionesIdioma,
    cargar_configuracion,
    guardar_configuracion,
)
from imabraille.nucleo.cursor import anuncio_cambio
from imabraille.nucleo.funciones.textos import texto

PLANTILLA = '''msgid ""
msgstr "Content-Type: text/plain; charset=utf-8\\n"

msgid "{n} puntos"
msgstr ""

msgid "Abrir"
msgstr ""

msgid "{n} línea"
msgid_plural "{n} líneas"
msgstr[0] ""
msgstr[1] ""
'''


@pytest.fixture
def catalogos(tmp_path: Path) -> Path:
    """Catálogos sin traducir con tres cadenas."""
    ruta_plantilla(tmp_path).write_text(PLANTILLA, encoding="utf-8")
    actualizar(tmp_path)
    return tmp_path


def _traducir(carpeta: Path, idioma: str, antes: str, despues: str) -> None:
    ruta = ruta_po(carpeta, idioma)
    contenido_po = ruta.read_text(encoding="utf-8")
    assert antes in contenido_po
    ruta.write_text(contenido_po.replace(antes, despues), encoding="utf-8")


@pytest.fixture
def restaurar():
    """Deja la interfaz y los contenidos como estaban."""
    yield
    i18n.activar("es")
    elegir_contenidos(IGUAL_QUE_TABLA)


def test_sin_catalogo_queda_el_castellano(tmp_path: Path) -> None:
    euskera = Contenido("eu", tmp_path)
    assert euskera.t("Dominio: {conjunto}.") == "Dominio: {conjunto}."
    assert [euskera.nt("{n} dato", "{n} datos", n) for n in (1, 2)] == ["{n} dato", "{n} datos"]


def test_catalogo_danado_queda_el_castellano(catalogos: Path) -> None:
    ruta_po(catalogos, "eu").with_suffix(".mo").write_bytes(b"nada")
    assert Contenido("eu", catalogos).t("Abrir") == "Abrir"


def test_cadena_sin_traducir_queda_en_castellano(catalogos: Path) -> None:
    _traducir(catalogos, "eu", 'msgid "Abrir"\nmsgstr ""', 'msgid "Abrir"\nmsgstr "Ireki"')
    compilar(catalogos)
    euskera = Contenido("eu", catalogos)
    assert euskera.t("Abrir") == "Ireki"
    assert euskera.t("{n} puntos") == "{n} puntos"
    assert euskera.nt("{n} línea", "{n} líneas", 2) == "{n} líneas"


def test_idioma_desconocido() -> None:
    with pytest.raises(ValueError, match="«fr»"):
        contenido("fr")


def test_interfaz(catalogos: Path, monkeypatch: pytest.MonkeyPatch, restaurar: None) -> None:
    _traducir(catalogos, "gl", 'msgid "Abrir"\nmsgstr ""',
              'msgid "Abrir"\nmsgstr "Abrir (gl)"\n\nmsgctxt "menú"\nmsgid "Abrir"\nmsgstr "Outro"')
    compilar(catalogos)
    monkeypatch.setattr(i18n, "CARPETA", catalogos)
    monkeypatch.setattr(i18n, "idioma_del_sistema", lambda: "gl")
    i18n.activar(i18n.SISTEMA)
    assert i18n.idioma_interfaz() == "gl"
    assert (i18n._("Abrir"), i18n.pgettext("menú", "Abrir")) == ("Abrir (gl)", "Outro")
    assert i18n.ngettext("{n} línea", "{n} líneas", 1) == "{n} línea"
    i18n.activar("es")
    assert i18n._("Abrir") == i18n.pgettext("menú", "Abrir") == "Abrir"


def test_idioma_del_sistema(monkeypatch: pytest.MonkeyPatch) -> None:
    funcion = "GetUserDefaultUILanguage"
    for identificador, esperado in (
        (0x0C0A, "es"), (0x0403, "ca"), (0x0803, "ca"), (0x042D, "eu"), (0x0456, "gl"),
        (0x0409, "es"),
    ):
        nucleo = type("Nucleo", (), {funcion: staticmethod(lambda i=identificador: i)})
        monkeypatch.setattr(i18n.ctypes, "windll", type("Dll", (), {"kernel32": nucleo}))
        assert i18n.idioma_del_sistema() == esperado


def test_idioma_de_los_contenidos(restaurar: None) -> None:
    assert [contenido_de(t).idioma for t in Tabla] == ["es", "es", "ca", "eu", "gl"]
    assert texto("ap_dominio", contenido_de(Tabla.CATALAN)) == "Domini i recorregut"
    elegir_contenidos("ca")
    assert contenido_de(Tabla.ESPANOL) is contenido("ca")


def test_configuracion_de_idioma(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    idiomas = OpcionesIdioma("eu", "gl", Tabla.CATALAN)
    guardar_configuracion(Configuracion(idiomas=idiomas), ruta)
    assert cargar_configuracion(ruta).idiomas == idiomas
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    del datos["configuracion"]["idiomas"]  # como la guardaban las versiones anteriores
    datos["configuracion"]["celdas_linea"] = 20
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion(celdas_linea=20)
    for campos in ({"interfaz": "fr"}, {"contenidos": "sistema"}):
        with pytest.raises(ValueError, match="desconocido"):
            OpcionesIdioma(**campos)


def test_comprobar_marcadores(catalogos: Path) -> None:
    assert comprobar(catalogos) == []
    _traducir(catalogos, "ca", 'msgid "{n} puntos"\nmsgstr ""', 'msgid "{n} puntos"\nmsgstr "punts"')
    _traducir(catalogos, "gl", 'msgid "{n} puntos"\nmsgstr ""', 'msgid "{n} puntos"\nmsgstr "{n puntos"')
    _traducir(catalogos, "eu", 'msgstr[1] ""', 'msgstr[1] "{m} lerro"')
    errores = comprobar(catalogos)
    assert len(errores) == 3
    assert errores[0] == "ca: faltan o sobran {n} en «punts» («{n} puntos»)."
    assert errores[1].startswith("eu: faltan o sobran {m}, {n}")
    assert "llaves mal cerradas" in errores[2]


def test_actualizar_conserva_lo_traducido(catalogos: Path) -> None:
    _traducir(catalogos, "ca", 'msgid "Abrir"\nmsgstr ""', 'msgid "Abrir"\nmsgstr "Obrir"')
    ruta = ruta_plantilla(catalogos)
    ruta.write_text(PLANTILLA + '\nmsgid "Cerrar"\nmsgstr ""\n', encoding="utf-8")
    actualizar(catalogos)
    assert leer(ruta_po(catalogos, "ca"), "ca")["Abrir"].string == "Obrir"
    assert resumen(catalogos)[0] == "ca: 1 de 4 cadenas traducidas."


def test_catalogos_del_programa(tmp_path: Path) -> None:
    """La plantilla tiene todas las cadenas del código y los `.po` no tienen errores."""
    assert comprobar() == []
    extraer(tmp_path)
    cadenas = {(m.context, m.id) for m in leer(ruta_plantilla(tmp_path))}
    for ruta in (ruta_plantilla(i18n.CARPETA), *(ruta_po(i18n.CARPETA, i) for i in ("ca", "eu", "gl"))):
        assert {(m.context, m.id) for m in leer(ruta)} == cadenas, ruta


class _Falso(Contenido):
    """Idioma de prueba: pone lo que no conoce entre corchetes, sin tocar los marcadores."""

    def __init__(self) -> None:
        super().__init__("eu", Path("no existe"))

    def t(self, mensaje: str) -> str:
        return f"[{mensaje}]"

    def nt(self, singular: str, plural: str, n: int) -> str:
        return f"[{singular if n == 1 else plural}]"


def test_mensaje_del_nucleo() -> None:
    aviso = MN_("{n} punto", "{n} puntos", 2)
    error = ValueError(M_("Fila {fila}: {aviso}", fila=3, aviso=aviso))
    mensaje = M_("No se puede. {error}", error=error)
    assert mensaje == "No se puede. Fila 3: 2 puntos"
    assert mensaje.en(_Falso()) == "[No se puede. [Fila 3: [2 puntos]]]"
    assert pickle.loads(pickle.dumps(mensaje)).en(_Falso()) == mensaje.en(_Falso())


def test_mensaje_unido_y_con_mayuscula() -> None:
    region = M_("{uno} y {otro}", uno="la curva a", otro=lambda idioma: idioma.t("el eje"))
    assert region.con_mayuscula() == "La curva a y el eje"
    unido = unir((M_("Uno"), "{dos}", region.con_mayuscula()), ". ")
    assert unido == "Uno. {dos}. La curva a y el eje"
    assert unido.en(_Falso()) == "[[Uno]. {dos}. [la curva a y [el eje]]]"
    assert unir(()) == unir(()).en(_Falso()) == ""


def test_sustituir_un_dato_del_mensaje(tmp_path: Path) -> None:
    ruta = tmp_path / "mapa.png"
    mensaje = M_("Aviso: {causa}", causa=M_("No se puede leer «{ruta}».", ruta=ruta))
    corto = mensaje.sustituir(str(ruta), ruta.name)
    assert corto == "Aviso: No se puede leer «mapa.png»."
    assert corto.en(_Falso()) == "[Aviso: [No se puede leer «mapa.png».]]"


def test_la_interfaz_traduce_los_textos_del_nucleo(monkeypatch: pytest.MonkeyPatch) -> None:
    error = ValueError(M_("Ancho de {mm} mm no válido.", mm=5))
    assert traducir(error) == "Ancho de 5 mm no válido."
    monkeypatch.setattr(i18n, "interfaz", _Falso)
    assert traducir(error) == "[Ancho de 5 mm no válido.]"
    assert traducir("sin marcar") == "sin marcar"


def test_los_anuncios_usan_el_idioma_que_reciben() -> None:
    assert anuncio_cambio(0, 0, _Falso()) == "[Ningún punto cambiado]"
    assert anuncio_cambio(0, 0) == anuncio_cambio(0, 0, CASTELLANO) == "Ningún punto cambiado"


def test_manual_del_idioma_de_la_interfaz(tmp_path):
    (tmp_path / "MANUAL.md").write_text("es", encoding="utf-8")
    (tmp_path / "MANUAL.eu.md").write_text("eu", encoding="utf-8")
    assert i18n.ruta_manual("eu", tmp_path) == tmp_path / "MANUAL.eu.md"
    assert i18n.ruta_manual("gl", tmp_path) == tmp_path / "MANUAL.md"
    assert i18n.ruta_manual("es", tmp_path) == tmp_path / "MANUAL.md"


def test_manuales_traducidos_con_nota_y_mismos_apartados():
    carpeta = i18n.carpeta_programa()
    apartados = sum(1 for linea in (carpeta / "MANUAL.md").read_text(encoding="utf-8").splitlines()
                    if linea.startswith("#"))
    for idioma in ("ca", "eu", "gl"):
        ruta = i18n.ruta_manual(idioma, carpeta)
        assert ruta.name == f"MANUAL.{idioma}.md"
        lineas = ruta.read_text(encoding="utf-8").splitlines()
        assert lineas[2].startswith(">"), "falta la nota de traducción pendiente de revisión"
        # El glosario es un apartado más al final.
        assert sum(1 for linea in lineas if linea.startswith("#")) == apartados + 1
