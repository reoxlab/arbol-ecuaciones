"""Pruebas unitarias de disposición geométrica, tipografía y renderizado de fotogramas."""

from __future__ import annotations

from pathlib import Path

from src.renderizador import (
    ALTO,
    ANCHO,
    DURACION_SEGUNDOS,
    FPS,
    RUTA_LOGO_DEFECTO,
    TOTAL_FOTOGRAMAS,
    _construir_fondo_base,
    _preparar_logo_circular,
    calcular_disposicion_arbol,
    formatear_error_cientifico,
    renderizar_fotograma,
)
from src.tipografia import parsear_segmentos_matematicos


def test_disposicion_arbol_sin_solapes_y_legible() -> None:
    """Verifica que los 56 nodos caben sin solaparse y con tamaño legible.

    Comprueba los márgenes horizontales y verticales de la escena 1080×1920 y
    que ninguna cápsula tenga tamaño de fuente inferior a 18 px.

    Parámetros:
        Ninguno.

    Devuelve:
        None.
    """
    nodos = calcular_disposicion_arbol()
    assert len(nodos) == 56

    for nodo in nodos:
        x1 = nodo.cx - nodo.ancho / 2.0
        x2 = nodo.cx + nodo.ancho / 2.0
        y1 = nodo.cy - nodo.alto / 2.0
        y2 = nodo.cy + nodo.alto / 2.0
        assert x1 >= 36.0, f"Desborde izquierdo en {nodo.ecuacion.texto}"
        assert x2 <= ANCHO - 36.0, f"Desborde derecho en {nodo.ecuacion.texto}"
        assert y1 >= 440.0
        assert y2 <= ALTO - 90.0
        assert nodo.tamano_fuente >= 18

    # Comprueba ausencia de solape entre cualquier par de nodos.
    for i, a in enumerate(nodos):
        ax1, ax2 = a.cx - a.ancho / 2.0, a.cx + a.ancho / 2.0
        ay1, ay2 = a.cy - a.alto / 2.0, a.cy + a.alto / 2.0
        for b in nodos[i + 1 :]:
            bx1, bx2 = b.cx - b.ancho / 2.0, b.cx + b.ancho / 2.0
            by1, by2 = b.cy - b.alto / 2.0, b.cy + b.alto / 2.0
            solape_x = ax1 < bx2 and ax2 > bx1
            solape_y = ay1 < by2 and ay2 > by1
            assert not (solape_x and solape_y), (
                f"Solape entre {a.ecuacion.texto} y {b.ecuacion.texto}"
            )


def test_cronograma_encendido_y_fases() -> None:
    """Valida los tiempos de encendido y los parámetros globales del vídeo.

    Parámetros:
        Ninguno.

    Devuelve:
        None.
    """
    assert DURACION_SEGUNDOS == 45.0
    assert FPS == 30
    assert TOTAL_FOTOGRAMAS == 1350

    nodos = calcular_disposicion_arbol()
    tiempos = [n.tiempo_encendido for n in nodos]
    assert tiempos == sorted(tiempos)
    # Ningún nodo debe encenderse dentro de la ventana de código (20–24 s) ni después de 29.5 s.
    for t in tiempos:
        assert not (20.0 <= t < 24.0), f"Encendido durante ventana de código: {t}"
        assert t < 29.5, f"Encendido demasiado tardío para portada t=30 s: {t}"


def test_parseo_notacion_y_formateo_error() -> None:
    """Comprueba el analizador ^{...}/_{...} y el formateador de error científico.

    Parámetros:
        Ninguno.

    Devuelve:
        None.
    """
    segs = parsear_segmentos_matematicos("∫_{0}^{π} sin x dx = 2")
    assert [(s.rol, s.texto) for s in segs] == [
        ("normal", "∫"),
        ("sub", "0"),
        ("sup", "π"),
        ("normal", " sin x dx = 2"),
    ]
    assert formatear_error_cientifico(6.079e-7) == "6.08 × 10^{-7}"


def test_renderizado_fotogramas_fases() -> None:
    """Comprueba el renderizado de fotogramas clave en todas las fases sin errores.

    Parámetros:
        Ninguno.

    Devuelve:
        None.
    """
    assert RUTA_LOGO_DEFECTO.exists()
    nodos = calcular_disposicion_arbol()
    fondo = _construir_fondo_base()
    logo = _preparar_logo_circular(Path(RUTA_LOGO_DEFECTO), 82)
    error_txt = formatear_error_cientifico(6.079e-7)

    for t in (0.0, 1.5, 6.0, 15.0, 22.0, 25.5, 30.0, 37.5, 40.5, 43.5):
        idx = int(round(t * FPS))
        img = renderizar_fotograma(idx, nodos, fondo, logo, error_txt)
        assert img.size == (ANCHO, ALTO)
        assert img.mode == "RGB"
