"""Paso de dataclasses a JSON y vuelta, con comprobación de tipos, y escritura segura."""

import os
import uuid
from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path
from types import UnionType
from typing import Any, TypeVar, get_args, get_origin, get_type_hints

from imabraille.i18n import M_

T = TypeVar("T")


class DatosNoValidos(ValueError):
    """Los datos leídos no tienen la forma o los valores esperados."""


def _guardados(clase: Any) -> set[str]:
    """Campos que van al JSON: todos salvo los de `metadata={"guardar": False}`."""
    return {campo.name for campo in fields(clase) if campo.metadata.get("guardar", True)}


def a_json(valor: Any) -> Any:
    """Convierte dataclasses, enumerados, conjuntos, tuplas y diccionarios a valores de JSON."""
    if is_dataclass(valor):
        guardados = _guardados(valor)
        return {
            campo.name: a_json(getattr(valor, campo.name))
            for campo in fields(valor) if campo.name in guardados}
    if isinstance(valor, Enum):
        return _codigo(valor)
    if isinstance(valor, frozenset):
        return sorted(a_json(v) for v in valor)
    if isinstance(valor, tuple):
        return [a_json(v) for v in valor]
    if isinstance(valor, dict):
        return {clave: a_json(v) for clave, v in valor.items()}
    return valor


def _codigo(opcion: Enum) -> Any:
    """Valor de la opción, o su nombre si el valor reúne varios datos."""
    return opcion.name if isinstance(opcion.value, tuple) else opcion.value


def desde_json(clase: type[T], datos: Any) -> T:
    """Crea la dataclass con los datos. Lanza `DatosNoValidos` si falta, sobra o falla algo.

    Los campos que no se guardan toman su valor por defecto.
    """
    if not isinstance(datos, dict):
        raise DatosNoValidos(M_("Se esperaba un objeto para {clase}.", clase=clase.__name__))
    guardados = _guardados(clase)
    tipos = {nombre: tipo for nombre, tipo in get_type_hints(clase).items() if nombre in guardados}
    if set(datos) != set(tipos):
        distintos = ", ".join(sorted(set(datos) ^ set(tipos)))
        raise DatosNoValidos(M_(
            "Campos que faltan o sobran en {clase}: {campos}.",
            clase=clase.__name__, campos=distintos))
    valores = {nombre: _leer(tipo, datos[nombre], nombre) for nombre, tipo in tipos.items()}
    try:
        return clase(**valores)
    except ValueError as error:
        raise DatosNoValidos(str(error)) from error


def _leer(tipo: Any, valor: Any, nombre: str) -> Any:
    """Valor comprobado y convertido al tipo del campo `nombre`."""
    origen, argumentos = get_origin(tipo), get_args(tipo)
    if origen is UnionType:  # solo se usa «X | None»
        return None if valor is None else _leer(argumentos[0], valor, nombre)
    if origen is frozenset and isinstance(valor, list):
        return frozenset(_leer(argumentos[0], v, nombre) for v in valor)
    if origen is tuple and isinstance(valor, list) and argumentos[-1] is Ellipsis:
        return tuple(_leer(argumentos[0], v, nombre) for v in valor)
    if origen is tuple and isinstance(valor, list) and len(valor) == len(argumentos):
        return tuple(_leer(t, v, nombre) for t, v in zip(argumentos, valor))
    if origen is dict and isinstance(valor, dict):
        return {clave: _leer(argumentos[1], v, nombre) for clave, v in valor.items()}
    if is_dataclass(tipo):
        return desde_json(tipo, valor)
    if isinstance(tipo, type) and issubclass(tipo, Enum):
        for opcion in tipo:
            if valor == _codigo(opcion):
                return opcion
    elif tipo is float and type(valor) in (int, float):
        if abs(valor) < 1e9:  # deja fuera también infinitos y NaN
            return float(valor)
    elif tipo in (bool, int, str) and type(valor) is tipo:
        return valor
    raise DatosNoValidos(M_("Valor no válido en «{nombre}».", nombre=nombre))


def escribir_seguro(ruta: Path, datos: bytes) -> None:
    """Escribe en un archivo temporal de la misma carpeta y luego sustituye el destino.

    Si algo falla (OSError), el archivo anterior queda intacto.
    """
    # Sin `tempfile`: en Windows se queda probando nombres si la carpeta no se puede escribir.
    temporal = ruta.with_name(f"{ruta.name}.{uuid.uuid4().hex[:8]}.tmp")
    archivo = temporal.open("xb")
    try:
        with archivo:
            archivo.write(datos)
            archivo.flush()
            os.fsync(archivo.fileno())
        os.replace(temporal, ruta)
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise
