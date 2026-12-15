"""Punto de entrada CLI para verificar ecuaciones y renderizar el vídeo de arbol-ecuaciones."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.ecuaciones import verificar_catalogo
from src.renderizador import (
    FPS,
    RUTA_LOGO_DEFECTO,
    _construir_fondo_base,
    _preparar_logo_circular,
    calcular_disposicion_arbol,
    formatear_error_cientifico,
    renderizar_fotograma,
    renderizar_video,
)


def generar_muestras_fotogramas(tiempos_s: list[float], carpeta_salida: Path) -> list[Path]:
    """Renderiza fotogramas aislados en los instantes dados para inspección visual.

    Parámetros:
        tiempos_s: Lista de tiempos en segundos a muestrear.
        carpeta_salida: Directorio donde guardar los PNG resultantes.

    Devuelve:
        Lista de rutas a los archivos PNG generados.
    """
    carpeta_salida.mkdir(parents=True, exist_ok=True)
    _, resumen = verificar_catalogo(Path("datos/mediciones.json"))
    error_max_texto = formatear_error_cientifico(float(resumen["error_max_global_relativo"]))
    nodos = calcular_disposicion_arbol()
    fondo_base = _construir_fondo_base()
    logo_circular = _preparar_logo_circular(RUTA_LOGO_DEFECTO, 82)

    rutas: list[Path] = []
    for t in tiempos_s:
        idx = int(round(t * FPS))
        img = renderizar_fotograma(idx, nodos, fondo_base, logo_circular, error_max_texto)
        destino = carpeta_salida / f"muestra_t{t:04.1f}.png"
        img.save(destino, format="PNG")
        rutas.append(destino)
    return rutas


def main() -> None:
    """Ejecuta el flujo CLI de verificación de ecuaciones o renderizado del vídeo.

    Parámetros:
        Ninguno (lee argumentos de línea de comandos con argparse).

    Devuelve:
        None.
    """
    parser = argparse.ArgumentParser(description="arbol-ecuaciones v1.0.0 — Reox Lab")
    parser.add_argument(
        "--solo-verificar",
        action="store_true",
        help="Solo verifica las 56 ecuaciones y actualiza datos/mediciones.json.",
    )
    parser.add_argument(
        "--muestras",
        action="store_true",
        help="Renderiza fotogramas clave de cada fase en video/frames/ para revisión.",
    )
    args = parser.parse_args()

    if args.solo_verificar:
        _, resumen = verificar_catalogo(Path("datos/mediciones.json"))
        print(
            f"Verificadas {resumen['ecuaciones_verificadas']}/{resumen['total_ecuaciones']} | "
            f"error_max={resumen['error_max_global_relativo']:.3e}"
        )
        return

    if args.muestras:
        rutas = generar_muestras_fotogramas(
            [1.5, 6.0, 15.0, 22.0, 25.5, 30.0, 37.5, 40.5, 43.5],
            Path("video/frames"),
        )
        print("Muestras generadas:", [str(r) for r in rutas])
        return

    info = renderizar_video()
    resumen = info["resumen"]
    print(
        f"Render completo: {info['video']} | portada: {info['portada']} | "
        f"ecuaciones={resumen['ecuaciones_verificadas']}/{resumen['total_ecuaciones']}"
    )


if __name__ == "__main__":
    main()
