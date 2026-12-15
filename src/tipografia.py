"""Utilidades de tipografía mixta y renderizado de notación matemática ligera en Pillow."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import ImageDraw, ImageFont


RUTA_MONTSERRAT = Path("/home/rixuko/.fonts/Montserrat-Variable.ttf")
RUTA_DEJAVU_REGULAR = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
RUTA_DEJAVU_BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
RUTA_MONO = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")
RUTA_MONO_BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf")


@dataclass(frozen=True)
class SegmentoTexto:
    """Fragmento de una expresión matemática con su rol tipográfico.

    Atributos:
        texto: Cadena literal del fragmento.
        rol: 'normal', 'sup' (superíndice) o 'sub' (subíndice).
    """

    texto: str
    rol: str


def obtener_familia_principal() -> str:
    """Devuelve el nombre de la tipografía sans-serif principal disponible.

    Parámetros:
        Ninguno.

    Devuelve:
        'Montserrat (Variable)' si el archivo existe en el sistema; en caso
        contrario 'DejaVu Sans'.
    """
    if RUTA_MONTSERRAT.exists():
        return "Montserrat (Variable)"
    return "DejaVu Sans"


@lru_cache(maxsize=8)
def _cargar_cmap(ruta: str) -> frozenset[int]:
    """Lee y almacena en caché los puntos de código Unicode cubiertos por una fuente.

    Parámetros:
        ruta: Ruta absoluta al archivo TTF/OTF.

    Devuelve:
        Conjunto inmutable de enteros Unicode presentes en la tabla cmap.
    """
    tt = TTFont(ruta)
    cmap = tt.getBestCmap() or {}
    return frozenset(cmap.keys())


@lru_cache(maxsize=128)
def cargar_fuente_sans(tamano: int, peso: str = "SemiBold") -> ImageFont.FreeTypeFont:
    """Carga la fuente sans-serif principal con el peso solicitado.

    Usa Montserrat-Variable.ttf si está disponible aplicando su eje de variación;
    si no existe en el sistema, recurre a DejaVu Sans equivalente.

    Parámetros:
        tamano: Tamaño en píxeles de la fuente.
        peso: Nombre del peso ('Regular', 'Medium', 'SemiBold', 'Bold', 'ExtraBold').

    Devuelve:
        Instancia ImageFont.FreeTypeFont lista para medir y dibujar texto.
    """
    if RUTA_MONTSERRAT.exists():
        fuente = ImageFont.truetype(str(RUTA_MONTSERRAT), tamano)
        try:
            fuente.set_variation_by_name(peso)
        except (OSError, ValueError):
            pass
        return fuente
    es_negrita = peso in {"SemiBold", "Bold", "ExtraBold", "Black"}
    ruta_respaldo = RUTA_DEJAVU_BOLD if es_negrita else RUTA_DEJAVU_REGULAR
    return ImageFont.truetype(str(ruta_respaldo), tamano)


@lru_cache(maxsize=64)
def _cargar_fuente_respaldo(tamano: int, negrita: bool = True) -> ImageFont.FreeTypeFont:
    """Carga DejaVu Sans como respaldo para glifos matemáticos ausentes en Montserrat.

    Parámetros:
        tamano: Tamaño en píxeles de la fuente.
        negrita: Indica si se utiliza la variante Bold.

    Devuelve:
        Instancia ImageFont.FreeTypeFont de DejaVu Sans.
    """
    ruta = RUTA_DEJAVU_BOLD if negrita and RUTA_DEJAVU_BOLD.exists() else RUTA_DEJAVU_REGULAR
    return ImageFont.truetype(str(ruta), tamano)


@lru_cache(maxsize=32)
def cargar_fuente_mono(tamano: int, negrita: bool = False) -> ImageFont.FreeTypeFont:
    """Carga una fuente monoespaciada para el fragmento de código Python.

    Parámetros:
        tamano: Tamaño en píxeles de la fuente.
        negrita: Indica si se prefiere DejaVuSansMono-Bold.

    Devuelve:
        Instancia ImageFont.FreeTypeFont monoespaciada.
    """
    ruta = RUTA_MONO_BOLD if negrita and RUTA_MONO_BOLD.exists() else RUTA_MONO
    return ImageFont.truetype(str(ruta), tamano)


def _fuente_para_caracter(
    caracter: str,
    tamano: int,
    peso: str,
) -> ImageFont.FreeTypeFont:
    """Selecciona Montserrat si contiene el glifo o DejaVu Sans como respaldo.

    Parámetros:
        caracter: Carácter Unicode individual a dibujar.
        tamano: Tamaño en píxeles del bloque actual.
        peso: Peso tipográfico deseado.

    Devuelve:
        Fuente FreeType que garantiza la representación sin cuadros faltantes.
    """
    if RUTA_MONTSERRAT.exists():
        cmap_mont = _cargar_cmap(str(RUTA_MONTSERRAT))
        if ord(caracter) in cmap_mont:
            return cargar_fuente_sans(tamano, peso)
    es_negrita = peso in {"SemiBold", "Bold", "ExtraBold", "Black"}
    return _cargar_fuente_respaldo(tamano, negrita=es_negrita)


def _agrupar_por_fuente(
    cadena: str,
    tamano: int,
    peso: str,
) -> list[tuple[str, ImageFont.FreeTypeFont]]:
    """Agrupa caracteres consecutivos que comparten la misma fuente física.

    Minimiza las llamadas a draw.text preservando el ajuste exacto de kerning
    dentro de cada tramo homogéneo.

    Parámetros:
        cadena: Texto plano sin marcas de superíndice/subíndice.
        tamano: Tamaño en píxeles de la fuente.
        peso: Peso tipográfico solicitado.

    Devuelve:
        Lista de pares (subcadena, fuente).
    """
    if not cadena:
        return []
    tramos: list[tuple[str, ImageFont.FreeTypeFont]] = []
    acumulado: list[str] = [cadena[0]]
    fuente_actual = _fuente_para_caracter(cadena[0], tamano, peso)
    for ch in cadena[1:]:
        fuente_ch = _fuente_para_caracter(ch, tamano, peso)
        if fuente_ch is fuente_actual:
            acumulado.append(ch)
        else:
            tramos.append(("".join(acumulado), fuente_actual))
            acumulado = [ch]
            fuente_actual = fuente_ch
    tramos.append(("".join(acumulado), fuente_actual))
    return tramos


def parsear_segmentos_matematicos(expresion: str) -> list[SegmentoTexto]:
    """Descompone una expresión con sintaxis ligera ^{...} y _{...} en segmentos.

    Parámetros:
        expresion: Cadena de la ecuación con posibles marcas ^{...} o _{...}.

    Devuelve:
        Lista ordenada de SegmentoTexto con rol 'normal', 'sup' o 'sub'.
    """
    segmentos: list[SegmentoTexto] = []
    i = 0
    n = len(expresion)
    buffer: list[str] = []
    while i < n:
        if i + 1 < n and expresion[i] in {"^", "_"} and expresion[i + 1] == "{":
            if buffer:
                segmentos.append(SegmentoTexto("".join(buffer), "normal"))
                buffer.clear()
            rol = "sup" if expresion[i] == "^" else "sub"
            cierre = expresion.find("}", i + 2)
            if cierre == -1:
                buffer.append(expresion[i])
                i += 1
                continue
            contenido = expresion[i + 2 : cierre]
            segmentos.append(SegmentoTexto(contenido, rol))
            i = cierre + 1
        else:
            buffer.append(expresion[i])
            i += 1
    if buffer:
        segmentos.append(SegmentoTexto("".join(buffer), "normal"))
    return segmentos


def _medir_tramo_plano(cadena: str, tamano: int, peso: str) -> float:
    """Mide el avance horizontal total de una cadena plana con respaldo mixto.

    Parámetros:
        cadena: Texto plano sin etiquetas ^{...}/_{...}.
        tamano: Tamaño en píxeles.
        peso: Peso tipográfico.

    Devuelve:
        Ancho horizontal en píxeles (flotante).
    """
    ancho = 0.0
    for sub, fuente in _agrupar_por_fuente(cadena, tamano, peso):
        ancho += float(fuente.getlength(sub))
    return ancho


def _dibujar_tramo_plano(
    draw: ImageDraw.ImageDraw,
    x: float,
    y_baseline: float,
    cadena: str,
    tamano: int,
    peso: str,
    color: tuple[int, int, int, int] | tuple[int, int, int],
) -> float:
    """Dibuja una cadena plana alineada por línea base usando fuentes mixtas.

    Parámetros:
        draw: Lienzo ImageDraw donde renderizar.
        x: Coordenada horizontal inicial.
        y_baseline: Coordenada vertical de la línea base ('ls').
        cadena: Texto plano a dibujar.
        tamano: Tamaño en píxeles.
        peso: Peso tipográfico.
        color: Tupla RGB o RGBA del relleno.

    Devuelve:
        Avance horizontal total dibujado en píxeles.
    """
    cursor = x
    for sub, fuente in _agrupar_por_fuente(cadena, tamano, peso):
        draw.text((cursor, y_baseline), sub, font=fuente, fill=color, anchor="ls")
        cursor += float(fuente.getlength(sub))
    return cursor - x


def medir_ecuacion(expresion: str, tamano: int, peso: str = "SemiBold") -> tuple[float, float]:
    """Calcula el ancho total y la altura visual aproximada de una ecuación.

    Combina subíndices y superíndices consecutivos (como en integrales y sumas)
    para que ocupen una única columna horizontal compacta.

    Parámetros:
        expresion: Cadena de la ecuación con marcas ^{...} y _{...}.
        tamano: Tamaño base en píxeles.
        peso: Peso tipográfico principal.

    Devuelve:
        Tupla (ancho_px, alto_px).
    """
    segmentos = parsear_segmentos_matematicos(expresion)
    tam_indice = max(10, int(round(tamano * 0.64)))
    ancho_total = 0.0
    i = 0
    while i < len(segmentos):
        seg = segmentos[i]
        if seg.rol == "normal":
            ancho_total += _medir_tramo_plano(seg.texto, tamano, peso)
            i += 1
        elif (
            i + 1 < len(segmentos)
            and segmentos[i + 1].rol in {"sup", "sub"}
            and segmentos[i + 1].rol != seg.rol
        ):
            w1 = _medir_tramo_plano(seg.texto, tam_indice, peso)
            w2 = _medir_tramo_plano(segmentos[i + 1].texto, tam_indice, peso)
            ancho_total += max(w1, w2) + 2.0
            i += 2
        else:
            ancho_total += _medir_tramo_plano(seg.texto, tam_indice, peso) + 1.0
            i += 1
    alto_total = float(tamano) * 1.25
    return ancho_total, alto_total


def dibujar_ecuacion_centrada(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    expresion: str,
    tamano: int,
    color: tuple[int, int, int, int] | tuple[int, int, int],
    peso: str = "SemiBold",
) -> None:
    """Dibuja una ecuación centrada horizontal y verticalmente alrededor de (cx, cy).

    Parámetros:
        draw: Lienzo ImageDraw sobre el que se dibuja.
        cx: Centro horizontal en píxeles.
        cy: Centro vertical en píxeles.
        expresion: Cadena con posible notación ^{...} y _{...}.
        tamano: Tamaño base en píxeles.
        color: Color RGB o RGBA del texto.
        peso: Peso tipográfico de la fuente.

    Devuelve:
        None.
    """
    ancho, _ = medir_ecuacion(expresion, tamano, peso)
    cursor_x = cx - ancho / 2.0
    baseline = cy + tamano * 0.34
    tam_indice = max(10, int(round(tamano * 0.64)))
    offset_sup = -tamano * 0.38
    offset_sub = tamano * 0.22

    segmentos = parsear_segmentos_matematicos(expresion)
    i = 0
    while i < len(segmentos):
        seg = segmentos[i]
        if seg.rol == "normal":
            cursor_x += _dibujar_tramo_plano(draw, cursor_x, baseline, seg.texto, tamano, peso, color)
            i += 1
        elif (
            i + 1 < len(segmentos)
            and segmentos[i + 1].rol in {"sup", "sub"}
            and segmentos[i + 1].rol != seg.rol
        ):
            sub_seg = seg if seg.rol == "sub" else segmentos[i + 1]
            sup_seg = seg if seg.rol == "sup" else segmentos[i + 1]
            w_sub = _dibujar_tramo_plano(
                draw, cursor_x, baseline + offset_sub, sub_seg.texto, tam_indice, peso, color
            )
            w_sup = _dibujar_tramo_plano(
                draw, cursor_x, baseline + offset_sup, sup_seg.texto, tam_indice, peso, color
            )
            cursor_x += max(w_sub, w_sup) + 2.0
            i += 2
        else:
            dy = offset_sup if seg.rol == "sup" else offset_sub
            cursor_x += _dibujar_tramo_plano(
                draw, cursor_x, baseline + dy, seg.texto, tam_indice, peso, color
            ) + 1.0
            i += 1


def dibujar_texto_plano(
    draw: ImageDraw.ImageDraw,
    pos: tuple[float, float],
    texto: str,
    tamano: int,
    color: tuple[int, int, int, int] | tuple[int, int, int],
    peso: str = "Bold",
    anchor: str = "mm",
) -> None:
    """Dibuja texto plano español/matemático con Montserrat y respaldo automático.

    Calcula la posición de la línea base según el ancla solicitada ('mm', 'lm' o 'la')
    y renderiza carácter a carácter con agrupación por fuente.

    Parámetros:
        draw: Lienzo ImageDraw donde dibujar.
        pos: Coordenada (x, y) de referencia según el ancla.
        texto: Cadena de texto a dibujar.
        tamano: Tamaño en píxeles.
        color: Tupla RGB o RGBA.
        peso: Peso tipográfico de Montserrat.
        anchor: Ancla simplificada ('mm' centrado, 'lm' izquierda-centro, 'la' izquierda-arriba).

    Devuelve:
        None.
    """
    ancho = _medir_tramo_plano(texto, tamano, peso)
    x, y = pos
    if anchor == "mm":
        x_ini = x - ancho / 2.0
        y_base = y + tamano * 0.34
    elif anchor == "lm":
        x_ini = x
        y_base = y + tamano * 0.34
    else:
        x_ini = x
        y_base = y + tamano * 0.85
    _dibujar_tramo_plano(draw, x_ini, y_base, texto, tamano, peso, color)


def medir_ancho_plano(texto: str, tamano: int, peso: str = "Bold") -> float:
    """Devuelve el ancho horizontal en píxeles de una cadena de texto plano.

    Parámetros:
        texto: Cadena de texto a medir.
        tamano: Tamaño en píxeles.
        peso: Peso tipográfico.

    Devuelve:
        Ancho en píxeles.
    """
    return _medir_tramo_plano(texto, tamano, peso)
