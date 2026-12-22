"""Pasos del asistente de gráficas: qué viene después y qué falta para avanzar, sin wx."""

from dataclasses import replace
from enum import Enum

from imabraille.gui.graficas.regiones_elegidas import RegionesElegidas
from imabraille.i18n import N_, _, interfaz, traducir
from imabraille.nucleo.funciones.definicion import (
    GENERAL, DatosLimite, DatosTramo, ErrorDatos, Errores, construir_funcion, texto_tramo,
)
from imabraille.nucleo.funciones.definicion_grafica import (
    DatosFuncion, construir_grafica, texto_funcion,
)
from imabraille.nucleo.funciones.estudio_grafica import EstudioGrafica
from imabraille.nucleo.funciones.modelo import MAX_FUNCIONES, Estilo, Funcion, Grafica
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.tipos import TIPOS

_LETRAS = "abc"  # de las funciones, si hay varias


class Paso(Enum):
    """Pasos, con su título."""

    TIPO = N_("Tipo de función")
    PARAMETROS = N_("Parámetros")
    TRAMOS = N_("Tramos")
    FUNCIONES = N_("Funciones")
    ESTUDIO = N_("Estudio")
    REGIONES = N_("Regiones (opcional)")
    REGION = N_("Región")  # los datos de una; cuenta como parte del paso anterior
    GEOMETRIA = N_("Geometría")  # solo si se ha importado
    VENTANA = N_("Ventana y opciones")


