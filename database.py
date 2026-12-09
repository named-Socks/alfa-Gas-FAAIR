import os
import json
import shutil
import calendar
import subprocess
import unicodedata
from datetime import datetime, date
import tkinter as tk
import mysql.connector
from mysql.connector import Error
import bcrypt
import customtkinter as ctk
from config_ui import aplicar_fuente_en_arbol, fuente_escalada
from iconos import obtener_icono
from excepciones import (
    AlfaGasError,
    AutenticacionError,
    ConexionBDError,
    ValidacionError,
)
from validaciones import (
    validar_capacidad_kg,
    validar_codigo_producto,
    validar_contrasena,
    validar_correo,
    validar_nombre_persona,
    validar_nombre_producto,
    validar_nombre_usuario,
    validar_precio_producto,
    validar_telefono_10_digitos,
    validar_usuario_login,
)


def _normalizar_texto(texto):
    """Convierte a minúsculas y elimina acentos para búsquedas flexibles."""
    if not texto:
        return ""
    nfd = unicodedata.normalize("NFD", str(texto))
    sin_acentos = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return sin_acentos.lower().strip()


def formatear_fecha(valor, formato="%d/%m/%Y"):
    """Convierte una fecha/datetime de MySQL a texto. Si viene vacía devuelve '—'."""
    if not valor:
        return "—"
    if isinstance(valor, str):
        return valor
    return valor.strftime(formato)


def texto_a_fecha(texto):
    """Convierte 'dd/mm/aaaa' a 'aaaa-mm-dd'. Vacío -> None. Inválido -> ValidacionError."""
    texto = texto.strip()
    if not texto:
        return None
    try:
        return datetime.strptime(texto, "%d/%m/%Y").strftime("%Y-%m-%d")
    except ValueError as e:
        raise ValidacionError("Formato de fecha inválido (usa dd/mm/aaaa).", detalle=str(e)) from e


def _abreviar_via(texto):
    """Abrevia prefijos comunes de vialidad para ganar espacio en tablas."""
    if not texto:
        return ""
    t = str(texto).strip()
    reemplazos = [
        ("Calle ", ""),
        ("CALLE ", ""),
        ("Avenida ", "Av. "),
        ("AVENIDA ", "Av. "),
        ("Boulevard ", "Blvd. "),
        ("BOULEVARD ", "Blvd. "),
        ("Fraccionamiento ", "Fracc. "),
        ("FRACCIONAMIENTO ", "Fracc. "),
    ]
    for prefijo, corto in reemplazos:
        if t.startswith(prefijo):
            return corto + t[len(prefijo):]
    return t


def armar_direccion(calle_o_fila, num_exterior=None, colonia=None, corto=False):
    """Arma la dirección completa o abreviada desde columnas individuales o un diccionario."""
    if isinstance(calle_o_fila, dict):
        fila = calle_o_fila
        calle = fila.get("calle")
        if not calle:
            return "Sin dirección"
        calle_txt = _abreviar_via(calle) if corto else str(calle).strip()
        num_ext = fila.get("num_exterior") or "S/N"
        num_int = fila.get("num_interior")
        col_txt = fila.get("nombre_colonia") or ""

        partes = [f"{calle_txt} #{num_ext}"]
        if num_int and not corto:
            partes.append(f"Int. {num_int}")
        if col_txt:
            partes.append(f"Col. {col_txt}")
        if not corto:
            cp = fila.get("codigo_postal")
            mun = fila.get("nombre_municipio")
            ent = fila.get("nombre_entidad_fede")
            if cp:
                partes.append(f"C.P. {cp}")
            if mun:
                partes.append(str(mun))
            if ent:
                partes.append(str(ent))
        return ", ".join(partes)

    if not calle_o_fila:
        return "Sin dirección"
    calle_txt = _abreviar_via(calle_o_fila) if corto else str(calle_o_fila).strip()
    num_txt = num_exterior if num_exterior else "S/N"
    if colonia:
        return f"{calle_txt} #{num_txt}, Col. {colonia}"
    return f"{calle_txt} #{num_txt}"


