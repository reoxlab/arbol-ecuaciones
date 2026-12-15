"""Motor de renderizado Pillow + FFmpeg para el vídeo 9:16 de arbol-ecuaciones."""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from src.ecuaciones import Ecuacion, construir_catalogo, verificar_catalogo
from src.tipografia import (
    cargar_fuente_mono,
    dibujar_ecuacion_centrada,
    dibujar_texto_plano,
    medir_ecuacion,
)


ANCHO = 1080
ALTO = 1920
FPS = 30
DURACION_SEGUNDOS = 45.0
TOTAL_FOTOGRAMAS = int(round(DURACION_SEGUNDOS * FPS))  # 1350 fotogramas exactos.

# Paleta oficial de marca Reox Lab (carbón, dorado y vino).
COLOR_CARBON = (19, 19, 21)         # #131315
COLOR_CARBON_OSCURO = (11, 11, 13)  # #0B0B0D
COLOR_DORADO = (204, 167, 87)       # #CCA757
COLOR_DORADO_BRILLO = (244, 216, 142)
COLOR_VINO = (128, 0, 30)           # #80001E
COLOR_VINO_BRILLO = (196, 38, 76)
COLOR_MARFIL = (245, 239, 230)
COLOR_APAGADO_TEXTO = (82, 76, 88)
COLOR_APAGADO_FONDO = (26, 25, 30)
COLOR_APAGADO_BORDE = (48, 44, 54)

RUTA_AUDIO_DEFECTO = Path.home() / "musica-reoxlab" / "reoxlab-tema-epica-45s-norm.wav"
RUTA_LOGO_DEFECTO = Path("assets/logo-v2.png")


@dataclass(frozen=True)
class NodoArbol:
    """Posición y estilo calculados para una ecuación dentro de la silueta del árbol.

    Atributos:
        ecuacion: Ecuación del catálogo asociada al nodo.
        cx: Centro horizontal en píxeles.
        cy: Centro vertical en píxeles.
        ancho: Ancho de la cápsula en píxeles.
        alto: Alto de la cápsula en píxeles.
        tamano_fuente: Tamaño base de la tipografía en píxeles.
        tiempo_encendido: Instante en segundos en que el nodo se verifica y enciende.
        estilo_luz: Variante visual ('dorado', 'vino' o 'tronco').
    """

    ecuacion: Ecuacion
    cx: float
    cy: float
    ancho: float
    alto: float
    tamano_fuente: int
    tiempo_encendido: float
    estilo_luz: str


def _suavizar(t: float) -> float:
    """Aplica una curva cúbica suave (smoothstep) acotada a [0, 1].

    Parámetros:
        t: Progreso lineal de entrada.

    Devuelve:
        Valor suavizado en el intervalo [0.0, 1.0].
    """
    x = max(0.0, min(1.0, t))
    return x * x * (3.0 - 2.0 * x)


def _mezclar_color(
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
    factor: float,
) -> tuple[int, int, int]:
    """Interpola linealmente dos colores RGB.

    Parámetros:
        c1: Color inicial (factor = 0).
        c2: Color final (factor = 1).
        factor: Peso de mezcla en [0, 1].

    Devuelve:
        Tupla RGB entera interpolada.
    """
    f = max(0.0, min(1.0, factor))
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * f)),
        int(round(c1[1] + (c2[1] - c1[1]) * f)),
        int(round(c1[2] + (c2[2] - c1[2]) * f)),
    )


def _tiempos_encendido_catalogo() -> dict[int, float]:
    """Asigna el instante exacto de encendido (en segundos) para cada ecuación 1..56.

    Distribuye los encendidos según la narrativa del vídeo:
    - 0–3 s (gancho): ecuaciones 1..3
    - 3–10 s (primeras filas): ecuaciones 4..13
    - 10–20 s (crecimiento): ecuaciones 14..35
    - 20–24 s (código fijo): pausa de encendidos
    - 24–29.2 s (cierre del árbol y tronco): ecuaciones 36..56

    Parámetros:
        Ninguno.

    Devuelve:
        Diccionario {id_ecuacion: tiempo_en_segundos}.
    """
    tiempos: dict[int, float] = {}
    for idx, eq_id in enumerate(range(1, 4)):
        tiempos[eq_id] = 0.55 + idx * 0.78
    for idx, eq_id in enumerate(range(4, 14)):
        tiempos[eq_id] = 3.25 + idx * 0.66
    for idx, eq_id in enumerate(range(14, 36)):
        tiempos[eq_id] = 10.25 + idx * 0.43
    for idx, eq_id in enumerate(range(36, 57)):
        tiempos[eq_id] = 24.20 + idx * 0.235
    return tiempos


