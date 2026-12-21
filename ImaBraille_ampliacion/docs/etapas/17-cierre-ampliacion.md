# Etapa 17: cierre de la ampliación

Lee: `docs/MAPA.md`, `docs/ESTADO.md`. Abre otros archivos solo si un fallo lo exige.

Haz:
- Resolver los pendientes de las etapas 11 a 16.
- Ampliar `MANUAL.md`: menú Accesibilidad, menú Texto, carga de documentos, formatos de exportación, tablas braille y la limitación de texto e imagen en la misma página.
- PyInstaller: incluir `vendor/liblouis` (DLL y tablas) y el aviso de licencia LGPL. Comprobar que el ejecutable traduce un texto sin el entorno de desarrollo.
- Batería completa de tests.

Terminada cuando: el ejecutable convierte un DOCX con una imagen y genera un `.ibe` válido.
