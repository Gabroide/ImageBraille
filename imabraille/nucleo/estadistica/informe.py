"""Página de texto de un gráfico: resumen, frecuencias, cómo leerlo y tabla de datos."""

import math
from collections.abc import Sequence

from imabraille.i18n import CASTELLANO, Contenido
from imabraille.nucleo.braille.maquetacion import Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.braille.texto_matematico import a_bloque
from imabraille.nucleo.claves_graficas import DISTANCIA_LETRAS_MM
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.funciones.descripcion import enumerar
from imabraille.nucleo.funciones.ejes import CADA_LARGA
from imabraille.nucleo.funciones.formula import decimal_escrito
from imabraille.nucleo.funciones.informe import Seccion
from imabraille.nucleo.funciones.notacion import notacion_por_defecto
from imabraille.nucleo.funciones.paginas import NOMBRES_TRAMA
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.textos import texto as texto_funciones
from imabraille.nucleo.regiones.modelo import Trama
from imabraille.nucleo.regiones.tramas import ORDEN_AUTOMATICO

from .datos import Datos
from .graficos import GraficoTactil, TipoGrafico
from .lienzo import EjeNumerico
from .puntos import ESTILOS
from .resumen import frecuencias, resumir
from .textos import texto


def redactar_grafico(
    grafico: GraficoTactil, idioma: Contenido = CASTELLANO, con_tabla: bool = True,
    escritura: Escritura = Escritura.PALABRAS,
) -> tuple[Seccion, ...]:
    """Resumen de los datos, explicación del dibujo, si lo hay, y tabla, si se pide."""
    return _Informe(grafico, idioma, escritura).redactar(con_tabla)


def frases_lectura(grafico: GraficoTactil, idioma: Contenido) -> list[str]:
    """Ejes, series y claves: lo necesario para leer el dibujo, sin medidas ni datos."""
    informe = _Informe(grafico, idioma, notacion_por_defecto().escritura)
    lectura = informe._lectura()[1][1:]  # la primera dice en qué página está
    return [*lectura, *informe._series()[1], *informe._claves()[1]]


def componer_grafico(
    grafico: GraficoTactil, tabla: Tabla, titulo: str = "", con_tabla: bool = True
) -> list[PaginaBraille]:
    """Páginas de texto, en el idioma de la tabla, y el gráfico en la última, si lo hay.

    Lanza `ErrorTraduccion` si no se puede pasar a braille.
    """
    idioma, escritura = contenido_de(tabla), notacion_por_defecto().escritura
    frases = [(titulo or titulo_de(grafico, idioma), Estilo.TITULO)]
    for seccion in redactar_grafico(grafico, idioma, con_tabla, escritura):
        frases.append((seccion.titulo, Estilo.TITULO))
        frases += [(frase, Estilo.LISTA) for frase in seccion.frases]
    bloques = [a_bloque(frase, tabla, estilo) for frase, estilo in frases]
    pagina = grafico.pagina
    hojas = maquetar(bloques, pagina.caracteres_por_linea, pagina.lineas_por_pagina)
    return [*hojas, *([PaginaGrafica(grafico.malla, origen=grafico.origen)] if grafico.malla is not None else [])]


def titulo_de(grafico: GraficoTactil, idioma: Contenido) -> str:
    """Por ejemplo, «Gráfico de barras verticales»."""
    tipo = texto(grafico.opciones.tipo.name.lower(), idioma)
    if grafico.opciones.tipo is TipoGrafico.HISTOGRAMA:
        return tipo.capitalize()
    return texto("titulo", idioma, tipo=tipo)


