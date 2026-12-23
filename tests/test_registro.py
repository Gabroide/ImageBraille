"""Registro de impresiones: anotación de cada camino, copias exactas, consultas y conservación."""

import csv
import io
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from imabraille.__main__ import main
from imabraille.i18n import CASTELLANO
from imabraille.impresion import anotacion
from imabraille.impresion.anotacion import Recuento, contar, registrar
from imabraille.impresion.canales import CanalArchivo, CanalTCP
from imabraille.impresion.exportadores import exportar, Formato
from imabraille.impresion.index_v5 import generar_trabajos
from imabraille.nucleo.aula import registro
from imabraille.nucleo.aula.alumnado import (
    Alumno, Grupo, borrar_alumno, guardar_alumno, guardar_grupo,
)
from imabraille.nucleo.aula.base_datos import ErrorAula, carpeta_copias, conectar
from imabraille.nucleo.aula.exportar_registro import exportar_csv, exportar_xlsx, tabla
from imabraille.nucleo.aula.registro import (
    Agrupacion, Anotacion, Entrega, Filtros, Procedencia, Total, anotar_entrega, borrar_anteriores,
    consultar, leer_copia, totales,
)
from imabraille.nucleo.caras import repartir
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica, PaginaTexto
from imabraille.nucleo.fichas.generacion import (
    OpcionesFichas, Versiones, copias_de, guardar, preparar,
)
from imabraille.nucleo.fichas.modelo import Cabecera, Ejercicio, Ficha
from imabraille.nucleo.filtros import PREAJUSTES
from imabraille.nucleo.lotes import Lote, OpcionesLote, ejecutar
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4")
MODELO = PAGINA.modelo


def _texto() -> PaginaTexto:
    return PaginaTexto.desde_lineas([[1, 3], [], [63]])  # 1 + 2 + 6 puntos


def _grafica(puntos: int = 5) -> PaginaGrafica:
    malla = MallaPuntos(PAGINA)
    for columna in range(puntos):
        malla.poner(10, 2 * columna)
    return PaginaGrafica(malla)


def _leer(filtros: Filtros = Filtros()) -> list[Anotacion]:
    with conectar() as base:
        return consultar(base, filtros)


def _clase() -> tuple[Alumno, Alumno]:
    with conectar() as base:
        mates = guardar_grupo(base, Grupo("3.º ESO B", asignatura="Matemáticas"))
        fisica = guardar_grupo(base, Grupo("4.º ESO A", asignatura="Física"))
        return (guardar_alumno(base, Alumno("Ana López", mates)),
                guardar_alumno(base, Alumno("Luis del Mar", fisica)))


def _anotar(
    ahora: str, datos: bytes = b"x", hojas: int = 1, impresora: str = "Index",
    procedencia: Procedencia = Procedencia("Mapa"), con_copia: bool = True,
) -> None:
    with conectar() as base:
        anotar_entrega(
            base, Entrega(procedencia, datos, impresora, MODELO, hojas, hojas, 1, 9),
            datetime.fromisoformat(ahora), con_copia)


# Recuento.
@pytest.mark.parametrize("paginas", [
    [_texto()] * 3, [_grafica()], [_texto(), _texto(), _texto(), _grafica(), _texto()]])
@pytest.mark.parametrize("doble", [False, True])
@pytest.mark.parametrize("copias", [1, 2])
def test_cuenta_como_el_reparto(paginas: Sequence[PaginaBraille], doble: bool, copias: int) -> None:
    reparto = repartir([paginas], doble)
    puntos = sum(5 if isinstance(p, PaginaGrafica) else 9 for p in paginas)
    esperado = Recuento(
        len(reparto.hojas) * copias, len(reparto.paginas) * copias, puntos * copias)
    assert contar(generar_trabajos(reparto, PAGINA, copias)) == esperado
    if copias == 1:  # el `.ibe` va en un solo trabajo, con los reversos en blanco
        datos = exportar(reparto.caras, PAGINA, Formato.IBE, doble_cara=reparto.doble_cara)
        assert contar([datos]) == esperado


