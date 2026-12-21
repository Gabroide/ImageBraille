"""Textos del recorrido de la gráfica, la parte de `TEXTOS` que se anuncia al explorarla."""

from imabraille.i18n import N_

TEXTOS_RECORRIDO: dict[str, str] = {
    "rec_fuera_dominio": N_("fuera del dominio"),
    "rec_fuera_ventana": N_("fuera de la ventana"),
    "rec_creciente": N_("creciente"),
    "rec_decreciente": N_("decreciente"),
    "rec_constante": N_("constante"),
    "rec_union": N_("Unión de tramos"),
    "rec_incluido_izquierda": N_("punto incluido en el tramo de la izquierda"),
    "rec_incluido_derecha": N_("punto incluido en el tramo de la derecha"),
    "rec_en_ninguno": N_("punto no incluido en ninguno de los dos"),
    "rec_discontinuidad": N_("Discontinuidad {tipo}"),
    "rec_extremo": N_("Extremo del dominio"),
    "rec_incluido": N_("punto incluido"),
    "rec_excluido": N_("punto no incluido"),
    "rec_principio": N_("Principio de la ventana"),
    "rec_final": N_("Final de la ventana"),
    "rec_sin_siguiente": N_("No hay más puntos notables a la derecha"),
    "rec_sin_anterior": N_("No hay más puntos notables a la izquierda"),
    "rec_una_funcion": N_("Solo hay una función"),
    "rec_paso": N_("Paso: {paso}"),
}