def calcular_disposicion_arbol(catalogo: list[Ecuacion] | None = None) -> list[NodoArbol]:
    """Calcula coordenadas, tamaños y tiempos de encendido de los 56 nodos del árbol.

    Ajusta dinámicamente el tamaño tipográfico de cada fila para garantizar que
    todas las ecuaciones quepan dentro de los márgenes seguros [46, 1034] px sin
    solaparse y manteniendo alta legibilidad en formato vertical 1080×1920.

    Parámetros:
        catalogo: Lista opcional de ecuaciones; si es None, usa construir_catalogo().

    Devuelve:
        Lista ordenada de 56 objetos NodoArbol.
    """
    if catalogo is None:
        catalogo = construir_catalogo()
    tiempos = _tiempos_encendido_catalogo()

    filas: dict[int, list[Ecuacion]] = {}
    for eq in catalogo:
        filas.setdefault(eq.fila, []).append(eq)

    tamanos_base_fila = {
        0: 36,
        1: 30,
        2: 28,
        3: 27,
        4: 25,
        5: 23,
        6: 22,
        7: 22,
        8: 21,
        9: 21,
        10: 20,
        11: 23,
        12: 22,
    }

    nodos: list[NodoArbol] = []
    for fila_idx in sorted(filas.keys()):
        eqs_fila = filas[fila_idx]
        es_tronco = eqs_fila[0].parte == "tronco"
        if es_tronco:
            cy = 1650.0 + (fila_idx - 11) * 95.0
        elif fila_idx == 0:
            # La fila 0 forma una sola insignia dorada junto a la estrella de la cima.
            cy = 496.0
        else:
            cy = 510.0 + fila_idx * 102.0
        ancho_max_fila = 576.0 if es_tronco else 976.0
        gap = 14.0 if len(eqs_fila) <= 5 else 10.0
        tam = tamanos_base_fila.get(fila_idx, 21)

        # Reduce el tamaño de fuente solo lo necesario si una fila supera el ancho útil.
        while tam > 16:
            anchos_eq = [medir_ecuacion(eq.texto, tam, "SemiBold")[0] for eq in eqs_fila]
            pad_x = max(14.0, tam * 0.72)
            anchos_pill = [w + 2.0 * pad_x for w in anchos_eq]
            ancho_total = sum(anchos_pill) + gap * (len(eqs_fila) - 1)
            if ancho_total <= ancho_max_fila:
                break
            tam -= 1

        anchos_eq = [medir_ecuacion(eq.texto, tam, "SemiBold")[0] for eq in eqs_fila]
        pad_x = max(14.0, tam * 0.72)
        anchos_pill = [w + 2.0 * pad_x for w in anchos_eq]
        ancho_total = sum(anchos_pill) + gap * (len(eqs_fila) - 1)
        alto_pill = max(52.0, tam * 2.25)

        cursor_x = ANCHO / 2.0 - ancho_total / 2.0
        for pos_en_fila, (eq, w_pill) in enumerate(zip(eqs_fila, anchos_pill)):
            cx = cursor_x + w_pill / 2.0
            if es_tronco:
                estilo = "tronco"
            elif eq.id == 1:
                estilo = "dorado"
            elif (fila_idx + pos_en_fila) % 2 == 0:
                estilo = "dorado"
            else:
                estilo = "vino"

            nodos.append(
                NodoArbol(
                    ecuacion=eq,
                    cx=cx,
                    cy=cy,
                    ancho=w_pill,
                    alto=alto_pill,
                    tamano_fuente=tam,
                    tiempo_encendido=tiempos[eq.id],
                    estilo_luz=estilo,
                )
            )
            cursor_x += w_pill + gap

    return nodos


def formatear_error_cientifico(error: float) -> str:
    """Formatea un error numérico pequeño con mantisa y exponente ^{...} uniforme.

    Usa notación ligera ^{...} para que signo y exponente compartan la misma
    escala y línea base al dibujarse con dibujar_ecuacion_centrada.

    Parámetros:
        error: Valor flotante positivo del error relativo.

    Devuelve:
        Cadena legible en notación científica, por ejemplo '6.08 × 10^{-7}'.
    """
    if error <= 0.0:
        return "0.00"
    exp = int(math.floor(math.log10(error)))
    mantisa = error / (10.0**exp)
    return f"{mantisa:.2f} × 10^{{{exp}}}"


def _preparar_logo_circular(ruta_logo: Path, tamano: int) -> Image.Image:
    """Carga el logo Reox Lab y lo recorta en un medallón circular con borde dorado.

    Parámetros:
        ruta_logo: Ruta al archivo PNG del logotipo.
        tamano: Diámetro final en píxeles del medallón RGBA.

    Devuelve:
        Imagen PIL en modo RGBA lista para pegar con transparencia.
    """
    logo = Image.open(ruta_logo).convert("RGBA").resize((tamano, tamano), Image.Resampling.LANCZOS)
    mascara = Image.new("L", (tamano, tamano), 0)
    draw_m = ImageDraw.Draw(mascara)
    draw_m.ellipse((2, 2, tamano - 3, tamano - 3), fill=255)
    salida = Image.new("RGBA", (tamano, tamano), (0, 0, 0, 0))
    salida.paste(logo, (0, 0), mascara)
    draw_s = ImageDraw.Draw(salida)
    draw_s.ellipse((1, 1, tamano - 2, tamano - 2), outline=(*COLOR_DORADO, 235), width=3)
    return salida


