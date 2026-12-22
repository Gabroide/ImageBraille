"""Revisión de una página antes de imprimirla: hallazgos ordenados y puntuación."""

from dataclasses import dataclass

from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica

from .perfiles import Perfil
from .reglas import REGLAS, Hallazgo, Severidad

PESOS = {Severidad.ERROR: 15, Severidad.AVISO: 5, Severidad.SUGERENCIA: 1}
_ORDEN = {severidad: i for i, severidad in enumerate(Severidad)}


@dataclass(frozen=True)
class Revision:
    """Hallazgos, primero los más graves y, entre iguales, de arriba abajo."""

    hallazgos: tuple[Hallazgo, ...] = ()

    @property
    def puntuacion(self) -> int:
        """De 0 a 100."""
        return max(0, 100 - sum(PESOS[h.severidad] for h in self.hallazgos))

    def contar(self, severidad: Severidad) -> int:
        """Hallazgos de una severidad."""
        return sum(h.severidad is severidad for h in self.hallazgos)


def revisar(pagina_braille: PaginaBraille, perfil: Perfil) -> Revision:
    """Aplica todas las reglas a un gráfico. Una página de texto no tiene hallazgos."""
    if not isinstance(pagina_braille, PaginaGrafica):
        return Revision()
    malla = pagina_braille.malla
    origen = pagina_braille.origen.vigente(malla)
    hallazgos = [h for regla in REGLAS for h in regla(malla, origen, perfil)]
    hallazgos.sort(key=lambda h: (_ORDEN[h.severidad], h.zona.fila0, h.zona.columna0))
    return Revision(tuple(hallazgos))
