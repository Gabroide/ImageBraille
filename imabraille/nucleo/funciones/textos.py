"""Textos del estudio de una función. Los catálogos de `locale` los traducen."""

from enum import Enum

from imabraille.i18n import N_, Contenido

from .textos_recorrido import TEXTOS_RECORRIDO
from .textos_varias import TEXTOS_VARIAS


class Escritura(Enum):
    """Cómo se escriben las fórmulas y los números.

    `CMU` es solo para las páginas braille: las fórmulas van incrustadas en las frases, como las
    lee `texto_matematico`.
    """

    PALABRAS = N_("con palabras")
    SIGNOS = N_("con signos matemáticos")
    CMU = "cmu"


# Las que se pueden elegir para la pantalla.
EN_PANTALLA = (Escritura.PALABRAS, Escritura.SIGNOS)


def texto(
    clave: str, idioma: Contenido, escritura: Escritura = Escritura.PALABRAS, **datos: object
) -> str:
    """Texto de la clave con sus datos puestos."""
    textos = TEXTOS
    if escritura is Escritura.SIGNOS and clave in CON_SIGNOS:
        textos = CON_SIGNOS
    return idioma.t(textos[clave]).format(**datos)


TEXTOS: dict[str, str] = {
    **TEXTOS_VARIAS,
    **TEXTOS_RECORRIDO,
    # Fórmulas y números
    "seno": N_("seno de"),
    "coseno": N_("coseno de"),
    "tangente": N_("tangente de"),
    "neperiano": N_("logaritmo neperiano de"),
    "logaritmo": N_("logaritmo en base {base} de {de}"),
    "valor_absoluto": N_("valor absoluto de"),
    "raiz_2": N_("raíz de"),
    "raiz_3": N_("raíz cúbica de"),
    "raiz_4": N_("raíz cuarta de"),
    "raiz_5": N_("raíz quinta de"),
    "raiz_n": N_("raíz de índice {n} de"),
    "cuadrado": N_("al cuadrado"),
    "cubo": N_("al cubo"),
    "elevado": N_("elevado a"),
    "mas": N_("más"),
    "menos": N_("menos"),
    "por": N_("por"),
    "partido": N_("partido por"),
    "parentesis": N_("abre paréntesis {dentro} cierra paréntesis"),
    "igual": N_("{nombre} de x igual a {formula}"),
    "para_x": N_("{formula}, para x {condicion}"),
    "mayor": N_("mayor que {n}"),
    "mayor_igual": N_("mayor o igual que {n}"),
    "menor": N_("menor que {n}"),
    "menor_igual": N_("menor o igual que {n}"),
    "y": N_(" y "),
    "infinito": N_("infinito"),
    "aproximado": N_("aproximadamente {n}"),
    "es_igual": N_("{variable} igual a {n}"),
    # Nombres de los apartados
    "ap_funcion": N_("Función"),
    "ap_dominio": N_("Dominio y recorrido"),
    "ap_cortes": N_("Cortes con los ejes"),
    "ap_signo": N_("Signo"),
    "ap_continuidad": N_("Continuidad y derivabilidad"),
    "ap_monotonia": N_("Monotonía y extremos"),
    "ap_curvatura": N_("Curvatura"),
    "ap_asintotas": N_("Asíntotas"),
    "ap_simetria": N_("Simetría y periodo"),
    # Alcance del estudio
    "repeticion": N_(
        "Se repite cada {periodo} {lado}. Lo que sigue detalla solo una parte: {base}."),
    "dos_lados": N_("hacia los dos lados"),
    "izquierda": N_("hacia la izquierda"),
    "derecha": N_("hacia la derecha"),
    "limitado": N_(
        "Tiene demasiados puntos para listarlos todos: se detalla solo esta parte: {base}."),
    "numerico": N_("Buscado con un método numérico: podría faltar algún resultado."),
    # Resultados
    "sin_dominio": N_("No está definida para ningún número real."),
    "dominio": N_("Dominio: {conjunto}."),
    "recorrido": N_("Recorrido: {conjunto}."),
    "reales": N_("todos los números reales"),
    "reales_salvo": N_("todos los números reales salvo {puntos}"),
    "o_bien": N_("; o bien "),
    "corta_x": N_("Corta el eje x en x igual a {x}."),
    "no_corta_x": N_("No corta el eje x."),
    "corta_y": N_("Corta el eje y en y igual a {y}."),
    "no_corta_y": N_("No corta el eje y."),
    "positivo": N_("Es positiva para {zona}."),
    "negativo": N_("Es negativa para {zona}."),
    "nulo": N_("Vale 0 para {zona}."),
    "continua": N_("Es continua en todo su dominio."),
    "discontinuidad": N_("Discontinuidad en x igual a {x}, {tipo}: {detalle}."),
    "evitable": N_("evitable"),
    "salto": N_("de salto finito"),
    "infinita": N_("infinita"),
    "extremo": N_("en un extremo del dominio"),
    "sin_limite": N_("sin límite lateral"),
    "limite_izquierda": N_("por la izquierda tiende a {n}"),
    "limite_derecha": N_("por la derecha tiende a {n}"),
    "valor": N_("en ese punto vale {n}"),
    "sin_valor": N_("en ese punto no está definida"),
    "derivable": N_("En la unión de tramos x igual a {x} es continua y derivable."),
    "no_derivable": N_("En x igual a {x} es continua, pero no derivable{detalle}."),
    "derivada_izquierda": N_("la derivada por la izquierda es {n}"),
    "derivada_derecha": N_("la derivada por la derecha es {n}"),
    "creciente": N_("Es creciente para {zona}."),
    "decreciente": N_("Es decreciente para {zona}."),
    "constante": N_("Es constante para {zona}."),
    "maximo": N_("Máximo relativo en x igual a {x}, y igual a {y}."),
    "minimo": N_("Mínimo relativo en x igual a {x}, y igual a {y}."),
    "sin_relativos": N_("No tiene extremos relativos."),
    "maximo_absoluto": N_("Máximo absoluto {n}, en {donde}."),
    "minimo_absoluto": N_("Mínimo absoluto {n}, en {donde}."),
    "supremo": N_("No tiene máximo absoluto: se acerca a {n}, pero no lo alcanza."),
    "infimo": N_("No tiene mínimo absoluto: se acerca a {n}, pero no lo alcanza."),
    "sin_maximo": N_("No tiene máximo absoluto: no está acotada superiormente."),
    "sin_minimo": N_("No tiene mínimo absoluto: no está acotada inferiormente."),
    "hacia_arriba": N_("Concavidad hacia arriba para {zona}."),
    "hacia_abajo": N_("Concavidad hacia abajo para {zona}."),
    "recta": N_("Es una recta para {zona}."),
    "inflexion": N_("Punto de inflexión en x igual a {x}, y igual a {y}."),
    "sin_inflexion": N_("No tiene puntos de inflexión."),
    "vertical": N_("Asíntota vertical: x igual a {x}."),
    "horizontal": N_("Asíntota horizontal {lado}: y igual a {recta}."),
    "oblicua": N_("Asíntota oblicua {lado}: y igual a {recta}."),
    "sin_asintotas": N_("No tiene asíntotas."),
    "par": N_("Es par: simétrica respecto al eje y."),
    "impar": N_("Es impar: simétrica respecto al origen."),
    "ninguna": N_("No es par ni impar."),
    "periodo": N_("Es periódica, de periodo {n}."),
    "sin_periodo": N_("No es periódica."),
    # Página de texto que acompaña a la gráfica
    "titulo": N_("Estudio de la función {nombre}"),
    "formula": N_("Fórmula"),
    "estudio": N_("Estudio"),
    "ventana": N_("Ventana y escala"),
    "pagina_siguiente": N_("La gráfica está en la página siguiente."),
    "rango": N_("El eje {eje} va de {desde} a {hasta}."),
    "marcas": N_(
        "Eje {eje}: una marca cada {paso}, larga en los múltiplos de {larga}. "
        "Entre dos marcas hay {mm} milímetros."),
    "eje_en_borde": N_(
        "El eje {eje} se dibuja en el borde, en {otro} igual a {n}, porque el 0 no está en la "
        "ventana."),
    "simbolos": N_("Símbolos"),
    "flecha": N_("Flecha: sentido positivo de cada eje."),
    "ley_incluido": N_("Cuadrado relleno: punto incluido en la función, en un extremo o un salto."),
    "ley_excluido": N_("Cuadrado hueco: punto excluido de la función."),
    "ley_notable": N_("Aspa: corte con el eje x, máximo, mínimo o inflexión."),
    "ley_asintota": N_("Puntos muy espaciados: asíntota."),
    "asintota_en_eje": N_("Una asíntota coincide con el eje {eje} y no se dibuja aparte."),
    "ley_cuadricula": N_("Puntos sueltos: cuadrícula, en los cruces de las marcas largas."),
    "puntos": N_("Puntos, de izquierda a derecha"),
    "sin_puntos": N_("No hay puntos marcados en la gráfica."),
    "punto": N_("x igual a {x}, y igual a {y}: {clases}; {simbolo}."),
    "sin_simbolo": N_("sin símbolo por falta de espacio"),
    "sim_incluido": N_("cuadrado relleno"),
    "sim_excluido": N_("cuadrado hueco"),
    "sim_notable": N_("aspa"),
    "pt_incluido": N_("punto incluido"),
    "pt_excluido": N_("punto excluido"),
    "pt_maximo": N_("máximo relativo"),
    "pt_minimo": N_("mínimo relativo"),
    "pt_raiz": N_("corte con el eje x"),
    "pt_inflexion": N_("punto de inflexión"),
}

