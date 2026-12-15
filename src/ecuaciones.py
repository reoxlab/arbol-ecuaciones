"""Catálogo y motor de verificación simbólica y numérica de ecuaciones."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from typing import Callable

import numpy as np
import sympy as sp


# Tolerancias declaradas para las comprobaciones numéricas.
TOLERANCIA_IDENTIDAD_RELATIVA: float = 1e-9
COTA_SERIE_TRUNCADA_RELATIVA: float = 2e-6
TERMINOS_SERIE_LENTA: int = 1_000_000


@dataclass(frozen=True)
class ResultadoVerificacion:
    """Resultado de comprobar una ecuación matemática por vía simbólica y numérica.

    Atributos:
        id: Identificador entero único de la ecuación (1..56).
        texto: Representación visual de la ecuación en el árbol.
        nombre: Descripción breve en español de la identidad o teorema.
        categoria: Tipo de comprobación ('identidad_exacta' o 'serie_truncada').
        valida_simbolica: True si SymPy confirma la igualdad exacta.
        valida_numerica: True si el error relativo numérico es menor que la tolerancia.
        error_relativo: Error relativo máximo medido en la comprobación numérica.
        tolerancia_declarada: Cota máxima de error relativo aceptada.
        detalle: Explicación corta del método de comprobación aplicado.
    """

    id: int
    texto: str
    nombre: str
    categoria: str
    valida_simbolica: bool
    valida_numerica: bool
    error_relativo: float
    tolerancia_declarada: float
    detalle: str


@dataclass(frozen=True)
class Ecuacion:
    """Definición de una ecuación matemática ubicada en el árbol navideño.

    Atributos:
        id: Índice único en orden de encendido (1..56).
        fila: Índice de fila en el árbol (0 en la cima, 12 en la base del tronco).
        parte: Zona del árbol a la que pertenece ('copa' o 'tronco').
        texto: Cadena con notación ligera (soporta ^{...} y _{...}).
        nombre: Título descriptivo en español.
        categoria: 'identidad_exacta' o 'serie_truncada'.
        tolerancia_declarada: Tolerancia relativa declarada para la prueba.
        verificador: Función sin argumentos que devuelve (valida_simb, err_rel, detalle).
    """

    id: int
    fila: int
    parte: str
    texto: str
    nombre: str
    categoria: str
    tolerancia_declarada: float
    verificador: Callable[[], tuple[bool, float, str]]


def _error_relativo(lhs: float | complex, rhs: float | complex) -> float:
    """Calcula el error relativo entre dos valores reales o complejos.

    Si el valor de referencia es cero, emplea escala unitaria para evitar
    divisiones por cero y medir la discrepancia absoluta de forma estable.

    Parámetros:
        lhs: Valor obtenido en el miembro izquierdo.
        rhs: Valor esperado o miembro derecho.

    Devuelve:
        Error relativo no negativo como flotante de doble precisión.
    """
    escala = max(1.0, abs(lhs), abs(rhs))
    return float(abs(lhs - rhs) / escala)


def _verificar_sympy_igualdad(expr_lhs: sp.Expr, expr_rhs: sp.Expr) -> bool:
    """Comprueba mediante SymPy si dos expresiones simbólicas son idénticas.

    Aplica simplificación simbólica, expansión trigonométrica y reescritura
    cuando la resta directa no colapsa inmediatamente a cero.

    Parámetros:
        expr_lhs: Expresión simbólica del miembro izquierdo.
        expr_rhs: Expresión simbólica del miembro derecho.

    Devuelve:
        True si SymPy demuestra que expr_lhs - expr_rhs == 0; False en caso contrario.
    """
    diferencia = sp.simplify(expr_lhs - expr_rhs)
    if diferencia == 0:
        return True
    diferencia_trig = sp.trigsimp(expr_lhs - expr_rhs)
    if diferencia_trig == 0:
        return True
    diferencia_expand = sp.expand(expr_lhs - expr_rhs)
    return bool(diferencia_expand == 0)


def _crear_verificador_constante(
    expr_lhs: sp.Expr,
    expr_rhs: sp.Expr,
    eval_lhs: Callable[[], float | complex],
    eval_rhs: Callable[[], float | complex],
    descripcion: str,
) -> Callable[[], tuple[bool, float, str]]:
    """Construye una función verificadora para identidades sin variables libres.

    Parámetros:
        expr_lhs: Expresión SymPy del lado izquierdo.
        expr_rhs: Expresión SymPy del lado derecho.
        eval_lhs: Función sin argumentos que evalúa el lado izquierdo en float/complex.
        eval_rhs: Función sin argumentos que evalúa el lado derecho en float/complex.
        descripcion: Resumen legible del método de verificación.

    Devuelve:
        Función sin argumentos que devuelve (valida_simb, err_rel, detalle).
    """

    def _verificar() -> tuple[bool, float, str]:
        """Ejecuta la verificación simbólica y numérica de la identidad constante.

        Parámetros:
            Ninguno.

        Devuelve:
            Tupla (valida_simb, error_relativo, descripcion).
        """
        valida_simb = _verificar_sympy_igualdad(expr_lhs, expr_rhs)
        err_rel = _error_relativo(eval_lhs(), eval_rhs())
        return valida_simb, err_rel, descripcion

    return _verificar


def _crear_verificador_identidad_variable(
    expr_lhs: sp.Expr,
    expr_rhs: sp.Expr,
    simbolos: tuple[sp.Symbol, ...],
    puntos_prueba: list[tuple[float, ...]],
    eval_lhs: Callable[..., float],
    eval_rhs: Callable[..., float],
    descripcion: str,
) -> Callable[[], tuple[bool, float, str]]:
    """Construye un verificador simbólico y multipunto para identidades con variables.

    Parámetros:
        expr_lhs: Expresión SymPy del lado izquierdo.
        expr_rhs: Expresión SymPy del lado derecho.
        simbolos: Tupla de símbolos involucrados (reservada para trazabilidad).
        puntos_prueba: Lista de tuplas numéricas donde se evalúa la identidad.
        eval_lhs: Función numérica del lado izquierdo.
        eval_rhs: Función numérica del lado derecho.
        descripcion: Resumen legible de la comprobación.

    Devuelve:
        Función sin argumentos que devuelve (valida_simb, err_rel_max, detalle).
    """
    _ = simbolos  # Se conserva en la firma para documentar los símbolos de la identidad.

    def _verificar() -> tuple[bool, float, str]:
        """Evalúa simbólicamente la identidad y mide el error máximo en puntos de prueba.

        Parámetros:
            Ninguno.

        Devuelve:
            Tupla (valida_simb, error_relativo_maximo, descripcion).
        """
        valida_simb = _verificar_sympy_igualdad(expr_lhs, expr_rhs)
        errores = [_error_relativo(eval_lhs(*pt), eval_rhs(*pt)) for pt in puntos_prueba]
        return valida_simb, float(max(errores)), descripcion

    return _verificar


def _crear_verificador_serie_infinita(
    serie_sympy: sp.Sum,
    objetivo_sympy: sp.Expr,
    suma_parcial_fn: Callable[[], float],
    objetivo_num: float,
    descripcion: str,
) -> Callable[[], tuple[bool, float, str]]:
    """Construye un verificador para series infinitas convergentes con truncamiento.

    Combina la evaluación simbólica exacta de la suma infinita en SymPy con
    una suma parcial vectorizada en NumPy para medir el error de truncamiento.

    Parámetros:
        serie_sympy: Objeto sympy.Sum que representa la serie infinita.
        objetivo_sympy: Valor simbólico exacto de la suma.
        suma_parcial_fn: Función que calcula la suma parcial finita en float64.
        objetivo_num: Valor numérico de referencia en doble precisión.
        descripcion: Resumen legible con el número de términos truncados.

    Devuelve:
        Función sin argumentos que devuelve (valida_simb, err_rel, detalle).
    """

    def _verificar() -> tuple[bool, float, str]:
        """Comprueba la convergencia simbólica exacta y mide el error de truncamiento.

        Parámetros:
            Ninguno.

        Devuelve:
            Tupla (valida_simb, error_relativo_truncado, descripcion).
        """
        suma_exacta = serie_sympy.doit()
        valida_simb = _verificar_sympy_igualdad(suma_exacta, objetivo_sympy)
        err_rel = _error_relativo(suma_parcial_fn(), objetivo_num)
        return valida_simb, err_rel, descripcion

    return _verificar


def _crear_verificador_integral(
    integrando: sp.Expr,
    var: sp.Symbol,
    lim_inf: sp.Expr | int | float,
    lim_sup: sp.Expr | int | float,
    objetivo_sympy: sp.Expr,
    eval_num_fn: Callable[[], float],
    objetivo_num: float,
    descripcion: str,
) -> Callable[[], tuple[bool, float, str]]:
    """Construye un verificador simbólico y de cuadratura numérica para integrales definidas.

    Parámetros:
        integrando: Expresión simbólica a integrar.
        var: Variable de integración.
        lim_inf: Límite inferior de integración.
        lim_sup: Límite superior de integración.
        objetivo_sympy: Valor simbólico exacto esperado.
        eval_num_fn: Función que calcula una aproximación numérica de alta precisión.
        objetivo_num: Valor flotante esperado.
        descripcion: Resumen legible del método.

    Devuelve:
        Función sin argumentos que devuelve (valida_simb, err_rel, detalle).
    """

    def _verificar() -> tuple[bool, float, str]:
        """Comprueba la integral definida por vía simbólica y cuadratura numérica.

        Parámetros:
            Ninguno.

        Devuelve:
            Tupla (valida_simb, error_relativo, descripcion).
        """
        integral_exacta = sp.integrate(integrando, (var, lim_inf, lim_sup))
        valida_simb = _verificar_sympy_igualdad(integral_exacta, objetivo_sympy)
        err_rel = _error_relativo(eval_num_fn(), objetivo_num)
        return valida_simb, err_rel, descripcion

    return _verificar


def _cuadratura_simpson(fn: Callable[[np.ndarray], np.ndarray], a: float, b: float, n: int = 2000) -> float:
    """Calcula la integral definida mediante la regla compuesta de Simpson.

    Se usa un número par elevado de subintervalos para obtener un error de
    cuadratura O(h⁴) muy por debajo de la tolerancia declarada 1e-9.

    Parámetros:
        fn: Función vectorizada evaluable sobre arreglos NumPy.
        a: Extremo inferior del intervalo.
        b: Extremo superior del intervalo.
        n: Número par de subintervalos (por defecto 2000).

    Devuelve:
        Aproximación numérica de la integral definida en [a, b].
    """
    m = n if n % 2 == 0 else n + 1
    x = np.linspace(a, b, m + 1)
    y = fn(x)
    h = (b - a) / m
    return float((h / 3.0) * (y[0] + y[-1] + 4.0 * np.sum(y[1:-1:2]) + 2.0 * np.sum(y[2:-2:2])))


def construir_catalogo() -> list[Ecuacion]:
    """Construye el catálogo ordenado de las 56 ecuaciones del árbol navideño.

    Las filas 0 a 10 forman la copa en tres niveles crecientes (50 ecuaciones)
    y las filas 11 a 12 forman el tronco (6 ecuaciones). Cada ecuación incluye
    su verificador simbólico y numérico con tolerancia declarada.

    Parámetros:
        Ninguno.

    Devuelve:
        Lista ordenada de 56 instancias Ecuacion.
    """
    n_sym = sp.Symbol("n", integer=True, positive=True)
    n0_sym = sp.Symbol("n", integer=True, nonnegative=True)
    k_sym = sp.Symbol("k", integer=True)
    x_sym = sp.Symbol("x", real=True)
    a_sym, b_sym = sp.symbols("a b", real=True)
    phi_sym = (1 + sp.sqrt(5)) / 2
    phi_num = (1.0 + math.sqrt(5.0)) / 2.0

    tol_id = TOLERANCIA_IDENTIDAD_RELATIVA
    tol_ser = COTA_SERIE_TRUNCADA_RELATIVA
    n_lenta = TERMINOS_SERIE_LENTA

    catalogo: list[Ecuacion] = [
        # --- Fila 0 (1): Cima bajo la estrella ---
        Ecuacion(
            id=1,
            fila=0,
            parte="copa",
            texto="e^{iπ} + 1 = 0",
            nombre="Identidad de Euler",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.exp(sp.I * sp.pi) + 1,
                sp.Integer(0),
                lambda: np.exp(1j * np.pi) + 1.0,
                lambda: 0.0 + 0.0j,
                "SymPy exp(i*pi)+1=0 y aritmética compleja IEEE-754",
            ),
        ),
        # --- Fila 1 (2) ---
        Ecuacion(
            id=2,
            fila=1,
            parte="copa",
            texto="φ² = φ + 1",
            nombre="Ecuación de la razón áurea",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                phi_sym**2,
                phi_sym + 1,
                lambda: phi_num**2,
                lambda: phi_num + 1.0,
                "SymPy phi=(1+sqrt(5))/2 y comprobación en float64",
            ),
        ),
        Ecuacion(
            id=3,
            fila=1,
            parte="copa",
            texto="sin²x + cos²x = 1",
            nombre="Identidad pitagórica trigonométrica",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_identidad_variable(
                sp.sin(x_sym) ** 2 + sp.cos(x_sym) ** 2,
                sp.Integer(1),
                (x_sym,),
                [(0.0,), (0.7,), (1.9,), (-2.3,), (3.14159 / 5,)],
                lambda x: math.sin(x) ** 2 + math.cos(x) ** 2,
                lambda _x: 1.0,
                "SymPy trigsimp + 5 puntos reales",
            ),
        ),
        # --- Fila 2 (3) ---
        Ecuacion(
            id=4,
            fila=2,
            parte="copa",
            texto="∑ 1/n² = π²/6",
            nombre="Problema de Basilea",
            categoria="serie_truncada",
            tolerancia_declarada=tol_ser,
            verificador=_crear_verificador_serie_infinita(
                sp.Sum(1 / n_sym**2, (n_sym, 1, sp.oo)),
                sp.pi**2 / 6,
                lambda: float(np.sum(1.0 / (np.arange(1, n_lenta + 1, dtype=np.float64) ** 2))),
                math.pi**2 / 6.0,
                f"SymPy Sum(1/n²,1..oo)=π²/6 + suma parcial N={n_lenta:,}",
            ),
        ),
        Ecuacion(
            id=5,
            fila=2,
            parte="copa",
            texto="∑ 1/n! = e",
            nombre="Serie exponencial de Euler",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_serie_infinita(
                sp.Sum(1 / sp.factorial(n0_sym), (n0_sym, 0, sp.oo)),
                sp.E,
                lambda: sum(1.0 / math.factorial(k) for k in range(25)),
                math.e,
                "SymPy Sum(1/n!,0..oo)=e + suma parcial N=25 (cola < 1e-25)",
            ),
        ),
        Ecuacion(
            id=6,
            fila=2,
            parte="copa",
            texto="∑ 1/2ⁿ = 1",
            nombre="Serie geométrica binaria",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_serie_infinita(
                sp.Sum(sp.Rational(1, 2) ** n_sym, (n_sym, 1, sp.oo)),
                sp.Integer(1),
                lambda: float(np.sum(0.5 ** np.arange(1, 65, dtype=np.float64))),
                1.0,
                "SymPy Sum(2^-n,1..oo)=1 + suma parcial N=64",
            ),
        ),
        # --- Fila 3 (3) ---
        Ecuacion(
            id=7,
            fila=3,
            parte="copa",
            texto="3² + 4² = 5²",
            nombre="Terna pitagórica fundamental",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(3) ** 2 + sp.Integer(4) ** 2,
                sp.Integer(5) ** 2,
                lambda: float(3**2 + 4**2),
                lambda: float(5**2),
                "Igualdad entera exacta 9 + 16 = 25",
            ),
        ),
        Ecuacion(
            id=8,
            fila=3,
            parte="copa",
            texto="ln(eˣ) = x",
            nombre="Inversa logaritmo-exponencial",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_identidad_variable(
                sp.log(sp.exp(x_sym)),
                x_sym,
                (x_sym,),
                [(-3.5,), (-0.4,), (0.0,), (1.25,), (4.8,)],
                lambda x: math.log(math.exp(x)),
                lambda x: x,
                "SymPy ln(exp(x))=x en reales + 5 evaluaciones",
            ),
        ),
        Ecuacion(
            id=9,
            fila=3,
            parte="copa",
            texto="∫_{0}^{π} sin x dx = 2",
            nombre="Integral del seno en medio periodo",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_integral(
                sp.sin(x_sym),
                x_sym,
                0,
                sp.pi,
                sp.Integer(2),
                lambda: _cuadratura_simpson(np.sin, 0.0, math.pi, 2000),
                2.0,
                "SymPy integrate(sin x,0,π)=2 + Simpson N=2000",
            ),
        ),
        # --- Fila 4 (4) ---
        Ecuacion(
            id=10,
            fila=4,
            parte="copa",
            texto="i² = −1",
            nombre="Definición de la unidad imaginaria",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.I**2,
                sp.Integer(-1),
                lambda: (1j) ** 2,
                lambda: -1.0 + 0.0j,
                "SymPy I**2=-1 y complejo Python (1j)**2",
            ),
        ),
        Ecuacion(
            id=11,
            fila=4,
            parte="copa",
            texto="e^{0} = 1",
            nombre="Exponencial en cero",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.exp(0),
                sp.Integer(1),
                lambda: math.exp(0.0),
                lambda: 1.0,
                "SymPy exp(0)=1 y math.exp(0.0)",
            ),
        ),
        Ecuacion(
            id=12,
            fila=4,
            parte="copa",
            texto="0! = 1",
            nombre="Factorial de cero",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.factorial(0),
                sp.Integer(1),
                lambda: float(math.factorial(0)),
                lambda: 1.0,
                "SymPy factorial(0)=1 y math.factorial(0)",
            ),
        ),
        Ecuacion(
            id=13,
            fila=4,
            parte="copa",
            texto="cos(2x) = cos²x − sin²x",
            nombre="Coseno del ángulo doble",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_identidad_variable(
                sp.cos(2 * x_sym),
                sp.cos(x_sym) ** 2 - sp.sin(x_sym) ** 2,
                (x_sym,),
                [(0.0,), (0.45,), (1.1,), (-1.7,), (2.6,)],
                lambda x: math.cos(2.0 * x),
                lambda x: math.cos(x) ** 2 - math.sin(x) ** 2,
                "SymPy trigsimp + 5 puntos reales",
            ),
        ),
        # --- Fila 5 (5) ---
        Ecuacion(
            id=14,
            fila=5,
            parte="copa",
            texto="log_{2}(8) = 3",
            nombre="Logaritmo binario de ocho",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.log(8, 2),
                sp.Integer(3),
                lambda: math.log2(8.0),
                lambda: 3.0,
                "SymPy log(8,2)=3 y math.log2(8)",
            ),
        ),
        Ecuacion(
            id=15,
            fila=5,
            parte="copa",
            texto="1+2+3+4 = 10",
            nombre="Cuarto número triangular",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(1 + 2 + 3 + 4),
                sp.Integer(10),
                lambda: float(sum(range(1, 5))),
                lambda: 10.0,
                "Suma aritmética exacta 1+2+3+4=10",
            ),
        ),
        Ecuacion(
            id=16,
            fila=5,
            parte="copa",
            texto="5! = 120",
            nombre="Factorial de cinco",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.factorial(5),
                sp.Integer(120),
                lambda: float(math.factorial(5)),
                lambda: 120.0,
                "SymPy factorial(5)=120 y math.factorial(5)",
            ),
        ),
        Ecuacion(
            id=17,
            fila=5,
            parte="copa",
            texto="sin(π/6) = 1/2",
            nombre="Seno notable de π/6",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.sin(sp.pi / 6),
                sp.Rational(1, 2),
                lambda: math.sin(math.pi / 6.0),
                lambda: 0.5,
                "SymPy sin(π/6)=1/2 y math.sin",
            ),
        ),
        Ecuacion(
            id=18,
            fila=5,
            parte="copa",
            texto="√2 · √8 = 4",
            nombre="Producto de radicales cuadráticos",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.sqrt(2) * sp.sqrt(8),
                sp.Integer(4),
                lambda: math.sqrt(2.0) * math.sqrt(8.0),
                lambda: 4.0,
                "SymPy sqrt(2)*sqrt(8)=4 y float64",
            ),
        ),
        # --- Fila 6 (6) ---
        Ecuacion(
            id=19,
            fila=6,
            parte="copa",
            texto="2^{10} = 1024",
            nombre="Décima potencia de dos",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(2) ** 10,
                sp.Integer(1024),
                lambda: float(2**10),
                lambda: 1024.0,
                "Potencia exacta 2^10=1024",
            ),
        ),
        Ecuacion(
            id=20,
            fila=6,
            parte="copa",
            texto="cos(π) = −1",
            nombre="Coseno en media vuelta",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.cos(sp.pi),
                sp.Integer(-1),
                lambda: math.cos(math.pi),
                lambda: -1.0,
                "SymPy cos(π)=-1 y math.cos(math.pi)",
            ),
        ),
        Ecuacion(
            id=21,
            fila=6,
            parte="copa",
            texto="tan(π/4) = 1",
            nombre="Tangente de π/4",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.tan(sp.pi / 4),
                sp.Integer(1),
                lambda: math.tan(math.pi / 4.0),
                lambda: 1.0,
                "SymPy tan(π/4)=1 y math.tan(math.pi/4)",
            ),
        ),
        Ecuacion(
            id=22,
            fila=6,
            parte="copa",
            texto="7² = 49",
            nombre="Cuadrado de siete",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(7) ** 2,
                sp.Integer(49),
                lambda: float(7**2),
                lambda: 49.0,
                "Aritmética exacta 7²=49",
            ),
        ),
        Ecuacion(
            id=23,
            fila=6,
            parte="copa",
            texto="√144 = 12",
            nombre="Raíz cuadrada de doce al cuadrado",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.sqrt(144),
                sp.Integer(12),
                lambda: math.sqrt(144.0),
                lambda: 12.0,
                "SymPy sqrt(144)=12 y math.sqrt(144)",
            ),
        ),
        Ecuacion(
            id=24,
            fila=6,
            parte="copa",
            texto="e^{ln 5} = 5",
            nombre="Exponencial del logaritmo natural",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.exp(sp.log(5)),
                sp.Integer(5),
                lambda: math.exp(math.log(5.0)),
                lambda: 5.0,
                "SymPy exp(log(5))=5 y float64",
            ),
        ),
        # --- Fila 7 (5) ---
        Ecuacion(
            id=25,
            fila=7,
            parte="copa",
            texto="∑ n/2ⁿ = 2",
            nombre="Serie aritmético-geométrica",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_serie_infinita(
                sp.Sum(n_sym / (sp.Integer(2) ** n_sym), (n_sym, 1, sp.oo)),
                sp.Integer(2),
                lambda: float(
                    np.sum(
                        np.arange(1, 80, dtype=np.float64)
                        / (2.0 ** np.arange(1, 80, dtype=np.float64))
                    )
                ),
                2.0,
                "SymPy Sum(n/2^n,1..oo)=2 + suma parcial N=79",
            ),
        ),
        Ecuacion(
            id=26,
            fila=7,
            parte="copa",
            texto="∫_{0}^{1} x² dx = 1/3",
            nombre="Área bajo la parábola unitaria",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_integral(
                x_sym**2,
                x_sym,
                0,
                1,
                sp.Rational(1, 3),
                lambda: _cuadratura_simpson(lambda t: t**2, 0.0, 1.0, 200),
                1.0 / 3.0,
                "SymPy integrate(x²,0,1)=1/3 + Simpson N=200",
            ),
        ),
        Ecuacion(
            id=27,
            fila=7,
            parte="copa",
            texto="(a+b)² = a²+2ab+b²",
            nombre="Binomio al cuadrado",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_identidad_variable(
                (a_sym + b_sym) ** 2,
                a_sym**2 + 2 * a_sym * b_sym + b_sym**2,
                (a_sym, b_sym),
                [(1.5, 2.5), (-3.0, 7.2), (0.1, -0.9), (12.0, 5.0)],
                lambda a, b: (a + b) ** 2,
                lambda a, b: a**2 + 2.0 * a * b + b**2,
                "SymPy expand((a+b)²) + 4 pares reales",
            ),
        ),
        Ecuacion(
            id=28,
            fila=7,
            parte="copa",
            texto="∑ (-1)^{n-1}/n = ln 2",
            nombre="Serie armónica alternada",
            categoria="serie_truncada",
            tolerancia_declarada=tol_ser,
            verificador=_crear_verificador_serie_infinita(
                sp.Sum((sp.Integer(-1) ** (n_sym - 1)) / n_sym, (n_sym, 1, sp.oo)),
                sp.log(2),
                lambda: float(
                    np.sum(
                        np.where(
                            np.arange(1, n_lenta + 1) % 2 == 1,
                            1.0,
                            -1.0,
                        )
                        / np.arange(1, n_lenta + 1, dtype=np.float64)
                    )
                ),
                math.log(2.0),
                f"SymPy Sum((-1)^(n-1)/n,1..oo)=ln(2) + suma parcial N={n_lenta:,}",
            ),
        ),
        Ecuacion(
            id=29,
            fila=7,
            parte="copa",
            texto="cosh²x − sinh²x = 1",
            nombre="Identidad hiperbólica fundamental",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_identidad_variable(
                sp.cosh(x_sym) ** 2 - sp.sinh(x_sym) ** 2,
                sp.Integer(1),
                (x_sym,),
                [(0.0,), (0.6,), (-1.3,), (2.2,), (-2.5,)],
                lambda x: math.cosh(x) ** 2 - math.sinh(x) ** 2,
                lambda _x: 1.0,
                "SymPy trigsimp hiperbólico + 5 puntos reales",
            ),
        ),
        # --- Fila 8 (6) ---
        Ecuacion(
            id=30,
            fila=8,
            parte="copa",
            texto="5² + 12² = 13²",
            nombre="Segunda terna pitagórica",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(5) ** 2 + sp.Integer(12) ** 2,
                sp.Integer(13) ** 2,
                lambda: float(5**2 + 12**2),
                lambda: float(13**2),
                "Igualdad entera exacta 25 + 144 = 169",
            ),
        ),
        Ecuacion(
            id=31,
            fila=8,
            parte="copa",
            texto="8² + 15² = 17²",
            nombre="Tercera terna pitagórica",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(8) ** 2 + sp.Integer(15) ** 2,
                sp.Integer(17) ** 2,
                lambda: float(8**2 + 15**2),
                lambda: float(17**2),
                "Igualdad entera exacta 64 + 225 = 289",
            ),
        ),
        Ecuacion(
            id=32,
            fila=8,
            parte="copa",
            texto="1³+2³+3³ = 6²",
            nombre="Teorema de Nicómaco (n=3)",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(1) ** 3 + sp.Integer(2) ** 3 + sp.Integer(3) ** 3,
                sp.Integer(6) ** 2,
                lambda: float(1**3 + 2**3 + 3**3),
                lambda: float(6**2),
                "Suma de cubos 1+8+27 = 36 = 6²",
            ),
        ),
        Ecuacion(
            id=33,
            fila=8,
            parte="copa",
            texto="sin(2x) = 2sin x cos x",
            nombre="Seno del ángulo doble",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_identidad_variable(
                sp.sin(2 * x_sym),
                2 * sp.sin(x_sym) * sp.cos(x_sym),
                (x_sym,),
                [(0.0,), (0.5,), (-1.2,), (2.1,), (3.0,)],
                lambda x: math.sin(2.0 * x),
                lambda x: 2.0 * math.sin(x) * math.cos(x),
                "SymPy trigsimp + 5 evaluaciones",
            ),
        ),
        Ecuacion(
            id=34,
            fila=8,
            parte="copa",
            texto="C(6,2) = 15",
            nombre="Combinaciones de 6 en 2",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.binomial(6, 2),
                sp.Integer(15),
                lambda: float(math.comb(6, 2)),
                lambda: 15.0,
                "SymPy binomial(6,2)=15 y math.comb",
            ),
        ),
        Ecuacion(
            id=35,
            fila=8,
            parte="copa",
            texto="ln(1) = 0",
            nombre="Logaritmo natural de la unidad",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.log(1),
                sp.Integer(0),
                lambda: math.log(1.0),
                lambda: 0.0,
                "SymPy log(1)=0 y math.log(1.0)",
            ),
        ),
        # --- Fila 9 (7) ---
        Ecuacion(
            id=36,
            fila=9,
            parte="copa",
            texto="2^{5} = 32",
            nombre="Quinta potencia de dos",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(2) ** 5,
                sp.Integer(32),
                lambda: float(2**5),
                lambda: 32.0,
                "Potencia exacta 2⁵=32",
            ),
        ),
        Ecuacion(
            id=37,
            fila=9,
            parte="copa",
            texto="3^{4} = 81",
            nombre="Cuarta potencia de tres",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(3) ** 4,
                sp.Integer(81),
                lambda: float(3**4),
                lambda: 81.0,
                "Potencia exacta 3⁴=81",
            ),
        ),
        Ecuacion(
            id=38,
            fila=9,
            parte="copa",
            texto="4! = 24",
            nombre="Factorial de cuatro",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.factorial(4),
                sp.Integer(24),
                lambda: float(math.factorial(4)),
                lambda: 24.0,
                "SymPy factorial(4)=24 y math.factorial(4)",
            ),
        ),
        Ecuacion(
            id=39,
            fila=9,
            parte="copa",
            texto="6! = 720",
            nombre="Factorial de seis",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.factorial(6),
                sp.Integer(720),
                lambda: float(math.factorial(6)),
                lambda: 720.0,
                "SymPy factorial(6)=720 y math.factorial(6)",
            ),
        ),
        Ecuacion(
            id=40,
            fila=9,
            parte="copa",
            texto="√169 = 13",
            nombre="Raíz cuadrada de 169",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.sqrt(169),
                sp.Integer(13),
                lambda: math.sqrt(169.0),
                lambda: 13.0,
                "SymPy sqrt(169)=13 y math.sqrt(169)",
            ),
        ),
        Ecuacion(
            id=41,
            fila=9,
            parte="copa",
            texto="log_{10}(1000) = 3",
            nombre="Logaritmo decimal de mil",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.log(1000, 10),
                sp.Integer(3),
                lambda: math.log10(1000.0),
                lambda: 3.0,
                "SymPy log(1000,10)=3 y math.log10",
            ),
        ),
        Ecuacion(
            id=42,
            fila=9,
            parte="copa",
            texto="sin(π/2) = 1",
            nombre="Máximo del seno",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.sin(sp.pi / 2),
                sp.Integer(1),
                lambda: math.sin(math.pi / 2.0),
                lambda: 1.0,
                "SymPy sin(π/2)=1 y math.sin",
            ),
        ),
        # --- Fila 10 (8) ---
        Ecuacion(
            id=43,
            fila=10,
            parte="copa",
            texto="1+3+5+7 = 4²",
            nombre="Suma de los primeros cuatro impares",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(1 + 3 + 5 + 7),
                sp.Integer(4) ** 2,
                lambda: float(1 + 3 + 5 + 7),
                lambda: float(4**2),
                "Suma exacta 1+3+5+7 = 16 = 4²",
            ),
        ),
        Ecuacion(
            id=44,
            fila=10,
            parte="copa",
            texto="6²+8² = 10²",
            nombre="Terna pitagórica duplicada",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(6) ** 2 + sp.Integer(8) ** 2,
                sp.Integer(10) ** 2,
                lambda: float(6**2 + 8**2),
                lambda: float(10**2),
                "Igualdad entera 36 + 64 = 100",
            ),
        ),
        Ecuacion(
            id=45,
            fila=10,
            parte="copa",
            texto="9² = 81",
            nombre="Cuadrado de nueve",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(9) ** 2,
                sp.Integer(81),
                lambda: float(9**2),
                lambda: 81.0,
                "Aritmética exacta 9²=81",
            ),
        ),
        Ecuacion(
            id=46,
            fila=10,
            parte="copa",
            texto="2^{6} = 64",
            nombre="Sexta potencia de dos",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(2) ** 6,
                sp.Integer(64),
                lambda: float(2**6),
                lambda: 64.0,
                "Potencia exacta 2⁶=64",
            ),
        ),
        Ecuacion(
            id=47,
            fila=10,
            parte="copa",
            texto="3! = 6",
            nombre="Factorial de tres",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.factorial(3),
                sp.Integer(6),
                lambda: float(math.factorial(3)),
                lambda: 6.0,
                "SymPy factorial(3)=6 y math.factorial(3)",
            ),
        ),
        Ecuacion(
            id=48,
            fila=10,
            parte="copa",
            texto="cos(0) = 1",
            nombre="Coseno en cero",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.cos(0),
                sp.Integer(1),
                lambda: math.cos(0.0),
                lambda: 1.0,
                "SymPy cos(0)=1 y math.cos(0)",
            ),
        ),
        Ecuacion(
            id=49,
            fila=10,
            parte="copa",
            texto="√25 = 5",
            nombre="Raíz cuadrada de veinticinco",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.sqrt(25),
                sp.Integer(5),
                lambda: math.sqrt(25.0),
                lambda: 5.0,
                "SymPy sqrt(25)=5 y math.sqrt(25)",
            ),
        ),
        Ecuacion(
            id=50,
            fila=10,
            parte="copa",
            texto="C(5,2) = 10",
            nombre="Combinaciones de 5 en 2",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.binomial(5, 2),
                sp.Integer(10),
                lambda: float(math.comb(5, 2)),
                lambda: 10.0,
                "SymPy binomial(5,2)=10 y math.comb(5,2)",
            ),
        ),
        # --- Fila 11 (3): Tronco superior ---
        Ecuacion(
            id=51,
            fila=11,
            parte="tronco",
            texto="∑_{k=1}^{10} k = 55",
            nombre="Suma de Gauss hasta diez",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_serie_infinita(
                sp.Sum(k_sym, (k_sym, 1, 10)),
                sp.Integer(55),
                lambda: float(sum(range(1, 11))),
                55.0,
                "SymPy Sum(k,1..10)=55 y suma entera",
            ),
        ),
        Ecuacion(
            id=52,
            fila=11,
            parte="tronco",
            texto="e^{i·2π} = 1",
            nombre="Periodicidad compleja de Euler",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.exp(sp.I * 2 * sp.pi),
                sp.Integer(1),
                lambda: np.exp(1j * 2.0 * np.pi),
                lambda: 1.0 + 0.0j,
                "SymPy exp(2iπ)=1 y aritmética compleja",
            ),
        ),
        Ecuacion(
            id=53,
            fila=11,
            parte="tronco",
            texto="∫_{0}^{1} eˣ dx = e − 1",
            nombre="Integral de la exponencial en [0,1]",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_integral(
                sp.exp(x_sym),
                x_sym,
                0,
                1,
                sp.E - 1,
                lambda: _cuadratura_simpson(np.exp, 0.0, 1.0, 400),
                math.e - 1.0,
                "SymPy integrate(exp(x),0,1)=e-1 + Simpson N=400",
            ),
        ),
        # --- Fila 12 (3): Tronco inferior ---
        Ecuacion(
            id=54,
            fila=12,
            parte="tronco",
            texto="π/4 = ∑ (-1)ⁿ/(2n+1)",
            nombre="Serie de Leibniz-Madhava",
            categoria="serie_truncada",
            tolerancia_declarada=tol_ser,
            verificador=_crear_verificador_serie_infinita(
                sp.Sum((sp.Integer(-1) ** n0_sym) / (2 * n0_sym + 1), (n0_sym, 0, sp.oo)),
                sp.pi / 4,
                lambda: float(
                    np.sum(
                        np.where(np.arange(0, n_lenta) % 2 == 0, 1.0, -1.0)
                        / (2.0 * np.arange(0, n_lenta, dtype=np.float64) + 1.0)
                    )
                ),
                math.pi / 4.0,
                f"SymPy Sum((-1)^n/(2n+1),0..oo)=π/4 + suma parcial N={n_lenta:,}",
            ),
        ),
        Ecuacion(
            id=55,
            fila=12,
            parte="tronco",
            texto="∑_{k=0}^{5} 2^{k} = 63",
            nombre="Suma geométrica finita",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_serie_infinita(
                sp.Sum(sp.Integer(2) ** k_sym, (k_sym, 0, 5)),
                sp.Integer(63),
                lambda: float(sum(2**k for k in range(6))),
                63.0,
                "SymPy Sum(2^k,0..5)=63 y suma entera",
            ),
        ),
        Ecuacion(
            id=56,
            fila=12,
            parte="tronco",
            texto="45² + 1 = 2026",
            nombre="Año 2026 como cuadrado más uno",
            categoria="identidad_exacta",
            tolerancia_declarada=tol_id,
            verificador=_crear_verificador_constante(
                sp.Integer(45) ** 2 + 1,
                sp.Integer(2026),
                lambda: float(45**2 + 1),
                lambda: 2026.0,
                "SymPy 45²+1=2026 y aritmética exacta",
            ),
        ),
    ]
    return catalogo


def verificar_ecuacion(ecuacion: Ecuacion) -> ResultadoVerificacion:
    """Ejecuta la verificación simbólica y numérica de una ecuación individual.

    Parámetros:
        ecuacion: Instancia Ecuacion del catálogo a comprobar.

    Devuelve:
        ResultadoVerificacion con las banderas de validez y el error relativo medido.
    """
    valida_simb, err_rel, detalle = ecuacion.verificador()
    valida_num = bool(math.isfinite(err_rel) and err_rel <= ecuacion.tolerancia_declarada)
    return ResultadoVerificacion(
        id=ecuacion.id,
        texto=ecuacion.texto,
        nombre=ecuacion.nombre,
        categoria=ecuacion.categoria,
        valida_simbolica=bool(valida_simb),
        valida_numerica=valida_num,
        error_relativo=float(err_rel),
        tolerancia_declarada=ecuacion.tolerancia_declarada,
        detalle=detalle,
    )


def verificar_catalogo(ruta_salida: Path | None = None) -> tuple[list[ResultadoVerificacion], dict[str, object]]:
    """Verifica todas las ecuaciones del catálogo y calcula las métricas agregadas.

    Si se indica `ruta_salida`, persiste el JSON de mediciones verificadas en disco
    con formato legible en UTF-8.

    Parámetros:
        ruta_salida: Ruta opcional donde guardar datos/mediciones.json.

    Devuelve:
        Tupla (resultados, resumen) con la lista de ResultadoVerificacion y el
        diccionario completo de mediciones.
    """
    catalogo = construir_catalogo()
    resultados = [verificar_ecuacion(eq) for eq in catalogo]

    verificadas = [r for r in resultados if r.valida_simbolica and r.valida_numerica]
    exactas = [r for r in resultados if r.categoria == "identidad_exacta"]
    series = [r for r in resultados if r.categoria == "serie_truncada"]

    error_max_global = max(r.error_relativo for r in resultados)
    error_max_identidades = max(r.error_relativo for r in exactas) if exactas else 0.0
    error_max_series = max(r.error_relativo for r in series) if series else 0.0

    resumen: dict[str, object] = {
        "proyecto": "arbol-ecuaciones",
        "version": "1.0.0",
        "fecha_verificacion_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_ecuaciones": len(catalogo),
        "ecuaciones_verificadas": len(verificadas),
        "todas_verificadas": len(verificadas) == len(catalogo),
        "filas_copa": 11,
        "filas_tronco": 2,
        "tolerancia_identidades_relativa": TOLERANCIA_IDENTIDAD_RELATIVA,
        "cota_series_truncadas_relativa": COTA_SERIE_TRUNCADA_RELATIVA,
        "terminos_series_lentas": TERMINOS_SERIE_LENTA,
        "error_max_global_relativo": error_max_global,
        "error_max_identidades_relativo": error_max_identidades,
        "error_max_series_relativo": error_max_series,
        "ecuaciones": [asdict(r) for r in resultados],
    }

    if ruta_salida is not None:
        ruta_salida.parent.mkdir(parents=True, exist_ok=True)
        ruta_salida.write_text(json.dumps(resumen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return resultados, resumen
