"""Motor de íconos vectoriales de alta definición (anti-aliasing por supermuestreo) para Alfa Gas.

Todos los íconos de interfaz se dibujan en un sistema de coordenadas vectoriales uniforme
(viewBox 24x24, estilo Lucide/Feather) con el mismo grosor de trazo, esquinas redondeadas
y márgenes ópticos idénticos, para garantizar uniformidad y nitidez en pantallas estándar y HiDPI.
"""

import math
import os
from functools import lru_cache
from PIL import Image, ImageDraw
import customtkinter as ctk
from core.paths import LOGO_PATH

try:
    _RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:
    _RESAMPLE = Image.LANCZOS


class _VectorCanvas:
    """Lienzo vectorial sobre viewBox 0..24 con supermuestreo para trazos nítidos."""

    def __init__(self, viewbox=24.0, super_size=256):
        self.viewbox = float(viewbox)
        self.super_size = int(super_size)
        self.scale = self.super_size / self.viewbox
        self.img = Image.new("RGBA", (self.super_size, self.super_size), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.img)

    def _p(self, x, y):
        return (x * self.scale, y * self.scale)

    def _r(self, v):
        return v * self.scale

    def circle_fill(self, cx, cy, r, color):
        x0, y0 = self._p(cx - r, cy - r)
        x1, y1 = self._p(cx + r, cy + r)
        self.draw.ellipse([x0, y0, x1, y1], fill=color)

    def circle_stroke(self, cx, cy, r, color, width=2.0):
        x0, y0 = self._p(cx - r, cy - r)
        x1, y1 = self._p(cx + r, cy + r)
        w = max(1, int(round(self._r(width))))
        self.draw.ellipse([x0, y0, x1, y1], outline=color, width=w)

    def rounded_rect_fill(self, x0, y0, x1, y1, radius, color):
        r_safe = min(radius, max(0.0, (x1 - x0) * 0.45), max(0.0, (y1 - y0) * 0.45))
        self.draw.rounded_rectangle(
            [self._p(x0, y0), self._p(x1, y1)],
            radius=int(self._r(r_safe)),
            fill=color,
        )

    def rounded_rect_stroke(self, x0, y0, x1, y1, radius, color, width=2.0):
        w = max(1, int(round(self._r(width))))
        r_safe = min(radius, max(0.0, (x1 - x0) * 0.45), max(0.0, (y1 - y0) * 0.45))
        self.draw.rounded_rectangle(
            [self._p(x0, y0), self._p(x1, y1)],
            radius=int(self._r(r_safe)),
            outline=color,
            width=w,
        )

    def polygon_fill(self, pts, color):
        self.draw.polygon([self._p(x, y) for x, y in pts], fill=color)

    def stroke_path(self, pts, color, width=2.0, closed=False):
        """Dibuja una polilínea con extremos y uniones perfectamente redondeadas."""
        if not pts:
            return
        scaled = [self._p(x, y) for x, y in pts]
        if closed and len(scaled) > 2:
            scaled.append(scaled[0])
        w = max(1, int(round(self._r(width))))
        r = w / 2.0

        if len(scaled) == 1:
            x, y = scaled[0]
            self.draw.ellipse([x - r, y - r, x + r, y + r], fill=color)
            return

        for i in range(len(scaled) - 1):
            p1 = scaled[i]
            p2 = scaled[i + 1]
            self.draw.line([p1, p2], fill=color, width=w)

        for x, y in scaled:
            self.draw.ellipse([x - r, y - r, x + r, y + r], fill=color)

    def stroke_arc(self, cx, cy, rx, ry, deg_start, deg_end, color, width=2.0, steps=40):
        pts = []
        for i in range(steps + 1):
            t = deg_start + (deg_end - deg_start) * (i / steps)
            rad = math.radians(t)
            pts.append((cx + rx * math.cos(rad), cy + ry * math.sin(rad)))
        self.stroke_path(pts, color, width=width)

    def stroke_quad_bezier(self, p0, p1, p2, color, width=2.0, steps=32):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
            y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.stroke_path(pts, color, width=width)

    def stroke_cubic_bezier(self, p0, p1, p2, p3, color, width=2.0, steps=36):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = (mt**3) * p0[0] + 3 * (mt**2) * t * p1[0] + 3 * mt * (t**2) * p2[0] + (t**3) * p3[0]
            y = (mt**3) * p0[1] + 3 * (mt**2) * t * p1[1] + 3 * mt * (t**2) * p2[1] + (t**3) * p3[1]
            pts.append((x, y))
        self.stroke_path(pts, color, width=width)

    def finish(self, output_px=128):
        if output_px and output_px != self.super_size:
            return self.img.resize((output_px, output_px), _RESAMPLE)
        return self.img


