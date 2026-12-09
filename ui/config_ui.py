"""Gestión persistente del tamaño de fuente para Alfa Gas.

Ajusta exclusivamente la tipografía en vistas, modales y tablas Treeview
sin modificar la geometría, anchos de columna, alturas de fila ni estructura visual.
"""

import json
import os
from tkinter import ttk
import customtkinter as ctk
from core.paths import CONFIG_DIR, UI_CONFIG_PATH

_RUTA_CONFIG = UI_CONFIG_PATH

OPCIONES_FUENTE = {
    "pequena": {"etiqueta": "Pequeña", "delta": -2, "descripcion": "Compacta (-2 pt)"},
    "normal": {"etiqueta": "Normal", "delta": 0, "descripcion": "Estándar (predeterminada)"},
    "mediana": {"etiqueta": "Mediana", "delta": 1, "descripcion": "Lectura cómoda (+1 pt)"},
    "grande": {"etiqueta": "Grande", "delta": 2, "descripcion": "Máxima legibilidad (+2 pt)"},
}

_CLAVE_POR_DEFECTO = "normal"
_clave_actual = _CLAVE_POR_DEFECTO
_cargado = False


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


def _aplicar_en_widget(widget, delta):
    # Widgets que optan por no escalar (ej. botones de vista previa fija)
    if getattr(widget, "_ignorar_escala_fuente", False):
        return

    # 1. Tablas Treeview: actualiza únicamente el tag de fila seleccionada (el estilo global lo actualiza aplicar_en_app)
    if isinstance(widget, ttk.Treeview):
        try:
            tam_tabla = max(10, 13 + delta)
            widget.tag_configure("fila_seleccionada", font=("Arial", tam_tabla, "bold"))
        except Exception:
            pass
        return

    # 2. ComboBuscable: actualiza la fuente del menú desplegable
    if hasattr(widget, "_dropdown_font"):
        if not hasattr(widget, "_dropdown_fuente_base"):
            widget._dropdown_fuente_base = _extraer_fuente_base(widget._dropdown_font)
        if widget._dropdown_fuente_base is not None:
            widget._dropdown_font = _tupla_desde_base(widget._dropdown_fuente_base, delta)

    # 3. Widgets CustomTkinter con propiedad font
    if isinstance(widget, ctk.CTkBaseClass):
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
                try:
                    widget.configure(font=nueva_tupla)
                except Exception:
                    pass


def aplicar_fuente_en_arbol(raiz, delta=None):
    """Recorre recursivamente un contenedor o ventana y escala únicamente sus fuentes."""
    if delta is None:
        delta = obtener_delta_fuente()
    if raiz is None:
        return

    try:
        if not raiz.winfo_exists():
            return
    except Exception:
        return

    _aplicar_en_widget(raiz, delta)
    try:
        hijos = raiz.winfo_children()
    except Exception:
        return

    for hijo in hijos:
        aplicar_fuente_en_arbol(hijo, delta)


def aplicar_estilo_tablas_con_fuente(delta=None):
    """Actualiza solo las fuentes de ttk.Treeview manteniendo intacto rowheight y padding."""
    if delta is None:
        delta = obtener_delta_fuente()
    tam = max(10, 13 + delta)
    style = ttk.Style()
    style.configure("Treeview", font=("Arial", tam))
    style.configure("Treeview.Heading", font=("Arial", tam, "bold"))


def aplicar_fuente_global(app, clave=None):
    """Guarda (si se indica) y aplica el tamaño de fuente a toda la aplicación sin alterar el layout."""
    if clave is not None:
        guardar_config_ui(clave)
    delta = obtener_delta_fuente()
    aplicar_estilo_tablas_con_fuente(delta)
    aplicar_fuente_en_arbol(app, delta)