def _construir_fondo_base() -> Image.Image:
    """Genera la capa estática de fondo (carbón, aura vino, silueta de pino y retícula).

    Precalcula gradientes radiales con NumPy para mantener el render de 1350
    fotogramas ágil y sin ruido visual.

    Parámetros:
        Ninguno.

    Devuelve:
        Imagen PIL en modo RGBA de dimensiones 1080×1920.
    """
    yy, xx = np.mgrid[0:ALTO, 0:ANCHO].astype(np.float32)

    # Viñeta sutil desde carbón #131315 hacia bordes más profundos.
    dx_v = (xx - ANCHO * 0.5) / (ANCHO * 0.65)
    dy_v = (yy - ALTO * 0.52) / (ALTO * 0.65)
    dist_v = np.clip(np.sqrt(dx_v**2 + dy_v**2), 0.0, 1.35)
    mezcla_borde = np.clip((dist_v - 0.35) / 1.0, 0.0, 1.0)

    # Aura vino #80001E centrada suavemente detrás de la copa del árbol.
    dx_w = (xx - ANCHO * 0.5) / 520.0
    dy_w = (yy - 1030.0) / 620.0
    aura_vino = np.exp(-(dx_w**2 + dy_w**2) * 1.35) * 0.24

    # Aura dorada tenue alrededor de la estrella superior.
    dx_g = (xx - ANCHO * 0.5) / 280.0
    dy_g = (yy - 430.0) / 240.0
    aura_oro = np.exp(-(dx_g**2 + dy_g**2) * 1.9) * 0.10

    r = COLOR_CARBON[0] * (1.0 - mezcla_borde) + COLOR_CARBON_OSCURO[0] * mezcla_borde
    g = COLOR_CARBON[1] * (1.0 - mezcla_borde) + COLOR_CARBON_OSCURO[1] * mezcla_borde
    b = COLOR_CARBON[2] * (1.0 - mezcla_borde) + COLOR_CARBON_OSCURO[2] * mezcla_borde

    r = np.clip(r + aura_vino * COLOR_VINO[0] + aura_oro * COLOR_DORADO[0], 0, 255)
    g = np.clip(g + aura_vino * COLOR_VINO[1] + aura_oro * COLOR_DORADO[1], 0, 255)
    b = np.clip(b + aura_vino * COLOR_VINO[2] + aura_oro * COLOR_DORADO[2], 0, 255)

    rgb = np.stack([r, g, b], axis=-1).astype(np.uint8)
    base = Image.fromarray(rgb, mode="RGB").convert("RGBA")
    capa = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    draw = ImageDraw.Draw(capa)

    # Puntos discretos de fondo (estrellas tenues deterministas).
    rng = np.random.default_rng(20261220)
    for _ in range(70):
        px = int(rng.integers(30, ANCHO - 30))
        py = int(rng.integers(200, ALTO - 60))
        radio = int(rng.choice([1, 1, 2]))
        alfa = int(rng.integers(22, 65))
        draw.ellipse((px - radio, py - radio, px + radio, py + radio), fill=(*COLOR_DORADO, alfa))

    # Silueta geométrica en tres niveles del árbol de Navidad y tronco.
    niveles_pino = [
        [(540, 445), (345, 760), (735, 760)],
        [(540, 650), (195, 1170), (885, 1170)],
        [(540, 990), (42, 1595), (1038, 1595)],
    ]
    for poligono in niveles_pino:
        draw.polygon(poligono, fill=(28, 22, 26, 95), outline=(*COLOR_DORADO, 45))

    # Base del tronco detrás de las filas 11 y 12.
    draw.rounded_rectangle(
        (240, 1590, 840, 1805),
        radius=26,
        fill=(44, 14, 23, 120),
        outline=(*COLOR_VINO_BRILLO, 70),
        width=2,
    )

    return Image.alpha_composite(base, capa)


def _dibujar_estrella(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radio_ext: float,
    radio_int: float,
    relleno: tuple[int, int, int, int],
    borde: tuple[int, int, int, int],
) -> None:
    """Dibuja una estrella de 5 puntas centrada en (cx, cy).

    Parámetros:
        draw: Lienzo ImageDraw RGBA.
        cx: Coordenada horizontal del centro.
        cy: Coordenada vertical del centro.
        radio_ext: Radio de las puntas exteriores en píxeles.
        radio_int: Radio de los vértices interiores en píxeles.
        relleno: Color RGBA de relleno.
        borde: Color RGBA del contorno.

    Devuelve:
        None.
    """
    puntos: list[tuple[float, float]] = []
    for k in range(10):
        angulo = -math.pi / 2.0 + k * (math.pi / 5.0)
        r = radio_ext if k % 2 == 0 else radio_int
        puntos.append((cx + r * math.cos(angulo), cy + r * math.sin(angulo)))
    draw.polygon(puntos, fill=relleno, outline=borde, width=2)


