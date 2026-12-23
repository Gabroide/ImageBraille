# MathCAT 0.7.9-rc.1

Biblioteca de DAISY (Neil Soiffer) que escribe MathML en braille, compilada sin modificar para
Windows de 64 bits. Probada con Python 3.12; usa la interfaz estable de Python (`abi3`).
Origen: etiqueta `rc-0.7.9` de https://github.com/daisy/MathCATForPython (commit
`5847fcf073b24e895d4859d3843e21dcfd51c784`), con las versiones de su `Cargo.lock` y Rust 1.100.1.

- `libmathcat_py.pyd`: la biblioteca.
- `Rules/`: sus reglas, ya descomprimidas. Si se dejan los `.zip`, MathCAT los descomprime en esta
  carpeta al usarlos, y eso exige permiso de escritura donde esté instalado el programa.
- `LICENSE`: licencia MIT.
- `src/`: código fuente, solo para compilar; no se guarda en el repositorio.

## Recompilar
Hacen falta Rust (rustup) y el compilador de C++ de Visual Studio. Desde la raíz del proyecto, en
PowerShell, cambiando la etiqueta por la de la versión nueva:

```powershell
git clone --depth 1 --branch rc-0.7.9 https://github.com/daisy/MathCATForPython vendor/mathcat/src
$env:PYO3_PYTHON = "$PWD\.venv\Scripts\python.exe"
Push-Location vendor/mathcat/src
cargo build --release --locked
Pop-Location
```

Después:
1. Copiar `src/target/release/libmathcat_py.dll` aquí como `libmathcat_py.pyd`.
2. Sustituir `Rules/` por `src/addon/globalPlugins/MathCAT/Rules/`, descomprimir cada `.zip` en su
   propia carpeta y borrarlo.
3. Pasar `tests/test_matematicas.py`. Si la referencia cambia y el cambio es correcto, borrar
   `tests/datos/cmu_referencia.json` y repetir los tests para que se guarde la nueva.
4. Actualizar este archivo.
