"""Resumen del diálogo de imprimir: papel, modelo, páginas, avisos y trabajos."""

from imabraille.gui.modelo_impresora import aviso_modelo, nombre_modelo
from imabraille.i18n import _, traducir
from imabraille.impresion.modelos import Encuadernacion
from imabraille.nucleo.caras import Reparto
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.legibilidad.resumen import Legibilidad
from imabraille.nucleo.pagina import FORMATOS, Pagina
from imabraille.nucleo.proceso import Resultado


def _coma(valor: float) -> str:
    return f"{valor:g}".replace(".", ",")


def texto_papel(pagina: Pagina) -> str:
    """«A4 vertical, 210 por 297 mm»."""
    medidas = sorted((pagina.ancho_mm, pagina.alto_mm))
    nombre = next((n for n, m in FORMATOS.items() if sorted(m) == medidas), _("a medida"))
    orientacion = _("horizontal") if pagina.ancho_mm > pagina.alto_mm else _("vertical")
    return _("{papel} {orientacion}, {ancho} por {alto} mm").format(
        papel=nombre, orientacion=orientacion,
        ancho=_coma(pagina.ancho_mm), alto=_coma(pagina.alto_mm))


def avisos_resultado(resultado: Resultado) -> list[str]:
    """Una frase por aviso: líneas juntas, con su número en la lista, claves que no caben y tramas."""
    numeros = {linea.identificador: n for n, linea in enumerate(resultado.detectadas, 1)}
    return [
        _("Líneas {una} y {otra} demasiado juntas "
          "cerca de la fila {fila}, columna {columna}.").format(
            una=numeros[a.lineas[0]], otra=numeros[a.lineas[1]], fila=a.fila + 1, columna=a.columna + 1)
        for a in resultado.conversion.avisos
    ] + [*resultado.avisos_claves, *resultado.texturas.avisos]


def texto_resumen(
    reparto: Reparto, pagina: Pagina, avisos: list[str],
    encuadernacion: Encuadernacion = Encuadernacion.NORMAL, legibilidad: Legibilidad | None = None,
) -> str:
    """Resumen del trabajo, un dato por renglón. El primero es la legibilidad, si se ha revisado."""
    paginas = reparto.paginas
    mallas = [hoja.malla for hoja in paginas if isinstance(hoja, PaginaGrafica)]
    renglones = [
        *([] if legibilidad is None else [f"{traducir(legibilidad.texto())}."]),
        _("Impresora: {modelo}.").format(modelo=nombre_modelo(pagina.modelo)),
        *filter(None, [aviso_modelo(pagina.modelo)]),
        _("Papel: {papel}.").format(papel=texto_papel(pagina)),
        _("Ponga en la impresora este mismo tamaño de papel."),
    ]
    if len(mallas) < len(paginas):
        renglones.append(_("Páginas: {n}.").format(n=len(paginas)))
        if encuadernacion is not Encuadernacion.NORMAL:
            renglones.append(_("Encuadernación del texto: {modo}.").format(modo=_(encuadernacion.value)))
        renglones.append(traducir(reparto.resumen()))
        renglones.append(
            _("Texto: hasta {caracteres} caracteres por línea "
              "y {lineas} líneas por página.").format(
                caracteres=pagina.caracteres_por_linea, lineas=pagina.lineas_por_pagina))
    if mallas:
        renglones += [
            _("Distancia entre puntos: {mm} mm.").format(mm=_coma(pagina.distancia_mm)),
            _("Puntos: {n}.").format(n=sum(malla.contar() for malla in mallas)),
            _("Avisos: {n}.").format(n=len(avisos)) if avisos else _("Avisos: ninguno."),
        ]
    trabajos = len(reparto.trabajos())
    if trabajos > 1:
        renglones += [
            _("Trabajos: {n}. El texto y los gráficos se envían por separado, en orden.").format(
                n=trabajos),
            _("Con más copias se repite la serie entera."),
            _("No envíe nada más a la impresora hasta que terminen."),
        ]
    return "\n".join([*renglones, *map(traducir, avisos)])
