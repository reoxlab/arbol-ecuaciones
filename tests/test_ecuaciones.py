"""Suite de pruebas para el catálogo de ecuaciones, su verificación y la estructura del árbol."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.ecuaciones import (
    COTA_SERIE_TRUNCADA_RELATIVA,
    TOLERANCIA_IDENTIDAD_RELATIVA,
    Ecuacion,
    construir_catalogo,
    verificar_catalogo,
    verificar_ecuacion,
)


_CATALOGO = construir_catalogo()


def _etiqueta_ecuacion(eq: Ecuacion) -> str:
    """Genera un identificador legible para parametrizar las pruebas por ecuación.

    Parámetros:
        eq: Instancia Ecuacion del catálogo.

    Devuelve:
        Cadena compacta con el id y el texto de la ecuación.
    """
    return f"eq{eq.id:02d}:{eq.texto}"


def test_catalogo_completo_y_unico() -> None:
    """Comprueba que el catálogo contiene 56 ecuaciones únicas y bien formadas.

    Verifica también la distribución de filas de la copa (0..10) y el tronco (11..12)
    para asegurar la silueta creciente del árbol.

    Parámetros:
        Ninguno.

    Devuelve:
        None. Lanza AssertionError si alguna invariante estructural falla.
    """
    assert len(_CATALOGO) == 56
    ids = [eq.id for eq in _CATALOGO]
    assert ids == list(range(1, 57))
    textos = [eq.texto for eq in _CATALOGO]
    assert len(set(textos)) == 56, "No debe haber ecuaciones repetidas."

    copa = [eq for eq in _CATALOGO if eq.parte == "copa"]
    tronco = [eq for eq in _CATALOGO if eq.parte == "tronco"]
    assert len(copa) == 50
    assert len(tronco) == 6
    assert {eq.fila for eq in copa} == set(range(0, 11))
    assert {eq.fila for eq in tronco} == {11, 12}
    assert any(eq.fila == 0 and eq.texto == "e^{iπ} + 1 = 0" for eq in copa)
    assert any(eq.texto == "45² + 1 = 2026" for eq in tronco)


@pytest.mark.parametrize("ecuacion", _CATALOGO, ids=_etiqueta_ecuacion)
def test_ecuacion_individual_verificada(ecuacion: Ecuacion) -> None:
    """Verifica simbólica y numéricamente cada una de las 56 ecuaciones del árbol.

    Comprueba que la tolerancia declarada coincide con su categoría y que tanto
    SymPy como el cálculo numérico en doble precisión superan la cota de error.

    Parámetros:
        ecuacion: Ecuación parametrizada del catálogo completo.

    Devuelve:
        None. Falla si la ecuación no es válida simbólicamente o supera su tolerancia.
    """
    resultado = verificar_ecuacion(ecuacion)
    if ecuacion.categoria == "identidad_exacta":
        assert ecuacion.tolerancia_declarada == pytest.approx(TOLERANCIA_IDENTIDAD_RELATIVA)
    elif ecuacion.categoria == "serie_truncada":
        assert ecuacion.tolerancia_declarada == pytest.approx(COTA_SERIE_TRUNCADA_RELATIVA)
    else:
        pytest.fail(f"Categoría desconocida: {ecuacion.categoria}")

    assert resultado.valida_simbolica is True, f"Falló verificación simbólica en {ecuacion.texto}"
    assert resultado.valida_numerica is True, (
        f"Falló verificación numérica en {ecuacion.texto}: "
        f"err={resultado.error_relativo:.3e} > tol={resultado.tolerancia_declarada:.3e}"
    )
    assert resultado.error_relativo <= resultado.tolerancia_declarada


def test_mediciones_json_generado_y_consistente(tmp_path: Path) -> None:
    """Comprueba la generación de mediciones.json y la consistencia de sus cifras.

    Utiliza una ruta temporal para no alterar artefactos en disco durante la prueba
    unitaria y valida que el error máximo global coincide con el máximo individual.

    Parámetros:
        tmp_path: Directorio temporal inyectado por pytest.

    Devuelve:
        None.
    """
    destino = tmp_path / "mediciones.json"
    resultados, resumen = verificar_catalogo(destino)

    assert destino.exists()
    datos = json.loads(destino.read_text(encoding="utf-8"))
    assert datos["total_ecuaciones"] == 56
    assert datos["ecuaciones_verificadas"] == 56
    assert datos["todas_verificadas"] is True
    assert len(datos["ecuaciones"]) == 56

    max_observado = max(r.error_relativo for r in resultados)
    assert datos["error_max_global_relativo"] == pytest.approx(max_observado)
    assert datos["error_max_global_relativo"] == pytest.approx(resumen["error_max_global_relativo"])