# Anotar.
def test_imprimir_en_archivo_anota_las_hojas_y_la_copia(tmp_path: Path) -> None:
    ana, _luis = _clase()
    trabajos = generar_trabajos(
        repartir([[_texto(), _texto(), _texto(), _grafica()]], True), PAGINA, 2)
    canal = CanalArchivo(tmp_path / "a.prn")
    enviados = []
    for datos in trabajos:
        canal.enviar(datos, "a")
        enviados.append(canal.ruta.read_bytes())
    de = Procedencia("Mapa\nfísico", "C:/mapa.imabraille", ana, 72)
    assert registrar(trabajos, de, MODELO, canal, 2) is None
    fila, = _leer()
    assert (fila.hojas, fila.caras, fila.copias) == (6, 8, 2)
    assert (fila.titulo, fila.ruta, fila.legibilidad) == ("Mapa físico", de.ruta, 72)
    assert (fila.alumno, fila.grupo, fila.modelo) == ("Ana López", ana.grupo, MODELO)
    assert fila.impresora == "archivo" and fila.docente
    assert leer_copia(fila) == b"".join(enviados)


def test_dos_iguales_comparten_la_copia() -> None:
    trabajos = generar_trabajos(repartir([[_grafica()]], False), PAGINA)
    for _vez in range(2):
        registrar(trabajos, Procedencia("Mapa"), MODELO, CanalTCP("everest", 9100))
    registrar(generar_trabajos(repartir([[_grafica(6)]], False), PAGINA), Procedencia("b"), MODELO)
    filas = _leer()
    assert [f.impresora for f in filas] == ["archivo", "everest:9100", "everest:9100"]
    assert filas[1].copia == filas[2].copia != filas[0].copia
    assert {r.name for r in carpeta_copias().iterdir()} == {f.copia for f in filas}


def test_sin_copia_o_con_la_copia_danada() -> None:
    _anotar("2026-03-12T10:42:00", con_copia=False)
    with pytest.raises(ErrorAula, match="no se guardó"):
        leer_copia(_leer()[0])
    _anotar("2026-03-12T10:43:00")
    (carpeta_copias() / _leer()[0].copia).write_bytes(b"otra cosa")
    with pytest.raises(ErrorAula, match="dañada"):
        leer_copia(_leer()[0])
    _anotar("2026-03-12T10:44:00")  # la repone
    assert leer_copia(_leer()[0]) == b"x"


def test_un_fallo_al_anotar_solo_avisa(monkeypatch: pytest.MonkeyPatch) -> None:
    anotados = []
    monkeypatch.setattr(anotacion, "anotar", lambda _texto, error: anotados.append(error))
    trabajos = generar_trabajos(repartir([[_texto()]], False), PAGINA)

    def _lleno(*_datos: object) -> None:
        raise OSError("disco lleno")

    monkeypatch.setattr(registro, "escribir_seguro", _lleno)
    aviso = registrar(trabajos, Procedencia("a"), MODELO)
    assert "se ha entregado" in aviso and len(anotados) == 1
    assert _leer() == []  # ni una fila que diga que tiene copia
    borrado = Alumno("Eva", Grupo("X", id=99), id=99)
    assert registrar(trabajos, Procedencia("a", destinatario=borrado), MODELO) is not None


def test_un_lote_de_tres_archivos_crea_tres_filas(tmp_path: Path) -> None:
    archivos = []
    for nombre in ("a", "b", "c"):
        archivos.append(tmp_path / f"{nombre}.txt")
        archivos[-1].write_text(f"Texto {nombre}", encoding="utf-8")
    opciones = OpcionesLote(PAGINA, next(iter(PREAJUSTES)))
    lote = Lote(tuple(archivos), opciones, tmp_path / "salida")
    informe = ejecutar(lote, lambda _a: None, lambda: False)
    filas = sorted(_leer(), key=lambda f: f.titulo)
    assert [(f.titulo, f.ruta, f.hojas) for f in filas] == [
        (r.stem, str(r), 1) for r in archivos]
    assert [leer_copia(f) for f in filas] == [r.salida.read_bytes() for r in informe.resultados]
    assert [p.titulo for p in informe.procedencias] == ["a", "b", "c"]