def _dibujar_cabecera_persistente(
    canvas: Image.Image,
    logo_circular: Image.Image,
) -> None:
    """Dibuja la cabecera de marca Reox Lab y la pastilla «Simulado con Python».

    Presente desde el fotograma 0 hasta el final del vídeo sin créditos de autor.

    Parámetros:
        canvas: Imagen RGBA destino sobre la que se compone la cabecera.
        logo_circular: Medallón RGBA precalculado de assets/logo-v2.png.

    Devuelve:
        None.
    """
    draw = ImageDraw.Draw(canvas)
    # Medallón con el logo v2 arriba a la izquierda.
    canvas.paste(logo_circular, (52, 46), logo_circular)

    dibujar_texto_plano(
        draw,
        (152, 74),
        "REOX LAB",
        30,
        COLOR_MARFIL,
        peso="ExtraBold",
        anchor="lm",
    )
    dibujar_texto_plano(
        draw,
        (152, 108),
        "LABORATORIO DE SIMULACIÓN",
        16,
        COLOR_DORADO,
        peso="SemiBold",
        anchor="lm",
    )

    # Pastilla «Simulado con Python» justo bajo la cabecera.
    px1, py1, px2, py2 = 52, 146, 368, 192
    draw.rounded_rectangle(
        (px1, py1, px2, py2),
        radius=23,
        fill=(28, 25, 31, 235),
        outline=(*COLOR_DORADO, 195),
        width=2,
    )
    draw.ellipse((px1 + 16, py1 + 16, px1 + 30, py1 + 30), fill=(*COLOR_DORADO_BRILLO, 255))
    dibujar_texto_plano(
        draw,
        (px1 + 42, (py1 + py2) / 2.0),
        "Simulado con Python",
        21,
        COLOR_MARFIL,
        peso="SemiBold",
        anchor="lm",
    )


def _dibujar_banner_fase(
    canvas: Image.Image,
    t: float,
    encendidas: int,
    total: int,
    error_max_texto: str,
) -> None:
    """Dibuja el texto contextual y el indicador único correspondiente a cada fase.

    Respeta la regla de «una cifra por plano» evitando mostrar métricas múltiples
    simultáneamente y reservando la tarjeta de suscripción exclusivamente para 42–45 s.

    Parámetros:
        canvas: Lienzo RGBA del fotograma.
        t: Instante actual en segundos [0.0, 45.0).
        encendidas: Número de ecuaciones ya encendidas en el instante t.
        total: Número total de ecuaciones del árbol (56).
        error_max_texto: Cadena formateada del error máximo medido.

    Devuelve:
        None.
    """
    draw = ImageDraw.Draw(canvas)

    if t < 3.0:
        # 0–3 s: Gancho breve con promesa de la cifra final mientras el árbol empieza a encenderse.
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 248),
            "56 ecuaciones, todas verdaderas",
            38,
            COLOR_DORADO_BRILLO,
            peso="ExtraBold",
            anchor="mm",
        )
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 302),
            "¿Pasarán todas la prueba?",
            34,
            COLOR_MARFIL,
            peso="Bold",
            anchor="mm",
        )
    elif t < 10.0:
        # 3–10 s: Primeras filas y explicación de qué significa «verificada».
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 238),
            "Cada ecuación se verifica con código",
            31,
            COLOR_MARFIL,
            peso="Bold",
            anchor="mm",
        )
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 282),
            "antes de encenderse como luz",
            27,
            (205, 198, 210),
            peso="Medium",
            anchor="mm",
        )
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 336),
            f"Ecuaciones verificadas: {encendidas}/{total}",
            34,
            COLOR_DORADO_BRILLO,
            peso="ExtraBold",
            anchor="mm",
        )
    elif t < 20.0:
        # 10–20 s: El árbol crece fila a fila.
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 248),
            "El árbol crece fila a fila",
            35,
            COLOR_MARFIL,
            peso="Bold",
            anchor="mm",
        )
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 308),
            f"Ecuaciones verificadas: {encendidas}/{total}",
            38,
            COLOR_DORADO_BRILLO,
            peso="ExtraBold",
            anchor="mm",
        )
    elif t < 24.0:
        # 20–24 s: Encabezado discreto mientras el código protagoniza el centro.
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 268),
            "Comprobación real en ejecución",
            33,
            COLOR_DORADO_BRILLO,
            peso="Bold",
            anchor="mm",
        )
    elif t < 36.0:
        # 24–36 s: Bucle abierto al entrar al cierre del tronco y estado completo al encenderse todo.
        titulo = (
            "Árbol completo · todas comprobadas"
            if encendidas == total
            else "Falta una especial: la del tronco"
        )
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 248),
            titulo,
            34,
            COLOR_MARFIL,
            peso="Bold",
            anchor="mm",
        )
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 308),
            f"Ecuaciones verificadas: {encendidas}/{total}",
            38,
            COLOR_DORADO_BRILLO,
            peso="ExtraBold",
            anchor="mm",
        )
    elif t < 39.0:
        # 36–39 s: Veredicto que cumple la promesa inicial (conteo medido único en plano).
        draw.rounded_rectangle(
            (110, 214, ANCHO - 110, 366),
            radius=24,
            fill=(30, 14, 21, 225),
            outline=(*COLOR_DORADO, 220),
            width=3,
        )
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 248),
            "VEREDICTO · TODAS VERDADERAS",
            22,
            COLOR_DORADO,
            peso="Bold",
            anchor="mm",
        )
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 306),
            f"{encendidas}/{total} verificadas",
            52,
            COLOR_DORADO_BRILLO,
            peso="ExtraBold",
            anchor="mm",
        )
    elif t < 42.0:
        # 39–42 s: Veredicto (segunda cifra en plano separado: error máximo).
        draw.rounded_rectangle(
            (110, 214, ANCHO - 110, 366),
            radius=24,
            fill=(30, 14, 21, 225),
            outline=(*COLOR_DORADO, 220),
            width=3,
        )
        dibujar_texto_plano(
            draw,
            (ANCHO / 2.0, 248),
            "ERROR RELATIVO MÁXIMO",
            22,
            COLOR_DORADO,
            peso="Bold",
            anchor="mm",
        )
        dibujar_ecuacion_centrada(
            draw,
            ANCHO / 2.0,
            308.0,
            error_max_texto,
            52,
            COLOR_DORADO_BRILLO,
            peso="ExtraBold",
        )


