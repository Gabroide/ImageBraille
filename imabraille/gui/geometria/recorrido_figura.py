"""Pasos del asistente de figuras y su lista de elementos, sin wx."""

from enum import Enum
from itertools import chain, count

from imabraille.i18n import N_, _, interfaz, traducir, unir
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.funciones.definicion import GENERAL, ErrorDatos, Errores
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.geometria.definicion import DatosElemento, definir, puntos_de
from imabraille.nucleo.geometria.elementos import Elemento, Punto
from imabraille.nucleo.geometria.estado import (
    DatosPlano, EstadoFigura, FiguraTerminada, terminar_figura,
)
from imabraille.nucleo.geometria.exactos import ErrorGeometria
from imabraille.nucleo.geometria.filas import textos_elementos
from imabraille.nucleo.geometria.formas import FORMAS, Clase
from imabraille.nucleo.importacion.geogebra import ImportacionGeogebra
from imabraille.nucleo.pagina import Pagina


class Paso(Enum):
    """Pasos, con su título."""

    PLANO = N_("Plano")
    ELEMENTOS = N_("Elementos")
    PROPIEDADES = N_("Propiedades")


class RecorridoFigura:
    """Estado del asistente. `elegido` es la posición en la lista, o None si está vacía.

    La lista siempre es válida: lo que la estropearía se rechaza y se explica. Con una
    `importacion`, empieza en sus elementos, y su ventana es la que se puede elegir en el plano.
    """

    def __init__(
        self, pagina: Pagina, formulas: Escritura = Escritura.PALABRAS,
        tabla: Tabla = Tabla.ESPANOL, importacion: ImportacionGeogebra | None = None,
    ) -> None:
        self.formulas = formulas
        self.paso = Paso.PLANO
        self.plano = DatosPlano()
        self.tabla = tabla
        self.elementos: list[DatosElemento] = []
        self.elegido: int | None = None
        self.terminada: FiguraTerminada | None = None
        self._pagina = pagina
        self._construidos: list[Elemento] = []
        self.ventana_importada = None if importacion is None else importacion.ventana
        if importacion is not None and importacion.elementos:
            self.plano = DatosPlano(importacion.ejes, ventana=importacion.ventana)
            self._poner(list(importacion.elementos), "")
            self.elegido, self.paso = 0, Paso.ELEMENTOS

    # Pasos.
    def titulo(self) -> str:
        """«Paso 2 de 3. Elementos»."""
        return _("Paso {n} de {total}. {paso}").format(
            n=list(Paso).index(self.paso) + 1, total=len(Paso), paso=_(self.paso.value))

    @property
    def empezado(self) -> bool:
        """Si se perdería algo al salir."""
        return bool(self.elementos)

    @property
    def puede_volver(self) -> bool:
        return self.paso is not Paso.PLANO

    @property
    def ultimo(self) -> bool:
        return self.paso is Paso.PROPIEDADES

    def volver(self) -> None:
        if self.puede_volver:
            self.paso = list(Paso)[list(Paso).index(self.paso) - 1]

    def avanzar(self) -> Errores:
        """Pasa al paso siguiente, salvo si hay errores, que se devuelven.

        Al salir de los elementos dibuja la figura, que queda en `terminada`.
        """
        try:
            if self.paso is Paso.PLANO:
                self.plano.leer_escala()
                self.plano.leer_ventana(self._pagina)
                self.paso = Paso.ELEMENTOS
            elif self.paso is Paso.ELEMENTOS:
                self.terminada = self._dibujar()
                self.paso = Paso.PROPIEDADES
        except ErrorDatos as error:
            return error.errores
        return {}

    def _dibujar(self) -> FiguraTerminada:
        if not self.elementos:
            raise ErrorDatos({GENERAL: _("La figura no tiene ningún elemento. Use Añadir.")})
        estado = EstadoFigura(tuple(self.elementos), self.plano, self._pagina, self.tabla)
        if self.terminada is not None and self.terminada.estado == estado:
            return self.terminada
        try:
            return terminar_figura(estado)
        except (ErrorGeometria, ErrorTraduccion) as error:
            raise ErrorDatos({GENERAL: unir((error, "."), "")}) from error

    # Elementos.
    def textos(self) -> list[str]:
        """Una línea por elemento."""
        return [
            _("{elemento}; oculto en la versión del alumno").format(elemento=texto)
            if datos.oculto else texto
            for texto, datos in zip(
                textos_elementos(self._construidos, self.formulas, interfaz()), self.elementos)]

    def nombre(self, indice: int) -> str:
        """«Triángulo ABC»."""
        return self.textos()[indice].partition(":")[0]

    def puntos_antes(self, indice: int | None) -> dict[str, Punto]:
        """Los que puede usar ese elemento, por su nombre. Con None, uno nuevo: todos."""
        return {p.nombre: p for e in self._construidos[:indice] for p in puntos_de(e)}

    def propuesta(self, forma: str, indice: int | None) -> DatosElemento:
        """Datos iniciales de esa forma, con nombres de puntos que siguen libres.

        Si ya está en la lista, primero los que define él, que otros pueden usar.
        """
        usados = self.puntos_antes(None)
        propios = [] if indice is None else [
            p.nombre for p in puntos_de(self._construidos[indice])
            if p.nombre not in self.puntos_antes(indice)]
        letras = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
        libres = chain(propios, (
            f"{letra}{n or ''}" for n in count() for letra in letras
            if f"{letra}{n or ''}" not in usados))
        return DatosElemento(forma, {
            c.clave: (", " if c.clase is Clase.NOMBRES else "").join(
                next(libres) for _ in range(c.cuantos))
            for c in FORMAS[forma].campos if c.cuantos})

    def guardar(self, datos: DatosElemento, indice: int | None) -> None:
        """Añade el elemento al final o cambia el de esa posición. Lanza `ErrorDatos`."""
        # Primero él solo, para que cada error lleve su campo.
        definir(datos, self.puntos_antes(indice))
        lista = list(self.elementos)
        if indice is None:
            indice = len(lista)
            lista.append(datos)
        else:
            lista[indice] = datos
        self._poner(lista, _("No se puede cambiar"))
        self.elegido = indice

    def eliminar(self, indice: int) -> None:
        """Lanza `ErrorDatos` si otro elemento usa uno de sus puntos."""
        lista = self.elementos[:indice] + self.elementos[indice + 1:]
        self._poner(lista, _("No se puede eliminar"))
        self.elegido = min(indice, len(lista) - 1) if lista else None

    def mover(self, indice: int, pasos: int) -> None:
        """Sube (-1) o baja (1) el elemento. Lanza `ErrorDatos` si no se puede."""
        destino, nombre = indice + pasos, self.nombre(indice)
        if not 0 <= destino < len(self.elementos):
            aviso = (
                _("{nombre} ya está el primero.") if pasos < 0
                else _("{nombre} ya está el último."))
            raise ErrorDatos({GENERAL: aviso.format(nombre=nombre)})
        lista = list(self.elementos)
        lista.insert(destino, lista.pop(indice))
        self._poner(lista, _("No se puede mover"))
        self.elegido = destino

    def _poner(self, lista: list[DatosElemento], motivo: str) -> None:
        """Sustituye la lista si con la nueva se puede construir todo."""
        puntos: dict[str, Punto] = {}
        construidos: list[Elemento] = []
        for datos in lista:
            faltan = [n for n in dict.fromkeys(datos.citados()) if n not in puntos]
            if faltan:
                raise ErrorDatos({GENERAL: _(
                    "{motivo}: {elemento} usa el punto {punto}, que debe estar definido antes."
                ).format(motivo=motivo, elemento=self._nombre_de(datos), punto=faltan[0])})
            try:
                construidos.append(definir(datos, puntos))
            except ErrorDatos as error:
                raise ErrorDatos({GENERAL: _("{motivo}, por {elemento}: {errores}").format(
                    motivo=motivo, elemento=self._nombre_de(datos),
                    errores=" ".join(map(traducir, error.errores.values())))}) from error
        self.elementos, self._construidos = lista, construidos

    def _nombre_de(self, datos: DatosElemento) -> str:
        """Nombre de un elemento que ya estaba en la lista."""
        indice = next((i for i, d in enumerate(self.elementos) if d is datos), None)
        return _("el elemento nuevo") if indice is None else _en_frase(self.nombre(indice))


def _en_frase(nombre: str) -> str:
    return nombre[0].lower() + nombre[1:]
