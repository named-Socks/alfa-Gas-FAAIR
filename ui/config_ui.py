"""Gestión persistente del tamaño de fuente e íconos para Alfa Gas.

Ajusta la tipografía y el tamaño de los íconos vectoriales en vistas, modales y tablas Treeview
sin modificar la estructura visual ni generar parpadeos al cambiar de escala.
"""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import json
import os
import sys
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from core.paths import CONFIG_DIR, UI_CONFIG_PATH
from ui.iconos import obtener_icono, obtener_icono_menu

_RUTA_CONFIG = UI_CONFIG_PATH

OPCIONES_FUENTE = {
    "pequena": {"etiqueta": "Pequeña", "delta": -2, "escala_icono": 0.88, "descripcion": "Compacta (-2 pt)"},
    "normal": {"etiqueta": "Normal", "delta": 0, "escala_icono": 1.00, "descripcion": "Estándar (predeterminada)"},
    "mediana": {"etiqueta": "Mediana", "delta": 1, "escala_icono": 1.15, "descripcion": "Lectura cómoda (+1 pt)"},
    "grande": {"etiqueta": "Grande", "delta": 2, "escala_icono": 1.30, "descripcion": "Máxima legibilidad (+2 pt)"},
}

_CLAVE_POR_DEFECTO = "normal"
_clave_actual = _CLAVE_POR_DEFECTO
_cargado = False
_user32 = None


def _obtener_user32():
    global _user32
    if _user32 is not None:
        return _user32
    if sys.platform != "win32":
        return None
    try:
        u32 = ctypes.windll.user32
        u32.GetParent.argtypes = [wintypes.HWND]
        u32.GetParent.restype = wintypes.HWND
        u32.LockWindowUpdate.argtypes = [wintypes.HWND]
        u32.LockWindowUpdate.restype = wintypes.BOOL
        u32.RedrawWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
        u32.RedrawWindow.restype = wintypes.BOOL
        _user32 = u32
    except Exception:
        _user32 = None
    return _user32


@contextmanager
def pausar_redibujo(ventana):
    """Agrupa múltiples actualizaciones visuales en un solo repintado sin parpadeo (Windows)."""
    u32 = _obtener_user32()
    if u32 is None or ventana is None:
        yield
        return

    bloqueado = False
    hwnd = 0
    try:
        if ventana.winfo_exists() and ventana.winfo_ismapped():
            wid = ventana.winfo_id()
            hwnd = u32.GetParent(wid) or wid
            if hwnd and u32.LockWindowUpdate(hwnd):
                bloqueado = True
    except Exception:
        bloqueado = False

    try:
        yield
        if bloqueado and ventana.winfo_exists():
            ventana.update_idletasks()
    finally:
        if bloqueado:
            try:
                u32.LockWindowUpdate(0)
                # RDW_INVALIDATE (0x1) | RDW_ERASE (0x4) | RDW_ALLCHILDREN (0x80) | RDW_UPDATENOW (0x100)
                u32.RedrawWindow(hwnd, None, None, 0x0001 | 0x0004 | 0x0080 | 0x0100)
            except Exception:
                pass


def cargar_config_ui():
    """Lee la preferencia de tamaño de fuente desde ui_config.json."""
    global _clave_actual, _cargado
    _cargado = True
    try:
        if os.path.exists(_RUTA_CONFIG):
            with open(_RUTA_CONFIG, "r", encoding="utf-8") as f:
                data = json.load(f)
            clave = data.get("tamano_fuente", _CLAVE_POR_DEFECTO)
            if clave in OPCIONES_FUENTE:
                _clave_actual = clave
                return _clave_actual
    except Exception:
        pass
    _clave_actual = _CLAVE_POR_DEFECTO
    return _clave_actual