def _dibujar_bloque_codigo(canvas: Image.Image, t: float) -> None:
    """Superpone el fragmento de código Python fijo (5 líneas) entre 20 y 24 s.

    Muestra la verificación simbólica y numérica de la identidad de Euler con
    tipografía monoespaciada grande sobre un velo semitransparente que conserva
    visible el árbol encendido detrás.

    Parámetros:
        canvas: Lienzo RGBA del fotograma.
        t: Instante actual en segundos dentro de [20.0, 24.0).

    Devuelve:
        None.
    """
    fade_in = _suavizar((t - 20.0) / 0.35)
    fade_out = _suavizar((24.0 - t) / 0.35)
    alfa_panel = min(fade_in, fade_out)

    velo = Image.new("RGBA", (ANCHO, ALTO), (12, 12, 14, int(195 * alfa_panel)))
    canvas.alpha_composite(velo)

    panel = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    draw = ImageDraw.Draw(panel)

    x1, y1, x2, y2 = 54, 650, ANCHO - 54, 1140
    a_caja = int(242 * alfa_panel)
    draw.rounded_rectangle(
        (x1, y1, x2, y2),
        radius=28,
        fill=(22, 20, 26, a_caja),
        outline=(*COLOR_DORADO, int(230 * alfa_panel)),
        width=3,
    )
    # Barra superior tipo editor.
    draw.rounded_rectangle(
        (x1, y1, x2, y1 + 64),
        radius=28,
        fill=(48, 13, 24, a_caja),
    )
    draw.rectangle((x1, y1 + 36, x2, y1 + 64), fill=(48, 13, 24, a_caja))
    draw.ellipse((x1 + 26, y1 + 22, x1 + 44, y1 + 40), fill=(*COLOR_VINO_BRILLO, a_caja))
    draw.ellipse((x1 + 54, y1 + 22, x1 + 72, y1 + 40), fill=(*COLOR_DORADO, a_caja))
    dibujar_texto_plano(
        draw,
        (x1 + 96, y1 + 32),
        "verificacion.py · SymPy + NumPy",
        24,
        (*COLOR_MARFIL, a_caja),
        peso="SemiBold",
        anchor="lm",
    )

    lineas_codigo = [
        ("lhs = sp.exp(sp.I * sp.pi) + 1", COLOR_MARFIL),
        ("assert sp.simplify(lhs) == 0", COLOR_DORADO_BRILLO),
        ("err = abs(np.exp(1j * np.pi) + 1)", COLOR_MARFIL),
        ("assert err < 1e-9  # 1.22e-16", (235, 165, 185)),
        ("# e^(i*pi) + 1 = 0 -> VERIFICADA", COLOR_DORADO),
    ]
    fuente_mono = cargar_fuente_mono(34, negrita=True)
    y_linea = y1 + 115
    for texto_linea, color_base in lineas_codigo:
        draw.text(
            (x1 + 40, y_linea),
            texto_linea,
            font=fuente_mono,
            fill=(*color_base, a_caja),
        )
        y_linea += 72

    canvas.alpha_composite(panel)


