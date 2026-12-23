"""Registro sin ventana: filas, totales, periodos, reimpresión, preferencias y conservación."""

import json
from datetime import date, datetime
from pathlib import Path

import pytest

from imabraille.gui.aula.preferencias_registro import aplicar_conservacion
from imabraille.gui.envio import canales_de_trabajos, entregar
from imabraille.impresion.anotacion import registrar
from imabraille.impresion.canales import CanalArchivo, CanalColaWindows, CanalTCP, ErrorEnvio
from imabraille.impresion.index_v5 import generar_trabajos
from imabraille.impresion.reimpresion import Reimpresion, aviso_de_modelo, destinos, separar
from imabraille.nucleo.aula.alumnado import Alumno, Grupo, guardar_alumno, guardar_grupo
from imabraille.nucleo.aula.base_datos import ErrorAula, conectar
from imabraille.nucleo.aula.filas_registro import (
    Periodo, contar_anotaciones, describir_totales, fechas_de, fila_anotacion, leer_fecha,
    preguntar_limpieza, resumir_totales,
)
from imabraille.nucleo.aula.registro import (
    ARCHIVO, Anotacion, Entrega, Procedencia, anotar_entrega, borrar_anteriores, consultar,
    leer_copia,
)
from imabraille.nucleo.caras import repartir
from imabraille.nucleo.configuracion import (
    Configuracion, OpcionesImpresion, OpcionesRegistro, TipoCanal, cargar_configuracion,
    guardar_configuracion, ruta_configuracion,
)
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4")
HOY = date(2026, 5, 1)
B = Grupo("3.º ESO B", "3.º", "Matemáticas", id=1)
A = Grupo("4.º ESO A", "4.º", "Física", id=2)


def _anotacion(
    hojas: int = 3, caras: int | None = None, grupo: Grupo | None = None, alumno: str = "",
    fecha: str = "2026-03-12T10:42:00", copias: int = 1, impresora: str = "Index",
    copia: str | None = "x.ibe", modelo: str = PAGINA.modelo,
) -> Anotacion:
    return Anotacion(
        1, datetime.fromisoformat(fecha), "docente", 7 if alumno else None, alumno, grupo,
        "Mapa de España", "", "x", impresora, modelo, hojas, caras or hojas, copias, 9, None, copia)


# Textos.
def test_fila() -> None:
    assert fila_anotacion(_anotacion(3, 5, B, "Ana"), HOY) == (
        "12 de marzo, 10:42, Mapa de España, para Ana, 3 hojas a doble cara, Everest-D")
    assert fila_anotacion(_anotacion(1, grupo=B, modelo=""), date(2027, 1, 1)) == (
        "12 de marzo de 2026, 10:42, Mapa de España, para 3.º ESO B, 1 hoja")
    assert fila_anotacion(
        _anotacion(4, copias=2, impresora=ARCHIVO, copia=None), HOY).endswith(
        "4 hojas, Everest-D, 2 copias, guardado en un archivo, sin copia exacta")


def test_frase_de_totales() -> None:
    marzo = [_anotacion(88, grupo=B), _anotacion(76, grupo=A), _anotacion(50)]
    assert resumir_totales(marzo, HOY) == (
        "En marzo: 214 hojas; el grupo que más, 3.º ESO B con 88.")
    assert resumir_totales([_anotacion(1)], date(2027, 1, 1)) == "En marzo de 2026: 1 hoja."
    abril = _anotacion(12, grupo=A, fecha="2026-04-02T09:00:00")
    assert resumir_totales([*marzo, abril], HOY) == (
        "En total: 226 hojas; los grupos que más, con 88 cada uno: 3.º ESO B, 4.º ESO A.")
    assert "No hay ninguna" in resumir_totales([], HOY)
    assert contar_anotaciones(2) == "2 anotaciones."


def test_los_archivos_guardados_no_pasan_por_papel_gastado() -> None:
    assert resumir_totales([_anotacion(5), _anotacion(2, impresora=ARCHIVO)], HOY) == (
        "En marzo: 7 hojas. De ellas, 2 hojas no se imprimieron: son de archivos guardados.")


def test_grupos_con_el_mismo_nombre() -> None:
    otro = Grupo("3.º ESO B", "3.º", "Física", id=3)
    assert "3.º ESO B, 3.º, Matemáticas con 9" in resumir_totales(
        [_anotacion(9, grupo=B), _anotacion(2, grupo=otro)], HOY)


