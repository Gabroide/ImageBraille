"""Volver a imprimir una anotación del registro con los mismos bytes que se entregaron."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from imabraille.i18n import MN_, M_, Mensaje, unir
from imabraille.impresion.canales import Canal, CanalColaWindows, CanalTCP
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.index_v5 import ESC_D, FIN_DOCUMENTO
from imabraille.impresion.modelos import MODELOS
from imabraille.nucleo.aula.alumnado import Alumno
from imabraille.nucleo.aula.filas_registro import escribir_hojas, fila_anotacion
from imabraille.nucleo.aula.registro import ARCHIVO, Anotacion, Procedencia, leer_copia
from imabraille.nucleo.configuracion import OpcionesImpresion, TipoCanal


def separar(datos: bytes) -> list[bytes]:
    """Los trabajos de una copia exacta, que van seguidos.

    El final de uno y el principio del siguiente no salen juntos dentro de un trabajo.
    """
    final, principio = FIN_DOCUMENTO, ESC_D
    partes = datos.split(final + principio)
    return [
        (principio if n else b"") + parte + (final if n < len(partes) - 1 else b"")
        for n, parte in enumerate(partes)]


@dataclass(frozen=True)
class Reimpresion:
    """Una anotación y sus trabajos, listos para enviarse otra vez."""

    anotacion: Anotacion
    trabajos: tuple[bytes, ...]

    @classmethod
    def de(cls, anotacion: Anotacion) -> "Reimpresion":
        """Lee su copia exacta. Lanza `ValueError` u `OSError` si no la hay o no vale."""
        return cls(anotacion, tuple(separar(leer_copia(anotacion))))

    @property
    def procedencia(self) -> Procedencia:
        """La de la primera vez, para anotarla de nuevo."""
        a = self.anotacion
        para = a.grupo if a.alumno_id is None else Alumno(a.alumno, a.grupo, id=a.alumno_id)
        return Procedencia(a.titulo, a.ruta, para, a.legibilidad)

    def resumen(self, hoy: date) -> Mensaje:
        """Lo que hay que saber antes de confirmarlo, un dato por renglón."""
        a, papel = self.anotacion, decodificar(self.trabajos[0])
        renglones = [
            M_("Se imprimirá otra vez: {hojas}.", hojas=escribir_hojas(a)),
            M_("Anotación: {fila}.", fila=fila_anotacion(a, hoy))]
        if a.copias > 1:
            renglones.append(MN_(
                "Son las hojas de {n} copia.", "Son las hojas de {n} copias.", a.copias))
        renglones += [
            M_("Es la copia exacta de lo que se entregó, aunque el proyecto haya cambiado."),
            M_("Ponga el mismo papel que entonces: {ch} caracteres por línea y {lp} líneas por "
               "página.", ch=papel.caracteres_por_linea, lp=papel.lineas_por_pagina)]
        if len(self.trabajos) > 1:
            renglones.append(M_(
                "Trabajos: {n}. El texto y los gráficos se envían por separado, en orden.",
                n=len(self.trabajos)))
        return unir(renglones, "\n")


@dataclass(frozen=True)
class Destino:
    """Una impresora de la lista. Sin `canal`, un archivo que se elige al enviar."""

    nombre: str
    canal: Canal | None


def destinos(
    colas: Sequence[str], opciones: OpcionesImpresion, impresora: str
) -> tuple[list[Destino], int, bool]:
    """Impresoras posibles, la propuesta y si es la de la anotación (o esta era un archivo).

    Se propone la `impresora` de la anotación; si ya no está, la última que se usó.
    """
    lista = [Destino(cola, CanalColaWindows(cola)) for cola in colas]
    ultima = f"{opciones.equipo}:{opciones.puerto}" if opciones.equipo else ""
    for red in dict.fromkeys((impresora, ultima)):
        partes = re.fullmatch(r"([^\\]+):(\d{1,5})", red)
        if partes and red not in colas:
            lista.append(Destino(red, CanalTCP(partes[1], int(partes[2]))))
    nombres = [destino.nombre for destino in lista]
    lista.append(Destino(ARCHIVO, None))
    if impresora in nombres:
        return lista, nombres.index(impresora), True
    usada = {TipoCanal.COLA: opciones.cola, TipoCanal.RED: ultima}.get(opciones.canal)
    lugar = nombres.index(usada) if usada in nombres else len(nombres)
    return lista, lugar, impresora == ARCHIVO


def aviso_de_modelo(anotacion: Anotacion, cola: str, modelos: Mapping[str, str]) -> Mensaje | None:
    """Aviso si esa cola es de otro modelo que el del trabajo; None si es el mismo o no se sabe."""
    suyo, hecho = MODELOS.get(modelos.get(cola, "")), MODELOS.get(anotacion.modelo)
    if suyo is None or hecho is None or suyo is hecho:
        return None
    return M_("Atención: el trabajo se hizo para {hecho} y esta impresora es {suyo}.",
              hecho=hecho.nombre, suyo=suyo.nombre)