def _dibujar_tarjeta_final(canvas: Image.Image, t: float) -> None:
    """Dibuja la tarjeta final de suscripción exclusiva para el tramo 42–45 s.

    Parámetros:
        canvas: Lienzo RGBA del fotograma.
        t: Instante actual en segundos dentro de [42.0, 45.0].

    Devuelve:
        None.
    """
    alfa = _suavizar((t - 42.0) / 0.35)
    velo = Image.new("RGBA", (ANCHO, ALTO), (*COLOR_CARBON, int(255 * alfa)))
    canvas.alpha_composite(velo)

    capa = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    draw = ImageDraw.Draw(capa)
    a = int(255 * alfa)

    # Marco elegante carbón-vino-dorado.
    draw.rounded_rectangle(
        (84, 520, ANCHO - 84, 1340),
        radius=36,
        fill=(26, 17, 22, int(235 * alfa)),
        outline=(*COLOR_DORADO, int(220 * alfa)),
        width=3,
    )

    # Estrella dorada simbólica coronando la tarjeta.
    _dibujar_estrella(
        draw,
        ANCHO / 2.0,
        660.0,
        56.0,
        24.0,
        (*COLOR_DORADO_BRILLO, a),
        (*COLOR_MARFIL, a),
    )

    dibujar_texto_plano(
        draw,
        (ANCHO / 2.0, 815),
        "Ciencia y tecnología",
        48,
        (*COLOR_MARFIL, a),
        peso="Bold",
        anchor="mm",
    )
    dibujar_texto_plano(
        draw,
        (ANCHO / 2.0, 882),
        "sin humo",
        48,
        (*COLOR_MARFIL, a),
        peso="Bold",
        anchor="mm",
    )

    # Línea divisoria dorada.
    draw.line((320, 965, ANCHO - 320, 965), fill=(*COLOR_DORADO, int(180 * alfa)), width=3)

    # Arroba @reoxlab en pastilla vino-dorada.
    draw.rounded_rectangle(
        (280, 1035, ANCHO - 280, 1145),
        radius=55,
        fill=(*COLOR_VINO, int(220 * alfa)),
        outline=(*COLOR_DORADO, a),
        width=3,
    )
    dibujar_texto_plano(
        draw,
        (ANCHO / 2.0, 1090),
        "@reoxlab",
        56,
        (*COLOR_DORADO_BRILLO, a),
        peso="ExtraBold",
        anchor="mm",
    )

    dibujar_texto_plano(
        draw,
        (ANCHO / 2.0, 1225),
        "Suscríbete para más simulaciones",
        27,
        (210, 200, 210, a),
        peso="Medium",
        anchor="mm",
    )

    canvas.alpha_composite(capa)


