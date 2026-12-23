"""Una línea de texto por ejercicio, dato, campo o página, para las listas y los anuncios."""

from dataclasses import dataclass

from imabraille.i18n import MN_, M_, CASTELLANO, Contenido, Mensaje, unir
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.estadistica.estado import EstadoEstadistica
from imabraille.nucleo.funciones.definicion_grafica import construir_grafica
from imabraille.nucleo.funciones.descripcion import enumerar
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.formula import expresion_escrita
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.tipos import TIPOS
from imabraille.nucleo.geometria.definicion import construir_elementos
from imabraille.nucleo.geometria.estado import EstadoFigura
from imabraille.nucleo.geometria.formas import FORMAS, Clase
from imabraille.nucleo.geometria.textos import nombrar_todos
from imabraille.nucleo.proyecto import EstadoDibujo, Proyecto, ProyectoDocumento
from imabraille.nucleo.proyecto_ocultos import hay_ocultos

from .modelo import Ejercicio
from .pautas import Pauta
from .variantes import CampoVariable, EstadoVariable, ParametroVariable

MAX_ENUNCIADO = 80


def describir_material(
    proyecto: Proyecto | ProyectoDocumento | EstadoDibujo,
    escritura: Escritura = Escritura.PALABRAS, idioma: Contenido = CASTELLANO,
) -> str:
    """«gráfica de x al cuadrado», «figura: triángulo ABC» o «imagen «mapa.png»»."""
    if isinstance(proyecto, EstadoGrafica):
        texto = _describir_grafica(proyecto, escritura, idioma)
    elif isinstance(proyecto, EstadoFigura):
        texto = idioma.t("figura: {elementos}").format(elementos=", ".join(
            nombrar_todos(construir_elementos(proyecto.elementos), idioma)))
    elif isinstance(proyecto, EstadoEstadistica):
        texto = idioma.t("gráfico estadístico, {tipo}").format(
            tipo=idioma.t(proyecto.grafico.tipo.value))
    elif isinstance(proyecto, ProyectoDocumento):
        texto = idioma.t("documento «{nombre}»").format(nombre=proyecto.estado.nombre)
    else:
        texto = idioma.t("imagen «{nombre}»").format(nombre=proyecto.estado.nombre_imagen)
    if isinstance(proyecto, EstadoVariable) and hay_ocultos(proyecto):
        texto = idioma.t("{material}, con partes ocultas al alumno").format(material=texto)
    return texto


def _describir_grafica(
    estado: EstadoGrafica, escritura: Escritura, idioma: Contenido
) -> str:
    formulas = []
    for curva in construir_grafica(estado.funciones).curvas:
        tramos = curva.funcion.tramos
        formulas.append(
            expresion_escrita(tramos[0].expresion, escritura, idioma) if len(tramos) == 1
            else idioma.t("una función a trozos"))
    return idioma.t("gráfica de {formulas}").format(formulas=enumerar(formulas, idioma))


def describir_pauta(pauta: Pauta, idioma: Contenido = CASTELLANO) -> str:
    """«ejes vacíos», «cuadrícula de puntos, con ejes» o «puntos para unir, 5 puntos»."""
    partes = [idioma.t(pauta.tipo.value)]
    if pauta.puntos:
        n = len(pauta.puntos)
        partes.append(idioma.nt("{n} punto", "{n} puntos", n).format(n=n))
    if pauta.ejes:
        partes.append(idioma.t("con ejes"))
    return ", ".join(partes)


def fila_ejercicio(
    numero: int, ejercicio: Ejercicio, material: str = "", idioma: Contenido = CASTELLANO
) -> str:
    """«Ejercicio 3: Representa la función; material: gráfica de x² - 4; con variantes».

    `material` es su descripción, si lo lleva.
    """
    enunciado = " ".join(ejercicio.enunciado.split())
    if len(enunciado) > MAX_ENUNCIADO:
        enunciado = enunciado[:MAX_ENUNCIADO].rstrip() + "…"
    partes = [idioma.t("Ejercicio {n}: {enunciado}").format(
        n=numero, enunciado=enunciado.removesuffix("."))]
    if ejercicio.material is not None:
        partes.append(idioma.t("material: {material}").format(material=material))
    if ejercicio.pauta is not None:
        partes.append(idioma.t("pauta: {pauta}").format(
            pauta=describir_pauta(ejercicio.pauta, idioma)))
    if ejercicio.lineas_respuesta:
        n = ejercicio.lineas_respuesta
        partes.append(
            idioma.nt("{n} línea de respuesta", "{n} líneas de respuesta", n).format(n=n))
    if ejercicio.solucion:
        partes.append(idioma.t("con solución escrita"))
    if ejercicio.variantes is not None:
        partes.append(idioma.t("con variantes"))
    return "; ".join(partes)


