# INFORME — arbol-ecuaciones v1.0.0

## Resumen ejecutivo

Se ha actualizado **arbol-ecuaciones v1.0.0** para Reox Lab manteniendo íntegramente [TAREA.md](TAREA.md) y [SPEC.md](SPEC.md): un árbol de Navidad en formato vertical (`1080×1920`, `30 fps`, `45,0 s` exactos) formado por **56 ecuaciones matemáticas verdaderas** verificadas simbólica y numéricamente antes de encenderse, sobre paleta oficial carbón `#131315`, dorado `#CCA757` y vino `#80001E`, incorporando los tres ajustes solicitados:

1. **Estrella con identidad de Euler:** la fila `0` (`e^{iπ} + 1 = 0`) forma una sola insignia dorada unida a la estrella de la cima, legible desde el inicio y encendida en dorado brillante (`#CCA757` / `#F4D88E`).
2. **Tronco con el año 2026:** la ecuación `56` del tronco (fila `12`) es `45² + 1 = 2026`, verificada simbólica (`SymPy`) y numéricamente (`float64`, error `0.0`) con su prueba parametrizada individual, manteniendo el total en `56 / 56`.
3. **Esqueleto maestro mejorado:** gancho `0–3 s` con promesa de la cifra final (`56 ecuaciones, todas verdaderas · ¿Pasarán todas la prueba?`) mientras el árbol comienza a encenderse; bucle abierto al entrar a la fase de completar el árbol (`24 s`, `Falta una especial: la del tronco`); y veredicto (`36–42 s`) que cumple la promesa con `56/56 verificadas` (`36–39 s`) y error máximo `6.08 × 10^{-7}` (`39–42 s`), respetando una cifra por plano.

---

## Verificación matemática y pruebas

- **Comando ejecutado:** `.venv/bin/pytest -v`
- **Resultado:** **`62 passed`** (0 fallos, 0 saltos).
  - [tests/test_ecuaciones.py](tests/test_ecuaciones.py): `58` pruebas (`56` ecuaciones verificadas individualmente, incluida `45² + 1 = 2026` en el tronco y `e^{iπ} + 1 = 0` en la fila `0`, más invariantes del catálogo y consistencia de [datos/mediciones.json](datos/mediciones.json)).
  - [tests/test_renderizador.py](tests/test_renderizador.py): `4` pruebas (disposición sin solapes y tamaño `≥ 18 px`, cronograma y fases, analizador `^{...}/_{...}`, y renderizado de fotogramas clave incluyendo `t = 1,5 s` y `t = 25,5 s`).
- **Cifras medidas reales ([datos/mediciones.json](datos/mediciones.json)):**
  - Ecuaciones verificadas: **`56 / 56`** (`50` en `11` filas de copa + `6` en `2` filas de tronco).
  - Error relativo máximo en identidades exactas (`53` ecuaciones, tolerancia `1e-9`): **`2.172e-13`**.
  - Error relativo máximo en series infinitas truncadas (`3` ecuaciones con `N = 1 000 000` términos, cota declarada `2e-6`): **`6.079e-07`**.
  - Error relativo máximo global: **`6.079e-07`** (mostrado en pantalla en el veredicto como `6.08 × 10^{-7}`).

---

## Verificación tipográfica y visual

- **Tipografía declarada:** `Montserrat` (`/home/rixuko/.fonts/Montserrat-Variable.ttf`, disponible en el sistema usando pesos `Medium`, `SemiBold`, `Bold`, `ExtraBold`).
  - Para los `6` glifos matemáticos ausentes en la tabla `cmap` de Montserrat (`φ`, `θ`, `Σ`, `⁺`, `⁻`, `∈`), [src/tipografia.py](src/tipografia.py) aplica respaldo automático por carácter hacia `DejaVu Sans` (`DejaVuSans.ttf` / `DejaVuSans-Bold.ttf`).
  - Bloque de código (`20–24 s`) renderizado con `DejaVu Sans Mono Bold` (`34 px`, `5` líneas).
- **Inspección visual de fotogramas y portada:**
  - Se inspeccionaron fotogramas de las fases clave (`t = 1,5 s`, `25,5 s`, `30,0 s`, `37,5 s`, `40,5 s`, `43,5 s`) y la portada final [video/arbol-ecuaciones-portada.png](video/arbol-ecuaciones-portada.png).
  - Confirmado: `e^{iπ} + 1 = 0` integrada y destacada en dorado junto a la estrella de la cima; `45² + 1 = 2026` visible y legible en el tronco; promesa en `0–3 s`, bucle abierto en `24 s` y cumplimiento en veredicto `36–42 s` con una cifra por plano; todas las ecuaciones sin solapes ni cuadros faltantes; cabecera con [assets/logo-v2.png](assets/logo-v2.png) desde el fotograma `0`; pastilla `Simulado con Python`; tarjeta `@reoxlab` + `Ciencia y tecnología sin humo` exclusivamente en `42–45 s`; y sin leyenda de crédito al autor.

---

## Verificación del vídeo y audio

| Parámetro | Resultado medido (`ffprobe` / `md5sum`) | Requisito |
| --- | --- | --- |
| Archivo MP4 | `video/arbol-ecuaciones-9x16-v100.mp4` (`4 706 194` bytes) | Sí |
| Duración exacta | `45.000000 s` (`1350` fotogramas) | `45,0 s` exactos |
| Resolución y píxeles | `1080×1920`, `yuv420p`, `H.264 High` | `1080×1920` |
| Tasa de cuadros | `30/1` (`30 fps`) | `30 fps` |
| Pista de audio | `AAC LC`, `48000 Hz`, `2` canales (`stereo`), `45.000000 s` | Estéreo `48 kHz` |
| Nivel de audio | `mean_volume: -16.3 dB`, `max_volume: -0.9 dB` (desde `~/musica-reoxlab/reoxlab-tema-epica-45s-norm.wav`, sin modificar el WAV) | Tema épico CC0 |
| MD5 del vídeo MP4 | `153c1108ddcacb67f979314dbe485fbd` | Registrado |
| Portada (`t = 30,0 s`) | `video/arbol-ecuaciones-portada.png` (`436 181` bytes, MD5 `4265fda89b019f13e74c689ff4d1ab91`) | Fotograma `t = 30 s` |

---

## Estado de Git y remotos (rama `dev`)

- **Rama local:** `dev` (nunca se creó ni se hizo push a `main`).
- **GitHub (`github` -> `git@github.com:reoxlab/arbol-ecuaciones.git`):** `push` a `dev` **exitoso** (`dev -> dev`).
- **Gitea (`origin` -> `ssh://git@192.168.1.113:2222/fpena/arbol-ecuaciones.git`):** el repositorio sigue sin existir en el servidor Gitea; documentado sin forzar ni intentar creación automática, conforme a la instrucción.
- **Exclusiones en `.gitignore`:** `.venv/`, `graphify-out/`, `video/*.mp4`, `video/*.png`, `video/frames/`, `*.log`, `prompt*.txt` y cachés de Python.