def renderizar_fotograma(
    indice_fotograma: int,
    nodos: list[NodoArbol],
    fondo_base: Image.Image,
    logo_circular: Image.Image,
    error_max_texto: str,
) -> Image.Image:
    """Renderiza un fotograma completo (1080×1920 RGB) para el instante dado.

    Parámetros:
        indice_fotograma: Índice entero del fotograma en [0, 1349].
        nodos: Disposición precalculada de los 56 nodos del árbol.
        fondo_base: Imagen RGBA estática del fondo y silueta del pino.
        logo_circular: Medallón RGBA del logo v2.
        error_max_texto: Error máximo relativo ya formateado para la fase de veredicto.

    Devuelve:
        Imagen PIL en modo RGB lista para codificar o guardar en disco.
    """
    t = indice_fotograma / float(FPS)
    canvas = fondo_base.copy()
    capa_brillos = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    draw_brillos = ImageDraw.Draw(capa_brillos)
    capa_nodos = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    draw_nodos = ImageDraw.Draw(capa_nodos)

    # Guirnaldas horizontales muy sutiles que conectan cada fila del árbol.
    filas_nodos: dict[int, list[NodoArbol]] = {}
    for nodo in nodos:
        filas_nodos.setdefault(nodo.ecuacion.fila, []).append(nodo)
    for fila_idx, grupo in filas_nodos.items():
        if len(grupo) >= 2 and fila_idx <= 10:
            encendidos_fila = sum(1 for nd in grupo if t >= nd.tiempo_encendido)
            alfa_cable = 30 + int(65 * (encendidos_fila / len(grupo)))
            draw_nodos.line(
                (grupo[0].cx, grupo[0].cy, grupo[-1].cx, grupo[-1].cy),
                fill=(*COLOR_DORADO, alfa_cable),
                width=2,
            )

    # Estrella en la cima unida a la identidad de Euler (se ilumina con id=1 y pulsa al completarse los 56 nodos).
    brillo_estrella = 0.28 + 0.50 * _suavizar((t - 0.55) / 0.38) + 0.22 * _suavizar((t - 29.0) / 0.8)
    pulso_estrella = 1.0 + 0.08 * math.sin(2.0 * math.pi * 0.9 * t) if t >= 29.0 else 1.0
    if brillo_estrella > 0.3:
        r_glow = 86.0 * pulso_estrella
        draw_brillos.ellipse(
            (540 - r_glow, 434 - r_glow, 540 + r_glow, 434 + r_glow),
            fill=(*COLOR_DORADO, int(125 * brillo_estrella)),
        )
    color_est_fill = _mezclar_color((88, 72, 42), COLOR_DORADO_BRILLO, brillo_estrella)
    color_est_borde = _mezclar_color((140, 114, 62), COLOR_MARFIL, brillo_estrella)
    # Conector dorado vertical que une la estrella (cy=418) con la placa de Euler (fila 0, cy=496).
    draw_nodos.line((540, 436, 540, 460), fill=(*color_est_fill, 245), width=6)
    _dibujar_estrella(
        draw_nodos,
        540.0,
        418.0,
        44.0 * pulso_estrella,
        19.0 * pulso_estrella,
        (*color_est_fill, 255),
        (*color_est_borde, 255),
    )

    encendidas = 0
    for nodo in nodos:
        dt_on = t - nodo.tiempo_encendido
        progreso = _suavizar(dt_on / 0.38) if dt_on >= 0.0 else 0.0
        if dt_on >= 0.0:
            encendidas += 1

        destello = math.exp(-dt_on * 3.8) if 0.0 <= dt_on < 1.2 else 0.0
        parpadeo = 0.5 + 0.5 * math.sin(2.0 * math.pi * 0.7 * t + nodo.ecuacion.id * 0.65)
        if t >= 29.2:
            # Pulso festivo suave cuando todo el árbol brilla.
            intensidad_pulso = 0.78 + 0.22 * parpadeo
        else:
            intensidad_pulso = 0.90 + 0.10 * parpadeo

        if nodo.ecuacion.id == 1:
            # La identidad de Euler forma parte de la estrella: siempre legible y destacada en dorado.
            fondo_apagado = (44, 35, 18)
            borde_apagado = (132, 106, 50)
            texto_apagado = (194, 164, 96)
            fondo_on = COLOR_DORADO
            borde_on = COLOR_DORADO_BRILLO
            texto_on = COLOR_CARBON_OSCURO
            glow_on = COLOR_DORADO_BRILLO
        elif nodo.estilo_luz == "dorado":
            fondo_apagado = COLOR_APAGADO_FONDO
            borde_apagado = COLOR_APAGADO_BORDE
            texto_apagado = COLOR_APAGADO_TEXTO
            fondo_on = (44, 34, 18)
            borde_on = COLOR_DORADO_BRILLO
            texto_on = COLOR_MARFIL
            glow_on = COLOR_DORADO
        elif nodo.estilo_luz == "vino":
            fondo_apagado = COLOR_APAGADO_FONDO
            borde_apagado = COLOR_APAGADO_BORDE
            texto_apagado = COLOR_APAGADO_TEXTO
            fondo_on = (56, 12, 26)
            borde_on = COLOR_VINO_BRILLO
            texto_on = COLOR_MARFIL
            glow_on = COLOR_VINO_BRILLO
        else:
            fondo_apagado = COLOR_APAGADO_FONDO
            borde_apagado = COLOR_APAGADO_BORDE
            texto_apagado = COLOR_APAGADO_TEXTO
            fondo_on = (52, 16, 24)
            borde_on = COLOR_DORADO
            texto_on = COLOR_DORADO_BRILLO
            glow_on = COLOR_DORADO

        fondo_act = _mezclar_color(fondo_apagado, fondo_on, progreso)
        borde_act = _mezclar_color(borde_apagado, borde_on, progreso)
        texto_act = _mezclar_color(texto_apagado, texto_on, progreso)

        if destello > 0.02:
            borde_act = _mezclar_color(borde_act, COLOR_MARFIL, destello * 0.65)
            fondo_act = _mezclar_color(fondo_act, glow_on, destello * 0.35)

        x1 = nodo.cx - nodo.ancho / 2.0
        y1 = nodo.cy - nodo.alto / 2.0
        x2 = nodo.cx + nodo.ancho / 2.0
        y2 = nodo.cy + nodo.alto / 2.0

        if progreso > 0.05:
            alfa_glow = int((68 * intensidad_pulso + 95 * destello) * progreso)
            pad_g = 9.0 + 7.0 * destello
            draw_brillos.rounded_rectangle(
                (x1 - pad_g, y1 - pad_g, x2 + pad_g, y2 + pad_g),
                radius=nodo.alto * 0.55,
                fill=(*glow_on, min(190, alfa_glow)),
            )

        draw_nodos.rounded_rectangle(
            (x1, y1, x2, y2),
            radius=nodo.alto * 0.44,
            fill=(*fondo_act, 238),
            outline=(*borde_act, 255),
            width=2 if progreso < 0.5 else 3,
        )
        dibujar_ecuacion_centrada(
            draw_nodos,
            nodo.cx,
            nodo.cy,
            nodo.ecuacion.texto,
            nodo.tamano_fuente,
            (*texto_act, 255),
            peso="ExtraBold" if nodo.ecuacion.id == 1 else "SemiBold",
        )

    # Difumina la capa de brillos una sola vez por fotograma para lograr halo realista.
    capa_brillos = capa_brillos.filter(ImageFilter.GaussianBlur(radius=14))
    canvas = Image.alpha_composite(canvas, capa_brillos)
    canvas = Image.alpha_composite(canvas, capa_nodos)

    # Fragmento de código en 20–24 s.
    if 20.0 <= t < 24.0:
        _dibujar_bloque_codigo(canvas, t)

    # Banner superior de fase (0–42 s).
    if t < 42.0:
        _dibujar_banner_fase(canvas, t, encendidas, len(nodos), error_max_texto)
    else:
        _dibujar_tarjeta_final(canvas, t)

    # Cabecera persistente con logo v2 y pastilla «Simulado con Python».
    _dibujar_cabecera_persistente(canvas, logo_circular)

    return canvas.convert("RGB")