# ----------------------------------------------------------------------
# Tooltip flotante de alto contraste para direcciones largas en tablas
# ----------------------------------------------------------------------
class TooltipTabla:
    """Muestra el contenido completo de celdas largas al pasar el cursor encima."""

    def __init__(self, treeview, columnas_objetivo):
        self.tree = treeview
        self.columnas_objetivo = set(columnas_objetivo)
        self._tip = None
        self._ultimo_item = None
        self._ultima_col = None

        self.tree.bind("<Motion>", self._al_mover, add="+")
        self.tree.bind("<Leave>", lambda _: self._ocultar(), add="+")
        self.tree.bind("<ButtonPress>", lambda _: self._ocultar(), add="+")

    def _al_mover(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell":
            self._ocultar()
            return

        item_id = self.tree.identify_row(event.y)
        col_id = self.tree.identify_column(event.x)
        if not item_id or not col_id:
            self._ocultar()
            return

        try:
            idx = int(col_id.replace("#", "")) - 1
            columnas = self.tree["columns"]
            nombre_col = columnas[idx] if 0 <= idx < len(columnas) else ""
        except ValueError:
            self._ocultar()
            return

        if nombre_col not in self.columnas_objetivo:
            self._ocultar()
            return

        valores = self.tree.item(item_id, "values")
        if not valores or idx >= len(valores):
            self._ocultar()
            return

        texto = str(valores[idx] or "").strip()
        if len(texto) < 26:
            self._ocultar()
            return

        if item_id == self._ultimo_item and col_id == self._ultima_col and self._tip:
            self._posicionar(event.x_root, event.y_root)
            return

        self._ultimo_item = item_id
        self._ultima_col = col_id
        self._mostrar(texto, event.x_root, event.y_root)

    def _mostrar(self, texto, x_root, y_root):
        self._ocultar()
        self._tip = tk.Toplevel(self.tree)
        self._tip.wm_overrideredirect(True)
        self._tip.configure(bg="#214328")

        marco = tk.Frame(self._tip, bg="#FFFDF5", padx=12, pady=8)
        marco.pack(padx=2, pady=2)

        lbl = tk.Label(
            marco,
            text=texto,
            bg="#FFFDF5",
            fg="#111827",
            font=("Arial", 15),
            justify="left",
            wraplength=440
        )
        lbl.pack()
        self._posicionar(x_root, y_root)

    def _posicionar(self, x_root, y_root):
        if not self._tip:
            return
        self._tip.update_idletasks()
        w = self._tip.winfo_reqwidth()
        h = self._tip.winfo_reqheight()
        sw = self._tip.winfo_screenwidth()
        sh = self._tip.winfo_screenheight()

        x = x_root + 14
        y = y_root + 18
        if x + w > sw - 12:
            x = max(12, x_root - w - 14)
        if y + h > sh - 12:
            y = max(12, y_root - h - 14)
        self._tip.wm_geometry(f"+{x}+{y}")

    def _ocultar(self):
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None
        self._ultimo_item = None
        self._ultima_col = None


# ----------------------------------------------------------------------
# Desplegable con búsqueda al escribir y flecha blanca sobre verde
# ----------------------------------------------------------------------
class ComboBuscable(ctk.CTkFrame):
    """Campo desplegable que permite escribir para filtrar opciones en tiempo real."""

    _combos_abiertos = set()

    @classmethod
    def cerrar_todos(cls):
        """Cierra cualquier desplegable abierto en la aplicación."""
        for combo in list(cls._combos_abiertos):
            try:
                combo._cerrar_dropdown(restaurar=True)
            except Exception:
                cls._combos_abiertos.discard(combo)

    def __init__(
        self,
        parent,
        values=None,
        variable=None,
        width=210,
        height=44,
        font=("Arial", 16),
        dropdown_font=("Arial", 15),
        placeholder_text="Escribe o selecciona...",
        command=None
    ):
        super().__init__(
            parent,
            fg_color="#FFFFFF",
            border_width=2,
            border_color="#214328",
            corner_radius=10,
            width=width,
            height=height
        )
        self.pack_propagate(False)
        self.grid_propagate(False)

        self._valores = list(values) if values else []
        self._variable = variable
        self._command = command
        self._font = font
        self._dropdown_font = dropdown_font
        self._popup = None
        self._valor_actual = ""
        self._valor_antes_editar = ""
        self._filtradas_actuales = list(self._valores)

        self.entry = ctk.CTkEntry(
            self,
            fg_color="transparent",
            border_width=0,
            text_color="#111827",
            placeholder_text=placeholder_text,
            placeholder_text_color="#6B7280",
            font=self._font
        )
        self.entry.pack(side="left", fill="both", expand=True, padx=(8, 2), pady=2)

        self.btn_flecha = ctk.CTkButton(
            self,
            text="",
            image=obtener_icono("chevron_down", "#FFFFFF", 16),
            width=38,
            height=height - 8,
            corner_radius=7,
            fg_color="#214328",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 13, "bold"),
            command=self._alternar_dropdown
        )
        self.btn_flecha.pack(side="right", padx=(2, 4), pady=4)

        if self._variable is not None and self._variable.get():
            self.set(self._variable.get())
        elif self._valores:
            self.set(self._valores[0])

        self.entry.bind("<FocusIn>", self._al_enfocar)
        self.entry.bind("<KeyRelease>", self._al_escribir)
        self.entry.bind("<Return>", self._al_enter)
        self.entry.bind("<Tab>", lambda _: self._cerrar_dropdown(restaurar=True))
        self.entry.bind("<Shift-Tab>", lambda _: self._cerrar_dropdown(restaurar=True))
        self.entry.bind("<Escape>", lambda _: self._cerrar_dropdown(restaurar=True))
        self.entry.bind("<FocusOut>", lambda _: self.after(180, self._verificar_foco_salida))
        self.bind("<Unmap>", lambda _: self._cerrar_dropdown(restaurar=True))
        self.bind("<Destroy>", lambda _: ComboBuscable._combos_abiertos.discard(self))

    def _es_opcion_general(self, texto):
        t = (texto or "").strip().lower()
        return (
            t.startswith("todo")
            or t.startswith("toda")
            or t.endswith(": todos")
            or t.endswith(": todas")
            or t.startswith("vista:")
        )

    def _al_enfocar(self, _event=None):
        if not self.winfo_ismapped() or not self.winfo_viewable():
            return
        self._valor_antes_editar = self._valor_actual
        if self._es_opcion_general(self._valor_actual):
            self.entry.delete(0, "end")
        self._abrir_dropdown(self._valores)

    def _al_escribir(self, event):
        if event.keysym in ("Return", "Escape", "Tab", "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R"):
            return
        consulta = _normalizar_texto(self.entry.get())
        if not consulta:
            filtradas = list(self._valores)
        else:
            filtradas = [v for v in self._valores if consulta in _normalizar_texto(v)]
        self._abrir_dropdown(filtradas)

    def _al_enter(self, _event=None):
        texto = self.entry.get().strip()
        if not texto:
            self._cerrar_dropdown(restaurar=True)
            return

        norm = _normalizar_texto(texto)
        for v in self._valores:
            if _normalizar_texto(v) == norm:
                self._seleccionar_opcion(v)
                return

        if self._filtradas_actuales:
            self._seleccionar_opcion(self._filtradas_actuales[0])
        else:
            self._cerrar_dropdown(restaurar=True)

    def _alternar_dropdown(self):
        if self._popup is not None and self._popup.winfo_exists():
            self._cerrar_dropdown(restaurar=True)
        else:
            self._valor_antes_editar = self._valor_actual
            self.entry.focus_set()
            self._abrir_dropdown(self._valores)

    def _verificar_foco_salida(self):
        if self._popup is None or not self._popup.winfo_exists():
            return
        try:
            foco = self.winfo_toplevel().focus_get()
        except Exception:
            foco = None

        if foco is not None:
            w = foco
            while w is not None:
                if w == self or w == self._popup:
                    return
                w = getattr(w, "master", None)

        self._cerrar_dropdown(restaurar=True)

    def _abrir_dropdown(self, opciones):
        if not self.winfo_ismapped() or not self.winfo_viewable():
            return
        for otro in list(ComboBuscable._combos_abiertos):
            if otro is not self:
                otro._cerrar_dropdown(restaurar=True)
        self._cerrar_dropdown(restaurar=False)
        self._filtradas_actuales = list(opciones)

        top = self.winfo_toplevel()
        self.update_idletasks()
        top.update_idletasks()

        ancho = max(self.winfo_width(), 190)
        filas_visibles = max(1, min(len(opciones), 6))
        alto_popup = filas_visibles * 40 + 12

        x = self.winfo_rootx() - top.winfo_rootx()
        y_abajo = self.winfo_rooty() - top.winfo_rooty() + self.winfo_height() + 2
        y_arriba = self.winfo_rooty() - top.winfo_rooty() - alto_popup - 2

        if y_abajo + alto_popup > top.winfo_height() - 10 and y_arriba >= 10:
            y = y_arriba
        else:
            y = y_abajo

        self._popup = ctk.CTkFrame(
            top,
            fg_color="#FFFFFF",
            border_width=2,
            border_color="#214328",
            corner_radius=10,
            width=ancho,
            height=alto_popup
        )
        self._popup.place(x=x, y=y)
        self._popup.lift()
        ComboBuscable._combos_abiertos.add(self)

        scroll = ctk.CTkScrollableFrame(
            self._popup,
            fg_color="#FFFFFF",
            corner_radius=8,
            scrollbar_button_color="#214328",
            scrollbar_button_hover_color="#18321E"
        )
        scroll.pack(fill="both", expand=True, padx=3, pady=3)

        def _scroll_rueda(ev):
            try:
                if getattr(ev, "num", None) == 4:
                    scroll._parent_canvas.yview_scroll(-2, "units")
                elif getattr(ev, "num", None) == 5:
                    scroll._parent_canvas.yview_scroll(2, "units")
                elif getattr(ev, "delta", 0):
                    paso = -1 if ev.delta > 0 else 1
                    scroll._parent_canvas.yview_scroll(paso * 2, "units")
            except Exception:
                pass

        scroll.bind("<Button-4>", _scroll_rueda, add="+")
        scroll.bind("<Button-5>", _scroll_rueda, add="+")
        scroll.bind("<MouseWheel>", _scroll_rueda, add="+")

        if not opciones:
            ctk.CTkLabel(
                scroll,
                text="Sin coincidencias",
                font=self._dropdown_font,
                text_color="#6B7280",
                anchor="w",
                height=34
            ).pack(fill="x", padx=8, pady=2)
            return

        for opcion in opciones:
            es_activa = (opcion == self._valor_actual)
            btn = ctk.CTkButton(
                scroll,
                text=opcion,
                anchor="w",
                height=36,
                corner_radius=6,
                fg_color="#E8F5E9" if es_activa else "transparent",
                hover_color="#D4E6D9",
                text_color="#214328" if es_activa else "#111827",
                font=("Arial", 15, "bold") if es_activa else self._dropdown_font,
                command=lambda val=opcion: self._seleccionar_opcion(val)
            )
            btn.pack(fill="x", padx=2, pady=1)
            btn.bind("<Button-4>", _scroll_rueda, add="+")
            btn.bind("<Button-5>", _scroll_rueda, add="+")
            btn.bind("<MouseWheel>", _scroll_rueda, add="+")

    def _cerrar_dropdown(self, restaurar=False):
        ComboBuscable._combos_abiertos.discard(self)
        if self._popup is not None:
            try:
                self._popup.destroy()
            except Exception:
                pass
            self._popup = None

        if restaurar:
            actual_entry = self.entry.get().strip()
            if actual_entry != self._valor_actual:
                self.entry.delete(0, "end")
                if self._valor_actual:
                    self.entry.insert(0, self._valor_actual)

    def _seleccionar_opcion(self, valor):
        self._valor_actual = valor
        self._valor_antes_editar = valor
        if self._variable is not None:
            self._variable.set(valor)
        self.entry.delete(0, "end")
        self.entry.insert(0, valor)
        self._cerrar_dropdown(restaurar=False)
        if self._command:
            self._command(valor)

    def set(self, valor):
        valor_str = "" if valor is None else str(valor)
        self._valor_actual = valor_str
        self._valor_antes_editar = valor_str
        if self._variable is not None:
            self._variable.set(valor_str)
        self.entry.delete(0, "end")
        if valor_str:
            self.entry.insert(0, valor_str)

    def get(self):
        return self._valor_actual

    def configure(self, **kwargs):
        if "values" in kwargs:
            self._valores = list(kwargs.pop("values") or [])
            self._filtradas_actuales = list(self._valores)
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        if "variable" in kwargs:
            self._variable = kwargs.pop("variable")
        if kwargs:
            super().configure(**kwargs)