# ----------------------------------------------------------------------
# Trazados vectoriales (viewBox 24x24, grosor uniforme 2.15)
# ----------------------------------------------------------------------
@lru_cache(maxsize=128)
def _dibujar_ui_icono(nombre, color):
    c = _VectorCanvas(viewbox=24.0, super_size=256)
    sw = 2.15

    if nombre == "home":
        c.stroke_path([(3, 10.5), (12, 3), (21, 10.5)], color, sw)
        c.stroke_path([(5.5, 9.2), (5.5, 20.5), (18.5, 20.5), (18.5, 9.2)], color, sw)
        c.stroke_path([(9.5, 20.5), (9.5, 14), (14.5, 14), (14.5, 20.5)], color, sw)

    elif nombre == "logout":
        c.stroke_path([(10, 4), (5.5, 4), (4.5, 5), (4.5, 19), (5.5, 20), (10, 20)], color, sw)
        c.stroke_path([(10, 12), (20, 12)], color, sw)
        c.stroke_path([(16, 8), (20, 12), (16, 16)], color, sw)

    elif nombre == "settings":
        c.circle_stroke(12, 12, 3.3, color, sw)
        c.circle_stroke(12, 12, 6.6, color, sw)
        for ang in range(0, 360, 45):
            rad = math.radians(ang)
            x1 = 12 + 6.7 * math.cos(rad)
            y1 = 12 + 6.7 * math.sin(rad)
            x2 = 12 + 9.4 * math.cos(rad)
            y2 = 12 + 9.4 * math.sin(rad)
            c.stroke_path([(x1, y1), (x2, y2)], color, width=2.4)

    elif nombre == "user":
        c.circle_stroke(12, 8, 3.8, color, sw)
        c.stroke_arc(12, 20.5, 7.2, 6.2, 195, 345, color, sw)

    elif nombre == "users":
        c.circle_stroke(9, 8.2, 3.2, color, sw)
        c.stroke_arc(9, 19.8, 6.0, 5.2, 195, 345, color, sw)
        c.circle_stroke(16.2, 9.2, 2.5, color, sw * 0.92)
        c.stroke_arc(16.2, 19.6, 4.8, 4.4, 240, 345, color, sw * 0.92)

    elif nombre == "plus":
        c.stroke_path([(12, 4.5), (12, 19.5)], color, sw + 0.3)
        c.stroke_path([(4.5, 12), (19.5, 12)], color, sw + 0.3)

    elif nombre == "edit":
        c.stroke_path([(4, 20), (5.2, 15.3), (15.8, 4.7), (19.3, 8.2), (8.7, 18.8)], color, sw, closed=True)
        c.stroke_path([(13.8, 6.7), (17.3, 10.2)], color, sw)

    elif nombre == "refresh":
        c.stroke_arc(12, 12, 7.2, 7.2, -55, 235, color, sw)
        c.stroke_path([(17.2, 4.8), (18.4, 8.6), (14.4, 8.8)], color, sw)

    elif nombre == "search":
        c.circle_stroke(10.5, 10.5, 6.2, color, sw)
        c.stroke_path([(15.2, 15.2), (20.2, 20.2)], color, sw + 0.25)

    elif nombre == "download":
        c.stroke_path([(12, 3.8), (12, 15.2)], color, sw)
        c.stroke_path([(7.6, 11.2), (12, 15.6), (16.4, 11.2)], color, sw)
        c.stroke_path([(4.5, 16.5), (4.5, 19.8), (19.5, 19.8), (19.5, 16.5)], color, sw)

    elif nombre == "check":
        c.stroke_path([(4.5, 12.8), (9.6, 17.8), (19.5, 6.8)], color, sw + 0.35)

    elif nombre == "ban":
        c.circle_stroke(12, 12, 8.0, color, sw)
        c.stroke_path([(6.4, 6.4), (17.6, 17.6)], color, sw)

    elif nombre == "lock":
        c.rounded_rect_stroke(5, 11, 19, 20.5, 2.2, color, sw)
        c.stroke_arc(12, 11, 4.2, 5.2, 180, 360, color, sw)
        c.circle_fill(12, 15.6, 1.35, color)

    elif nombre == "eye":
        c.stroke_quad_bezier((2.8, 12), (12, 4.5), (21.2, 12), color, sw)
        c.stroke_quad_bezier((2.8, 12), (12, 19.5), (21.2, 12), color, sw)
        c.circle_stroke(12, 12, 2.7, color, sw)

    elif nombre == "eye_off":
        c.stroke_quad_bezier((2.8, 12), (12, 4.5), (21.2, 12), color, sw)
        c.stroke_quad_bezier((2.8, 12), (12, 19.5), (21.2, 12), color, sw)
        c.circle_stroke(12, 12, 2.6, color, sw)
        c.stroke_path([(4.2, 4.2), (19.8, 19.8)], color, sw + 0.2)

    elif nombre == "phone":
        c.rounded_rect_stroke(6.5, 2.8, 17.5, 21.2, 2.4, color, sw)
        c.stroke_path([(10.5, 17.8), (13.5, 17.8)], color, sw)

    elif nombre == "send":
        c.stroke_path([(3.5, 11.2), (20.2, 4.0), (14.2, 20.4), (11.2, 13.4)], color, sw, closed=True)
        c.stroke_path([(11.2, 13.4), (20.0, 4.2)], color, sw * 0.9)

    elif nombre == "dollar":
        c.stroke_path([(12, 3.0), (12, 21.0)], color, sw)
        c.stroke_cubic_bezier((16.4, 7.6), (15.5, 5.2), (8.2, 5.2), (8.0, 8.6), color, sw)
        c.stroke_cubic_bezier((8.0, 8.6), (8.0, 12.2), (16.4, 11.8), (16.4, 15.5), color, sw)
        c.stroke_cubic_bezier((16.4, 15.5), (16.4, 18.8), (8.6, 18.8), (7.6, 16.4), color, sw)

    elif nombre == "save":
        c.stroke_path([(4.5, 4.0), (16.5, 4.0), (19.8, 7.3), (19.8, 20.0), (4.5, 20.0)], color, sw, closed=True)
        c.stroke_path([(8.0, 4.0), (8.0, 9.2), (14.8, 9.2), (14.8, 4.0)], color, sw * 0.9)
        c.stroke_path([(7.6, 20.0), (7.6, 13.8), (16.4, 13.8), (16.4, 20.0)], color, sw * 0.9)

    elif nombre == "calendar":
        c.rounded_rect_stroke(3.8, 5.4, 20.2, 20.2, 2.2, color, sw)
        c.stroke_path([(3.8, 10.2), (20.2, 10.2)], color, sw)
        c.stroke_path([(8.2, 3.2), (8.2, 7.0)], color, sw)
        c.stroke_path([(15.8, 3.2), (15.8, 7.0)], color, sw)
        c.circle_fill(8.5, 14.5, 1.1, color)
        c.circle_fill(12.0, 14.5, 1.1, color)
        c.circle_fill(15.5, 14.5, 1.1, color)

    elif nombre == "close":
        c.stroke_path([(6.0, 6.0), (18.0, 18.0)], color, sw + 0.2)
        c.stroke_path([(18.0, 6.0), (6.0, 18.0)], color, sw + 0.2)

    elif nombre == "chevron_left":
        c.stroke_path([(14.8, 5.5), (8.4, 12.0), (14.8, 18.5)], color, sw + 0.3)

    elif nombre == "chevron_right":
        c.stroke_path([(9.2, 5.5), (15.6, 12.0), (9.2, 18.5)], color, sw + 0.3)

    elif nombre == "chevron_down":
        c.stroke_path([(6.0, 9.2), (12.0, 15.4), (18.0, 9.2)], color, sw + 0.35)

    elif nombre == "type":
        # Ícono tipográfico "Aa" / tamaño de fuente
        c.stroke_path([(4.2, 6.2), (4.2, 4.6), (17.8, 4.6), (17.8, 6.2)], color, sw)
        c.stroke_path([(11.0, 4.6), (11.0, 19.4)], color, sw)
        c.stroke_path([(7.8, 19.4), (14.2, 19.4)], color, sw)
        c.stroke_path([(18.6, 11.5), (18.6, 19.4)], color, sw * 0.85)
        c.stroke_path([(16.2, 13.6), (18.6, 11.2), (21.0, 13.6)], color, sw * 0.85)

    elif nombre == "flame":
        c.stroke_cubic_bezier((12.0, 3.0), (16.5, 8.0), (18.5, 12.0), (17.2, 16.5), color, sw)
        c.stroke_cubic_bezier((17.2, 16.5), (16.0, 20.5), (8.0, 20.5), (6.8, 16.5), color, sw)
        c.stroke_cubic_bezier((6.8, 16.5), (5.5, 12.0), (8.0, 8.0), (12.0, 3.0), color, sw)

    elif nombre == "database":
        c.stroke_arc(12, 6.2, 7.2, 2.4, 0, 360, color, sw)
        c.stroke_path([(4.8, 6.2), (4.8, 17.8)], color, sw)
        c.stroke_path([(19.2, 6.2), (19.2, 17.8)], color, sw)
        c.stroke_arc(12, 12.0, 7.2, 2.4, 0, 180, color, sw)
        c.stroke_arc(12, 17.8, 7.2, 2.4, 0, 180, color, sw)

    else:
        c.circle_stroke(12, 12, 7.0, color, sw)

    return c.finish(output_px=128)


