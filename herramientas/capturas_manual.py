"""Capturas de pantalla del manual, tomadas del ejecutable en cada idioma.

Uso: python -m herramientas.capturas_manual [carpeta del ejecutable]

Arranca `ImaBraille.exe` con un APPDATA temporal (no toca la configuración del usuario y envía
a archivo, para que no salgan nombres de impresoras), abre cada ventana desde su menú y guarda
la imagen en `manual/capturas/<idioma>/`. El PDF escaneado de prueba se crea con Word y los datos del
aula son inventados. La biblioteca se ve en una unidad temporal, para que no salga la ruta del usuario.
"""

import ctypes
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import win32con
import win32gui
import win32print
import win32process
import win32ui

from herramientas.aula_de_ejemplo import crear_aula
from imabraille.i18n import IDIOMAS
from imabraille.nucleo.apariencia import Tema
from imabraille.nucleo.configuracion import (
    Configuracion,
    OpcionesBiblioteca,
    OpcionesIdioma,
    TipoCanal,
    guardar_configuracion,
)

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "manual" / "capturas"
ESPERA_S = 30
COLA_DE_EJEMPLO = "Index Everest-D V5"
# Posición de cada orden: (menú de la barra, elemento). Igual en todos los idiomas.
ABRIR_IMAGEN = (0, 0)
CARGAR_DOCUMENTO = (0, 1)
LOTES = (0, 8)
MICROCAPSULADO = (0, 11)
IMPRIMIR = (0, 13)
HOJAS = (2, 12)
TEXTOS = (3, 0)
NUEVA_GRAFICA = (4, 0)
ALUMNADO = (5, 0)
ABRIR_FICHA = (5, 2)
BIBLIOTECA = (5, 4)
REGISTRO = (5, 8)
APARIENCIA = (6, 0)
IDIOMA = (6, 1)
CONVERTIR_TEXTO = (1, 0)  # en la ventana de textos


def visibles(pid: int) -> list[int]:
    """Ventanas principales visibles del proceso."""
    encontradas: list[int] = []

    def mirar(hwnd: int, _dato: object) -> bool:
        if win32gui.IsWindowVisible(hwnd) and win32process.GetWindowThreadProcessId(hwnd)[1] == pid:
            encontradas.append(hwnd)
        return True

    win32gui.EnumWindows(mirar, None)
    return encontradas


def esperar(condicion: Callable[[], int | None]) -> int:
    """Espera a que `condicion` dé una ventana."""
    for _ in range(ESPERA_S * 4):
        hwnd = condicion()
        if hwnd:
            return hwnd
        time.sleep(0.25)
    raise TimeoutError("No aparece la ventana esperada.")


def nueva(pid: int, conocidas: set[int]) -> int:
    """La primera ventana del proceso que no estaba antes."""
    return esperar(lambda: next((h for h in visibles(pid) if h not in conocidas), None))


def ordenar(hwnd: int, posicion: tuple[int, int]) -> None:
    """Elige una orden de la barra de menús sin esperar a que termine."""
    submenu = win32gui.GetSubMenu(win32gui.GetMenu(hwnd), posicion[0])
    identificador = ctypes.windll.user32.GetMenuItemID(submenu, posicion[1])
    win32gui.PostMessage(hwnd, win32con.WM_COMMAND, identificador, 0)


def hijos(hwnd: int, clase: str) -> list[int]:
    encontrados: list[int] = []

    def mirar(hijo: int, _dato: object) -> bool:
        if win32gui.GetClassName(hijo) == clase:
            encontrados.append(hijo)
        return True

    win32gui.EnumChildWindows(hwnd, mirar, None)
    return encontrados


def elegir_archivo(pid: int, conocidas: set[int], ruta: Path) -> None:
    """Escribe la ruta en el diálogo de abrir de Windows y lo acepta."""
    dialogo = nueva(pid, conocidas)
    time.sleep(1)
    campo = hijos(dialogo, "Edit")[0]
    win32gui.SendMessage(campo, win32con.WM_SETTEXT, 0, str(ruta))
    win32gui.PostMessage(dialogo, win32con.WM_COMMAND, win32con.IDOK, 0)
    esperar(lambda: None if win32gui.IsWindow(dialogo) and win32gui.IsWindowVisible(dialogo) else 1)