def centrar_modal(modal, ancho_deseado, alto_deseado, foco_widget=None):
    """Ajusta el modal al tamaño disponible en pantalla, lo centra y asigna foco."""
    aplicar_fuente_en_arbol(modal)
    modal.update_idletasks()
    sw = modal.winfo_screenwidth()
    sh = modal.winfo_screenheight()

    ancho = min(ancho_deseado, max(360, sw - 40))
    alto = min(alto_deseado, max(360, sh - 90))

    master = modal.master.winfo_toplevel()
    x = master.winfo_rootx() + (master.winfo_width() - ancho) // 2
    y = master.winfo_rooty() + (master.winfo_height() - alto) // 2

    x = max(10, min(x, sw - ancho - 10))
    y = max(10, min(y, sh - alto - 50))

    modal.geometry(f"{ancho}x{alto}+{x}+{y}")
    modal.grab_set()
    if foco_widget is not None:
        foco_widget.focus_set()


# ----------------------------------------------------------------------
# Selector visual de fecha con calendario desplegable (Arial 16 / 44 px)
# ----------------------------------------------------------------------
class _CalendarioPopup(ctk.CTkToplevel):
    """Ventana emergente con calendario mensual para elegir una fecha con un clic."""

    MESES = [
        "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
    ]
    DIAS_SEMANA = ["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"]

    def __init__(self, parent, fecha_actual, al_seleccionar):
        super().__init__(parent)
        self.al_seleccionar = al_seleccionar
        self.fecha_seleccionada = fecha_actual

        referencia = fecha_actual or date.today()
        self.anio = referencia.year
        self.mes = referencia.month

        self.title("Seleccionar fecha")
        self.resizable(False, False)
        self.configure(fg_color="#FFFFFF")
        self.transient(parent.winfo_toplevel())
        self.bind("<Escape>", lambda _: self.destroy())

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=44)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkButton(
            header,
            text="",
            image=obtener_icono("chevron_left", "#FFFFFF", 16),
            width=34,
            height=30,
            fg_color="transparent",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 14, "bold"),
            command=self._mes_anterior
        ).pack(side="left", padx=6)

        self.lbl_mes_anio = ctk.CTkLabel(
            header,
            text="",
            font=("Arial", 14, "bold"),
            text_color="#FFFFFF"
        )
        self.lbl_mes_anio.pack(side="left", expand=True)

        ctk.CTkButton(
            header,
            text="",
            image=obtener_icono("chevron_right", "#FFFFFF", 16),
            width=34,
            height=30,
            fg_color="transparent",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 14, "bold"),
            command=self._mes_siguiente
        ).pack(side="right", padx=6)

        dias_header = ctk.CTkFrame(self, fg_color="#F4F6F7", corner_radius=0)
        dias_header.pack(fill="x", padx=8, pady=(8, 2))
        for i, dia_txt in enumerate(self.DIAS_SEMANA):
            dias_header.grid_columnconfigure(i, weight=1, uniform="dias")
            ctk.CTkLabel(
                dias_header,
                text=dia_txt,
                font=("Arial", 12, "bold"),
                text_color="#374151"
            ).grid(row=0, column=i, pady=3)

        self.grid_dias = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_dias.pack(fill="both", expand=True, padx=8, pady=4)
        for i in range(7):
            self.grid_dias.grid_columnconfigure(i, weight=1, uniform="celdas")

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=10, pady=(2, 10))
        footer.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            footer,
            text="Hoy",
            height=32,
            fg_color="#E8F5E9",
            text_color="#214328",
            hover_color="#D5E8D4",
            font=("Arial", 13, "bold"),
            corner_radius=6,
            command=lambda: self._elegir(date.today())
        ).grid(row=0, column=0, padx=(0, 4), sticky="ew")

        ctk.CTkButton(
            footer,
            text="Limpiar",
            height=32,
            fg_color="#F8F9FA",
            text_color="#374151",
            border_width=1,
            border_color="#D5DBDB",
            hover_color="#E9ECEF",
            font=("Arial", 13),
            corner_radius=6,
            command=lambda: self._elegir(None)
        ).grid(row=0, column=1, padx=(4, 0), sticky="ew")

        self._dibujar_mes()
        self.after(40, lambda: self._posicionar(parent))

    def _posicionar(self, widget_origen):
        self.update_idletasks()
        ancho = 285
        alto = 295
        x = widget_origen.winfo_rootx()
        y = widget_origen.winfo_rooty() + widget_origen.winfo_height() + 4

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        if x + ancho > sw:
            x = max(10, sw - ancho - 10)
        if y + alto > sh:
            y = max(10, widget_origen.winfo_rooty() - alto - 4)

        self.geometry(f"{ancho}x{alto}+{x}+{y}")
        self.grab_set()
        self.focus_set()

    def _mes_anterior(self):
        if self.mes == 1:
            self.mes = 12
            self.anio -= 1
        else:
            self.mes -= 1
        self._dibujar_mes()

    def _mes_siguiente(self):
        if self.mes == 12:
            self.mes = 1
            self.anio += 1
        else:
            self.mes += 1
        self._dibujar_mes()

    def _dibujar_mes(self):
        self.lbl_mes_anio.configure(text=f"{self.MESES[self.mes]} {self.anio}")
        for hijo in self.grid_dias.winfo_children():
            hijo.destroy()

        hoy = date.today()
        semanas = calendar.monthcalendar(self.anio, self.mes)

        for fila_idx, semana in enumerate(semanas):
            for col_idx, dia in enumerate(semana):
                if dia == 0:
                    ctk.CTkLabel(self.grid_dias, text="", height=30).grid(row=fila_idx, column=col_idx, padx=1, pady=1)
                    continue

                fecha_celda = date(self.anio, self.mes, dia)
                es_seleccionada = (self.fecha_seleccionada == fecha_celda)
                es_hoy = (hoy == fecha_celda)

                if es_seleccionada:
                    fg = "#214328"
                    txt_color = "#FFFFFF"
                    hover = "#18321E"
                    borde = 0
                    fuente = ("Arial", 12, "bold")
                elif es_hoy:
                    fg = "#E8F5E9"
                    txt_color = "#214328"
                    hover = "#D5E8D4"
                    borde = 1
                    fuente = ("Arial", 12, "bold")
                else:
                    fg = "transparent"
                    txt_color = "#111827"
                    hover = "#E9ECEF"
                    borde = 0
                    fuente = ("Arial", 12)

                ctk.CTkButton(
                    self.grid_dias,
                    text=str(dia),
                    width=34,
                    height=30,
                    corner_radius=6,
                    fg_color=fg,
                    text_color=txt_color,
                    hover_color=hover,
                    border_width=borde,
                    border_color="#214328",
                    font=fuente,
                    command=lambda f=fecha_celda: self._elegir(f)
                ).grid(row=fila_idx, column=col_idx, padx=1, pady=1, sticky="nsew")

    def _elegir(self, fecha_elegida):
        self.destroy()
        self.al_seleccionar(fecha_elegida)


