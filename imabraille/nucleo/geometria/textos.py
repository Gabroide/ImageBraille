"""Textos de las figuras, que traducen los catálogos de `locale`."""

from collections import Counter
from collections.abc import Sequence
from functools import partial

from imabraille.i18n import N_, Contenido, Mensaje, unir

from .elementos import Angulo, Elemento, Elipse, Lineal, Poligono, Punto, Rotulo, TipoConica


def texto(clave: str, idioma: Contenido, **datos: object) -> str:
    """Texto de la clave con sus datos puestos."""
    return idioma.t(TEXTOS[clave]).format(**datos)


def nombrar(elemento: Elemento, idioma: Contenido) -> str:
    """Por ejemplo, «triángulo ABC», «recta r» o «círculo de centro O»."""
    if isinstance(elemento, Punto):
        return _con_nombre("punto", elemento.nombre, idioma)
    if isinstance(elemento, Rotulo):
        return _con_nombre("rotulo", elemento.texto, idioma)
    if isinstance(elemento, Lineal):
        nombre = elemento.nombre or elemento.inicio.nombre + elemento.fin.nombre
        return _con_nombre(elemento.tipo.value, nombre, idioma)
    if isinstance(elemento, Angulo):
        lados = elemento.uno.nombre, elemento.vertice.nombre, elemento.otro.nombre
        return _con_nombre("angulo", elemento.nombre or "".join(lados), idioma)
    if isinstance(elemento, Poligono):
        base = texto(elemento.tipo.value, idioma, n=len(elemento.vertices))
        nombre = elemento.nombre or "".join(v.nombre for v in elemento.vertices)
        return f"{base} {nombre}".strip()
    base = "elipse" if isinstance(elemento, Elipse) else elemento.tipo.value
    con_centro = base != TipoConica.PARABOLA.value  # lo suyo es un vértice
    if con_centro and not elemento.nombre and elemento.centro.nombre:
        return texto("de_centro", idioma, que=texto(base, idioma), centro=elemento.centro.nombre)
    return _con_nombre(base, elemento.nombre, idioma)


def nombrar_todos(elementos: Sequence[Elemento], idioma: Contenido) -> list[str]:
    """Un nombre distinto para cada elemento: numera los que coinciden."""
    nombres = [nombrar(e, idioma) for e in elementos]
    veces, usados = Counter(nombres), Counter()
    unicos = []
    for nombre in nombres:
        usados[nombre] += 1
        unicos.append(f"{nombre} {usados[nombre]}" if veces[nombre] > 1 else nombre)
    return unicos


def mensajes_de_nombres(elementos: Sequence[Elemento]) -> list[Mensaje]:
    """Los mismos nombres, para los avisos: se traducen al mostrarlos."""
    todos = tuple(elementos)
    return [unir((partial(_nombre_en, todos, i),)) for i in range(len(todos))]


def _nombre_en(elementos: Sequence[Elemento], indice: int, idioma: Contenido) -> str:
    return nombrar_todos(elementos, idioma)[indice]


def _con_nombre(clave: str, nombre: str, idioma: Contenido) -> str:
    return f"{texto(clave, idioma)} {nombre}".strip()


TEXTOS: dict[str, str] = {
    # Elementos
    "punto": N_("punto"),
    "vertice": N_("vértice"),
    "centro": N_("centro"),
    "segmento": N_("segmento"),
    "recta": N_("recta"),
    "semirrecta": N_("semirrecta"),
    "poligono": N_("polígono de {n} lados"),
    "poligono_clave": N_("polígono"),
    "regular": N_("polígono regular de {n} lados"),
    "triangulo": N_("triángulo"),
    "rectangulo": N_("rectángulo"),
    "cuadrado": N_("cuadrado"),
    "rombo": N_("rombo"),
    "paralelogramo": N_("paralelogramo"),
    "trapecio": N_("trapecio"),
    "circunferencia": N_("circunferencia"),
    "circulo": N_("círculo"),
    "arco": N_("arco"),
    "sector": N_("sector"),
    "elipse": N_("elipse"),
    "angulo": N_("ángulo"),
    "vector": N_("vector"),
    "parabola": N_("parábola"),
    "hiperbola": N_("hipérbola"),
    "rotulo": N_("rótulo"),
    "de_centro": N_("{que} de centro {centro}"),
    # Medidas
    "longitud": N_("Longitud: {v}."),
    "lado": N_("Lado {de}: {v}."),
    "lados": N_("Todos los lados miden {v}."),
    "angulo_en": N_("Ángulo {de}: {v} grados."),
    "angulos": N_("Todos los ángulos miden {v} grados."),
    "amplitud": N_("Mide {v} grados."),
    "radio": N_("Radio: {v}."),
    "longitud_arco": N_("Longitud del arco: {v}."),
    "semieje_a": N_("Primer semieje: {v}."),
    "semieje_b": N_("Segundo semieje: {v}."),
    "focal": N_("Del vértice al foco: {v}."),
    "perimetro": N_("Perímetro: {v}."),
    "area": N_("Área: {v}."),
    "posicion": N_("{quien}: x igual a {x}, y igual a {y}."),
    "coordenadas": N_("x igual a {x}, y igual a {y}."),
    # Marcas
    "marca_iguales": N_("Lados iguales, con {n}: {lados}."),
    "un_trazo": N_("1 trazo"),
    "trazos": N_("{n} trazos"),
    "marca_paralelos": N_("Lados paralelos, con flecha: {lados}."),
    "marca_recto": N_("Ángulo recto marcado: {vertices}."),
    "segmento_iguales": N_("Marca de lado igual, con {n}."),
    "segmento_paralelo": N_("Marca de paralela, con flecha."),
    "estilo": N_("Línea {estilo}."),
    # Apartados
    "titulo": N_("Figura"),
    "claves": N_("Claves"),
    "simbolos": N_("Símbolos"),
    "rellenos": N_("Rellenos"),
    "escala": N_("Escala"),
    "rombos": N_("Cada clave es un rombo. De arriba abajo y de izquierda a derecha: {claves}."),
    "ley_punto": N_("Cuadrado relleno: punto o vértice."),
    "ley_centro": N_("Aspa: centro."),
    "ley_recto": N_("Cuadrado en un vértice: ángulo recto."),
    "ley_angulo": N_("Arco en un vértice: ángulo marcado."),
    "ley_iguales": N_(
        "Trazos que cruzan un lado: miden lo mismo los lados con el mismo número de trazos."),
    "ley_paralelos": N_("Punta de flecha a mitad de un lado: lados paralelos."),
    "ley_sigue": N_("Punta de flecha en el extremo: la recta sigue."),
    "ley_vector": N_("Punta de flecha en el final de un vector."),
    "relleno": N_("{trama}: {region}."),
    "pagina_siguiente": N_("La figura está en la página siguiente."),
    "unidad": N_("1 unidad mide {mm} milímetros en el papel."),
    "redondeo": N_(
        "Se puede medir con regla, con una diferencia de hasta {mm} milímetros, la distancia "
        "entre puntos."),
    "ejes": N_("Ejes x e y, con una marca cada {paso}, larga en los múltiplos de {larga}."),
}