def renderizar_video(
    ruta_video: Path = Path("video/arbol-ecuaciones-9x16-v100.mp4"),
    ruta_portada: Path = Path("video/arbol-ecuaciones-portada.png"),
    ruta_mediciones: Path = Path("datos/mediciones.json"),
    ruta_audio: Path = RUTA_AUDIO_DEFECTO,
    ruta_logo: Path = RUTA_LOGO_DEFECTO,
) -> dict[str, object]:
    """Verifica todas las ecuaciones, renderiza los 1350 fotogramas y genera el MP4 con audio.

    Canaliza los fotogramas RGB crudos por tubería directamente a FFmpeg junto al
    tema musical CC0 sin alterar el archivo WAV original, y extrae la portada en t = 30 s.

    Parámetros:
        ruta_video: Ruta de salida del archivo MP4 final.
        ruta_portada: Ruta de salida de la portada PNG en t = 30,0 s.
        ruta_mediciones: Ruta donde guardar datos/mediciones.json.
        ruta_audio: Ruta del archivo WAV estéreo a 48 kHz (sin modificar).
        ruta_logo: Ruta al logotipo assets/logo-v2.png.

    Devuelve:
        Diccionario con las mediciones verificadas y las rutas generadas.
    """
    if not ruta_audio.exists():
        raise FileNotFoundError(f"No se encontró el audio requerido: {ruta_audio}")
    if not ruta_logo.exists():
        raise FileNotFoundError(f"No se encontró el logotipo requerido: {ruta_logo}")

    catalogo = construir_catalogo()
    resultados, resumen = verificar_catalogo(ruta_mediciones)
    if not resumen["todas_verificadas"]:
        fallidas = [r.texto for r in resultados if not (r.valida_simbolica and r.valida_numerica)]
        raise RuntimeError(f"Hay ecuaciones sin verificar: {fallidas}")

    error_max_texto = formatear_error_cientifico(float(resumen["error_max_global_relativo"]))
    nodos = calcular_disposicion_arbol(catalogo)
    fondo_base = _construir_fondo_base()
    logo_circular = _preparar_logo_circular(ruta_logo, 82)

    ruta_video.parent.mkdir(parents=True, exist_ok=True)
    ruta_portada.parent.mkdir(parents=True, exist_ok=True)

    comando_ffmpeg = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{ANCHO}x{ALTO}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(ruta_audio),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-t",
        f"{DURACION_SEGUNDOS:.1f}",
        "-movflags",
        "+faststart",
        str(ruta_video),
    ]

    indice_portada = int(round(30.0 * FPS))  # Fotograma 900 -> t = 30,0 s.
    proceso = subprocess.Popen(
        comando_ffmpeg,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert proceso.stdin is not None
    try:
        for idx in range(TOTAL_FOTOGRAMAS):
            img = renderizar_fotograma(idx, nodos, fondo_base, logo_circular, error_max_texto)
            if idx == indice_portada:
                img.save(ruta_portada, format="PNG")
            proceso.stdin.write(img.tobytes())
        proceso.stdin.close()
    except BrokenPipeError:
        pass

    _, stderr_bytes = proceso.communicate()
    if proceso.returncode != 0:
        raise RuntimeError(f"FFmpeg falló ({proceso.returncode}): {stderr_bytes.decode(errors='replace')}")

    return {
        "resumen": resumen,
        "video": str(ruta_video),
        "portada": str(ruta_portada),
        "fotogramas": TOTAL_FOTOGRAMAS,
    }