class SelectorFecha(ctk.CTkFrame):
    """Campo clicable uniforme (44 px / Arial 16) que abre un calendario desplegable."""

    def __init__(self, parent, placeholder="Elegir fecha", width=185, height=44, on_change=None):
        super().__init__(
            parent,
            fg_color="#FFFFFF",
            corner_radius=10,
            border_width=2,
            border_color="#214328",
            width=width,
            height=height
        )
        self.pack_propagate(False)
        self.placeholder = placeholder
        self.on_change = on_change
        self._fecha = None
        self._popup = None

        self.btn_fecha = ctk.CTkButton(
            self,
            image=obtener_icono("calendar", "#214328", 18),
            text=f" {placeholder}",
            compound="left",
            fg_color="transparent",
            text_color="#4B5563",
            hover_color="#EEF4F0",
            font=fuente_escalada(16),
            anchor="w",
            command=self._abrir_calendario
        )
        self.btn_fecha.pack(side="left", fill="both", expand=True, padx=(6, 0))

        self.btn_limpiar = ctk.CTkButton(
            self,
            text="",
            image=obtener_icono("close", "#6B7280", 14),
            width=28,
            height=28,
            corner_radius=6,
            fg_color="transparent",
            text_color="#6B7280",
            hover_color="#FADBD8",
            font=("Arial", 14, "bold"),
            command=self.limpiar
        )

    def _abrir_calendario(self):
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.focus()
            return
        self._popup = _CalendarioPopup(self, self._fecha, self.set_fecha)

    def set_fecha(self, nueva_fecha):
        self._fecha = nueva_fecha
        if nueva_fecha:
            self.btn_fecha._fuente_base = ("Arial", 16, "bold", "roman")
            self.btn_fecha.configure(
                text=f" {nueva_fecha.strftime('%d/%m/%Y')}",
                text_color="#111827",
                font=fuente_escalada(16, "bold")
            )
            self.btn_limpiar.pack(side="right", padx=(0, 4))
        else:
            self.btn_fecha._fuente_base = ("Arial", 16, "normal", "roman")
            self.btn_fecha.configure(
                text=f" {self.placeholder}",
                text_color="#4B5563",
                font=fuente_escalada(16)
            )
            self.btn_limpiar.pack_forget()

        if self.on_change:
            self.on_change()

    def limpiar(self):
        self.set_fecha(None)

    def get(self):
        return self._fecha.strftime("%d/%m/%Y") if self._fecha else ""


