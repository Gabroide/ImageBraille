"""Alumnado, ficha, biblioteca y registro inventados, para las capturas del manual."""

from datetime import datetime, timedelta
from pathlib import Path

from imabraille.impresion.anotacion import contar
from imabraille.impresion.exportadores import Formato, exportar
from imabraille.impresion.modelos import MODELO_PREDETERMINADO
from imabraille.nucleo.aula.alumnado import Alumno, Grupo, guardar_alumno, guardar_grupo
from imabraille.nucleo.aula.base_datos import conectar
from imabraille.nucleo.aula.registro import Entrega, Procedencia, anotar_entrega
from imabraille.nucleo.biblioteca.almacen import Almacen
from imabraille.nucleo.biblioteca.entrada import DatosEntrada
from imabraille.nucleo.fichas.composicion import componer
from imabraille.nucleo.fichas.formato import guardar_ficha
from imabraille.nucleo.fichas.modelo import Cabecera, Ejercicio, Ficha, Version
from imabraille.nucleo.fichas.pautas import Pauta, TipoPauta
from imabraille.nucleo.pagina import Pagina

IMPRESORA = "Index Everest-D V5"
# Asignatura, curso, grupo, autora, título de la ficha, enunciados, y otros dos trabajos con su asignatura.
TEXTOS = {
    "es": ("Matemáticas", "3.º ESO", "3.º B", "Marta", "Funciones cuadráticas",
           "Dibuja la parábola que pasa por los puntos dados.", "Escribe las raíces de la función.",
           ("Rectas en el plano", "Matemáticas"), ("Mapa de los ríos", "Geografía")),
    "ca": ("Matemàtiques", "3r ESO", "3r B", "Marta", "Funcions quadràtiques",
           "Dibuixa la paràbola que passa pels punts donats.", "Escriu les arrels de la funció.",
           ("Rectes en el pla", "Matemàtiques"), ("Mapa dels rius", "Geografia")),
    "eu": ("Matematika", "DBH 3", "3. B", "Marta", "Funtzio koadratikoak",
           "Marraztu emandako puntuetatik pasatzen den parabola.", "Idatzi funtzioaren erroak.",
           ("Zuzenak planoan", "Matematika"), ("Ibaien mapa", "Geografia")),
    "gl": ("Matemáticas", "3.º ESO", "3.º B", "Marta", "Funcións cuadráticas",
           "Debuxa a parábola que pasa polos puntos dados.", "Escribe as raíces da función.",
           ("Rectas no plano", "Matemáticas"), ("Mapa dos ríos", "Xeografía")),
}


def _ficha(idioma: str, titulo: str, asignatura: str) -> Ficha:
    _asignatura, curso, _grupo, _autora, _titulo, primero, segundo, *_otros = TEXTOS[idioma]
    return Ficha(
        Cabecera(titulo, asignatura, curso), (
            Ejercicio(primero, lineas_respuesta=2, pauta=Pauta(TipoPauta.EJES)),
            Ejercicio(segundo, lineas_respuesta=3)),
        Pagina.desde_formato("A4"))


def crear_aula(idioma: str, biblioteca: Path, ficha: Path) -> None:
    """Escribe las entradas de la biblioteca, el archivo de la ficha y la base de datos.

    La base va en el `%APPDATA%` de este proceso: quien llama debe haberlo cambiado por uno temporal.
    """
    asignatura, curso, clase, autora, titulo, _primero, _segundo, *otros = TEXTOS[idioma]
    plantilla = _ficha(idioma, titulo, asignatura)
    guardar_ficha(plantilla, ficha)
    biblioteca.mkdir(parents=True)
    almacen = Almacen(biblioteca)
    for nombre, de in (*otros, (titulo, asignatura)):
        almacen.crear(
            DatosEntrada(nombre, asignatura=de, curso=curso, autor=autora, idioma=idioma),
            _ficha(idioma, nombre, de))
    datos = exportar(componer(plantilla, Version.ALUMNO), plantilla.pagina, Formato.IBE)
    recuento = contar([datos])
    with conectar() as conexion:
        grupo = guardar_grupo(conexion, Grupo(clase, curso, asignatura))
        ahora = datetime.now()
        for numero in range(1, 4):
            alumno = guardar_alumno(conexion, Alumno(f"Alias {numero}", grupo))
            anotar_entrega(conexion, Entrega(
                Procedencia(titulo, destinatario=alumno), datos, IMPRESORA,
                MODELO_PREDETERMINADO, recuento.hojas, recuento.caras, 1, recuento.puntos,
            ), ahora - timedelta(minutes=4 - numero))
