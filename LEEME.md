# Cómo usar este paquete

1. Descomprime la carpeta donde quieras el proyecto, por ejemplo `C:\Programming\Python\ImaBraille`.
2. Abre Claude Code en esa carpeta.
3. Escribe `/etapa 00`.
4. Revisa el resultado, escribe `/clear` y sigue con `/etapa 01`. Así hasta la `10`.

Usa `/clear` siempre entre etapas: es lo que más tokens ahorra. El estado queda en `docs/ESTADO.md`, así que no se pierde nada.

Después de la etapa 00, crea y activa el entorno `.venv` como indica el README antes de abrir Claude Code.

## Si `/etapa` no aparece
Pega este prompt, cambiando el número:

> Lee `.claude/commands/etapa.md` y ejecútalo con la etapa 00.

## Qué modelo usar
- Etapas 02, 04, 06 y 08: el más capaz que tengas (`/model opus`).
- Las demás: `/model sonnet`.

## Parada importante: etapa 02
Imprime la página de calibración en la Everest-D V5 antes de seguir y apunta los resultados en `docs/ESTADO.md`. Si algo no cuadra, se corrige ahí y no al final.

## Para corregir algo de una etapa terminada
> Lee `docs/MAPA.md`. Corrige solo esto: [describe el fallo]. Añade un test que lo reproduzca y no toques nada más.

## Archivos que ahorran tokens
| Archivo | Para qué sirve |
|---|---|
| `CLAUDE.md` | Reglas fijas, breves, que se cargan en cada sesión |
| `docs/ESTADO.md` | Qué está hecho, para poder borrar la conversación |
| `docs/MAPA.md` | Dónde está cada cosa, sin explorar el código |
| `docs/etapas/` | Solo se lee la etapa en curso |
| `docs/PROTOCOLO_INDEX.md` | Comandos de la impresora, sin volver a investigarlos |
| `.claude/settings.json` | Impide leer carpetas pesadas |
| `.claude/commands/etapa.md` | El prompt común, para no repetirlo |
