# arbol-ecuaciones v1.0.0

Simulación y renderizado vertical (`1080×1920`, `30 fps`, `45,0 s`) para Reox Lab de un árbol de Navidad construido íntegramente con **56 ecuaciones matemáticas verdaderas**, verificadas una a una mediante cálculo simbólico y numérico antes de encenderse como luces sobre la silueta del árbol.

## Método y arquitectura

1. **Catálogo y doble verificación ([src/ecuaciones.py](src/ecuaciones.py))**:
   - **56 ecuaciones únicas** organizadas en 11 filas de copa (`50` ecuaciones en 3 niveles crecientes, coronadas por la estrella con `e^{iπ} + 1 = 0` en dorado) y 2 filas de tronco (`6` ecuaciones, cerrando con `45² + 1 = 2026`).
   - Cada ecuación pasa dos comprobaciones independientes antes de encenderse:
     - **Simbólica** con `SymPy` (`simplify`, `trigsimp`, `expand`, `Sum.doit()`, `integrate`).
     - **Numérica** en doble precisión (`float64` / complejo IEEE-754, cuadratura de Simpson `O(h⁴)` o sumas parciales vectorizadas con `NumPy` de `N = 1 000 000` términos).
   - Tolerancias declaradas:
     - Identidades exactas (`53` ecuaciones): error relativo `≤ 1,0 × 10⁻⁹`.
     - Series infinitas lentas truncadas (`3` ecuaciones: Basilea, serie armónica alternada y Leibniz-Madhava con `N = 1 000 000` términos): cota de truncamiento `≤ 2,0 × 10⁻⁶`.

2. **Tipografía mixta y renderizado ([src/tipografia.py](src/tipografia.py), [src/renderizador.py](src/renderizador.py))**:
   - Paleta Reox Lab: carbón `#131315`, dorado `#CCA757` y vino `#80001E`.
   - Tipografía principal `Montserrat` (fuente variable local) con respaldo automático por glifo a `DejaVu Sans` para símbolos matemáticos (`φ`, `Σ`, etc.) y `DejaVu Sans Mono` para el fragmento de código.
   - Canalización directa de `1350` fotogramas RGB hacia `FFmpeg` junto al tema musical CC0 variante épica (`~/musica-reoxlab/reoxlab-tema-epica-45s-norm.wav`, estéreo `48 kHz`) sin alterar el audio original.
   - Narrativa en esqueleto maestro: gancho `0–3 s` con promesa inicial (`56 ecuaciones, todas verdaderas`), desarrollo `3–24 s` con fragmento real de verificación (`20–24 s`), bucle abierto al entrar al cierre del árbol (`24 s`, `Falta una especial: la del tronco`), veredicto (`36–42 s`) que cumple la promesa con `56/56 verificadas` y error máximo en planos separados, y tarjeta `@reoxlab` solo en `42–45 s`.

## Cifras medidas

Resultados registrados en [datos/mediciones.json](datos/mediciones.json):

| Métrica | Valor medido | Cota declarada |
| --- | --- | --- |
| Ecuaciones totales en el árbol | `56` (`50` copa + `6` tronco) | `36–56` |
| Ecuaciones verificadas (simbólica + numérica) | `56 / 56` (`100 %`) | `100 %` |
| Error relativo máximo en identidades exactas | `2,172 × 10⁻¹³` | `1,0 × 10⁻⁹` |
| Error relativo máximo en series truncadas (`N = 10⁶`) | `6,079 × 10⁻⁷` | `2,0 × 10⁻⁶` |
| Error relativo máximo global | `6,079 × 10⁻⁷` | `2,0 × 10⁻⁶` |

## Estructura del proyecto

- [src/ecuaciones.py](src/ecuaciones.py): catálogo de 56 ecuaciones y motor de verificación.
- [src/tipografia.py](src/tipografia.py): motor tipográfico mixto y parser de notación `^{...}` / `_{...}`.
- [src/renderizador.py](src/renderizador.py): disposición del árbol y generador de vídeo + portada.
- [src/main.py](src/main.py): interfaz CLI (`--solo-verificar`, `--muestras`, render completo).
- [tests/test_ecuaciones.py](tests/test_ecuaciones.py): verificación parametrizada de las 56 ecuaciones y `mediciones.json`.
- [tests/test_renderizador.py](tests/test_renderizador.py): invariantes geométricas sin solapes, cronograma y fotogramas de fase.
- [datos/mediciones.json](datos/mediciones.json): resumen y errores individuales medidos.
- `video/arbol-ecuaciones-9x16-v100.mp4` y `video/arbol-ecuaciones-portada.png`: salidas generadas (fuera de Git).

## Cómo reproducir

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# 1. Ejecutar las 62 pruebas (incluye las 56 ecuaciones una a una)
.venv/bin/pytest -v

# 2. Verificar ecuaciones y regenerar datos/mediciones.json
.venv/bin/python -m src.main --solo-verificar

# 3. Renderizar vídeo 45,0 s (1080×1920, 30 fps) y portada (t = 30,0 s)
.venv/bin/python -m src.main
```