class _Informe:
    def __init__(
        self, grafico: GraficoTactil, idioma: Contenido, escritura: Escritura
    ) -> None:
        self._g, self._idioma, self._escritura = grafico, idioma, escritura
        self._tipo = grafico.opciones.tipo

    def redactar(self, con_tabla: bool) -> tuple[Seccion, ...]:
        partes = [*self._resumenes(), self._frecuencias()]
        if self._g.malla is not None:
            partes += [self._lectura(), self._series(), self._claves()]
        if con_tabla:
            partes.append((self._t("datos"), self._tabla()))
        return tuple(Seccion(titulo, tuple(frases)) for titulo, frases in partes if frases)

    def _t(self, clave: str, **datos: object) -> str:
        return texto(clave, self._idioma, **datos)

    def _n(self, numero: float) -> str:
        return decimal_escrito(numero, self._idioma, self._escritura)

    def _nombres(self, datos: Datos) -> list[str]:
        """Nombre de cada serie; las que no lo tienen se numeran."""
        return [s.nombre or self._t("serie", n=i) for i, s in enumerate(datos.series, 1)]

    def _resumenes(self) -> list[tuple[str, list[str]]]:
        datos = self._g.datos
        if not datos.series:
            return [(self._t("resumen"), [self._t("n", v=len(datos.categorias))])]
        una = len(datos.series) == 1 and not datos.series[0].nombre
        return [
            (self._t("resumen") if una else self._t("resumen_de", serie=nombre),
             self._medidas(serie.valores))
            for serie, nombre in zip(datos.series, self._nombres(datos))]

    def _medidas(self, valores: Sequence[float]) -> list[str]:
        r = resumir(valores)
        moda = self._t("sin_moda")
        if r.modas:
            escritas = enumerar([self._n(m) for m in r.modas], self._idioma)
            moda = self._t("moda" if len(r.modas) == 1 else "modas", v=escritas)
        muestral = self._t("sin_muestral")
        if r.desviacion_muestral is not None:
            muestral = self._t("muestral", v=self._n(r.desviacion_muestral))
        return [
            self._t("n", v=r.n), self._t("media", v=self._n(r.media)),
            self._t("mediana", v=self._n(r.mediana)), moda,
            self._t("minimo", v=self._n(r.minimo)), self._t("maximo", v=self._n(r.maximo)),
            self._t("rango", v=self._n(r.rango)), self._t("cuartil_1", v=self._n(r.cuartil_1)),
            self._t("cuartil_3", v=self._n(r.cuartil_3)), self._t("metodo"),
            self._t("poblacional", v=self._n(r.desviacion_poblacional)), muestral]

    def _frecuencias(self) -> tuple[str, list[str]]:
        """De los textos, de los intervalos o de los sectores; vacías en los demás casos."""
        g = self._g
        if g.intervalos is not None:
            bordes, cuentas = g.intervalos.bordes, g.intervalos.cuentas
            frases = [
                self._frecuencia(
                    self._t("intervalo", desde=self._n(a), hasta=self._n(b)), cuenta, sum(cuentas))
                for a, b, cuenta in zip(bordes, bordes[1:], cuentas)]
            return self._t("intervalos"), [*frases, self._t("cerrados")]
        if self._tipo is TipoGrafico.SECTORES and g.malla is not None:
            valores = g.dibujados.series[0].valores
            total = math.fsum(valores)
            frases = [
                self._frecuencia(c, v, total) for c, v in zip(self._categorias(), valores)]
            if g.en_otros:
                frases.append(self._t("en_otros", v="; ".join(g.en_otros)))
            return self._t("sectores_titulo"), frases
        if not g.datos.series:
            categorias = g.datos.categorias
            return self._t("frecuencias"), [
                self._frecuencia(f.categoria, f.absoluta, len(categorias))
                for f in frecuencias(categorias)]
        return self._t("frecuencias"), []

    def _frecuencia(self, que: str, cantidad: float, total: float) -> str:
        parte = self._n(round(100 * cantidad / total, 1))
        return self._t("frecuencia", que=que, n=self._n(cantidad), p=parte)

    def _categorias(self) -> list[str]:
        """Las dibujadas, con «Otros» en el idioma del informe."""
        nombres = list(self._g.dibujados.categorias)
        if self._g.en_otros:
            nombres[-1] = self._t("otros")
        return nombres

    def _lectura(self) -> tuple[str, list[str]]:
        frases = [self._t("pagina_siguiente")]
        datos, tipo = self._g.dibujados, self._tipo
        if tipo is TipoGrafico.DISPERSION:
            nombres = datos.nombre_categorias, datos.series[0].nombre
            frases += [
                self._t("eje_variable", eje=eje, que=que) for eje, que in zip("xy", nombres) if que]
        for eje in self._g.ejes:
            frases += self._eje(eje)
        if tipo is TipoGrafico.HISTOGRAMA:
            frases.append(self._t("borde_intervalo"))
        elif tipo in (TipoGrafico.LINEAS, TipoGrafico.DISPERSION):
            frases.append(self._t(f"simbolo_{tipo.name.lower()}"))
        return self._t("lectura"), frases

    def _eje(self, eje: EjeNumerico) -> list[str]:
        def frase(clave: str, **datos: object) -> str:
            return texto_funciones(clave, self._idioma, eje=eje.nombre, **datos)

        n = self._n
        mm = round(eje.mm_entre_marcas(self._g.pagina.distancia_mm), 1)
        frases = [
            frase("rango", desde=n(eje.minimo), hasta=n(eje.maximo)),
            frase("marcas", paso=n(eje.paso), larga=n(CADA_LARGA * eje.paso), mm=n(mm))]
        if eje.cruce:
            otro = "x" if eje.nombre == "y" else "y"
            frases.append(texto_funciones(
                "eje_en_borde", self._idioma, eje=otro, otro=eje.nombre, n=n(eje.cruce)))
        return frases

    def _series(self) -> tuple[str, list[str]]:
        """Cómo se reconoce cada serie, si hay varias, y la trama de cada sector."""
        datos, idioma = self._g.dibujados, self._idioma
        nombres, frases = self._nombres(datos), []
        if self._tipo is TipoGrafico.SECTORES:
            frases = [
                self._t("trama", trama=self._trama(r.trama), que=c)
                for r, c in zip(self._g.regiones, self._categorias())]
            return self._t("tramas"), frases
        if len(nombres) > 1 and self._tipo is TipoGrafico.LINEAS:
            frases = [
                self._t(
                    "serie_lineas", serie=nombre,
                    estilo=texto_funciones(f"{estilo.value}_estilo", idioma))
                for nombre, estilo in zip(nombres, ESTILOS)]
        elif len(nombres) > 1:
            frases = [
                self._t("serie_barras", trama=self._trama(trama), serie=nombre, n=i)
                for i, (nombre, trama) in enumerate(zip(nombres, ORDEN_AUTOMATICO), 1)]
        return self._t("series"), frases

    def _trama(self, trama: Trama) -> str:
        return texto_funciones(NOMBRES_TRAMA[trama], self._idioma)

    def _claves(self) -> tuple[str, list[str]]:
        g = self._g
        if not g.claves:
            return self._t("claves"), []
        nombres = self._categorias()
        lineas = self._tipo is TipoGrafico.LINEAS and len(g.dibujados.series) > 1
        if lineas:
            nombres += self._nombres(g.dibujados)
        if g.pagina.distancia_mm == DISTANCIA_LETRAS_MM:
            frases = [
                self._t("clave", letra=c.texto, que=nombre) for c, nombre in zip(g.claves, nombres)]
        else:
            frases = [self._t("rombos", v="; ".join(nombres))]
        frases.append(self._t(f"sitio_{self._tipo.name.lower()}"))
        return self._t("claves"), [*frases, *([self._t("sitio_series")] if lineas else [])]

    def _tabla(self) -> list[str]:
        """Una línea por dato; una lista sin categorías va seguida."""
        datos = self._g.datos
        if not datos.series:
            return ["; ".join(datos.categorias)]
        if not datos.categorias:
            return ["; ".join(map(self._n, datos.series[0].valores))]
        nombres = self._nombres(datos)
        if len(nombres) == 1:
            nombres = [datos.series[0].nombre or self._t("valor")]
        columnas = [datos.nombre_categorias or self._t("categoria"), *nombres]
        # Los números van siempre con el signo en palabras.
        categorias = datos.categorias if datos.abscisas is None else map(self._n, datos.abscisas)
        filas = zip(categorias, *(s.valores for s in datos.series))
        return [
            self._t("columnas", v="; ".join(columnas)),
            *(self._t("fila", categoria=c, valores="; ".join(map(self._n, valores)))
              for c, *valores in filas)]
