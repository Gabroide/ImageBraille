"""Textos de la biblioteca: la fila y los detalles de una entrada, el recuento y las preguntas."""

from datetime import date, datetime

from imabraille.i18n import IDIOMAS, MN_, M_, N_, Mensaje, unir
from imabraille.nucleo.comparacion import sin_tildes
from imabraille.nucleo.legibilidad.perfiles import NOMBRES

from .almacen import DIAS_PAPELERA, Almacen
from .entrada import Entrada, TipoEntrada

_FECHAS = (
    N_("{dia} de enero"), N_("{dia} de febrero"), N_("{dia} de marzo"), N_("{dia} de abril"),
    N_("{dia} de mayo"), N_("{dia} de junio"), N_("{dia} de julio"), N_("{dia} de agosto"),
    N_("{dia} de septiembre"), N_("{dia} de octubre"), N_("{dia} de noviembre"),
    N_("{dia} de diciembre"))


def escribir_fecha(momento: datetime, hoy: date) -> Mensaje:
    """«12 de marzo», en la hora de este equipo; con el año si no es el de `hoy`."""
    dia = momento.astimezone().date()
    texto = M_(_FECHAS[dia.month - 1], dia=dia.day)
    if dia.year == hoy.year:
        return texto
    return M_("{fecha} de {anio}", fecha=texto, anio=dia.year)


def fila_entrada(entrada: Entrada, hoy: date) -> Mensaje:
    """«Mapa, Geografía, 1.º ESO, perfil intermedio, legibilidad 84, de Marta, 12 de marzo»."""
    datos = entrada.datos
    partes: list[object] = [datos.titulo]
    if entrada.tipo is TipoEntrada.FICHA:
        partes.append(M_("ficha"))
    partes += filter(None, (datos.asignatura, datos.curso))
    partes.append(M_("perfil {perfil}", perfil=M_(NOMBRES[datos.perfil])))
    if datos.legibilidad is not None:
        partes.append(M_("legibilidad {n}", n=datos.legibilidad))
    if datos.autor:
        partes.append(M_("de {autor}", autor=datos.autor))
    return unir((*partes, escribir_fecha(entrada.momento, hoy)), ", ")


def describir_entrada(entrada: Entrada, hoy: date) -> Mensaje:
    """Todos los datos de la entrada, uno por línea."""
    datos = entrada.datos
    lineas = [M_("Título: {texto}", texto=datos.titulo)]
    if entrada.tipo is TipoEntrada.FICHA:
        lineas.append(M_("Es una ficha de ejercicios."))
    lineas += [linea for texto, linea in (
        (datos.descripcion, M_("Descripción: {texto}", texto=datos.descripcion)),
        (datos.asignatura, M_("Asignatura: {texto}", texto=datos.asignatura)),
        (datos.curso, M_("Curso: {texto}", texto=datos.curso)),
        (datos.tema, M_("Tema: {texto}", texto=datos.tema)),
        (datos.etiquetas, M_("Etiquetas: {texto}", texto=", ".join(datos.etiquetas))),
        (datos.autor, M_("Autor: {texto}", texto=datos.autor)),
    ) if texto]
    return unir((
        *lineas,
        M_("Fecha: {texto}", texto=escribir_fecha(entrada.momento, hoy)),
        M_("Versión: {texto}", texto=entrada.version),
        M_("Idioma: {texto}", texto=M_(IDIOMAS[datos.idioma])),
        M_("Tabla braille: {texto}", texto=M_(datos.tabla.nombre)),
        M_("Perfil de lector: {texto}", texto=M_(NOMBRES[datos.perfil])),
        M_("Legibilidad: {texto}", texto=M_("sin gráficos que revisar")
           if datos.legibilidad is None else datos.legibilidad),
    ), "\n")


def contar_resultados(resultados: int, total: int, danadas: int) -> Mensaje:
    """«12 resultados.» y, si las hay, cuántas entradas no se pueden leer."""
    if not total:
        partes = [M_("La biblioteca está vacía. Guarde un trabajo con Control+Alt+G.")]
    elif not resultados:
        partes = [M_("Ningún resultado. Cambie el texto o los filtros.")]
    else:
        partes = [MN_("{n} resultado.", "{n} resultados.", resultados)]
    if danadas:
        partes.append(MN_(
            "Hay {n} entrada que no se puede leer.", "Hay {n} entradas que no se pueden leer.",
            danadas))
    return unir(partes)


def preguntar_borrado(entrada: Entrada, autor: str) -> Mensaje:
    """Lo que pasa al borrarla, con un aviso si la guardó otra persona."""
    datos = entrada.datos
    partes = [M_(
        "Se borrará «{titulo}» para todo el centro. Pasa a la papelera de la biblioteca, que se "
        "vacía a los {dias} días.", titulo=datos.titulo, dias=DIAS_PAPELERA)]
    if entrada.version > 1:
        partes.append(M_("También se borran sus versiones anteriores."))
    if sin_tildes(datos.autor) != sin_tildes(autor):
        partes.append(
            M_("Atención: no la guardó usted, sino {autor}.", autor=datos.autor) if datos.autor
            else M_("Atención: no dice quién la guardó."))
    return unir((*partes, M_("¿Borrar?")))


def describir_acceso(almacen: Almacen) -> Mensaje:
    """Resultado de probar una carpeta que ya se ha podido leer."""
    entradas = M_("Entradas, con las versiones anteriores: {n}.", n=len(almacen.ids()))
    if almacen.solo_lectura:
        return unir((M_(
            "La carpeta es de solo lectura: podrá buscar y abrir trabajos, pero no guardar ni "
            "borrar. Para guardar, pida permiso de escritura a quien administra la carpeta."),
            entradas))
    return unir((M_("La carpeta se puede leer y escribir."), entradas))