def capturar(hwnd: int, ruta: Path) -> None:
    """Guarda la ventana como PNG, aunque esté tapada."""
    izquierda, arriba, derecha, abajo = win32gui.GetWindowRect(hwnd)
    ancho, alto = derecha - izquierda, abajo - arriba
    origen = win32ui.CreateDCFromHandle(win32gui.GetWindowDC(hwnd))
    memoria = origen.CreateCompatibleDC()
    mapa = win32ui.CreateBitmap()
    mapa.CreateCompatibleBitmap(origen, ancho, alto)
    memoria.SelectObject(mapa)
    ctypes.windll.user32.PrintWindow(hwnd, memoria.GetSafeHdc(), 2)  # contenido completo
    pixeles = np.frombuffer(mapa.GetBitmapBits(True), np.uint8).reshape(alto, ancho, 4)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(ruta), pixeles[:, :, :3])
    win32gui.DeleteObject(mapa.GetHandle())
    memoria.DeleteDC()
    origen.DeleteDC()


def ocultar_impresoras(hwnd: int) -> None:
    """Pone una cola de ejemplo en las listas que muestran las impresoras del equipo."""
    nombres = {datos[2] for datos in win32print.EnumPrinters(
        win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)}
    for lista in hijos(hwnd, "ComboBox"):
        elementos = []
        for i in range(win32gui.SendMessage(lista, win32con.CB_GETCOUNT, 0, 0)):
            bufer = ctypes.create_unicode_buffer(512)
            ctypes.windll.user32.SendMessageW(lista, win32con.CB_GETLBTEXT, i, bufer)
            elementos.append(bufer.value)
        if nombres & set(elementos):
            win32gui.SendMessage(lista, win32con.CB_RESETCONTENT, 0, 0)
            win32gui.SendMessage(lista, win32con.CB_ADDSTRING, 0, COLA_DE_EJEMPLO)
            win32gui.SendMessage(lista, win32con.CB_SETCURSEL, 0, 0)


def cerrar(hwnd: int) -> None:
    win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
    esperar(lambda: None if win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd) else 1)


def dialogo(pid: int, principal: int, posicion: tuple[int, int], ruta: Path) -> None:
    """Abre un diálogo desde el menú, lo captura y lo cierra."""
    conocidas = set(visibles(pid))
    ordenar(principal, posicion)
    hwnd = nueva(pid, conocidas)
    time.sleep(1.5)
    ocultar_impresoras(hwnd)
    capturar(hwnd, ruta)
    cerrar(hwnd)


def ventana_aula(
    pid: int, principal: int, posicion: tuple[int, int], ruta: Path, archivo: Path | None = None
) -> None:
    """Captura una ventana del menú Aula; `archivo` es el que pide al abrirse."""
    conocidas = set(visibles(pid))
    ordenar(principal, posicion)
    if archivo is not None:
        elegir_archivo(pid, conocidas, archivo)
    hwnd = nueva(pid, conocidas)
    win32gui.MoveWindow(hwnd, 0, 0, 1000, 800, True)
    time.sleep(3)  # lectura de los datos en su hilo
    capturar(hwnd, ruta)
    cerrar(hwnd)


def imagen_de_prueba(ruta: Path) -> None:
    """Dibujo sencillo de una casa con un rótulo."""
    lienzo = np.full((900, 1200), 255, np.uint8)
    cv2.rectangle(lienzo, (300, 420), (800, 800), 0, 10)
    cv2.polylines(lienzo, [np.array([(260, 430), (550, 170), (840, 430)])], False, 0, 10)
    cv2.rectangle(lienzo, (500, 600), (600, 800), 0, 8)
    cv2.circle(lienzo, (1000, 180), 80, 0, 8)
    cv2.putText(lienzo, "CASA", (430, 520), cv2.FONT_HERSHEY_SIMPLEX, 2.5, 0, 8, cv2.LINE_AA)
    cv2.imwrite(str(ruta), lienzo)


def pdf_escaneado(carpeta: Path) -> Path:
    """PDF de una página que es solo una imagen, creado con Word."""
    import docx
    import win32com.client

    pagina = np.full((2200, 1700), 255, np.uint8)
    for i, linea in enumerate(("Documento escaneado", "Solo es una imagen.", "Prueba del manual.")):
        cv2.putText(pagina, linea, (150, 300 + i * 180), cv2.FONT_HERSHEY_SIMPLEX, 2.6, 0, 6,
                    cv2.LINE_AA)
    cv2.imwrite(str(carpeta / "pagina.png"), pagina)
    documento = docx.Document()
    documento.add_picture(str(carpeta / "pagina.png"), width=docx.shared.Cm(15))
    documento.save(str(carpeta / "escaneado.docx"))
    word = win32com.client.DispatchEx("Word.Application")
    try:
        abierto = word.Documents.Open(str(carpeta / "escaneado.docx"), ReadOnly=True)
        abierto.ExportAsFixedFormat(str(carpeta / "escaneado.pdf"), 17)
        abierto.Close(False)
    finally:
        word.Quit()
    return carpeta / "escaneado.pdf"