class Recorrido:
    """Estado del asistente. `actual` es la función o el tramo que se está escribiendo.

    En una función a trozos, el tramo entra en `tramos` al avanzar desde sus parámetros.
    `elegido` es su lugar en la lista, o None si es nuevo. Igual, la función entra en
    `funciones`, donde su lugar es `funcion_elegida`, al avanzar desde su último paso.
    """

    def __init__(self, formulas: Escritura = Escritura.PALABRAS) -> None:
        self.formulas = formulas
        self.paso = Paso.TIPO
        self.a_trozos = False
        self.actual = DatosTramo()
        self.tramos: list[DatosTramo] = []
        self.elegido: int | None = None
        self.funciones: list[DatosFuncion] = []
        self.funcion_elegida: int | None = None
        self.regiones = RegionesElegidas()
        self._estudiada: tuple[tuple[Funcion, ...], EstudioGrafica] | None = None

    def titulo(self) -> str:
        """«Paso 2 de 7. Parámetros del tramo 1 de la función b, cuadrática»."""
        pasos = [p for p in Paso if p not in self._sobran()]
        paso, texto = self.paso, _(self.paso.value)
        if paso is Paso.REGION:
            paso, lista = Paso.REGIONES, self.regiones
            numero = len(lista.lista) if lista.elegida is None else lista.elegida
            texto = _("Región {n}").format(n=numero + 1)
        en_tramo = self.a_trozos and self.paso in (Paso.TIPO, Paso.PARAMETROS)
        if en_tramo:
            posicion = len(self.tramos) if self.elegido is None else self.elegido
            texto = _("{paso} del tramo {n}").format(paso=texto, n=posicion + 1)
        if self.paso in (Paso.TIPO, Paso.PARAMETROS, Paso.TRAMOS):
            lugar = len(self.funciones) if self.funcion_elegida is None else self.funcion_elegida
            if max(len(self.funciones), lugar + 1) > 1:
                if self.paso is Paso.TIPO and not en_tramo:
                    texto = _("Tipo de la función {letra}").format(letra=_LETRAS[lugar])
                else:
                    texto = _("{paso} de la función {letra}").format(
                        paso=texto, letra=_LETRAS[lugar])
        if self.paso is Paso.PARAMETROS:
            texto += f", {traducir(TIPOS[self.actual.tipo].nombre).lower()}"
        return _("Paso {n} de {total}. {paso}").format(
            n=pasos.index(paso) + 1, total=len(pasos), paso=texto)

    def _sobran(self) -> set[Paso]:
        """Pasos que no se cuentan."""
        return {Paso.REGION, Paso.GEOMETRIA} | (set() if self.a_trozos else {Paso.TRAMOS})

    @property
    def empezado(self) -> bool:
        """Si se perdería algo al salir."""
        return self.paso is not Paso.TIPO or bool(self.tramos or self.funciones)

    @property
    def ultimo(self) -> bool:
        """Si el paso siguiente es terminar."""
        return self.paso is Paso.VENTANA

    # Función y estudio.
    def definicion(self) -> tuple[DatosTramo, ...]:
        """Tramos de la función actual; si no es a trozos, uno solo sin límites."""
        if self.a_trozos:
            return tuple(self.tramos)
        return (replace(self.actual, inferior=DatosLimite(), superior=DatosLimite()),)

    def funcion(self) -> Funcion:
        """La función actual. Lanza `ErrorDatos`."""
        return construir_funcion(self.definicion())

    def grafica(self) -> Grafica:
        """Todas las funciones de la lista, con sus estilos. Lanza `ErrorDatos`."""
        return construir_grafica(self.funciones)

    def poner_estudio(self, grafica: Grafica, estudio: EstudioGrafica) -> None:
        """Guarda el estudio, que vale mientras las funciones sean las mismas."""
        self._estudiada = _funciones(grafica), estudio

    def estudio(self) -> EstudioGrafica | None:
        """Estudio de las funciones de la lista, o None si aún no se ha hecho."""
        if self._estudiada is None or self._estudiada[0] != _funciones(self.grafica()):
            return None
        return self._estudiada[1]

    # Avanzar y volver.
    def avanzar(self) -> Errores:
        """Pasa al paso siguiente, salvo si hay errores, que se devuelven."""
        try:
            self._avanzar()
        except ErrorDatos as error:
            return error.errores
        return {}

    def _avanzar(self) -> None:
        if self.paso is Paso.TIPO:
            self.paso = Paso.PARAMETROS
        elif self.paso is Paso.PARAMETROS and self.a_trozos:
            self.actual.construir()
            if self.elegido is None:
                self.elegido = len(self.tramos)
                self.tramos.append(self.actual)
            else:
                self.tramos[self.elegido] = self.actual
            self.paso = Paso.TRAMOS
        elif self.paso in (Paso.PARAMETROS, Paso.TRAMOS):
            self.funcion()
            self._guardar_funcion()
            self.paso = Paso.FUNCIONES
        elif self.paso is Paso.FUNCIONES:
            self.grafica()
            self.paso = Paso.ESTUDIO
        elif self.paso is Paso.ESTUDIO:
            estudio = self.estudio()
            if estudio is None:
                raise ErrorDatos({GENERAL: _("El estudio no está listo. Espere a que termine.")})
            claves = [c.clave for c in self.grafica().curvas]
            self.regiones.poner_funciones(claves, estudio.cortes)
            self.paso = Paso.REGIONES
        elif self.paso is Paso.REGION:
            self.regiones.guardar()
            self.paso = Paso.REGIONES
        elif self.paso is Paso.REGIONES:
            self.paso = Paso.VENTANA

    def _guardar_funcion(self) -> None:
        """Pone la función actual en la lista. Una nueva lleva el primer estilo libre."""
        if self.funcion_elegida is None:
            usados = {f.estilo for f in self.funciones}
            libre = next(e for e in Estilo if e not in usados)
            self.funcion_elegida = len(self.funciones)
            self.funciones.append(DatosFuncion(self.definicion(), libre))
        else:
            self.funciones[self.funcion_elegida] = replace(
                self.funciones[self.funcion_elegida], tramos=self.definicion())

    @property
    def puede_volver(self) -> bool:
        """En el primer paso solo se puede volver a una lista ya empezada."""
        return (
            self.paso is not Paso.TIPO or bool(self.funciones)
            or (self.a_trozos and bool(self.tramos)))

    def volver(self) -> None:
        """Paso anterior. Desde el tipo de un tramo o de una función se vuelve a la lista.

        Desde los datos de una región, también. En los tres casos, la lista no cambia.
        """
        if not self.puede_volver:
            return
        if self.paso is Paso.TIPO:
            if self.a_trozos and self.tramos:
                if self.elegido is None:
                    self.elegido = len(self.tramos) - 1
                self.paso = Paso.TRAMOS
            else:
                if self.funcion_elegida is None:
                    self.funcion_elegida = len(self.funciones) - 1
                self.paso = Paso.FUNCIONES
        elif self.paso is Paso.PARAMETROS:
            self.paso = Paso.TIPO
        elif self.paso is Paso.TRAMOS:
            if self.elegido is None:
                self.anadir()
            else:
                self.editar(self.elegido)
        elif self.paso is Paso.FUNCIONES:
            if self.funcion_elegida is None:
                self.anadir_funcion()
            else:
                self.editar_funcion(self.funcion_elegida)
        elif self.paso is Paso.REGION:
            if self.regiones.elegida is None and self.regiones.lista:
                self.regiones.elegida = len(self.regiones.lista) - 1
            self.paso = Paso.REGIONES
        else:
            self.paso = {
                Paso.ESTUDIO: Paso.FUNCIONES, Paso.REGIONES: Paso.ESTUDIO,
                Paso.VENTANA: Paso.REGIONES,
            }[self.paso]

    # Lista de funciones.
    def textos_funciones(self) -> list[str]:
        """Una línea por función, en el orden de la lista."""
        if not self.funciones:
            return []
        return [
            texto_funcion(curva, self.formulas, interfaz()) for curva in self.grafica().curvas]

    def anadir_funcion(self) -> str:
        """Empieza una función nueva. Si ya no caben más, no hace nada y devuelve el motivo."""
        if len(self.funciones) == MAX_FUNCIONES:
            return _(
                "No se puede añadir otra función: una gráfica lleva {maximo} como máximo. "
                "Puede editar o eliminar una de la lista.").format(maximo=MAX_FUNCIONES)
        self.a_trozos, self.actual = False, DatosTramo()
        self.tramos, self.elegido, self.funcion_elegida = [], None, None
        self.paso = Paso.TIPO
        return ""

    def editar_funcion(self, indice: int) -> None:
        """Abre los parámetros de la función o, si es a trozos, sus tramos."""
        funcion = self.funciones[indice]
        self.funcion_elegida, self.a_trozos = indice, funcion.a_trozos
        self.actual = funcion.tramos[0]
        self.tramos = list(funcion.tramos) if self.a_trozos else []
        self.elegido = 0 if self.a_trozos else None
        self.paso = Paso.TRAMOS if self.a_trozos else Paso.PARAMETROS

    def eliminar_funcion(self, indice: int) -> int:
        """Quita la función y las regiones que la usan. Devuelve cuántas regiones eran."""
        del self.funciones[indice]
        self.funcion_elegida = min(indice, len(self.funciones) - 1) if self.funciones else None
        return self.regiones.quitar_funcion(indice)

    def cambiar_estilo(self, indice: int) -> int | None:
        """Pone el estilo siguiente. Si lo lleva otra función, los cambian y devuelve cuál es."""
        estilos, actual = list(Estilo), self.funciones[indice].estilo
        nuevo = estilos[(estilos.index(actual) + 1) % len(estilos)]
        otra = next((i for i, f in enumerate(self.funciones) if f.estilo is nuevo), None)
        self.funciones[indice] = replace(self.funciones[indice], estilo=nuevo)
        if otra is not None:
            self.funciones[otra] = replace(self.funciones[otra], estilo=actual)
        return otra

    # Lista de tramos.
    def textos_tramos(self) -> list[str]:
        """Una línea por tramo, en el orden de la lista."""
        return [
            texto_tramo(n, t.construir(), self.formulas, interfaz())
            for n, t in enumerate(self.tramos, 1)]

    def anadir(self) -> None:
        """Empieza un tramo nuevo, desde donde acaba el último."""
        self.actual = self.tramos[-1].siguiente() if self.tramos else DatosTramo()
        self.elegido = None
        self.paso = Paso.TIPO

    def editar(self, indice: int) -> None:
        """Abre los parámetros y los límites del tramo."""
        self.actual, self.elegido = self.tramos[indice], indice
        self.paso = Paso.PARAMETROS

    def eliminar(self, indice: int) -> None:
        """Quita el tramo y elige el que ocupa su lugar."""
        del self.tramos[indice]
        self.elegido = min(indice, len(self.tramos) - 1) if self.tramos else None

    def mover(self, indice: int, sentido: int) -> bool:
        """Cambia el tramo con el de arriba (-1) o el de abajo (1). False si no lo hay."""
        destino = indice + sentido
        if not 0 <= destino < len(self.tramos):
            return False
        self.tramos[indice], self.tramos[destino] = self.tramos[destino], self.tramos[indice]
        self.elegido = destino
        return True


def _funciones(grafica: Grafica) -> tuple[Funcion, ...]:
    return tuple(c.funcion for c in grafica.curvas)