def test_tabla_de_totales() -> None:
    lineas = describir_totales(
        [_anotacion(88, grupo=B), _anotacion(2), _anotacion(1, fecha="2025-12-01T08:00:00")],
        HOY).split("\n")
    assert lineas[1:] == [
        "", "Por mes", "diciembre de 2025: 1 hoja en 1 anotación",
        "marzo: 90 hojas en 2 anotaciones",
        "", "Por grupo", "3.º ESO B, 3.º, Matemáticas: 88 hojas en 1 anotación",
        "sin grupo: 3 hojas en 2 anotaciones",
        "", "Por asignatura", "Matemáticas: 88 hojas en 1 anotación",
        "sin asignatura: 3 hojas en 2 anotaciones"]


def test_pregunta_antes_de_limpiar() -> None:
    pregunta = preguntar_limpieza(12, date(2025, 5, 1))
    assert "12 anotaciones anteriores al 1/5/2025" in pregunta and pregunta.endswith("¿Borrar?")


# Fechas.
def test_periodos() -> None:
    assert fechas_de(Periodo.TODO, HOY) == (None, None)
    assert fechas_de(Periodo.MES, HOY) == (HOY, None)
    assert fechas_de(Periodo.MES_ANTERIOR, date(2026, 1, 31)) == (
        date(2025, 12, 1), date(2025, 12, 31))
    assert fechas_de(Periodo.CURSO, HOY)[0] == date(2025, 9, 1)
    assert fechas_de(Periodo.CURSO, date(2026, 9, 1))[0] == date(2026, 9, 1)
    assert fechas_de(Periodo.FECHAS, HOY, "1/3/2026", "") == (date(2026, 3, 1), None)
    with pytest.raises(ErrorAula, match="posterior"):
        fechas_de(Periodo.FECHAS, HOY, "2/3/2026", "1/3/2026")


@pytest.mark.parametrize("texto", ["31/2/2026", "marzo", "1/3/26", "2026-03-01", "1/3"])
def test_fecha_no_valida(texto: str) -> None:
    with pytest.raises(ErrorAula, match="no es una fecha"):
        leer_fecha(texto)


# Reimprimir.
def _imprimir(tmp_path: Path, copias: int = 2) -> tuple[list[bytes], Alumno]:
    """Imprime en un archivo, para Ana, tres páginas de texto y una gráfica a doble cara."""
    with conectar() as base:
        ana = guardar_alumno(base, Alumno("Ana", guardar_grupo(base, Grupo("3.º ESO B"))))
    malla = MallaPuntos(PAGINA)
    malla.poner(10, 4)
    texto = PaginaTexto.desde_lineas([[1, 3], [], [63]])
    trabajos = generar_trabajos(
        repartir([[texto, texto, texto, PaginaGrafica(malla), texto]], True), PAGINA, copias)
    registrar(trabajos, Procedencia("Mapa", "C:/mapa.imabraille", ana, 72), PAGINA.modelo,
              CanalArchivo(tmp_path / "a.prn"), copias)
    return trabajos, ana


def _leer() -> list[Anotacion]:
    with conectar() as base:
        return consultar(base)


def test_reimprime_los_mismos_trabajos_y_los_anota(tmp_path: Path) -> None:
    trabajos, ana = _imprimir(tmp_path)
    primera, = _leer()
    assert len(trabajos) > 2 and separar(leer_copia(primera)) == trabajos
    reimpresion = Reimpresion.de(primera)
    canal = CanalArchivo(tmp_path / "otra.prn")
    canales = canales_de_trabajos(canal, len(trabajos))
    assert entregar(canales, reimpresion.trabajos, "Mapa") is None
    assert [c.ruta.read_bytes() for c in canales] == trabajos
    assert registrar(
        reimpresion.trabajos, reimpresion.procedencia, primera.modelo, canal, primera.copias
    ) is None
    segunda = _leer()[0]
    for campo in ("titulo", "ruta", "huella", "hojas", "caras", "copias", "alumno_id",
                  "grupo", "legibilidad", "copia"):
        assert getattr(segunda, campo) == getattr(primera, campo), campo
    assert segunda.id != primera.id and segunda.alumno_id == ana.id


def test_confirmacion_con_el_numero_de_hojas(tmp_path: Path) -> None:
    _imprimir(tmp_path)
    anotacion, = _leer()
    renglones = Reimpresion.de(anotacion).resumen(date.today()).split("\n")
    assert anotacion.hojas == 8
    assert renglones[0] == "Se imprimirá otra vez: 8 hojas a doble cara."
    assert "para Ana" in renglones[1] and renglones[2] == "Son las hojas de 2 copias."
    assert f"{PAGINA.caracteres_por_linea} caracteres por línea" in renglones[4]


def test_sin_copia_exacta_no_se_reimprime(tmp_path: Path) -> None:
    guardar_configuracion(
        Configuracion(registro=OpcionesRegistro(copias=False)), ruta_configuracion())
    _imprimir(tmp_path)
    anotacion, = _leer()
    assert anotacion.copia is None
    with pytest.raises(ErrorAula, match="no se guardó"):
        Reimpresion.de(anotacion)


