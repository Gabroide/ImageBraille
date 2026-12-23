"""Página de texto de una figura: elementos con sus propiedades, claves y escala."""

from imabraille.i18n import CASTELLANO, Contenido
from imabraille.nucleo.braille.maquetacion import Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.braille.texto_matematico import a_bloque
from imabraille.nucleo.claves_graficas import DISTANCIA_LETRAS_MM
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.funciones.descripcion import describir_decimal, enumerar
from imabraille.nucleo.funciones.ejes import CADA_LARGA
from imabraille.nucleo.funciones.formula import valor_escrito
from imabraille.nucleo.funciones.informe import Seccion
from imabraille.nucleo.funciones.modelo import Estilo as EstiloLinea
from imabraille.nucleo.funciones.notacion import notacion_por_defecto
from imabraille.nucleo.funciones.paginas import NOMBRES_TRAMA
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.textos import texto as texto_funciones

from .elementos import (
    Angulo, Circular, Conica, Elemento, Elipse, Lineal, Poligono, Punto, Rotulo, TipoConica,
    TipoLinea,
)
from .exactos import a_valor
from .figura import FiguraTactil
from .propiedades import nombre_lado, nombre_vertice, propiedades
from .textos import nombrar_todos, texto


def redactar_figura(
    dibujo: FiguraTactil, idioma: Contenido = CASTELLANO,
    escritura: Escritura = Escritura.PALABRAS,
) -> tuple[Seccion, ...]:
    """Un apartado por elemento y, detrás, claves, rellenos, símbolos y escala."""
    elementos = dibujo.figura.elementos
    secciones = [*redactar_elementos(dibujo, idioma, escritura)]
    secciones += [
        Seccion(texto(clave, idioma), frases)
        for clave, frases in (
            ("claves", _claves(dibujo, idioma)), ("rellenos", _rellenos(dibujo, idioma)),
            ("simbolos", _simbolos(elementos, idioma)), ("escala", _escala(dibujo, idioma)))
        if frases]
    return tuple(secciones)


def redactar_elementos(
    dibujo: FiguraTactil, idioma: Contenido, escritura: Escritura
) -> tuple[Seccion, ...]:
    """Las propiedades de cada elemento, sin nada de cómo se lee el dibujo."""
    elementos = dibujo.figura.elementos
    return tuple(
        Seccion(nombre[0].upper() + nombre[1:], _elemento(e, dibujo.figura.ejes, idioma, escritura))
        for e, nombre in zip(elementos, nombrar_todos(elementos, idioma)))


def redactar_encima(dibujo: FiguraTactil, idioma: Contenido) -> tuple[Seccion, ...]:
    """Como `redactar_figura`, para las páginas de una gráfica, que ya explica su escala."""
    return redactar_figura(dibujo, idioma, notacion_por_defecto().escritura)[:-1]


def frases_lectura(
    dibujo: FiguraTactil, idioma: Contenido, con_escala: bool = True
) -> tuple[str, ...]:
    """Claves, rellenos y escala: lo necesario para leer el dibujo, sin las propiedades."""
    escala = _escala(dibujo, idioma)[1:] if con_escala else ()  # la primera dice su página
    return (*_claves(dibujo, idioma), *_rellenos(dibujo, idioma), *escala)


def componer_figura(dibujo: FiguraTactil, tabla: Tabla, titulo: str = "") -> list[PaginaBraille]:
    """Páginas de texto, en el idioma de la tabla, y la figura en la última.

    Lanza `ErrorTraduccion` si no se puede pasar a braille.
    """
    idioma = contenido_de(tabla)
    frases = [(titulo or texto("titulo", idioma), Estilo.TITULO)]
    for seccion in redactar_figura(dibujo, idioma, notacion_por_defecto().escritura):
        frases.append((seccion.titulo, Estilo.TITULO))
        frases += [(frase, Estilo.LISTA) for frase in seccion.frases]
    bloques = [a_bloque(frase, tabla, estilo) for frase, estilo in frases]
    pagina = dibujo.escala.pagina
    return [
        *maquetar(bloques, pagina.caracteres_por_linea, pagina.lineas_por_pagina),
        PaginaGrafica(dibujo.malla, origen=dibujo.origen)]


def _elemento(
    e: Elemento, ejes: bool, idioma: Contenido, escritura: Escritura
) -> tuple[str, ...]:
    """Posición, si hay ejes o no tiene otros datos, medidas y marcas."""
    frases = []
    if isinstance(e, Punto | Rotulo):
        frases.append(texto("coordenadas", idioma, **_coordenadas(e, idioma, escritura)))
    elif ejes or isinstance(e, Conica) or (
        isinstance(e, Lineal) and e.tipo is not TipoLinea.SEGMENTO
    ):
        for que, nombre, punto in _puntos(e):
            quien = f"{texto(que, idioma).capitalize()} {nombre}".strip()
            frases.append(
                texto("posicion", idioma, quien=quien, **_coordenadas(punto, idioma, escritura)))
    frases += [
        texto(p.medida.value, idioma, de=p.de, v=valor_escrito(p.valor, idioma, escritura))
        for p in propiedades(e)]
    return (*frases, *frases_marcas(e, idioma))


def _coordenadas(
    punto: Punto | Rotulo, idioma: Contenido, escritura: Escritura
) -> dict[str, str]:
    return {
        eje: valor_escrito(a_valor(v), idioma, escritura)
        for eje, v in (("x", punto.x), ("y", punto.y))}