def capturar_idioma(
    exe: Path, idioma: str, carpeta: Path, unidad: str, casa: Path, escaneado: Path
) -> None:
    """Todas las capturas de un idioma."""
    appdata = carpeta / f"appdata-{idioma}"
    os.environ["APPDATA"] = str(appdata)  # antes de crear el aula: no se toca la del usuario
    biblioteca, ficha = Path(f"{unidad}/{idioma}/Biblioteca"), carpeta / f"{idioma}.imaficha"
    crear_aula(idioma, biblioteca, ficha)
    configuracion = Configuracion()
    guardar_configuracion(replace(
        configuracion, idiomas=OpcionesIdioma(interfaz=idioma),
        apariencia=replace(configuracion.apariencia, tema=Tema.CLARO),
        impresion=replace(configuracion.impresion, canal=TipoCanal.ARCHIVO),
        biblioteca=OpcionesBiblioteca(str(biblioteca), "Marta")),
        appdata / "ImaBraille" / "configuracion.json")
    salida = DESTINO / idioma
    proceso = subprocess.Popen([str(exe)])
    try:
        pid = proceso.pid
        principal = esperar(lambda: next((h for h in visibles(pid) if win32gui.GetMenu(h)), None))
        win32gui.MoveWindow(principal, 0, 0, 1460, 1070, True)
        conocidas = set(visibles(pid))
        ordenar(principal, ABRIR_IMAGEN)
        elegir_archivo(pid, conocidas, casa)
        time.sleep(8)  # cálculo y rótulos
        capturar(principal, salida / "principal.png")
        for posicion, nombre in ((IDIOMA, "idioma"), (APARIENCIA, "apariencia"),
                                 (IMPRIMIR, "imprimir"), (LOTES, "lotes"),
                                 (HOJAS, "hojas"), (MICROCAPSULADO, "microcapsulado"),
                                 (NUEVA_GRAFICA, "grafica")):
            dialogo(pid, principal, posicion, salida / f"{nombre}.png")
        for posicion, nombre, archivo in (
            (ALUMNADO, "alumnado", None), (ABRIR_FICHA, "ficha", ficha),
            (BIBLIOTECA, "biblioteca", None), (REGISTRO, "registro", None)):
            ventana_aula(pid, principal, posicion, salida / f"{nombre}.png", archivo)
        conocidas = set(visibles(pid))
        ordenar(principal, TEXTOS)
        textos = nueva(pid, conocidas)
        win32gui.MoveWindow(textos, 0, 0, 1100, 760, True)
        campo = hijos(textos, "Edit")[0]
        win32gui.SendMessage(campo, win32con.WM_SETTEXT, 0, "ImaBraille.\r\nBraille 2026.")
        ordenar(textos, CONVERTIR_TEXTO)
        time.sleep(2)
        capturar(textos, salida / "textos.png")
        conocidas = set(visibles(pid))
        ordenar(principal, CARGAR_DOCUMENTO)
        elegir_archivo(pid, conocidas, escaneado)
        hwnd = nueva(pid, conocidas | {textos})
        time.sleep(1.5)
        capturar(hwnd, salida / "escaneado.png")
    finally:
        proceso.kill()
        proceso.wait()


def main(argumentos: list[str]) -> None:
    exe = Path(argumentos[0] if argumentos else RAIZ / "dist" / "ImaBraille") / "ImaBraille.exe"
    with tempfile.TemporaryDirectory() as temporal:
        carpeta = Path(temporal)
        casa = carpeta / "casa.png"
        imagen_de_prueba(casa)
        escaneado = pdf_escaneado(carpeta)
        unidad = next(f"{letra}:" for letra in "BTUVWXYZ" if not Path(f"{letra}:/").exists())
        subprocess.run(["subst", unidad, str(carpeta)], check=True)
        try:
            for idioma in IDIOMAS:
                capturar_idioma(exe, idioma, carpeta, unidad, casa, escaneado)
                print(f"{idioma}: capturas en {DESTINO / idioma}")
        finally:
            subprocess.run(["subst", unidad, "/d"], check=True)


if __name__ == "__main__":
    main(sys.argv[1:])
