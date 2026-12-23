"""Textos del registro de impresiones: filas, totales y preguntas; y los periodos que se eligen."""

import re
from collections.abc import Sequence
from datetime import date, timedelta
from enum import Enum

from imabraille.i18n import MN_, M_, N_, Mensaje, unir
from imabraille.impresion.modelos import MODELOS
from imabraille.nucleo.biblioteca.filas import escribir_fecha

from .base_datos import ErrorAula
from .registro import ARCHIVO, Agrupacion, Anotacion, inicio_de_curso, totales

_MESES = (
    N_("enero"), N_("febrero"), N_("marzo"), N_("abril"), N_("mayo"), N_("junio"), N_("julio"),
    N_("agosto"), N_("septiembre"), N_("octubre"), N_("noviembre"), N_("diciembre"))
_APARTADOS = {
    Agrupacion.MES: N_("Por mes"),
    Agrupacion.GRUPO: N_("Por grupo"),
    Agrupacion.ASIGNATURA: N_("Por asignatura"),
}


class Periodo(Enum):
    """Fechas que se consultan sin tener que escribirlas."""

    TODO = N_("cualquier fecha")
    MES = N_("este mes")
    MES_ANTERIOR = N_("el mes pasado")
    CURSO = N_("este curso, desde el 1 de septiembre")
    FECHAS = N_("entre dos fechas")


def leer_fecha(texto: str) -> date | None:
    """«12/3/2026», también con guiones o puntos; None si está vacía. Lanza `ErrorAula`."""
    texto = texto.strip()
    if not texto:
        return None
    partes = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", texto, re.ASCII)
    try:
        dia, mes, ano = map(int, partes.groups())
        return date(ano, mes, dia)
    except (AttributeError, ValueError):
        raise ErrorAula(M_(
            "«{texto}» no es una fecha. Escriba el día, el mes y el año, por ejemplo 12/3/2026.",
            texto=texto)) from None


def fechas_de(
    periodo: Periodo, hoy: date, desde: str = "", hasta: str = ""
) -> tuple[date | None, date | None]:
    """Primer y último día. `desde` y `hasta` son lo escrito para `FECHAS`. Lanza `ErrorAula`."""
    if periodo is Periodo.MES:
        return hoy.replace(day=1), None
    if periodo is Periodo.MES_ANTERIOR:
        ultimo = hoy.replace(day=1) - timedelta(days=1)
        return ultimo.replace(day=1), ultimo
    if periodo is Periodo.CURSO:
        return inicio_de_curso(hoy), None
    if periodo is Periodo.TODO:
        return None, None
    primero, ultimo = leer_fecha(desde), leer_fecha(hasta)
    if primero and ultimo and primero > ultimo:
        raise ErrorAula(M_("La primera fecha es posterior a la última."))
    return primero, ultimo


def fila_anotacion(anotacion: Anotacion, hoy: date) -> Mensaje:
    """«12 de marzo, 10:42, Mapa de España, para Ana, 3 hojas a doble cara, Everest-D»."""
    modelo = MODELOS.get(anotacion.modelo)
    partes = [
        escribir_fecha(anotacion.fecha, hoy), f"{anotacion.fecha:%H:%M}", anotacion.titulo,
        _destinatario(anotacion), escribir_hojas(anotacion),
        None if modelo is None else modelo.nombre.removesuffix(" V5")]
    if anotacion.copias > 1:
        partes.append(MN_("{n} copia", "{n} copias", anotacion.copias))
    if anotacion.impresora == ARCHIVO:
        partes.append(M_("guardado en un archivo"))
    if anotacion.copia is None:
        partes.append(M_("sin copia exacta"))
    return unir(filter(None, partes), ", ")


def _destinatario(anotacion: Anotacion) -> Mensaje | None:
    if anotacion.alumno_id is not None:
        return M_("para {nombre}", nombre=anotacion.alumno)
    return None if anotacion.grupo is None else M_("para {nombre}", nombre=anotacion.grupo.nombre)


def escribir_hojas(anotacion: Anotacion) -> Mensaje:
    """«3 hojas» o «3 hojas a doble cara», las de todas las copias."""
    if anotacion.caras > anotacion.hojas:
        return MN_("{n} hoja a doble cara", "{n} hojas a doble cara", anotacion.hojas)
    return MN_("{n} hoja", "{n} hojas", anotacion.hojas)


