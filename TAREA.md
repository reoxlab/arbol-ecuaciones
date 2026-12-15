# TAREA — arbol-ecuaciones v1.0.0 (vídeo corto Reox Lab)

Lee SPEC.md completo en esta carpeta y construye el vídeo. Publicación:
domingo 20 de diciembre de 2026, 12:00 CST, extra aprobado por Francisco.
Sin leyenda de crédito al autor en vídeo ni textos.

## Qué construir

Árbol de Navidad dibujado solo con ecuaciones verdaderas, cada una
verificada por código antes de aparecer. Python en Magi, render con
Pillow + FFmpeg (patrón de ~/tres-cuerpos: venv propio, src/, tests/,
video/, datos/mediciones.json, README.md, INFORME.md).

- Lista propia de ecuaciones verdaderas y bonitas: objetivo 56 como el
  concepto original; si 56 no se lee bien en 1080×1920, usa las que se
  lean (mínimo 36) y declara el número real medido en pantalla.
  Ejemplos: identidad de Euler, razón áurea φ²=φ+1, Pitágoras, series
  que suman π o e, 1+2+…+n, factoriales, logaritmos, trigonométricas.
- Cada ecuación lleva verificación numérica o simbólica en el código y
  un test que la comprueba (tolerancia declarada, p. ej. 1e-9 relativo;
  series truncadas con cota de error declarada).
- Cifras medidas en datos/mediciones.json y en pantalla: número de
  ecuaciones verificadas y error máximo de las verificaciones.
- Disposición en forma de árbol (filas crecientes) sobre carbón
  #131315, dorado #CCA757 y vino #80001E, estrella arriba, tronco.
  Las ecuaciones se encienden como luces fila a fila.
- Tipografía Montserrat si está disponible en el sistema; si no, la
  sans más parecida y decláralo en INFORME.md. Símbolos matemáticos
  (π, φ, √, Σ, ∞, ², ³, ⁿ) deben verse bien: verifica en fotogramas.

## Formato (esqueleto maestro)

- 45,0 s exactos, 1080×1920, 30 fps, español, unidades sin imperiales.
- Logo v2 (assets/logo-v2.png) en cabecera desde el fotograma 0.
- Pastilla «Simulado con Python» bajo la cabecera.
- Audio: tema musical propio CC0, variante ÉPICA (hash del slug
  módulo 3 = 0): ~/musica-reoxlab/reoxlab-tema-epica-45s-norm.wav,
  sin modificar, estéreo 48 kHz.
- Fases: 0–3 s gancho (árbol encendiéndose + pregunta breve, cero
  código); 3–10 s primeras filas y qué significa verificada; 10–20 s
  el árbol crece; 20–24 s fragmento de código fijo de 1–6 líneas (la
  verificación de una ecuación, letra grande, sobre la simulación);
  24–36 s se completa el árbol y se enciende entero; 36–42 s veredicto
  con el conteo medido y el error máximo; 42–45 s tarjeta final de
  suscripción («Ciencia y tecnología sin humo» + @reoxlab), solo ahí.
- Una cifra por plano. Contadores en español (p. ej. «ecuaciones
  verificadas: 37/56»).
- Toda función comentada en español: qué hace, parámetros, qué
  devuelve y lo no obvio. Sin excepciones, incluidos tests auxiliares.

## Entrega

- video/arbol-ecuaciones-9x16-v100.mp4 y video/arbol-ecuaciones-portada.png
  (fotograma t=30 s).
- Tests en verde con .venv/bin/pytest -v (cada ecuación comprobada).
- README.md con método, cifras medidas y cómo reproducir; INFORME.md
  con verificación (duración, resolución, fps, audio, MD5 del vídeo).
- git init si hace falta, rama dev, commit. Remotos: origin
  ssh://git@192.168.1.113:2222/fpena/arbol-ecuaciones.git y github
  git@github.com:reoxlab/arbol-ecuaciones.git. Push solo a dev en ambos;
  si el repo de Gitea no existe y el push falla, déjalo documentado en
  INFORME.md sin forzar. Nunca push a main.
- graphify-out/ en .gitignore; .venv y artefactos fuera del repo.

No programes nada en redes sociales. No toques otros proyectos.