def guardar_config_ui(clave):
    """Guarda la preferencia de tamaño de fuente en ui_config.json."""
    global _clave_actual, _cargado
    if clave not in OPCIONES_FUENTE:
        clave = _CLAVE_POR_DEFECTO
    _clave_actual = clave
    _cargado = True
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(_RUTA_CONFIG, "w", encoding="utf-8") as f:
            json.dump({"tamano_fuente": _clave_actual}, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def obtener_clave_fuente():
    if not _cargado:
        cargar_config_ui()
    return _clave_actual


def obtener_delta_fuente():
    return OPCIONES_FUENTE[obtener_clave_fuente()]["delta"]


def obtener_escala_icono():
    return OPCIONES_FUENTE[obtener_clave_fuente()]["escala_icono"]


def fuente_escalada(tamano_base, peso=None, familia="Arial", max_delta=None):
    """Devuelve una tupla de fuente escalada de forma segura."""
    delta = obtener_delta_fuente()
    if max_delta is not None and delta > max_delta:
        delta = max_delta
    nuevo_tam = max(10, int(round(tamano_base + delta)))
    if peso:
        return (familia, nuevo_tam, peso)
    return (familia, nuevo_tam)


def _extraer_fuente_base(font_obj):
    """Normaliza una fuente de CustomTkinter o tupla a (familia, tamano, peso, slant)."""
    if font_obj is None:
        return None
    if isinstance(font_obj, ctk.CTkFont):
        fam = font_obj.cget("family") or "Arial"
        size = int(font_obj.cget("size") or 14)
        weight = font_obj.cget("weight") or "normal"
        slant = font_obj.cget("slant") or "roman"
        return (fam, size, weight, slant)
    if isinstance(font_obj, (tuple, list)) and len(font_obj) >= 2:
        fam = font_obj[0] or "Arial"
        try:
            size = int(font_obj[1])
        except (TypeError, ValueError):
            return None
        estilo = " ".join(str(x).lower() for x in font_obj[2:])
        weight = "bold" if "bold" in estilo else "normal"
        slant = "italic" if "italic" in estilo else "roman"
        return (fam, size, weight, slant)
    return None


def _tupla_desde_base(base, delta, max_tam=None):
    fam, size, weight, slant = base
    nuevo = max(10, int(round(size + delta)))
    if max_tam is not None:
        nuevo = min(nuevo, max_tam)
    extras = []
    if weight == "bold":
        extras.append("bold")
    if slant == "italic":
        extras.append("italic")
    if extras:
        return (fam, nuevo, " ".join(extras))
    return (fam, nuevo)


def _escala_desde_delta(delta):
    for info in OPCIONES_FUENTE.values():
        if info["delta"] == delta:
            return info["escala_icono"]
    return max(0.85, min(1.35, 1.0 + delta * 0.12))


def _aplicar_en_widget(widget, delta, escala_icono):
    # Widgets que optan por no escalar (ej. botones de vista previa fija)
    if getattr(widget, "_ignorar_escala_fuente", False):
        return

    # 1. Tablas Treeview: actualiza únicamente el tag de fila seleccionada (el estilo global lo actualiza aplicar_en_app)
    if isinstance(widget, ttk.Treeview):
        try:
            tam_tabla = max(10, 13 + delta)
            if getattr(widget, "_tam_tag_sel", None) != tam_tabla:
                widget.tag_configure("fila_seleccionada", font=("Arial", tam_tabla, "bold"))
                widget._tam_tag_sel = tam_tabla
        except Exception:
            pass
        return

    # 2. ComboBuscable: actualiza la fuente del menú desplegable
    if hasattr(widget, "_dropdown_font"):
        if not hasattr(widget, "_dropdown_fuente_base"):
            widget._dropdown_fuente_base = _extraer_fuente_base(widget._dropdown_font)
        if widget._dropdown_fuente_base is not None:
            widget._dropdown_font = _tupla_desde_base(widget._dropdown_fuente_base, delta)

    # 3. Widgets CustomTkinter con propiedad font y/o image vectorial
    if isinstance(widget, ctk.CTkBaseClass):
        cambios = {}

        try:
            fuente_actual = widget.cget("font")
        except Exception:
            fuente_actual = None

        if fuente_actual is not None:
            if not hasattr(widget, "_fuente_base"):
                widget._fuente_base = _extraer_fuente_base(fuente_actual)

            base = widget._fuente_base
            if base is not None:
                # En botones compactos con ancho fijo reducido, limita el crecimiento a +1 pt
                # para evitar cualquier recorte o cambio en la estructura de las barras.
                delta_efectivo = delta
                if isinstance(widget, ctk.CTkButton) and delta > 1:
                    try:
                        w_actual = widget.cget("width")
                        if isinstance(w_actual, (int, float)) and 0 < w_actual <= 135:
                            delta_efectivo = 1
                    except Exception:
                        pass

                nueva_tupla = _tupla_desde_base(base, delta_efectivo)
                if getattr(widget, "_fuente_aplicada", None) != nueva_tupla:
                    cambios["font"] = nueva_tupla

        if isinstance(widget, (ctk.CTkButton, ctk.CTkLabel)):
            try:
                img_actual = widget.cget("image")
            except Exception:
                img_actual = None

            meta = getattr(img_actual, "_icono_meta", None) if img_actual is not None else None
            if meta is not None:
                base_icono = getattr(widget, "_icono_base", None)
                if base_icono is None or base_icono[:-1] != meta[:-1]:
                    widget._icono_base = meta
                    base_icono = meta

                escala_ef = escala_icono
                if isinstance(widget, ctk.CTkButton) and escala_ef > 1.18:
                    try:
                        w_actual = widget.cget("width")
                        txt_actual = (widget.cget("text") or "").strip()
                        if txt_actual and isinstance(w_actual, (int, float)) and 0 < w_actual <= 135:
                            escala_ef = 1.18
                    except Exception:
                        pass

                tipo = base_icono[0]
                if tipo == "ui":
                    _, nombre, color, tam_base = base_icono
                    nuevo_tam = max(12, int(round(tam_base * escala_ef)))
                    nueva_img = obtener_icono(nombre, color, nuevo_tam)
                elif tipo == "menu":
                    _, clave, tam_base = base_icono
                    nuevo_tam = max(48, int(round(tam_base * escala_ef)))
                    nueva_img = obtener_icono_menu(clave, nuevo_tam)
                else:
                    nueva_img = None

                if nueva_img is not None and nueva_img is not img_actual:
                    cambios["image"] = nueva_img

        if cambios:
            try:
                widget.configure(**cambios)
                if "font" in cambios:
                    widget._fuente_aplicada = cambios["font"]
            except Exception:
                pass


def aplicar_fuente_en_arbol(raiz, delta=None, escala_icono=None):
    """Recorre recursivamente un contenedor o ventana y escala fuentes e íconos."""
    if delta is None:
        delta = obtener_delta_fuente()
    if escala_icono is None:
        escala_icono = _escala_desde_delta(delta)
    if raiz is None:
        return

    try:
        if not raiz.winfo_exists():
            return
    except Exception:
        return

    _aplicar_en_widget(raiz, delta, escala_icono)
    try:
        hijos = raiz.winfo_children()
    except Exception:
        return

    for hijo in hijos:
        aplicar_fuente_en_arbol(hijo, delta, escala_icono)


def aplicar_estilo_tablas_con_fuente(delta=None):
    """Actualiza solo las fuentes de ttk.Treeview manteniendo intacto rowheight y padding."""
    if delta is None:
        delta = obtener_delta_fuente()
    tam = max(10, 13 + delta)
    style = ttk.Style()
    style.configure("Treeview", font=("Arial", tam))
    style.configure("Treeview.Heading", font=("Arial", tam, "bold"))


def aplicar_fuente_global(app, clave=None):
    """Guarda (si se indica) y aplica el tamaño de fuente e íconos sin parpadeo."""
    clave_previa = obtener_clave_fuente()
    if clave is not None:
        if clave == clave_previa:
            return
        guardar_config_ui(clave)

    clave_nueva = obtener_clave_fuente()
    delta = obtener_delta_fuente()
    escala_icono = obtener_escala_icono()

    try:
        from ui.widgets import ComboBuscable
        ComboBuscable.cerrar_todos()
    except Exception:
        pass

    aplicar_estilo_tablas_con_fuente(delta)

    with pausar_redibujo(app):
        vista_actual = getattr(app, "_vista_actual", None)
        if vista_actual is not None:
            aplicar_fuente_en_arbol(vista_actual, delta, escala_icono)
            vista_actual._clave_fuente_aplicada = clave_nueva
            # También actualiza cualquier modal Toplevel abierto
            try:
                for hijo in app.winfo_children():
                    if isinstance(hijo, (tk.Toplevel, ctk.CTkToplevel)):
                        aplicar_fuente_en_arbol(hijo, delta, escala_icono)
            except Exception:
                pass
        else:
            aplicar_fuente_en_arbol(app, delta, escala_icono)
