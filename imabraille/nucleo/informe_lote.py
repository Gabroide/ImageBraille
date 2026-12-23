"""Resultado de un lote: estado de cada archivo, avance, resumen e informe en texto."""

from dataclasses import dataclass
from pathlib import Path

from imabraille.i18n import MN_, M_, Mensaje, unir
from imabraille.nucleo.aula.registro import Procedencia
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica, tramos
from imabraille.nucleo.legibilidad.resumen import Legibilidad, reunir


def _coma(segundos: float) -> str:
    return f"{segundos:.1f}".replace(".", ",")


@dataclass(frozen=True)
class ResultadoArchivo:
    """Lo que ha pasado con un archivo. Si ha fallado, `error` dice por qué.

    `legibilidad` es la de sus gráficos, o None si solo tiene texto.
    """

    origen: Path
    segundos: float
    salida: Path | None = None
    paginas: tuple[PaginaBraille, ...] = ()
    avisos: tuple[str, ...] = ()
    error: str = ""
    legibilidad: Legibilidad | None = None

    @property
    def puntos(self) -> int:
        """Puntos de las páginas gráficas."""
        return sum(h.malla.contar() for h in self.paginas if isinstance(h, PaginaGrafica))

    @property
    def procedencia(self) -> Procedencia:
        """Con lo que se anota en el registro de impresiones."""
        return Procedencia.de(self.origen.stem, self.origen, self.legibilidad)

    def renglones(self) -> list[str]:
        """Datos del archivo para el informe."""
        tiempo = M_("Tiempo: {segundos} s", segundos=_coma(self.segundos))
        if self.error:
            datos = [M_("Estado: error. {error}", error=self.error), tiempo]
        else:
            datos = [
                M_("Estado: correcto"),
                M_("Guardado en: {ruta}", ruta=self.salida),
                M_("Páginas: {n}", n=len(self.paginas)),
                M_("Puntos en los gráficos: {n}", n=self.puntos),
                *([] if self.legibilidad is None else [self.legibilidad.texto()]),
                M_("Avisos: {n}", n=len(self.avisos)) if self.avisos else M_("Avisos: ninguno"),
                *(unir(("  ", aviso), "") for aviso in self.avisos),
                tiempo,
            ]
        return [str(self.origen), *(unir(("  ", dato), "") for dato in datos)]


@dataclass(frozen=True)
class Avance:
    """Archivo que empieza (`resultado` es None) o que ha terminado."""

    numero: int
    total: int
    origen: Path
    resultado: ResultadoArchivo | None = None

    def texto(self) -> str:
        """«Archivo 3 de 20: mapa_europa.png, correcto»."""
        lugar = {"numero": self.numero, "total": self.total, "archivo": self.origen.name}
        if self.resultado is None:
            return M_("Convirtiendo archivo {numero} de {total}: {archivo}", **lugar)
        if self.resultado.error:
            return M_(
                "Archivo {numero} de {total}: {archivo}, error. {error}", **lugar,
                error=self.resultado.error)
        avisos = len(self.resultado.avisos)
        if not avisos:
            return M_("Archivo {numero} de {total}: {archivo}, correcto", **lugar)
        return MN_(
            "Archivo {numero} de {total}: {archivo}, correcto, {n} aviso",
            "Archivo {numero} de {total}: {archivo}, correcto, {n} avisos", avisos, **lugar)


@dataclass(frozen=True)
class InformeLote:
    """Archivos convertidos, con error y los que quedaron sin convertir al cancelar.

    `ruta` es el informe guardado, o None si no se pudo guardar (lo explica `error_informe`).
    """

    resultados: tuple[ResultadoArchivo, ...]
    pendientes: tuple[Path, ...]
    segundos: float
    ruta: Path | None = None
    error_informe: str = ""

    @property
    def cancelado(self) -> bool:
        return bool(self.pendientes)

    @property
    def errores(self) -> tuple[ResultadoArchivo, ...]:
        return tuple(r for r in self.resultados if r.error)

    @property
    def paginas(self) -> tuple[PaginaBraille, ...]:
        """Páginas de todos los archivos convertidos, en orden."""
        return tuple(hoja for r in self.resultados for hoja in r.paginas)

    @property
    def documentos(self) -> tuple[tuple[PaginaBraille, ...], ...]:
        """Páginas de cada archivo convertido."""
        return tuple(r.paginas for r in self.resultados if r.paginas)

    @property
    def procedencias(self) -> tuple[Procedencia, ...]:
        """De qué archivo es cada uno de los `documentos`."""
        return tuple(r.procedencia for r in self.resultados if r.paginas)

    @property
    def avisos(self) -> list[str]:
        """Avisos de los archivos convertidos, con su nombre delante."""
        return [
            unir((r.origen.name, aviso), ": ") for r in self.resultados for aviso in r.avisos]

    @property
    def legibilidad(self) -> Legibilidad | None:
        """La de los gráficos de todos los archivos."""
        return reunir(r.legibilidad for r in self.resultados)

    def trabajos(self) -> int:
        """Trabajos de impresora que hacen falta para imprimir todas las páginas."""
        return len(tramos(self.paginas))

    def pregunta_imprimir(self) -> Mensaje:
        """Trabajos y hojas que saldrán al imprimir todo."""
        return M_(
            "Se imprimirán {archivos}: {trabajos} y unas {hojas} por copia. "
            "En el paso siguiente se eligen la impresora y las copias. ¿Continuar?",
            archivos=MN_(
                "{n} archivo", "{n} archivos", len(self.resultados) - len(self.errores)),
            trabajos=MN_("{n} trabajo", "{n} trabajos", self.trabajos()),
            hojas=MN_("{n} hoja", "{n} hojas", len(self.paginas)))

    def resumen(self) -> str:
        """Recuento en el primer renglón y un renglón por archivo con error."""
        renglones = [self._recuento()]
        renglones += [unir((r.origen.name, r.error), ": ") for r in self.errores]
        if self.error_informe:
            renglones.append(
                M_("No se pudo guardar el informe. {error}", error=self.error_informe))
        return unir(renglones, "\n")

    def _recuento(self) -> str:
        datos = {
            "correctos": len(self.resultados) - len(self.errores), "errores": len(self.errores),
            "paginas": len(self.paginas), "avisos": len(self.avisos),
            "segundos": _coma(self.segundos)}
        if self.cancelado:
            return M_(
                "Lote cancelado. Correctos: {correctos}. Con error: {errores}. "
                "Sin convertir: {pendientes}. Páginas: {paginas}. Avisos: {avisos}. "
                "Tiempo: {segundos} s.", **datos, pendientes=len(self.pendientes))
        return M_(
            "Lote terminado. Correctos: {correctos}. Con error: {errores}. "
            "Páginas: {paginas}. Avisos: {avisos}. Tiempo: {segundos} s.", **datos)

    def texto(self) -> Mensaje:
        """Contenido de `informe_lote.txt`."""
        partes = [M_("Informe de la conversión por lotes"), self._recuento()]
        partes += [unir(resultado.renglones(), "\n") for resultado in self.resultados]
        pendiente = M_("Estado: sin convertir, por la cancelación")
        partes += [unir((ruta, pendiente), "\n  ") for ruta in self.pendientes]
        return unir((unir(partes, "\n\n"), ""), "\n")