# ----------------------------------------------------------------------
# Clase principal de conexión y operaciones con MySQL
# ----------------------------------------------------------------------
class BaseDatosLocal:
    def __init__(self):
        self.host = "localhost"
        self.database = "faair_alfa_gas"
        self.user = "root"
        self.password = ""
        self.ultimo_error = None

        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.carpeta_respaldos = os.path.join(base_dir, "respaldos_bd")
        os.makedirs(self.carpeta_respaldos, exist_ok=True)
        self.archivo_estado_backup = os.path.join(self.carpeta_respaldos, "ultimo_respaldo.json")

    def conectar(self, lanzar_error=False):
        """Crea y devuelve la conexión a MySQL."""
        self.ultimo_error = None
        try:
            conexion = mysql.connector.connect(
                host=self.host,
                database=self.database,
                user=self.user,
                password=self.password
            )
            if conexion.is_connected():
                return conexion
            if lanzar_error:
                raise ConexionBDError("No se pudo establecer conexión con MySQL.")
            return None
        except Error as e:
            self.ultimo_error = e
            print(f"Error al conectar a MySQL: {e}")
            if lanzar_error:
                raise ConexionBDError("No se pudo conectar a la base de datos.", detalle=str(e)) from e
            return None

    def consultar(self, query, parametros=None):
        """Ejecuta consultas SELECT y devuelve una lista de diccionarios."""
        conexion = self.conectar()
        if conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                if parametros:
                    cursor.execute(query, parametros)
                else:
                    cursor.execute(query)
                return cursor.fetchall()
            except Error as e:
                print(f"Error en consulta SELECT: {e}")
                return []
            finally:
                cursor.close()
                conexion.close()
        return []

    def ejecutar(self, query, parametros=None):
        """Ejecuta comandos INSERT, UPDATE o DELETE."""
        conexion = self.conectar()
        if conexion:
            cursor = conexion.cursor()
            try:
                if parametros:
                    cursor.execute(query, parametros)
                else:
                    cursor.execute(query)
                conexion.commit()
                return cursor.lastrowid
            except Error as e:
                print(f"Error al ejecutar instrucción DML: {e}")
                conexion.rollback()
                return None
            finally:
                cursor.close()
                conexion.close()
        return None

    def _comprobar_password(self, contrasena_plana, pass_bd):
        """Compara una contraseña escrita contra texto plano o hash bcrypt."""
        pass_bd = pass_bd or ""
        if pass_bd.startswith("$2"):
            try:
                return bcrypt.checkpw(
                    contrasena_plana.encode("utf-8"),
                    pass_bd.encode("utf-8")
                )
            except ValueError:
                return False
        return contrasena_plana == pass_bd

    def autenticar_admin(self, usuario, contrasena_plana):
        """Valida credenciales (distinguiendo mayúsculas/minúsculas en el usuario) y propaga excepciones si falla."""
        usuario, contrasena_plana = validar_usuario_login(usuario, contrasena_plana)

        conexion = self.conectar(lanzar_error=True)
        cursor = conexion.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT id_adm, id_adm AS id_administrador,
                       nombre_adm, nombre_adm AS nombre_completo,
                       nombre_usuario_adm, id_sucursal, password
                FROM administrador
                WHERE BINARY nombre_usuario_adm = %s AND activo_adm = 1
                """,
                (usuario,)
            )
            fila = cursor.fetchone()
        except Error as e:
            self.ultimo_error = e
            raise ConexionBDError("Error al consultar el usuario en MySQL.", detalle=str(e)) from e
        finally:
            cursor.close()
            conexion.close()

        if (
            not fila
            or fila["nombre_usuario_adm"] != usuario
            or not self._comprobar_password(contrasena_plana, fila["password"])
        ):
            raise AutenticacionError("Usuario o contraseña incorrectos (respeta mayúsculas y minúsculas).")

        return fila

    def verificar_login(self, usuario, contrasena_plana):
        """Valida usuario y contraseña devolviendo (valido, datos)."""
        try:
            fila = self.autenticar_admin(usuario, contrasena_plana)
            return True, fila
        except AlfaGasError:
            return False, None

    def obtener_info_admin(self, identificador):
        """Obtiene datos del administrador activo."""
        if not identificador:
            return None
        query = """
            SELECT id_adm, nombre_adm, nombre_usuario_adm, id_sucursal
            FROM administrador
            WHERE activo_adm = 1 AND (nombre_adm = %s OR nombre_usuario_adm = %s)
            LIMIT 1
        """
        resultado = self.consultar(query, (identificador, identificador))
        return resultado[0] if resultado else None

    def es_admin_general(self, identificador):
        """Devuelve True si la cuenta es el Administrador General (id_adm=1 o sin sucursal fija)."""
        info = self.obtener_info_admin(identificador)
        if not info:
            return False
        return info["id_adm"] == 1 or info["id_sucursal"] is None

    def obtener_sucursales(self):
        """Lista las sucursales activas registradas."""
        return self.consultar(
            "SELECT id_sucursal, nombre_sucursal FROM sucursal WHERE activa_sucursal = 1 ORDER BY id_sucursal ASC"
        )

    def obtener_administradores(self):
        """Lista todos los administradores con su sucursal asignada (activos e inactivos)."""
        query = """
            SELECT
                a.id_adm,
                a.id_sucursal,
                s.nombre_sucursal,
                a.nombre_adm,
                a.correo_adm,
                a.numero_adm,
                a.nombre_usuario_adm,
                a.activo_adm
            FROM administrador a
            LEFT JOIN sucursal s ON s.id_sucursal = a.id_sucursal
            ORDER BY a.id_adm ASC
        """
        return self.consultar(query)

    def crear_administrador(self, nombre_completo, nombre_usuario, telefono, correo, contrasena, id_sucursal):
        """Crea un nuevo administrador con contraseña encriptada en bcrypt."""
        conexion = None
        cursor = None
        try:
            nombre_completo = validar_nombre_persona(nombre_completo, campo="nombre completo")
            nombre_usuario = validar_nombre_usuario(nombre_usuario)
            telefono = validar_telefono_10_digitos(telefono, campo="teléfono")
            correo = validar_correo(correo, obligatorio=False)
            contrasena = validar_contrasena(contrasena, campo="contraseña")

            conexion = self.conectar(lanzar_error=True)
            cursor = conexion.cursor(dictionary=True)

            cursor.execute(
                "SELECT id_adm FROM administrador WHERE nombre_usuario_adm = %s LIMIT 1",
                (nombre_usuario,)
            )
            if cursor.fetchone():
                raise ValidacionError(f"El usuario '{nombre_usuario}' ya existe.")

            cursor.execute(
                "SELECT id_adm FROM administrador WHERE numero_adm = %s LIMIT 1",
                (telefono,)
            )
            if cursor.fetchone():
                raise ValidacionError(f"El teléfono '{telefono}' ya está registrado en otro administrador.")

            if correo:
                cursor.execute(
                    "SELECT id_adm FROM administrador WHERE correo_adm = %s LIMIT 1",
                    (correo,)
                )
                if cursor.fetchone():
                    raise ValidacionError(f"El correo '{correo}' ya está registrado en otro administrador.")

            hash_pass = bcrypt.hashpw(
                contrasena.encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")

            cursor.execute(
                """
                INSERT INTO administrador (
                    nombre_adm, nombre_usuario_adm, numero_adm,
                    correo_adm, password, id_sucursal, activo_adm
                )
                VALUES (%s, %s, %s, %s, %s, %s, 1)
                """,
                (nombre_completo, nombre_usuario, telefono, correo or None, hash_pass, id_sucursal)
            )
            conexion.commit()
            return True, f"El administrador '{nombre_usuario}' se registró correctamente."
        except AlfaGasError as e:
            return False, str(e)
        except Error as e:
            if conexion:
                conexion.rollback()
            return False, f"Error al registrar administrador en MySQL: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion:
                conexion.close()

    def actualizar_administrador(
        self,
        id_adm,
        nombre_completo,
        nombre_usuario,
        telefono,
        correo,
        id_sucursal,
        activo_adm,
        nueva_contrasena=None,
        id_adm_sesion=None,
    ):
        """Actualiza los datos, sucursal/rol, estatus y opcionalmente contraseña de un administrador."""
        conexion = None
        cursor = None
        try:
            nombre_completo = validar_nombre_persona(nombre_completo, campo="nombre completo")
            nombre_usuario = validar_nombre_usuario(nombre_usuario)
            telefono = validar_telefono_10_digitos(telefono, campo="teléfono")
            correo = validar_correo(correo, obligatorio=False)
            activo_val = 1 if int(activo_adm) == 1 else 0

            pass_limpia = (nueva_contrasena or "")
            if pass_limpia:
                pass_limpia = validar_contrasena(pass_limpia, campo="nueva contraseña")

            if id_adm == 1 and activo_val == 0:
                raise ValidacionError("No se puede desactivar la cuenta del Administrador General principal.")
            if id_adm == 1 and id_sucursal is not None:
                raise ValidacionError("El Administrador General principal debe mantener acceso a todas las sucursales.")
            if id_adm_sesion is not None and id_adm == id_adm_sesion:
                if activo_val == 0:
                    raise ValidacionError("No puedes desactivar tu propia cuenta mientras tienes la sesión iniciada.")
                if id_sucursal is not None:
                    raise ValidacionError(
                        "No puedes cambiar tu propio rol a Administrador de Sucursal desde tu sesión actual."
                    )

            conexion = self.conectar(lanzar_error=True)
            cursor = conexion.cursor(dictionary=True)

            cursor.execute("SELECT id_adm FROM administrador WHERE id_adm = %s LIMIT 1", (id_adm,))
            if not cursor.fetchone():
                raise ValidacionError("No se encontró el administrador seleccionado en la base de datos.")

            cursor.execute(
                "SELECT id_adm FROM administrador WHERE nombre_usuario_adm = %s AND id_adm <> %s LIMIT 1",
                (nombre_usuario, id_adm)
            )
            if cursor.fetchone():
                raise ValidacionError(f"El usuario '{nombre_usuario}' ya está en uso por otro administrador.")

            cursor.execute(
                "SELECT id_adm FROM administrador WHERE numero_adm = %s AND id_adm <> %s LIMIT 1",
                (telefono, id_adm)
            )
            if cursor.fetchone():
                raise ValidacionError(f"El teléfono '{telefono}' ya está registrado en otro administrador.")

            if correo:
                cursor.execute(
                    "SELECT id_adm FROM administrador WHERE correo_adm = %s AND id_adm <> %s LIMIT 1",
                    (correo, id_adm)
                )
                if cursor.fetchone():
                    raise ValidacionError(f"El correo '{correo}' ya está registrado en otro administrador.")

            if pass_limpia:
                hash_pass = bcrypt.hashpw(
                    pass_limpia.encode("utf-8"),
                    bcrypt.gensalt()
                ).decode("utf-8")
                cursor.execute(
                    """
                    UPDATE administrador
                    SET nombre_adm = %s,
                        nombre_usuario_adm = %s,
                        numero_adm = %s,
                        correo_adm = %s,
                        id_sucursal = %s,
                        activo_adm = %s,
                        password = %s
                    WHERE id_adm = %s
                    """,
                    (
                        nombre_completo,
                        nombre_usuario,
                        telefono,
                        correo or None,
                        id_sucursal,
                        activo_val,
                        hash_pass,
                        id_adm,
                    )
                )
            else:
                cursor.execute(
                    """
                    UPDATE administrador
                    SET nombre_adm = %s,
                        nombre_usuario_adm = %s,
                        numero_adm = %s,
                        correo_adm = %s,
                        id_sucursal = %s,
                        activo_adm = %s
                    WHERE id_adm = %s
                    """,
                    (
                        nombre_completo,
                        nombre_usuario,
                        telefono,
                        correo or None,
                        id_sucursal,
                        activo_val,
                        id_adm,
                    )
                )

            conexion.commit()
            return True, f"Los datos del administrador '{nombre_usuario}' se actualizaron correctamente."
        except AlfaGasError as e:
            return False, str(e)
        except Error as e:
            if conexion:
                conexion.rollback()
            return False, f"Error al actualizar administrador en MySQL: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion:
                conexion.close()

    def cambiar_estatus_administrador(self, id_adm, nuevo_activo, id_adm_sesion=None):
        """Activa o desactiva la cuenta de un administrador existente."""
        conexion = None
        cursor = None
        try:
            activo_val = 1 if int(nuevo_activo) == 1 else 0

            if id_adm == 1 and activo_val == 0:
                raise ValidacionError("No se puede desactivar la cuenta del Administrador General principal.")
            if id_adm_sesion is not None and id_adm == id_adm_sesion and activo_val == 0:
                raise ValidacionError("No puedes desactivar tu propia cuenta mientras tienes la sesión iniciada.")

            conexion = self.conectar(lanzar_error=True)
            cursor = conexion.cursor(dictionary=True)

            cursor.execute(
                "SELECT id_adm, nombre_usuario_adm, activo_adm FROM administrador WHERE id_adm = %s LIMIT 1",
                (id_adm,)
            )
            admin = cursor.fetchone()
            if not admin:
                raise ValidacionError("No se encontró el administrador seleccionado.")

            if int(admin["activo_adm"]) == activo_val:
                estado_txt = "activo" if activo_val == 1 else "inactivo"
                return True, f"El administrador '{admin['nombre_usuario_adm']}' ya se encuentra {estado_txt}."

            cursor.execute(
                "UPDATE administrador SET activo_adm = %s WHERE id_adm = %s",
                (activo_val, id_adm)
            )
            conexion.commit()
            accion = "activó" if activo_val == 1 else "desactivó"
            return True, f"Se {accion} la cuenta del administrador '{admin['nombre_usuario_adm']}'."
        except AlfaGasError as e:
            return False, str(e)
        except Error as e:
            if conexion:
                conexion.rollback()
            return False, f"Error al cambiar estatus del administrador en MySQL: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion:
                conexion.close()

    def cambiar_contrasena_admin(self, identificador, contrasena_actual, contrasena_nueva):
        """Verifica la contraseña actual y guarda la nueva encriptada con bcrypt."""
        conexion = None
        cursor = None
        try:
            conexion = self.conectar(lanzar_error=True)
            cursor = conexion.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT id_adm, password
                FROM administrador
                WHERE activo_adm = 1 AND (nombre_adm = %s OR nombre_usuario_adm = %s)
                LIMIT 1
                """,
                (identificador, identificador)
            )
            admin = cursor.fetchone()
            if not admin:
                raise AutenticacionError("No se encontró el usuario administrador en la base de datos.")

            if not self._comprobar_password(contrasena_actual, admin["password"]):
                raise AutenticacionError("La contraseña actual es incorrecta.")

            if contrasena_actual == contrasena_nueva:
                raise ValidacionError("La nueva contraseña debe ser diferente a la actual.")

            nuevo_hash = bcrypt.hashpw(
                contrasena_nueva.encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")

            cursor.execute(
                "UPDATE administrador SET password = %s WHERE id_adm = %s",
                (nuevo_hash, admin["id_adm"])
            )
            conexion.commit()
            return True, "La contraseña se actualizó correctamente."
        except AlfaGasError as e:
            return False, str(e)
        except Error as e:
            if conexion:
                conexion.rollback()
            return False, f"Error al actualizar la contraseña en MySQL: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion:
                conexion.close()

    def obtener_precio_vigente(self):
        """Devuelve el precio vigente de Gas LP Estacionario."""
        query = """
            SELECT pp.precio_producto
            FROM precio_producto pp
            JOIN producto pr ON pr.id_producto = pp.id_producto
            WHERE pr.tipo_producto = 'GAS_ESTACIONARIO'
              AND pr.activo_producto = 1
              AND pp.activo = 1
              AND pp.fecha_inicio <= CURDATE()
              AND (pp.fecha_fin IS NULL OR pp.fecha_fin >= CURDATE())
            ORDER BY pp.fecha_inicio DESC, pp.id_precio DESC
            LIMIT 1
        """
        resultado = self.consultar(query)
        return resultado[0]["precio_producto"] if resultado else None

    def _obtener_id_admin(self, cursor, nombre_admin):
        if not nombre_admin:
            return None
        cursor.execute(
            "SELECT id_adm FROM administrador WHERE nombre_adm = %s OR nombre_usuario_adm = %s LIMIT 1",
            (nombre_admin, nombre_admin)
        )
        adm = cursor.fetchone()
        return adm["id_adm"] if adm else None

    def actualizar_precio_gas(self, nuevo_precio, nombre_admin=None):
        """Actualiza el precio vigente de Gas LP Estacionario."""
        try:
            nuevo_precio = validar_precio_producto(nuevo_precio, tipo_producto="GAS_ESTACIONARIO")
        except ValidacionError as e:
            return False, str(e)

        conexion = self.conectar()
        if not conexion:
            return False, "No se pudo conectar a la base de datos."

        cursor = conexion.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id_producto FROM producto WHERE tipo_producto = 'GAS_ESTACIONARIO' AND activo_producto = 1 LIMIT 1"
            )
            prod = cursor.fetchone()
            if not prod:
                return False, "No se encontró el producto de Gas LP Estacionario en la base de datos."
            id_producto = prod["id_producto"]
            id_adm = self._obtener_id_admin(cursor, nombre_admin)

            cursor.execute(
                """
                UPDATE precio_producto
                SET activo = 0,
                    fecha_fin = CASE
                        WHEN fecha_fin IS NULL AND fecha_inicio < CURDATE()
                            THEN DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                        ELSE fecha_fin
                    END
                WHERE id_producto = %s
                  AND activo = 1
                  AND COALESCE(fecha_fin, '9999-12-31') >= CURDATE()
                  AND fecha_inicio <= '9999-12-31'
                """,
                (id_producto,)
            )
            cursor.execute(
                """
                INSERT INTO precio_producto (id_producto, precio_producto, fecha_inicio, fecha_fin, activo, id_adm)
                VALUES (%s, %s, CURDATE(), NULL, 1, %s)
                """,
                (id_producto, nuevo_precio, id_adm)
            )

            conexion.commit()
            return True, f"El nuevo precio de ${nuevo_precio:.2f} por litro quedó guardado."
        except Error as e:
            conexion.rollback()
            return False, f"Error al guardar el precio en MySQL: {e}"
        finally:
            cursor.close()
            conexion.close()

    def obtener_productos_y_precios(self, solo_vigentes=True):
        """Consulta el catálogo de productos y su historial de precios."""
        where_extra = (
            "WHERE pr.activo_producto = 1 AND (pp.id_precio IS NULL OR pp.activo = 1)"
            if solo_vigentes else ""
        )
        query = f"""
            SELECT
                pr.id_producto,
                pr.codigo_producto,
                pr.nombre_producto,
                pr.tipo_producto,
                pr.capacidad_kg,
                pr.activo_producto,
                pp.id_precio,
                pp.precio_producto,
                pp.fecha_inicio,
                pp.fecha_fin,
                pp.activo,
                adm.nombre_adm
            FROM producto pr
            LEFT JOIN precio_producto pp ON pp.id_producto = pr.id_producto
            LEFT JOIN administrador adm ON adm.id_adm = pp.id_adm
            {where_extra}
            ORDER BY pr.id_producto ASC, pp.activo DESC, pp.fecha_inicio ASC, pp.id_precio DESC
        """
        return self.consultar(query)

    def registrar_precio_producto(self, id_producto, nuevo_precio, nombre_admin=None, fecha_inicio=None, fecha_fin=None):
        """Desactiva los precios activos que se traslapen con el rango y registra el nuevo precio activo."""
        f_inicio = fecha_inicio or date.today().strftime("%Y-%m-%d")
        f_fin = fecha_fin if fecha_fin else None
        if f_fin and f_fin < f_inicio:
            return False, "La fecha de fin no puede ser menor que la fecha de inicio."

        conexion = self.conectar()
        if not conexion:
            return False, "No se pudo conectar a la base de datos."

        cursor = conexion.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT tipo_producto FROM producto WHERE id_producto = %s LIMIT 1",
                (id_producto,)
            )
            prod_info = cursor.fetchone()
            tipo_prod = prod_info["tipo_producto"] if prod_info else "CILINDRO_PORTATIL"
            try:
                nuevo_precio = validar_precio_producto(nuevo_precio, tipo_producto=tipo_prod)
            except ValidacionError as e:
                return False, str(e)

            id_adm = self._obtener_id_admin(cursor, nombre_admin)
            f_fin_cmp = f_fin or "9999-12-31"

            # Marcar como inactivos los precios activos cuyo rango se entrelaza con el nuevo rango
            cursor.execute(
                """
                UPDATE precio_producto
                SET activo = 0,
                    fecha_fin = CASE
                        WHEN fecha_fin IS NULL AND fecha_inicio < %s
                            THEN DATE_SUB(%s, INTERVAL 1 DAY)
                        ELSE fecha_fin
                    END
                WHERE id_producto = %s
                  AND activo = 1
                  AND fecha_inicio <= %s
                  AND COALESCE(fecha_fin, '9999-12-31') >= %s
                """,
                (f_inicio, f_inicio, id_producto, f_fin_cmp, f_inicio)
            )
            desactivados = cursor.rowcount

            cursor.execute(
                """
                INSERT INTO precio_producto (id_producto, precio_producto, fecha_inicio, fecha_fin, activo, id_adm)
                VALUES (%s, %s, %s, %s, 1, %s)
                """,
                (id_producto, nuevo_precio, f_inicio, f_fin, id_adm)
            )
            conexion.commit()
            extra = f" ({desactivados} precio(s) anterior(es) marcado(s) como inactivo(s))" if desactivados else ""
            return True, f"Precio actualizado a ${nuevo_precio:,.2f}{extra}."
        except Error as e:
            conexion.rollback()
            return False, f"Error al actualizar precio: {e}"
        finally:
            cursor.close()
            conexion.close()

    def desactivar_precio_producto(self, id_precio):
        """Marca un registro de precio como inactivo (activo = 0)."""
        conexion = self.conectar()
        if not conexion:
            return False, "No se pudo conectar a la base de datos."

        cursor = conexion.cursor()
        try:
            cursor.execute(
                "UPDATE precio_producto SET activo = 0 WHERE id_precio = %s AND activo = 1",
                (id_precio,)
            )
            conexion.commit()
            if cursor.rowcount == 0:
                return False, "El precio ya estaba inactivo o no existe."
            return True, "El precio se marcó como inactivo."
        except Error as e:
            conexion.rollback()
            return False, f"Error al desactivar precio: {e}"
        finally:
            cursor.close()
            conexion.close()

    def crear_producto(
        self,
        codigo_producto,
        nombre_producto,
        tipo_producto,
        capacidad_kg=None,
        precio_inicial=None,
        fecha_inicio=None,
        fecha_fin=None,
        nombre_admin=None
    ):
        """Da de alta un nuevo producto y opcionalmente registra su precio inicial activo."""
        try:
            codigo = validar_codigo_producto(codigo_producto)
            nombre = validar_nombre_producto(nombre_producto)
            if tipo_producto not in ("GAS_ESTACIONARIO", "CILINDRO_PORTATIL"):
                raise ValidacionError("Tipo de producto inválido.")
            if tipo_producto == "CILINDRO_PORTATIL":
                capacidad_kg = validar_capacidad_kg(capacidad_kg)
            else:
                capacidad_kg = None
            if precio_inicial is not None:
                precio_inicial = validar_precio_producto(precio_inicial, tipo_producto=tipo_producto)
        except ValidacionError as e:
            return False, str(e)

        f_inicio = fecha_inicio or date.today().strftime("%Y-%m-%d")
        f_fin = fecha_fin if fecha_fin else None
        if precio_inicial is not None and f_fin and f_fin < f_inicio:
            return False, "La fecha de fin no puede ser menor que la fecha de inicio."

        conexion = self.conectar()
        if not conexion:
            return False, "No se pudo conectar a la base de datos."

        cursor = conexion.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id_producto FROM producto WHERE UPPER(codigo_producto) = %s LIMIT 1",
                (codigo,)
            )
            if cursor.fetchone():
                return False, f"Ya existe un producto registrado con el código '{codigo}'."

            cursor.execute(
                """
                INSERT INTO producto (codigo_producto, nombre_producto, tipo_producto, capacidad_kg, activo_producto)
                VALUES (%s, %s, %s, %s, 1)
                """,
                (codigo, nombre, tipo_producto, capacidad_kg)
            )
            id_producto = cursor.lastrowid

            if precio_inicial is not None:
                id_adm = self._obtener_id_admin(cursor, nombre_admin)
                cursor.execute(
                    """
                    INSERT INTO precio_producto (id_producto, precio_producto, fecha_inicio, fecha_fin, activo, id_adm)
                    VALUES (%s, %s, %s, %s, 1, %s)
                    """,
                    (id_producto, precio_inicial, f_inicio, f_fin, id_adm)
                )

            conexion.commit()
            return True, f"Producto '{nombre}' ({codigo}) registrado correctamente."
        except Error as e:
            conexion.rollback()
            return False, f"Error al registrar producto: {e}"
        finally:
            cursor.close()
            conexion.close()

    def _buscar_mysqldump(self):
        for herramienta in ("mysqldump", "mariadb-dump"):
            ruta = shutil.which(herramienta)
            if ruta:
                return ruta
        for ruta_xampp in ("/opt/lampp/bin/mysqldump", "/opt/lampp/bin/mariadb-dump"):
            if os.path.exists(ruta_xampp):
                return ruta_xampp
        return None

    def generar_respaldo(self, ruta_destino):
        mysqldump = self._buscar_mysqldump()
        if not mysqldump:
            return False, "No se encontró 'mysqldump' ni 'mariadb-dump' en la computadora."

        comando = [
            mysqldump,
            f"-h{self.host}",
            f"-u{self.user}",
            "--triggers",
            "--single-transaction",
            self.database,
        ]
        if self.password:
            comando.insert(3, f"-p{self.password}")

        try:
            with open(ruta_destino, "w", encoding="utf-8") as archivo_sql:
                resultado = subprocess.run(
                    comando,
                    stdout=archivo_sql,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=False
                )

            if resultado.returncode != 0:
                if os.path.exists(ruta_destino):
                    os.remove(ruta_destino)
                return False, f"Error de MySQL al respaldar:\n{resultado.stderr}"

            fecha_str = datetime.now().strftime("%d/%m/%Y %H:%M")
            with open(self.archivo_estado_backup, "w", encoding="utf-8") as f:
                json.dump({"fecha": fecha_str, "archivo": ruta_destino}, f, ensure_ascii=False, indent=2)

            return True, ruta_destino
        except Exception as e:
            if os.path.exists(ruta_destino):
                os.remove(ruta_destino)
            return False, f"Error inesperado al crear el respaldo: {e}"

    def obtener_fecha_ultimo_respaldo(self):
        if os.path.exists(self.archivo_estado_backup):
            try:
                with open(self.archivo_estado_backup, "r", encoding="utf-8") as f:
                    return json.load(f).get("fecha")
            except Exception:
                return None
        return None