@lru_cache(maxsize=512)
def obtener_icono(nombre, color="#FFFFFF", tamano=20):
    """Devuelve un CTkImage vectorial anti-aliased y cacheado de tamaño uniforme."""
    tam = max(10, int(round(tamano)))
    img = _dibujar_ui_icono(nombre, color)
    ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(tam, tam))
    ctk_img._icono_meta = ("ui", nombre, color, tam)
    return ctk_img


# ----------------------------------------------------------------------
# Íconos vectoriales de tarjetas del Menú Principal (duotono con insignia uniforme)
# ----------------------------------------------------------------------
@lru_cache(maxsize=16)
def _dibujar_icono_menu(clave):
    c = _VectorCanvas(viewbox=100.0, super_size=512)

    fondos = {
        "clientes": ("#EBF5FB", "#AED6F1"),
        "pedidos": ("#FEF5E7", "#FAD7A0"),
        "reportes": ("#E8F6F3", "#A3E4D7"),
        "alertas": ("#FDEDEC", "#F5B7B1"),
        "historial": ("#EAFAF1", "#ABEBC6"),
        "productos": ("#E9F7EF", "#A9DFBF"),
    }
    bg_color, border_color = fondos.get(clave, ("#EEF4F0", "#B8CEBE"))

    # Insignia exterior uniforme (misma geometría y peso visual para los 6 módulos)
    c.rounded_rect_fill(6, 6, 94, 94, 24, bg_color)
    c.rounded_rect_stroke(6, 6, 94, 94, 24, border_color, width=2.4)

    if clave == "clientes":
        # Usuario secundario (derecha)
        c.circle_fill(65, 37, 10.5, "#5DADE2")
        c.stroke_arc(65, 75, 18, 17, 195, 345, "#5DADE2", width=7.5)
        c.polygon_fill([(49, 73), (81, 73), (78, 63), (52, 63)], "#5DADE2")
        # Usuario principal (izquierda, más prominente)
        c.circle_fill(41, 35, 12.5, "#1F618D")
        c.stroke_arc(41, 76, 21.5, 20.5, 190, 350, "#1F618D", width=9.0)
        c.polygon_fill([(22, 74), (60, 74), (56, 61), (26, 61)], "#1F618D")

    elif clave == "pedidos":
        # Caja isométrica vectorial con proporciones limpias
        c.polygon_fill([(50, 20), (80, 34), (50, 48), (20, 34)], "#F5B041")
        c.polygon_fill([(20, 34), (50, 48), (50, 80), (20, 66)], "#E67E22")
        c.polygon_fill([(80, 34), (50, 48), (50, 80), (80, 66)], "#CA6F1E")
        # Cinta superior
        c.polygon_fill([(34, 27), (66, 41), (59, 44.5), (27, 30.5)], "#FEF9E7")
        # Contornos nítidos
        c.stroke_path([(50, 20), (80, 34), (80, 66), (50, 80), (20, 66), (20, 34)], "#9C4A0A", width=2.4, closed=True)
        c.stroke_path([(20, 34), (50, 48), (80, 34)], "#9C4A0A", width=2.4)
        c.stroke_path([(50, 48), (50, 80)], "#9C4A0A", width=2.4)

    elif clave == "reportes":
        # Barras ascendentes con bordes redondeados y línea de tendencia
        c.rounded_rect_fill(23, 56, 36, 77, 4, "#2980B9")
        c.rounded_rect_fill(43, 42, 56, 77, 4, "#E67E22")
        c.rounded_rect_fill(63, 27, 76, 77, 4, "#214328")
        c.stroke_path([(18, 78), (82, 78)], "#2C3E50", width=3.6)
        c.stroke_path([(23, 43), (44, 30), (69, 20)], "#1E8449", width=3.0)
        c.stroke_path([(62, 18), (70, 20), (67, 27)], "#1E8449", width=3.0)

    elif clave == "alertas":
        # Triángulo de alerta con vértices suavizados
        pts = [(50, 21), (81, 76), (19, 76)]
        c.polygon_fill(pts, "#E74C3C")
        c.stroke_path(pts, "#C0392B", width=5.5, closed=True)
        c.polygon_fill([(50, 25), (77, 73), (23, 73)], "#E74C3C")
        # Signo de exclamación nítido
        c.stroke_path([(50, 40), (50, 57)], "#FFFFFF", width=6.2)
        c.circle_fill(50, 66.5, 3.6, "#FFFFFF")

    elif clave == "historial":
        # Documento limpio + sello de verificación verde
        c.rounded_rect_fill(24, 19, 67, 79, 7, "#FFFFFF")
        c.rounded_rect_stroke(24, 19, 67, 79, 7, "#2C3E50", width=3.0)
        c.stroke_path([(34, 33), (57, 33)], "#214328", width=4.0)
        c.stroke_path([(34, 45), (57, 45)], "#7F8C8D", width=3.6)
        c.stroke_path([(34, 57), (48, 57)], "#7F8C8D", width=3.6)
        # Insignia check
        c.circle_fill(67, 67, 16, "#FFFFFF")
        c.circle_fill(67, 67, 13.5, "#27AE60")
        c.stroke_path([(60.5, 67.5), (65.0, 72.0), (74.0, 62.0)], "#FFFFFF", width=4.0)

    elif clave == "productos":
        # Cilindro de gas LP estilizado + flama vectorial
        c.rounded_rect_fill(29, 20, 51, 28, 3.5, "#18321E")
        c.rounded_rect_fill(37, 26, 43, 33, 2, "#566573")
        c.rounded_rect_fill(21, 32, 59, 77, 13, "#214328")
        c.rounded_rect_fill(21, 49, 59, 58, 2, "#2E7D32")
        c.rounded_rect_fill(27, 74, 53, 81, 3.5, "#18321E")
        # Flama naranja/dorada nítida a la derecha
        c.polygon_fill([(70, 39), (83, 60), (79, 77), (61, 77), (57, 60)], "#E67E22")
        c.circle_fill(70, 68, 11.2, "#E67E22")
        c.polygon_fill([(70, 50), (77, 64), (74, 75), (66, 75), (63, 64)], "#F4D03F")
        c.circle_fill(70, 69, 6.2, "#F4D03F")

    return c.finish(output_px=256)


@lru_cache(maxsize=32)
def obtener_icono_menu(clave, tamano=82):
    """Devuelve un ícono vectorial de alta calidad para las tarjetas del menú principal."""
    tam = max(32, int(round(tamano)))
    img = _dibujar_icono_menu(clave)
    ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(tam, tam))
    ctk_img._icono_meta = ("menu", clave, tam)
    return ctk_img


@lru_cache(maxsize=1)
def _cargar_imagen_logo():
    if not os.path.exists(LOGO_PATH):
        return None
    return Image.open(LOGO_PATH).copy()


@lru_cache(maxsize=8)
def obtener_logo_alfa(ancho=209, alto=71):
    """Devuelve el logo de Alfa Gas en caché compartida para evitar leer el PNG en cada vista."""
    img = _cargar_imagen_logo()
    if img is None:
        return None
    return ctk.CTkImage(light_image=img, dark_image=img, size=(ancho, alto))