def test_cada_ficha_es_de_su_alumno() -> None:
    ana, luis = _clase()
    ficha = Ficha(Cabecera("Sumas"), (Ejercicio("Calcula 2 + 2."),), PAGINA)
    copias = (*copias_de(ficha, Versiones.ALUMNO, ana, ()), *copias_de(ficha, Versiones.ALUMNO, luis, ()))
    preparacion = preparar(ficha, copias, lambda _a: None, lambda: False)
    de = preparacion.procedencias("sumas.imaficha")
    assert [(p.titulo, p.ruta, p.destinatario) for p in de] == [
        ("Sumas", "sumas.imaficha", ana), ("Sumas", "sumas.imaficha", luis)]
    opciones = OpcionesFichas(ruta="sumas.imaficha")
    guardar(preparacion, carpeta_copias().with_name("fichas"), opciones, lambda _a: None, lambda: False)
    assert sorted((f.alumno, f.titulo) for f in _leer()) == [
        ("Ana López", "Sumas"), ("Luis del Mar", "Sumas")]
    with conectar() as base:
        borrar_alumno(base, ana.id)
    quedan = _leer()
    assert [f.alumno for f in quedan] == ["Luis del Mar"]
    assert [r.name for r in carpeta_copias().iterdir()] == [quedan[0].copia]


