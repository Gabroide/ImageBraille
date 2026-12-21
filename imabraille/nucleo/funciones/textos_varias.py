"""Textos que solo hacen falta con varias funciones o con regiones."""

from imabraille.i18n import N_

TEXTOS_VARIAS: dict[str, str] = {
    "titulo_varias": N_("Estudio de las funciones {nombres}"),
    "funcion_varias": N_("Función {funcion}, línea {estilo}"),
    # Puntos de corte
    "ap_cortes_funciones": N_("Puntos de corte, de izquierda a derecha"),
    "corte": N_("Las funciones {uno} y {otro} se cortan en x igual a {x}, y igual a {y}."),
    "coinciden": N_(
        "Las funciones {uno} y {otro} coinciden desde x igual a {desde} hasta x igual a {hasta}."),
    "sin_cortes": N_("Las funciones {uno} y {otro} no se cortan en el rango de x dibujado."),
    # Leyenda
    "lineas": N_("Líneas y claves"),
    "ley_curva": N_("Línea {estilo}: función {funcion}."),
    "continua_estilo": N_("continua"),
    "discontinua_estilo": N_("discontinua"),
    "punteada_estilo": N_("punteada"),
    "ley_claves": N_("La clave de cada función está junto al extremo derecho de su línea."),
    "ley_rombos": N_("Rombo: extremo derecho de cada línea. De arriba abajo: {claves}."),
    "ley_notable_varias": N_(
        "Aspa: corte con el eje x o entre funciones, máximo, mínimo o inflexión."),
    "pt_corte": N_("corte entre funciones"),
    "de_una": N_("Función {claves}: {punto}"),
    "de_varias": N_("Funciones {claves}: {punto}"),
    # Regiones
    "regiones": N_("Regiones"),
    "ley_region": N_("{trama}: {region}."),
    "reg_bajo": N_("entre la curva {funcion} y el eje x"),
    "reg_entre": N_("entre las curvas {funcion} y {otra}"),
    "reg_encima": N_("y mayor que {funcion} de x"),
    "reg_debajo": N_("y menor que {funcion} de x"),
    "reg_limites": N_("{region}, de x igual a {desde} a x igual a {hasta}"),
    "disperso": N_("Punteado disperso"),
    "denso": N_("Punteado denso"),
    "horizontal_trama": N_("Rayado horizontal"),
    "vertical_trama": N_("Rayado vertical"),
    "diagonal": N_("Rayado diagonal"),
    "cuadricula_trama": N_("Cuadrícula"),
}
