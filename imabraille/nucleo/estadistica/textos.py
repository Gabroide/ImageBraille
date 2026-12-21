"""Textos de los gráficos estadísticos, que traducen los catálogos de `locale`."""

from imabraille.i18n import N_, Contenido


def texto(clave: str, idioma: Contenido, **datos: object) -> str:
    """Texto de la clave con sus datos puestos."""
    return idioma.t(TEXTOS[clave]).format(**datos)


TEXTOS: dict[str, str] = {
    "titulo": N_("Gráfico de {tipo}"),
    "barras": N_("barras verticales"),
    "barras_horizontales": N_("barras horizontales"),
    "histograma": N_("histograma"),
    "sectores": N_("sectores"),
    "lineas": N_("líneas"),
    "dispersion": N_("dispersión"),
    "serie": N_("serie {n}"),
    "otros": N_("Otros"),
    # Resumen
    "resumen": N_("Resumen"),
    "resumen_de": N_("Resumen de {serie}"),
    "n": N_("Número de datos: {v}"),
    "media": N_("Media: {v}"),
    "mediana": N_("Mediana: {v}"),
    "moda": N_("Moda: {v}"),
    "modas": N_("Modas: {v}"),
    "sin_moda": N_("Sin moda: todos los valores se repiten igual."),
    "minimo": N_("Mínimo: {v}"),
    "maximo": N_("Máximo: {v}"),
    "rango": N_("Rango: {v}"),
    "cuartil_1": N_("Primer cuartil: {v}"),
    "cuartil_3": N_("Tercer cuartil: {v}"),
    "metodo": N_("Cuartiles calculados con el método lineal, el de las hojas de cálculo."),
    "poblacional": N_("Desviación típica poblacional: {v}"),
    "muestral": N_("Desviación típica muestral: {v}"),
    "sin_muestral": N_("Con un solo dato no hay desviación típica muestral."),
    # Frecuencias
    "frecuencias": N_("Frecuencias"),
    "frecuencia": N_("{que}: {n}, {p} por ciento"),
    "intervalos": N_("Intervalos"),
    "intervalo": N_("De {desde} a {hasta}"),
    "cerrados": N_(
        "Cada intervalo incluye su primer valor y no el último, salvo el último intervalo, que "
        "incluye los dos."),
    "sectores_titulo": N_("Sectores"),
    "en_otros": N_("Otros reúne: {v}"),
    # Datos
    "datos": N_("Datos"),
    "columnas": N_("Cada línea tiene: {v}"),
    "categoria": N_("categoría"),
    "valor": N_("valor"),
    "fila": N_("{categoria}: {valores}"),
    # Cómo leer el gráfico
    "lectura": N_("Cómo leer el gráfico"),
    "pagina_siguiente": N_("El gráfico está en la página siguiente."),
    "claves": N_("Claves"),
    "clave": N_("{letra}: {que}"),
    "rombos": N_("Rombos, en orden: {v}"),
    "sitio_barras": N_("Las claves están debajo de las barras."),
    "sitio_barras_horizontales": N_("Las claves están a la izquierda de las barras."),
    "sitio_lineas": N_("Las claves de las categorías están debajo de sus datos."),
    "sitio_series": N_("La clave de cada línea está a la derecha de su último dato."),
    "sitio_sectores": N_(
        "Los sectores empiezan arriba y siguen el sentido de las agujas del reloj. La clave está "
        "dentro o, si no cabe, al lado."),
    "series": N_("Series"),
    "serie_barras": N_("{trama}: {serie}, barra {n} de cada grupo"),
    "tramas": N_("Tramas"),
    "trama": N_("{trama}: {que}"),
    "serie_lineas": N_("Línea {estilo}: {serie}"),
    "borde_intervalo": N_(
        "Eje horizontal: una marca en cada borde de intervalo. Las barras comparten lado."),
    "simbolo_lineas": N_("Cuadrado relleno: un dato."),
    "simbolo_dispersion": N_("Aspa: un dato."),
    "eje_variable": N_("Eje {eje}: {que}"),
}