def _puntos(e: Elemento) -> list[tuple[str, str, Punto]]:
    """Los que sitúan el elemento en el plano."""
    if isinstance(e, Poligono):
        return [("vertice", nombre_vertice(e, i), v) for i, v in enumerate(e.vertices)]
    if isinstance(e, Circular | Elipse):
        return [("centro", e.centro.nombre, e.centro)]
    if isinstance(e, Conica):
        que = "vertice" if e.tipo is TipoConica.PARABOLA else "centro"
        return [(que, e.centro.nombre, e.centro)]
    if isinstance(e, Angulo):
        return [("vertice", e.vertice.nombre, e.vertice)]
    if isinstance(e, Lineal):
        return [("punto", p.nombre or str(i), p) for i, p in enumerate((e.inicio, e.fin), 1)]
    return []


def frases_marcas(e: Elemento, idioma: Contenido) -> list[str]:
    """Estilo de línea, lados iguales y paralelos y ángulos rectos marcados."""
    def trazos(n: int) -> str:
        return texto("un_trazo", idioma) if n == 1 else texto("trazos", idioma, n=n)

    frases = []
    estilo = getattr(e, "estilo", EstiloLinea.CONTINUA)  # los puntos, ángulos y rótulos no tienen
    if estilo is not EstiloLinea.CONTINUA:
        frases.append(texto("estilo", idioma, estilo=idioma.t(estilo.value)))
    if isinstance(e, Lineal):
        if e.iguales:
            frases.append(texto("segmento_iguales", idioma, n=trazos(e.iguales)))
        if e.paralelo:
            frases.append(texto("segmento_paralelo", idioma))
    elif isinstance(e, Poligono):
        for n in sorted(set(e.iguales) - {0}):
            lados = [nombre_lado(e, i) for i, suyos in enumerate(e.iguales) if suyos == n]
            frases.append(texto(
                "marca_iguales", idioma, n=trazos(n), lados=enumerar(lados, idioma)))
        if e.paralelos:
            lados = [nombre_lado(e, i) for i in e.paralelos]
            frases.append(texto("marca_paralelos", idioma, lados=enumerar(lados, idioma)))
        if e.rectos:
            vertices = [nombre_vertice(e, i) for i in e.rectos]
            frases.append(texto("marca_recto", idioma, vertices=enumerar(vertices, idioma)))
    return frases


def _claves(dibujo: FiguraTactil, idioma: Contenido) -> tuple[str, ...]:
    """«a: vértice A». Si la malla no admite letras, el orden de los rombos."""
    que = {c.que: texto(c.que, idioma) for c in dibujo.claves}
    if not dibujo.claves:
        return ()
    if dibujo.escala.pagina.distancia_mm == DISTANCIA_LETRAS_MM:
        return tuple(f"{c.clave}: {que[c.que]} {c.nombre}" for c in dibujo.claves)
    en_orden = sorted(dibujo.claves, key=lambda c: (c.fila, c.columna))
    nombres = enumerar([f"{que[c.que]} {c.nombre}" for c in en_orden], idioma)
    return (texto("rombos", idioma, claves=nombres),)


def _rellenos(dibujo: FiguraTactil, idioma: Contenido) -> tuple[str, ...]:
    elementos = dibujo.figura.elementos
    return tuple(
        texto(
            "relleno", idioma, trama=texto_funciones(NOMBRES_TRAMA[e.trama], idioma), region=nombre)
        for e, nombre in zip(elementos, nombrar_todos(elementos, idioma))
        if isinstance(e, Poligono | Circular | Elipse) and e.trama)


def _simbolos(elementos: tuple[Elemento, ...], idioma: Contenido) -> tuple[str, ...]:
    """Solo los que se usan en la figura."""
    lineales = [e for e in elementos if isinstance(e, Lineal)]
    poligonos = [e for e in elementos if isinstance(e, Poligono)]
    angulos = [e for e in elementos if isinstance(e, Angulo)]
    curvas = [e for e in elementos if isinstance(e, Circular | Elipse)]
    conicas = {e.tipo for e in elementos if isinstance(e, Conica) and e.centro.nombre}
    usados = {
        "ley_punto": any(isinstance(e, Punto) for e in elementos)
        or any(e.marcar_puntos for e in lineales) or any(e.marcar_vertices for e in poligonos)
        or TipoConica.PARABOLA in conicas,
        "ley_centro": any(e.marcar_centro for e in poligonos + curvas)
        or any(e.centro.nombre for e in curvas) or TipoConica.HIPERBOLA in conicas,
        "ley_recto": any(e.rectos for e in poligonos) or any(e.recto for e in angulos),
        "ley_angulo": any(not e.recto for e in angulos),
        "ley_iguales": any(any(e.iguales) for e in poligonos) or any(e.iguales for e in lineales),
        "ley_paralelos": any(e.paralelos for e in poligonos) or any(e.paralelo for e in lineales),
        "ley_sigue": any(e.infinita for e in lineales),
        "ley_vector": any(e.tipo is TipoLinea.VECTOR for e in lineales),
    }
    return tuple(texto(clave, idioma) for clave, usado in usados.items() if usado)


def _escala(dibujo: FiguraTactil, idioma: Contenido) -> tuple[str, ...]:
    def n(numero: float) -> str:
        return describir_decimal(numero, idioma)

    escala = dibujo.escala
    frases = [
        texto("pagina_siguiente", idioma),
        texto("unidad", idioma, mm=n(round(escala.mm_por_unidad_x, 2)))]
    if dibujo.figura.mm_por_unidad is not None:
        frases.append(texto("redondeo", idioma, mm=n(escala.pagina.distancia_mm)))
    if dibujo.figura.ejes:
        paso = escala.ventana.paso_x
        frases.append(texto("ejes", idioma, paso=n(paso), larga=n(CADA_LARGA * paso)))
    return tuple(frases)