def test_entrega_que_falla_a_medias() -> None:
    class Falla:
        def enviar(self, _datos: bytes, _nombre: str) -> None:
            raise ErrorEnvio("Sin papel.")

    class Va:
        def enviar(self, _datos: bytes, _nombre: str) -> None: ...

    assert entregar([Va(), Falla()], [b"a", b"b"], "x").startswith("Se entregaron 1 de 2")
    assert entregar([Falla(), Va()], [b"a", b"b"], "x") == "Sin papel."


def test_destinos() -> None:
    opciones = OpcionesImpresion(cola="Otra", equipo="aula", puerto=9100)
    lista, elegido, esta = destinos(["Index", "Otra"], opciones, "Index")
    assert [d.nombre for d in lista] == ["Index", "Otra", "aula:9100", ARCHIVO]
    assert (elegido, esta, lista[-1].canal) == (0, True, None)
    assert isinstance(lista[0].canal, CanalColaWindows)
    # La de aquella vez ya no está: se propone la última y se avisa.
    assert destinos(["Index", "Otra"], opciones, "Vieja")[1:] == (1, False)
    assert destinos(["Index", "Otra"], opciones, ARCHIVO)[1:] == (1, True)
    lista, elegido, esta = destinos([], opciones, "10.0.0.7:9101")
    canal = lista[elegido].canal
    assert esta and isinstance(canal, CanalTCP) and (canal.equipo, canal.puerto) == (
        "10.0.0.7", 9101)
    assert destinos([], OpcionesImpresion(TipoCanal.ARCHIVO), "Vieja")[1:] == (0, False)


def test_aviso_si_la_impresora_es_de_otro_modelo() -> None:
    modelos = {"Index": PAGINA.modelo, "Otra": "basic-d"}
    assert aviso_de_modelo(_anotacion(), "Index", modelos) is None
    assert aviso_de_modelo(_anotacion(), "Nueva", modelos) is None
    assert "Basic-D V5" in aviso_de_modelo(_anotacion(), "Otra", modelos)


# Preferencias.
def test_preferencias(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    configuracion = Configuracion(celdas_linea=20, registro=OpcionesRegistro(False, False, 24))
    guardar_configuracion(configuracion, ruta)
    assert cargar_configuracion(ruta) == configuracion
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    del contenido["configuracion"]["registro"]  # de antes de esta etapa
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion(celdas_linea=20)
    # Lo guardado cuando solo había meses: 12 era el valor por defecto; otro lo eligió alguien.
    for meses, conservar in ((12, None), (24, 24)):
        contenido["configuracion"]["registro"] = {"copias": True, "meses": meses}
        ruta.write_text(json.dumps(contenido), encoding="utf-8")
        leida = cargar_configuracion(ruta)
        assert (leida.celdas_linea, leida.registro.conservar) == (20, conservar)
    for meses in (0, 121):
        with pytest.raises(ValueError, match="entre 1 y 120"):
            OpcionesRegistro(meses=meses)


def test_al_empezar_el_curso_se_borra_lo_del_anterior() -> None:
    assert OpcionesRegistro().conservar is None
    with conectar() as base:
        for fecha in ("2025-09-01T08:00:00", "2026-06-20T09:00:00", "2026-08-31T23:59:59",
                      "2026-09-01T00:00:00"):
            anotar_entrega(
                base, Entrega(Procedencia("a"), b"x", "Index", PAGINA.modelo, 1, 1, 1, 1),
                datetime.fromisoformat(fecha))
        assert borrar_anteriores(base, None, date(2026, 8, 31)) == 0  # aún es el mismo curso
        assert borrar_anteriores(base, None, date(2026, 9, 1)) == 3
        assert borrar_anteriores(base, None, date(2027, 6, 30)) == 0
    assert leer_copia(_leer()[0]) == b"x"


def test_al_abrir_se_borra_lo_antiguo() -> None:
    class Principal:
        archivo = type("Archivo", (), {"registro": OpcionesRegistro()})
        dicho: list[str] = []

        def estado(self, texto: str) -> None:
            self.dicho.append(texto)

    principal = Principal()
    aplicar_conservacion(principal)  # sin base de datos no hace nada
    with conectar() as base:
        for fecha in (datetime(2001, 1, 1), datetime.now()):
            anotar_entrega(
                base, Entrega(Procedencia("a"), b"x", "Index", PAGINA.modelo, 1, 1, 1, 1), fecha)
    aplicar_conservacion(principal)
    aplicar_conservacion(principal)
    assert principal.dicho == ["Borrada 1 anotación antigua del registro de impresiones."]
    assert len(_leer()) == 1 and leer_copia(_leer()[0]) == b"x"
