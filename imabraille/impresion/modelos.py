"""Perfiles de los modelos Index V5: papeles, límites, celdas por línea y modos DP.

Los datos están en `modelos.json`; vienen de `docs/REFERENCIA_6.md` y solo la Everest-D
está probada en papel. Este módulo no importa nada del núcleo, que sí lo usa a él.
"""

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from imabraille.i18n import M_, N_, Mensaje

MODELO_PREDETERMINADO = "everest-d"
_ARCHIVO = Path(__file__).with_name("modelos.json")
_TOLERANCIA_MM = 0.5  # para reconocer un papel fijo escrito con decimales


class Encuadernacion(Enum):
    """Cómo salen las hojas de un trabajo de texto. Las gráficas van siempre como NORMAL."""

    NORMAL = N_("Hojas sueltas")
    Z = N_("Plegado en Z")
    CUADERNILLO = N_("Cuadernillo")


_CLAVES_MODO = {"normal": Encuadernacion.NORMAL, "z": Encuadernacion.Z,
                "cuadernillo": Encuadernacion.CUADERNILLO}

Medidas = tuple[float, float]


@dataclass(frozen=True)
class Modelo:
    """Perfil de una impresora. Papeles como (ancho transversal, largo) en mm."""

    clave: str
    nombre: str
    continuo: bool
    ancho: Medidas
    largo: Medidas
    papeles: tuple[Medidas, ...]  # vacío: cualquier medida dentro de los límites
    papeles_cuadernillo: tuple[Medidas, ...]
    celdas_max: int
    modos: dict[Encuadernacion, tuple[int, int]]  # DP a una cara y a doble cara
    verificado: bool

    def problema_papel(self, ancho: float, largo: float) -> Mensaje | None:
        """Por qué no admite este papel, o None si lo admite."""
        if self.papeles:
            if _entre(self.papeles, ancho, largo):
                return None
            return M_("La {modelo} solo admite estos papeles: {papeles}.",
                      modelo=self.nombre, papeles=_lista(self.papeles))
        if not self.ancho[0] <= ancho <= self.ancho[1]:
            return M_("Ancho de {ancho} mm fuera del rango de la {modelo} ({minimo:g} a {maximo:g} mm).",
                      ancho=ancho, modelo=self.nombre, minimo=self.ancho[0], maximo=self.ancho[1])
        if not self.largo[0] <= largo <= self.largo[1]:
            return M_("Largo de {largo} mm fuera del rango de la {modelo} ({minimo:g} a {maximo:g} mm).",
                      largo=largo, modelo=self.nombre, minimo=self.largo[0], maximo=self.largo[1])
        return None

    def problema_cuadernillo(self, ancho: float, largo: float) -> Mensaje | None:
        """Comprueba la hoja de un cuadernillo con páginas de `ancho` × `largo` (la hoja dobla el largo)."""
        hoja = (ancho, 2 * largo)
        if not self.papeles_cuadernillo:
            return self.problema_papel(*hoja)
        if _entre(self.papeles_cuadernillo, *hoja):
            return None
        return M_("La {modelo} solo hace cuadernillos en estas hojas: {papeles}.",
                  modelo=self.nombre, papeles=_lista(self.papeles_cuadernillo))

    def codigo_dp(self, encuadernacion: Encuadernacion, doble_cara: bool) -> int:
        """Parámetro DP. Lanza `ValueError` si el modelo no tiene esa encuadernación."""
        if encuadernacion not in self.modos:
            raise ValueError(M_("La {modelo} no admite «{modo}».",
                                modelo=self.nombre, modo=encuadernacion.value))
        return self.modos[encuadernacion][int(doble_cara)]


def _entre(papeles: tuple[Medidas, ...], ancho: float, largo: float) -> bool:
    return any(abs(ancho - a) <= _TOLERANCIA_MM and abs(largo - l) <= _TOLERANCIA_MM
               for a, l in papeles)


def _lista(papeles: tuple[Medidas, ...]) -> str:
    return ", ".join(f"{a:g} × {l:g} mm" for a, l in papeles).replace(".", ",")


def _medidas(valor: list[float]) -> Medidas:
    return float(valor[0]), float(valor[1])


def _cargar() -> dict[str, Modelo]:
    datos = json.loads(_ARCHIVO.read_text(encoding="utf-8"))
    modelos = {}
    for perfil in datos["modelos"]:
        modelos[perfil["clave"]] = Modelo(
            perfil["clave"], perfil["nombre"], perfil["continuo"],
            _medidas(perfil["ancho"]), _medidas(perfil["largo"]),
            tuple(map(_medidas, perfil["papeles"])),
            tuple(map(_medidas, perfil["papeles_cuadernillo"])),
            perfil["celdas_max"],
            {_CLAVES_MODO[clave]: (una, doble) for clave, (una, doble) in perfil["modos"].items()},
            perfil["verificado"])
    return modelos


MODELOS: dict[str, Modelo] = _cargar()


def buscar_modelo(clave: str) -> Modelo:
    """Perfil del modelo. Lanza `ValueError` si no existe."""
    if clave not in MODELOS:
        raise ValueError(M_("Modelo de impresora desconocido: «{clave}».", clave=clave))
    return MODELOS[clave]
