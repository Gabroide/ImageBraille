"""Redacta el estudio y los puntos de corte en frases cortas, una por resultado."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import partial

from imabraille.i18n import CASTELLANO, Contenido

from .cortes import CortesPar
from .descripcion import describir_decimal, describir_valor
from .formula import condicion_escrita, expresion_escrita, funcion_escrita
from .modelo import Funcion
from .numeros import Valor, escribir, escribir_aproximado, mismo
from .operaciones import X
from .resultados import (
    Alcance, Apartado, Asintota, Curvatura, Derivabilidad, Discontinuidad, Estudio,
    ExtremoAbsoluto, Intervalo, Monotonia, Repeticion, Signo, Simetria, TipoDiscontinuidad, Zona,
)
from .textos import Escritura, texto

_ZONAS = {
    Signo.POSITIVO: "positivo", Signo.NEGATIVO: "negativo", Signo.NULO: "nulo",
    Monotonia.CRECIENTE: "creciente", Monotonia.DECRECIENTE: "decreciente",
    Monotonia.CONSTANTE: "constante", Curvatura.HACIA_ARRIBA: "hacia_arriba",
    Curvatura.HACIA_ABAJO: "hacia_abajo", Curvatura.RECTA: "recta",
}
_TIPOS = {
    TipoDiscontinuidad.EVITABLE: "evitable", TipoDiscontinuidad.SALTO: "salto",
    TipoDiscontinuidad.INFINITA: "infinita", TipoDiscontinuidad.EXTREMO: "extremo",
    TipoDiscontinuidad.SIN_LIMITE: "sin_limite",
}
_SIMETRIAS = {Simetria.PAR: "par", Simetria.IMPAR: "impar", Simetria.NINGUNA: "ninguna"}


@dataclass(frozen=True)
class Seccion:
    """Apartado del informe con sus frases."""

    titulo: str
    frases: tuple[str, ...]


def redactar(
    funcion: Funcion, estudio: Estudio, idioma: Contenido = CASTELLANO,
    escritura: Escritura = Escritura.PALABRAS,
) -> tuple[Seccion, ...]:
    """Informe completo. El primer apartado es la fórmula, con una frase por tramo.

    Con signos, también las condiciones y las igualdades: «x < 10» y no «x menor que 10».
    """
    return _Informe(funcion, estudio, idioma, escritura).secciones()


def redactar_cortes(
    cortes: Sequence[CortesPar], idioma: Contenido = CASTELLANO,
    escritura: Escritura = Escritura.PALABRAS,
) -> Seccion:
    """Cortes de todos los pares, de izquierda a derecha, y los pares que no tienen ninguno."""
    def frase(clave: str, par: CortesPar, **datos: object) -> str:
        uno, otro = par.claves
        return texto(clave, idioma, escritura, uno=uno, otro=otro, **datos).replace("= ≈", "≈")

    n = partial(_numero, idioma=idioma, escritura=escritura)
    halladas = [
        (p.x.aproximado, frase("corte", par, x=n(p.x), y=n(p.y)))
        for par in cortes for p in par.puntos]
    halladas += [
        (i.inferior.aproximado, frase("coinciden", par, desde=n(i.inferior), hasta=n(i.superior)))
        for par in cortes for i in par.coincidencias]
    frases = [f for _, f in sorted(halladas, key=lambda h: h[0])] + [
        frase("sin_cortes", p) for p in cortes if not (p.puntos or p.coincidencias)]
    if not all(par.completo for par in cortes):
        frases.append(texto("numerico", idioma))
    return Seccion(texto("ap_cortes_funciones", idioma), tuple(frases))


def _numero(valor: Valor, idioma: Contenido, escritura: Escritura) -> str:
    return escribir(valor) if escritura is Escritura.SIGNOS else describir_valor(valor, idioma)


def como_texto(secciones: Iterable[Seccion]) -> str:
    """Una frase por línea y una línea en blanco entre apartados."""
    return "\n\n".join("\n".join((s.titulo, *s.frases)) for s in secciones)


class _Informe:
    def __init__(
        self, funcion: Funcion, estudio: Estudio, idioma: Contenido, escritura: Escritura
    ) -> None:
        self._funcion, self._e, self._idioma = funcion, estudio, idioma
        self._escritura = escritura

    def _t(self, clave: str, **datos: object) -> str:
        frase = texto(clave, self._idioma, self._escritura, f=self._funcion.nombre, **datos)
        return frase.replace("= ≈", "≈")

    def _n(self, valor: Valor) -> str:
        return _numero(valor, self._idioma, self._escritura)

    def _en_condicion(self, valor: Valor) -> str:
        """Con signos, el decimal va entre paréntesis: «x < √2 (≈ 1,414)»."""
        escrito = self._n(valor)
        if self._escritura is Escritura.PALABRAS:
            return escrito
        escrito = re.sub("^([^≈=]+) ≈ (.+)$", r"\1 (≈ \2)", escrito)
        return re.sub("^([^≈=]+) = (.+)$", r"\1 (\2)", escrito)

    def secciones(self) -> tuple[Seccion, ...]:
        escrita = funcion_escrita(self._funcion, self._escritura, self._idioma)
        formula = [f"{linea}." for linea in escrita.split("\n")]
        if not self._e.dominio:
            return (
                Seccion(self._t("ap_funcion"), tuple(formula)),
                Seccion(self._t("ap_dominio"), (self._t("sin_dominio"),)),
            )
        # Cada apartado, con los del estudio que pueden haberse buscado de forma numérica.
        apartados = (
            ("ap_funcion", formula, set()),
            ("ap_dominio", self._dominio(), {Apartado.DOMINIO, Apartado.MONOTONIA}),
            ("ap_cortes", self._cortes(), {Apartado.RAICES}),
            ("ap_signo", self._zonas(self._e.signo), {Apartado.RAICES}),
            ("ap_continuidad", self._continuidad(), {Apartado.DOMINIO}),
            ("ap_monotonia", self._monotonia(), {Apartado.MONOTONIA}),
            ("ap_curvatura", self._curvatura(), {Apartado.CURVATURA}),
            ("ap_asintotas", self._asintotas(), {Apartado.DOMINIO}),
            ("ap_simetria", self._simetria(), {Apartado.SIMETRIA, Apartado.PERIODO}),
        )
        return tuple(
            Seccion(self._t(titulo), (
                *frases, *([self._t("numerico")] if buscados & self._e.aproximados else []),
            ))
            for titulo, frases, buscados in apartados
        )

    def _dominio(self) -> list[str]:
        frases = [self._repeticion(r) for r in self._e.repeticiones]
        if self._e.limitado:
            frases.append(self._t("limitado", base=self._conjunto(self._e.limitado, "x")))
        return [
            *frases,
            self._t("dominio", conjunto=self._conjunto(self._e.dominio, "x")),
            self._t("recorrido", conjunto=self._conjunto(self._e.recorrido, "y")),
        ]

    def _repeticion(self, r: Repeticion) -> str:
        return self._t(
            "repeticion", periodo=self._n(r.periodo), base=self._intervalo(r.base, "x"),
            lado=self._lado(r.hacia_izquierda, r.hacia_derecha),
        )

    def _lado(self, izquierda: bool, derecha: bool) -> str:
        if izquierda and derecha:
            return self._t("dos_lados")
        return self._t("izquierda" if izquierda else "derecha")

    def _cortes(self) -> list[str]:
        nulas = [z for z in self._e.signo if z.clase is Signo.NULO]
        frases = self._zonas(nulas) + [self._t("corta_x", x=self._n(x)) for x in self._e.raices]
        corte = self._e.corte_y
        return [
            *(frases or [self._t("no_corta_x")]),
            self._t("no_corta_y") if corte is None else self._t("corta_y", y=self._n(corte)),
        ]

    def _zonas(self, zonas: Iterable[Zona]) -> list[str]:
        return [
            self._t(_ZONAS[z.clase], zona=self._intervalo(z.intervalo, "x")) for z in zonas
        ]

    def _continuidad(self) -> list[str]:
        frases = [self._discontinuidad(d) for d in self._e.discontinuidades]
        if all(d.valor is None for d in self._e.discontinuidades):
            frases.insert(0, self._t("continua"))
        frases += [
            self._t("derivable", x=self._n(u.x)) for u in self._e.uniones
            if u.continua and u.derivabilidad.derivable
        ]
        return frases + [self._no_derivable(d) for d in self._e.no_derivables]

    def _discontinuidad(self, d: Discontinuidad) -> str:
        detalle = self._laterales("limite", d.limite_izquierda, d.limite_derecha)
        detalle.append(
            self._t("sin_valor") if d.valor is None else self._t("valor", n=self._n(d.valor))
        )
        return self._t(
            "discontinuidad", x=self._n(d.x), tipo=self._t(_TIPOS[d.tipo]),
            detalle="; ".join(detalle),
        )

    def _no_derivable(self, d: Derivabilidad) -> str:
        detalle = self._laterales("derivada", d.derivada_izquierda, d.derivada_derecha)
        return self._t(
            "no_derivable", x=self._n(d.x), detalle=": " + "; ".join(detalle) if detalle else ""
        )

    def _laterales(
        self, clave: str, izquierda: Valor | None, derecha: Valor | None
    ) -> list[str]:
        return [
            self._t(f"{clave}_{lado}", n=self._n(valor))
            for lado, valor in (("izquierda", izquierda), ("derecha", derecha))
            if valor is not None
        ]

    def _monotonia(self) -> list[str]:
        relativos = [
            self._t(
                "maximo" if e.es_maximo else "minimo", x=self._n(e.punto.x), y=self._n(e.punto.y)
            )
            for e in self._e.extremos
        ]
        return [
            *self._zonas(self._e.monotonia),
            *(relativos or [self._t("sin_relativos")]),
            *self._absoluto(self._e.maximo, "maximo", "supremo"),
            *self._absoluto(self._e.minimo, "minimo", "infimo"),
        ]

    def _absoluto(self, e: ExtremoAbsoluto | None, nombre: str, limite: str) -> list[str]:
        if e is None:
            return []
        if e.alcance is Alcance.NO_ACOTADA:
            return [self._t(f"sin_{nombre}")]
        if e.alcance is Alcance.NO_ALCANZADO:
            return [self._t(limite, n=self._n(e.valor))]
        donde = [self._t("es_igual", variable="x", n=self._n(x)) for x in e.puntos]
        donde += [self._intervalo(i, "x") for i in e.intervalos]
        return [self._t(f"{nombre}_absoluto", n=self._n(e.valor), donde="; ".join(donde))]

    def _curvatura(self) -> list[str]:
        puntos = [
            self._t("inflexion", x=self._n(p.x), y=self._n(p.y)) for p in self._e.inflexiones
        ]
        return self._zonas(self._e.curvatura) + (puntos or [self._t("sin_inflexion")])

    def _asintotas(self) -> list[str]:
        frases = [self._t("vertical", x=self._n(a.x)) for a in self._e.verticales]
        frases += [
            self._t(
                "oblicua" if a.pendiente.aproximado else "horizontal",
                lado=self._lado(a.en_menos_infinito, a.en_mas_infinito), recta=self._recta(a),
            )
            for a in self._e.asintotas
        ]
        return frases or [self._t("sin_asintotas")]

    def _recta(self, a: Asintota) -> str:
        m, n = a.pendiente, a.ordenada
        if not m.aproximado:
            return self._n(n)
        if m.exacto is not None and n.exacto is not None:
            return expresion_escrita(m.exacto * X + n.exacto, self._escritura, self._idioma)
        if self._escritura is Escritura.SIGNOS:
            signo = "-" if n.aproximado < 0 else "+"
            termino = f" {signo} {escribir_aproximado(abs(n.aproximado))}" if n.aproximado else ""
            return f"≈ {escribir_aproximado(m.aproximado)}x{termino}"
        recta = f"{describir_decimal(m.aproximado, self._idioma)} {self._t('por')} x"
        if n.aproximado:
            signo = self._t("mas" if n.aproximado > 0 else "menos")
            recta += f" {signo} {describir_decimal(abs(n.aproximado), self._idioma)}"
        return self._t("aproximado", n=recta)

    def _simetria(self) -> list[str]:
        periodo = self._e.periodo
        frases = [self._t(_SIMETRIAS[self._e.simetria])]
        if periodo is not None:
            frases.append(self._t("periodo", n=self._n(periodo)))
        elif not self._e.repeticiones:  # si se repite hacia un lado, ya se ha dicho
            frases.append(self._t("sin_periodo"))
        return frases

    def _conjunto(self, intervalos: tuple[Intervalo, ...], variable: str) -> str:
        """Los intervalos, o toda la recta «salvo» los puntos que los separan."""
        huecos = list(zip(intervalos, intervalos[1:]))
        toda = intervalos[0].inferior.es_infinito and intervalos[-1].superior.es_infinito
        if huecos and toda and all(mismo(a.superior, b.inferior) for a, b in huecos):
            puntos = "; ".join(self._en_condicion(a.superior) for a, _ in huecos)
            return self._t("reales_salvo", variable=variable, puntos=puntos)
        return self._t("o_bien").join(self._intervalo(i, variable) for i in intervalos)

    def _intervalo(self, i: Intervalo, variable: str) -> str:
        if i.inferior.es_infinito and i.superior.es_infinito:
            return self._t("reales", variable=variable)
        if mismo(i.inferior, i.superior):
            return self._t("es_igual", variable=variable, n=self._n(i.inferior))
        if self._escritura is Escritura.SIGNOS:
            inferior, superior = (
                None if v.es_infinito else self._en_condicion(v) for v in (i.inferior, i.superior))
            return condicion_escrita(
                variable, inferior, i.incluye_inferior, superior, i.incluye_superior)
        partes = [
            self._t(f"{clave}_igual" if incluido else clave, n=self._n(valor))
            for clave, valor, incluido in (
                ("mayor", i.inferior, i.incluye_inferior),
                ("menor", i.superior, i.incluye_superior))
            if not valor.es_infinito
        ]
        return f"{variable} {self._t('y').join(partes)}"