# Variantes.
def fila_dato(dato: ParametroVariable, distinto_de_cero: bool = False) -> Mensaje:
    """«a: de -3 a 3, de 1 en 1, distinto de 0» o «b: uno de estos valores: 2; 4; 6»."""
    if dato.lista:
        texto = M_("{nombre}: uno de estos valores: {valores}", nombre=dato.nombre,
                   valores="; ".join(dato.lista))
    else:
        texto = M_("{nombre}: de {desde} a {hasta}, de {paso} en {paso}", nombre=dato.nombre,
                   desde=dato.desde, hasta=dato.hasta, paso=dato.paso)
    return unir((texto, M_("distinto de 0")), ", ") if distinto_de_cero else texto


@dataclass(frozen=True)
class CampoProyecto:
    """Campo del proyecto que puede cambiar en cada variante, con su valor actual."""

    parte: int
    campo: str
    nombre: str
    valor: str
    tramo: int = 0

    def variable(self, texto: str) -> CampoVariable:
        """El campo con otro texto, que cita los datos: «{a}»."""
        return CampoVariable(self.parte, self.campo, texto, self.tramo)

    def es(self, campo: CampoVariable) -> bool:
        """Si es ese campo."""
        return (self.parte, self.campo, self.tramo) == (campo.parte, campo.campo, campo.tramo)

    def fila(self, texto: str | None) -> Mensaje:
        """El campo con su valor, o con el `texto` que lo cambia."""
        nombre = self.nombre[:1].upper() + self.nombre[1:]
        if texto is None:
            return M_("{campo}: {valor}, no cambia", campo=nombre, valor=_corto(self.valor))
        return M_("{campo}: cambia, {texto}", campo=nombre, texto=_corto(texto))


def _corto(valor: str) -> str:
    """En una línea; los campos vacíos se dicen."""
    return "; ".join(valor.split("\n")) if valor.strip() else M_("vacío")


def campos_de(estado: EstadoVariable, idioma: Contenido = CASTELLANO) -> list[CampoProyecto]:
    """Los campos con números o textos de las funciones de la gráfica o de la figura."""
    if isinstance(estado, EstadoFigura):
        nombres = nombrar_todos(construir_elementos(estado.elementos), idioma)
        return [
            CampoProyecto(i, c.clave, f"{nombre}, {_en(c.etiqueta, idioma)}", datos.valor(c.clave))
            for i, (nombre, datos) in enumerate(zip(nombres, estado.elementos))
            for c in FORMAS[datos.forma].campos if c.clase not in (Clase.CASILLA, Clase.OPCION)]
    campos = []
    curvas = construir_grafica(estado.funciones).curvas
    for i, (curva, funcion) in enumerate(zip(curvas, estado.funciones)):
        for j, tramo in enumerate(funcion.tramos):
            lugar = []
            if len(curvas) > 1:
                lugar.append(idioma.t("función {clave}").format(clave=curva.clave))
            if len(funcion.tramos) > 1:
                lugar.append(idioma.t("tramo {n}").format(n=j + 1))
            campos += [
                CampoProyecto(
                    i, p.nombre, ", ".join((*lugar, _en(p.etiqueta, idioma))),
                    tramo.valor(p.nombre), j)
                for p in TIPOS[tramo.tipo].parametros if not p.opciones]
    return campos


def _en(texto: str, idioma: Contenido) -> str:
    return texto.en(idioma) if isinstance(texto, Mensaje) else idioma.t(texto)


# Páginas.
def describir_pagina(hoja: PaginaBraille, numero: int, total: int) -> Mensaje:
    """«Página 2 de 5: gráfico, 830 puntos»."""
    if isinstance(hoja, PaginaGrafica):
        puntos = hoja.malla.contar()
        que = unir((M_("gráfico"), MN_("{n} punto", "{n} puntos", puntos)), ", ")
    else:
        que = M_("texto")
    return M_("Página {n} de {total}: {que}", n=numero, total=total, que=que)
