"""Comparación de textos sin distinguir mayúsculas ni tildes."""

import unicodedata


def sin_tildes(texto: str) -> str:
    """El texto en minúsculas y sin tildes ni otras marcas («Ñandú» → «nandu»)."""
    descompuesto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))