# Frases del estudio que cambian con signos matemáticos. `f` es el nombre de la función.
CON_SIGNOS: dict[str, str] = {
    "corte": N_("Las funciones {uno} y {otro} se cortan en x = {x}; y = {y}."),
    "coinciden": N_("{uno}(x) = {otro}(x) desde x = {desde} hasta x = {hasta}."),
    "es_igual": N_("{variable} = {n}"),
    "reales": N_("{variable} ∈ ℝ"),
    "reales_salvo": N_("{variable} ∈ ℝ - {{{puntos}}}"),
    "corta_x": N_("Corta el eje x en x = {x}."),
    "corta_y": N_("Corta el eje y en y = {y}."),
    "positivo": N_("{f}(x) > 0 si {zona}."),
    "negativo": N_("{f}(x) < 0 si {zona}."),
    "nulo": N_("{f}(x) = 0 si {zona}."),
    "discontinuidad": N_("Discontinuidad en x = {x}, {tipo}: {detalle}."),
    "limite_izquierda": N_("por la izquierda, {f}(x) → {n}"),
    "limite_derecha": N_("por la derecha, {f}(x) → {n}"),
    "valor": N_("en ese punto, {f}(x) = {n}"),
    "derivable": N_("En la unión de tramos x = {x} es continua y derivable."),
    "no_derivable": N_("En x = {x} es continua, pero no derivable{detalle}."),
    "derivada_izquierda": N_("por la izquierda, {f}'(x) = {n}"),
    "derivada_derecha": N_("por la derecha, {f}'(x) = {n}"),
    "maximo": N_("Máximo relativo en x = {x}; y = {y}."),
    "minimo": N_("Mínimo relativo en x = {x}; y = {y}."),
    "maximo_absoluto": N_("Máximo absoluto: y = {n}, en {donde}."),
    "minimo_absoluto": N_("Mínimo absoluto: y = {n}, en {donde}."),
    "supremo": N_("No tiene máximo absoluto: {f}(x) → {n}, pero no lo alcanza."),
    "infimo": N_("No tiene mínimo absoluto: {f}(x) → {n}, pero no lo alcanza."),
    "inflexion": N_("Punto de inflexión en x = {x}; y = {y}."),
    "vertical": N_("Asíntota vertical: x = {x}."),
    "horizontal": N_("Asíntota horizontal {lado}: y = {recta}."),
    "oblicua": N_("Asíntota oblicua {lado}: y = {recta}."),
    "par": N_("Es par: {f}(-x) = {f}(x)."),
    "impar": N_("Es impar: {f}(-x) = -{f}(x)."),
}