def resumir_totales(anotaciones: Sequence[Anotacion], hoy: date) -> Mensaje:
    """«En marzo: 214 hojas; el grupo que más, 3.º ESO B con 88.»"""
    if not anotaciones:
        return M_("No hay ninguna anotación. Cambie las fechas o los demás filtros.")
    hojas = sum(a.hojas for a in anotaciones)
    detalle: list[Mensaje] = [MN_("{n} hoja", "{n} hojas", hojas)]
    grupos = [t for t in totales(anotaciones, Agrupacion.GRUPO) if t.clave]
    primeros = [t for t in grupos if t.hojas == grupos[0].hojas]
    if primeros:
        nombres = _nombres_cortos(anotaciones)
        escritos = unir((nombres[t.clave] for t in primeros), ", ")
        detalle.append(
            M_("el grupo que más, {grupo} con {n}", grupo=escritos, n=primeros[0].hojas)
            if len(primeros) == 1 else
            M_("los grupos que más, con {n} cada uno: {grupos}", grupos=escritos,
               n=primeros[0].hojas))
    meses = totales(anotaciones, Agrupacion.MES)
    texto = unir(detalle, "; ")
    partes = [
        M_("En {mes}: {detalle}.", mes=_mes(meses[0].clave, hoy), detalle=texto)
        if len(meses) == 1 else M_("En total: {detalle}.", detalle=texto)]
    guardadas = sum(a.hojas for a in anotaciones if a.impresora == ARCHIVO)
    if guardadas:
        partes.append(MN_(
            "De ellas, {n} hoja no se imprimió: es de archivos guardados.",
            "De ellas, {n} hojas no se imprimieron: son de archivos guardados.", guardadas))
    return unir(partes)


def _nombres_cortos(anotaciones: Sequence[Anotacion]) -> dict[str, str]:
    """El nombre de cada grupo, o todos sus datos si otro se llama igual."""
    nombres = {str(a.grupo.texto()): a.grupo.nombre for a in anotaciones if a.grupo is not None}
    repetidos = list(nombres.values())
    return {
        clave: clave if repetidos.count(nombre) > 1 else nombre
        for clave, nombre in nombres.items()}


def _mes(clave: str, hoy: date) -> Mensaje:
    """«marzo», con el año si no es el de `hoy`."""
    ano, mes = map(int, clave.split("-"))
    nombre = M_(_MESES[mes - 1])
    return nombre if ano == hoy.year else M_("{mes} de {anio}", mes=nombre, anio=ano)


def describir_totales(anotaciones: Sequence[Anotacion], hoy: date) -> Mensaje:
    """El resumen y, debajo, las hojas de cada mes, grupo y asignatura, una línea cada uno."""
    lineas: list[object] = [resumir_totales(anotaciones, hoy)]
    for por, titulo in _APARTADOS.items() if anotaciones else ():
        lineas += ["", M_(titulo)]
        for total in totales(anotaciones, por):
            if por is Agrupacion.MES:
                nombre = _mes(total.clave, hoy)
            else:
                nombre = total.clave or (
                    M_("sin grupo") if por is Agrupacion.GRUPO else M_("sin asignatura"))
            lineas.append(M_(
                "{nombre}: {hojas} en {veces}", nombre=nombre,
                hojas=MN_("{n} hoja", "{n} hojas", total.hojas),
                veces=MN_("{n} anotación", "{n} anotaciones", total.entregas)))
    return unir(lineas, "\n")


def contar_anotaciones(cuantas: int) -> Mensaje:
    """«12 anotaciones.»"""
    return MN_("{n} anotación.", "{n} anotaciones.", cuantas)


def preguntar_limpieza(cuantas: int, limite: date) -> Mensaje:
    """Lo que se borrará del registro, para confirmarlo."""
    dia = f"{limite.day}/{limite.month}/{limite.year}"
    return unir((
        MN_("Se borrará {n} anotación anterior al {dia}, con su copia exacta.",
            "Se borrarán {n} anotaciones anteriores al {dia}, con sus copias exactas.",
            cuantas, dia=dia),
        M_("No se puede deshacer. ¿Borrar?")))