def test_ordenes_de_consola(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    origen = tmp_path / "carta.txt"
    origen.write_text("Hola", encoding="utf-8")
    for extension in (".ibe", ".brf"):  # el BRF no se anota
        assert main(["convertir", str(origen), "--salida", str(tmp_path / f"carta{extension}")]) == 0
    enviados = []
    monkeypatch.setattr(CanalTCP, "enviar", lambda _canal, datos, _nombre: enviados.append(datos))
    orden = ["imprimir", str(tmp_path / "carta.ibe"), "--red", "everest:9100"]
    assert main(orden, lambda _pregunta: "n") == 1
    assert main(orden, lambda _pregunta: "s") == 0
    filas = _leer()
    assert [(f.titulo, f.impresora) for f in filas] == [
        ("carta", "everest:9100"), ("carta", "archivo")]
    assert leer_copia(filas[0]) == enviados[0]


# Consultar.
def test_filtros_y_totales() -> None:
    ana, luis = _clase()
    _anotar("2026-02-28T23:59:59", hojas=4, procedencia=Procedencia("a", destinatario=ana))
    _anotar("2026-03-01T00:00:00", hojas=9, procedencia=Procedencia("b", destinatario=luis))
    _anotar("2026-03-31T23:59:59", hojas=2, procedencia=Procedencia("c", destinatario=ana.grupo))
    _anotar("2026-04-01T00:00:00", hojas=1, impresora="Otra", procedencia=Procedencia("d"))

    def _titulos(**filtros: object) -> str:
        return "".join(f.titulo for f in _leer(Filtros(**filtros)))

    assert _titulos() == "dcba"
    assert _titulos(desde=date(2026, 3, 1), hasta=date(2026, 3, 31)) == "cb"
    assert _titulos(alumno_id=ana.id) == "a"
    assert _titulos(grupo_id=ana.grupo.id) == "ca"
    assert _titulos(asignatura="Física") == "b"
    assert _titulos(impresora="Otra") == "d"
    assert _titulos(hasta=date(2026, 3, 31), asignatura="Matemáticas") == "ca"
    filas = _leer()
    assert totales(filas, Agrupacion.MES) == [
        Total("2026-02", 1, 4), Total("2026-03", 2, 11), Total("2026-04", 1, 1)]
    assert totales(filas, Agrupacion.GRUPO) == [
        Total("4.º ESO A, Física", 1, 9), Total("3.º ESO B, Matemáticas", 2, 6), Total("", 1, 1)]
    assert [t.clave for t in totales(filas, Agrupacion.ASIGNATURA)] == ["Física", "Matemáticas", ""]


# Conservar.
def test_borrar_lo_anterior_a_doce_meses() -> None:
    _anotar("2025-12-22T23:59:59", b"vieja")
    _anotar("2025-12-22T12:00:00", b"compartida")
    _anotar("2025-12-23T00:00:00", b"compartida")
    with conectar() as base:
        assert borrar_anteriores(base, 12, date(2026, 12, 23)) == 2
        assert borrar_anteriores(base, 12, date(2026, 12, 23)) == 0
    fila, = _leer()
    assert leer_copia(fila) == b"compartida"
    assert len(list(carpeta_copias().iterdir())) == 1


def test_meses_sin_ese_dia() -> None:
    _anotar("2026-02-27T10:00:00")
    _anotar("2026-02-28T10:00:00")
    with conectar() as base:
        assert borrar_anteriores(base, 1, date(2026, 3, 31)) == 1
        with pytest.raises(ErrorAula):
            borrar_anteriores(base, 0, date(2026, 3, 31))


# Exportar.
def _para_exportar() -> list[Anotacion]:
    ana, luis = _clase()
    for titulo, para in (("=2x; «y»", ana), ("Ficha_de_ANA", ana), ("Gráfica del seno", luis),
                         ("Repaso lopez", None)):
        _anotar("2026-03-12T10:42:00", procedencia=Procedencia(titulo, "C:/Users/ana/x", para))
    return _leer()[::-1]


def test_csv_con_bom_y_punto_y_coma(tmp_path: Path) -> None:
    exportar_csv(_para_exportar(), tmp_path / "r.csv", None)
    datos = (tmp_path / "r.csv").read_bytes()
    assert datos.startswith(b"\xef\xbb\xbfFecha;Docente;Alumno;")
    filas = list(csv.DictReader(io.StringIO(datos.decode("utf-8-sig"), newline=""), delimiter=";"))
    assert filas[0]["Título"] == "'=2x; «y»" and filas[0]["Fecha"] == "2026-03-12 10:42:00"
    assert filas[0]["Alumno"] == "Ana López" and filas[0]["Ruta"] == "C:/Users/ana/x"


def test_xlsx_sin_formulas(tmp_path: Path) -> None:
    exportar_xlsx(_para_exportar(), tmp_path / "r.xlsx", None)
    hoja = load_workbook(tmp_path / "r.xlsx").active
    titulos = [c.value for c in hoja[1]]
    celda = hoja.cell(2, titulos.index("Título") + 1)
    assert (celda.value, celda.data_type) == ("=2x; «y»", "s")
    assert hoja.cell(2, titulos.index("Hojas") + 1).value == 1 and hoja.max_row == 5


def test_anonimizado_no_lleva_nombres(tmp_path: Path) -> None:
    filas = _para_exportar()
    nombres = ["Ana López", "Luis del Mar"]
    exportar_csv(filas, tmp_path / "r.csv", nombres)
    exportar_xlsx(filas, tmp_path / "r.xlsx", nombres)
    texto = (tmp_path / "r.csv").read_text(encoding="utf-8-sig")
    texto += str(list(load_workbook(tmp_path / "r.xlsx").active.values))
    for secreto in ("ana", "lópez", "lopez", "luis", "users", filas[0].docente):
        assert secreto.casefold() not in texto.casefold()
    celdas = tabla(filas, nombres, CASTELLANO)
    titulo, alumno = celdas[0].index("Título"), celdas[0].index("Alumno")
    assert [f[titulo] for f in celdas[1:]] == [
        "=2x; «y»", "(título oculto)", "Gráfica del seno", "(título oculto)"]
    assert [f[alumno] for f in celdas[1:]] == [
        *[f"Alumno {filas[0].alumno_id}"] * 2, f"Alumno {filas[2].alumno_id}", ""]
    assert "Ruta" not in celdas[0]
