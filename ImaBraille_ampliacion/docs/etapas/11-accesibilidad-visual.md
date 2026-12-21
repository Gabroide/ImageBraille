# Etapa 11: menú Accesibilidad

Lee: `docs/ESPECIFICACION_2.md` (Accesibilidad), `gui/ventana.py`, `gui/vista.py`, `nucleo/configuracion.py`.

Antes de nada:
- Añade a `docs/ESTADO.md` las filas de las etapas 11 a 17.
- Añade `documentos/` a `.gitignore` y a `deny` de `.claude/settings.json`.

Crea:
- `nucleo/apariencia.py`: dataclass `Apariencia` con todos los ajustes, validación de rangos, paletas de cada tema y cálculo del contraste WCAG. Ninguna combinación de un tema por defecto baja de 4,5:1 en texto ni de 3:1 en el foco y los puntos. Se guarda en la configuración existente.
- `gui/apariencia.py`: aplica la apariencia a todas las ventanas abiertas y a las que se abran después.
  - Letra: recorre los controles y ajusta la fuente; recalcula el tamaño de las ventanas.
  - Tema oscuro: comprueba si `wx.App.MSWEnableDarkMode` existe (wxPython 4.3 o posterior). Si existe, úsalo. Si no, aplica colores a paneles y controles propios y avisa en el diálogo de que algunos controles nativos seguirán claros. No cambies de versión de wxPython sin preguntar.
  - Foco: dibuja un rectángulo del grosor y color elegidos alrededor del control con el foco (`EVT_CHILD_FOCUS` y pintado en el panel padre). No debe tapar el contenido ni quedarse dibujado al cambiar de control.
  - Contraste alto de Windows: si está activo, no apliques colores propios.
- `gui/dialogo_apariencia.py`: menú Accesibilidad → Apariencia. Controles nativos etiquetados; los colores se eligen de una lista con nombre («amarillo», «azul oscuro»…) además del selector de color. La vista previa muestra un texto, un botón, una lista y una muestra de puntos con el foco dibujado. Al cambiar un valor, anuncia el contraste resultante si baja del mínimo.
- Atajos Ctrl+más, Ctrl+menos y Ctrl+0.

Tests: validación, contraste de cada tema por defecto, guardar y cargar, configuración antigua sin apariencia.

Terminada cuando: los tests pasan. Da al usuario 6 comprobaciones (con NVDA y con lupa o zoom de Windows).
