"""Componentes de interfaz reutilizables y optimizados para Alfa Gas."""

import calendar
import unicodedata
from datetime import date
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from ui.config_ui import aplicar_fuente_en_arbol, fuente_escalada
from ui.iconos import obtener_icono


def normalizar_texto(texto):
    """Convierte a minúsculas y elimina acentos para búsquedas flexibles."""
    if not texto:
        return ""
    nfd = unicodedata.normalize("NFD", str(texto))
    sin_acentos = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return sin_acentos.lower().strip()


def vincular_busqueda_con_espera(entry_widget, callback, espera_ms=180):
    """Vincula <KeyRelease> con debounce para evitar consultas SQL por cada tecla."""
    estado = {"job": None}

    def _programar(_event=None):
        if estado["job"] is not None:
            try:
                entry_widget.after_cancel(estado["job"])
            except Exception:
                pass
        estado["job"] = entry_widget.after(espera_ms, _ejecutar)

    def _ejecutar():
        estado["job"] = None
        if entry_widget.winfo_exists():
            callback()

    entry_widget.bind("<KeyRelease>", _programar)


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
            wraplength=440,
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
# Desplegable rápido con búsqueda al escribir (Listbox nativo estilizado)
# ----------------------------------------------------------------------
class ComboBuscable(ctk.CTkFrame):
    """Campo desplegable de alto rendimiento con búsqueda en tiempo real."""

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
        command=None,
    ):
        super().__init__(
            parent,
            fg_color="#FFFFFF",
            border_width=2,
            border_color="#214328",
            corner_radius=10,
            width=width,
            height=height,
        )
        self.pack_propagate(False)
        self.grid_propagate(False)

        self._valores = list(values) if values else []
        self._valores_norm = [(v, normalizar_texto(v)) for v in self._valores]
        self._variable = variable
        self._command = command
        self._font = font
        self._dropdown_font = dropdown_font
        self._popup = None
        self._listbox = None
        self._scrollbar = None
        self._job_busqueda = None
        self._valor_actual = ""
        self._valor_antes_editar = ""
        self._filtradas_actuales = list(self._valores)
        self._sin_coincidencias = False

        self.entry = ctk.CTkEntry(
            self,
            fg_color="transparent",
            border_width=0,
            text_color="#111827",
            placeholder_text=placeholder_text,
            placeholder_text_color="#6B7280",
            font=self._font,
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
            command=self._alternar_dropdown,
        )
        self.btn_flecha.pack(side="right", padx=(2, 4), pady=4)

        if self._variable is not None and self._variable.get():
            self.set(self._variable.get())
        elif self._valores:
            self.set(self._valores[0])

        self.entry.bind("<FocusIn>", self._al_enfocar)
        self.entry.bind("<KeyRelease>", self._al_escribir)
        self.entry.bind("<Return>", self._al_enter)
        self.entry.bind("<Down>", self._navegar_abajo)
        self.entry.bind("<Up>", self._navegar_arriba)
        self.entry.bind("<Tab>", lambda _: self._cerrar_dropdown(restaurar=True))
        self.entry.bind("<Shift-Tab>", lambda _: self._cerrar_dropdown(restaurar=True))
        self.entry.bind("<Escape>", lambda _: self._cerrar_dropdown(restaurar=True))
        self.entry.bind("<FocusOut>", lambda _: self.after(160, self._verificar_foco_salida))
        self.bind("<Unmap>", lambda _: self._cerrar_dropdown(restaurar=True))
        self.bind("<Destroy>", self._al_destruir)

    def _al_destruir(self, _event=None):
        self._cancelar_job_busqueda()
        ComboBuscable._combos_abiertos.discard(self)

    def _cancelar_job_busqueda(self):
        if self._job_busqueda is not None:
            try:
                self.after_cancel(self._job_busqueda)
            except Exception:
                pass
            self._job_busqueda = None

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
        if event.keysym in (
            "Return",
            "Escape",
            "Tab",
            "Shift_L",
            "Shift_R",
            "Control_L",
            "Control_R",
            "Alt_L",
            "Alt_R",
            "Up",
            "Down",
            "Left",
            "Right",
        ):
            return
        self._cancelar_job_busqueda()
        self._job_busqueda = self.after(65, self._ejecutar_busqueda)

    def _ejecutar_busqueda(self):
        self._job_busqueda = None
        if not self.winfo_exists():
            return
        consulta = normalizar_texto(self.entry.get())
        if not consulta:
            filtradas = list(self._valores)
        else:
            filtradas = [v for v, norm in self._valores_norm if consulta in norm]
        self._abrir_dropdown(filtradas)

    def _navegar_abajo(self, _event=None):
        if self._popup is None or not self._popup.winfo_exists():
            self._abrir_dropdown(self._valores)
            return "break"
        if self._listbox is None or self._sin_coincidencias or not self._filtradas_actuales:
            return "break"
        sel = self._listbox.curselection()
        idx = (sel[0] + 1) if sel else 0
        if idx >= len(self._filtradas_actuales):
            idx = 0
        self._listbox.selection_clear(0, "end")
        self._listbox.selection_set(idx)
        self._listbox.see(idx)
        return "break"

    def _navegar_arriba(self, _event=None):
        if self._popup is None or not self._popup.winfo_exists():
            self._abrir_dropdown(self._valores)
            return "break"
        if self._listbox is None or self._sin_coincidencias or not self._filtradas_actuales:
            return "break"
        sel = self._listbox.curselection()
        idx = (sel[0] - 1) if sel else (len(self._filtradas_actuales) - 1)
        if idx < 0:
            idx = len(self._filtradas_actuales) - 1
        self._listbox.selection_clear(0, "end")
        self._listbox.selection_set(idx)
        self._listbox.see(idx)
        return "break"

    def _al_enter(self, _event=None):
        self._cancelar_job_busqueda()
        if (
            self._listbox is not None
            and self._popup is not None
            and self._popup.winfo_exists()
            and not self._sin_coincidencias
        ):
            sel = self._listbox.curselection()
            if sel and 0 <= sel[0] < len(self._filtradas_actuales):
                self._seleccionar_opcion(self._filtradas_actuales[sel[0]])
                return

        texto = self.entry.get().strip()
        if not texto:
            self._cerrar_dropdown(restaurar=True)
            return

        norm = normalizar_texto(texto)
        for v, v_norm in self._valores_norm:
            if v_norm == norm:
                self._seleccionar_opcion(v)
                return

        filtradas = [v for v, v_norm in self._valores_norm if norm in v_norm]
        if filtradas:
            self._seleccionar_opcion(filtradas[0])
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

    def _obtener_escala_widget(self):
        try:
            escala = float(self._get_widget_scaling())
            return escala if escala > 0 else 1.0
        except Exception:
            return 1.0

    def _tamano_fuente_dropdown(self):
        f = self._dropdown_font
        if isinstance(f, (tuple, list)) and len(f) >= 2:
            try:
                return int(f[1])
            except (TypeError, ValueError):
                pass
        elif isinstance(f, ctk.CTkFont):
            try:
                return int(f.cget("size") or 15)
            except Exception:
                pass
        return 15

    def _calcular_geometria_popup(self, top, num_opciones):
        escala = self._obtener_escala_widget()
        ancho_px = max(self.winfo_width(), int(round(190 * escala)))
        filas_visibles = max(1, min(num_opciones, 8))
        alto_fila_logico = max(28, self._tamano_fuente_dropdown() + 15)
        alto_popup_logico = filas_visibles * alto_fila_logico + 12
        alto_popup_px = int(round(alto_popup_logico * escala))
        margen_px = max(2, int(round(2 * escala)))

        x_px = self.winfo_rootx() - top.winfo_rootx()
        top_w = top.winfo_width()
        top_h = top.winfo_height()

        if top_w > 0 and x_px + ancho_px > top_w - 8:
            x_px = max(8, top_w - ancho_px - 8)
        x_px = max(4, x_px)

        y_abajo_px = self.winfo_rooty() - top.winfo_rooty() + self.winfo_height() + margen_px
        y_arriba_px = self.winfo_rooty() - top.winfo_rooty() - alto_popup_px - margen_px

        if top_h > 0 and y_abajo_px + alto_popup_px > top_h - 10 and y_arriba_px >= 10:
            y_px = y_arriba_px
        else:
            y_px = y_abajo_px

        ancho_logico = max(190, int(round(ancho_px / escala)))
        return x_px, y_px, ancho_logico, alto_popup_logico, filas_visibles

    def _abrir_dropdown(self, opciones):
        if not self.winfo_ismapped() or not self.winfo_viewable():
            return
        for otro in list(ComboBuscable._combos_abiertos):
            if otro is not self:
                otro._cerrar_dropdown(restaurar=True)

        self._filtradas_actuales = list(opciones)
        self._sin_coincidencias = len(self._filtradas_actuales) == 0

        top = self.winfo_toplevel()
        x_px, y_px, ancho_logico, alto_logico, filas_visibles = self._calcular_geometria_popup(
            top, len(self._filtradas_actuales)
        )

        if self._popup is None or not self._popup.winfo_exists():
            self._popup = ctk.CTkFrame(
                top,
                fg_color="#FFFFFF",
                border_width=2,
                border_color="#214328",
                corner_radius=10,
                width=ancho_logico,
                height=alto_logico,
            )
            self._popup.pack_propagate(False)

            contenedor = tk.Frame(self._popup, bg="#FFFFFF", bd=0, highlightthickness=0)
            contenedor.pack(fill="both", expand=True, padx=4, pady=4)

            self._scrollbar = ttk.Scrollbar(contenedor, orient="vertical")
            self._listbox = tk.Listbox(
                contenedor,
                bg="#FFFFFF",
                fg="#111827",
                selectbackground="#D4E6D9",
                selectforeground="#214328",
                activestyle="none",
                borderwidth=0,
                highlightthickness=0,
                relief="flat",
                exportselection=False,
                font=self._dropdown_font,
                cursor="hand2",
                yscrollcommand=self._scrollbar.set,
            )
            self._scrollbar.config(command=self._listbox.yview)
            self._listbox.pack(side="left", fill="both", expand=True)

            self._listbox.bind("<Motion>", self._al_hover_listbox)
            self._listbox.bind("<ButtonRelease-1>", self._al_clic_listbox)
            self._listbox.bind("<MouseWheel>", self._al_rueda_listbox)
            self._listbox.bind("<Button-4>", self._al_rueda_listbox)
            self._listbox.bind("<Button-5>", self._al_rueda_listbox)

            ComboBuscable._combos_abiertos.add(self)
        else:
            self._popup.configure(width=ancho_logico, height=alto_logico)
            self._listbox.configure(font=self._dropdown_font)

        # Usar tk.Frame.place directamente para evitar el doble escalado DPI de CTkBaseClass.place
        tk.Frame.place(self._popup, x=x_px, y=y_px)
        self._popup.lift()

        self._listbox.delete(0, "end")
        if self._sin_coincidencias:
            self._listbox.insert("end", " Sin coincidencias")
            self._listbox.configure(fg="#6B7280", height=1)
            self._scrollbar.pack_forget()
            return

        self._listbox.configure(fg="#111827", height=filas_visibles)
        # Inserción en bloque: instantánea incluso con miles de opciones
        self._listbox.insert("end", *[f" {op}" for op in self._filtradas_actuales])

        if len(self._filtradas_actuales) > filas_visibles:
            self._scrollbar.pack(side="right", fill="y")
        else:
            self._scrollbar.pack_forget()

        if self._valor_actual in self._filtradas_actuales:
            idx_activo = self._filtradas_actuales.index(self._valor_actual)
            self._listbox.selection_clear(0, "end")
            self._listbox.selection_set(idx_activo)
            self._listbox.see(idx_activo)

    def _al_hover_listbox(self, event):
        if self._sin_coincidencias or self._listbox is None:
            return
        idx = self._listbox.nearest(event.y)
        if 0 <= idx < len(self._filtradas_actuales):
            self._listbox.selection_clear(0, "end")
            self._listbox.selection_set(idx)

    def _al_clic_listbox(self, event):
        if self._sin_coincidencias or self._listbox is None:
            return
        idx = self._listbox.nearest(event.y)
        if 0 <= idx < len(self._filtradas_actuales):
            self._seleccionar_opcion(self._filtradas_actuales[idx])

    def _al_rueda_listbox(self, event):
        if self._listbox is None:
            return "break"
        try:
            if getattr(event, "num", None) == 4:
                self._listbox.yview_scroll(-3, "units")
            elif getattr(event, "num", None) == 5:
                self._listbox.yview_scroll(3, "units")
            elif getattr(event, "delta", 0):
                paso = -1 if event.delta > 0 else 1
                self._listbox.yview_scroll(paso * 3, "units")
        except Exception:
            pass
        return "break"

    def _cerrar_dropdown(self, restaurar=False):
        self._cancelar_job_busqueda()
        ComboBuscable._combos_abiertos.discard(self)
        if self._popup is not None:
            try:
                self._popup.destroy()
            except Exception:
                pass
            self._popup = None
            self._listbox = None
            self._scrollbar = None

        if restaurar and self.winfo_exists():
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
            self._valores_norm = [(v, normalizar_texto(v)) for v in self._valores]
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
        "",
        "Enero",
        "Febrero",
        "Marzo",
        "Abril",
        "Mayo",
        "Junio",
        "Julio",
        "Agosto",
        "Septiembre",
        "Octubre",
        "Noviembre",
        "Diciembre",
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
            command=self._mes_anterior,
        ).pack(side="left", padx=6)

        self.lbl_mes_anio = ctk.CTkLabel(
            header,
            text="",
            font=("Arial", 14, "bold"),
            text_color="#FFFFFF",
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
            command=self._mes_siguiente,
        ).pack(side="right", padx=6)

        dias_header = ctk.CTkFrame(self, fg_color="#F4F6F7", corner_radius=0)
        dias_header.pack(fill="x", padx=8, pady=(8, 2))
        for i, dia_txt in enumerate(self.DIAS_SEMANA):
            dias_header.grid_columnconfigure(i, weight=1, uniform="dias")
            ctk.CTkLabel(
                dias_header,
                text=dia_txt,
                font=("Arial", 12, "bold"),
                text_color="#374151",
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
            command=lambda: self._elegir(date.today()),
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
            command=lambda: self._elegir(None),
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
                    ctk.CTkLabel(self.grid_dias, text="", height=30).grid(
                        row=fila_idx, column=col_idx, padx=1, pady=1
                    )
                    continue

                fecha_celda = date(self.anio, self.mes, dia)
                es_seleccionada = self.fecha_seleccionada == fecha_celda
                es_hoy = hoy == fecha_celda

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
                    command=lambda f=fecha_celda: self._elegir(f),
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
            height=height,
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
            command=self._abrir_calendario,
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
            command=self.limpiar,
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
                font=fuente_escalada(16, "bold"),
            )
            self.btn_limpiar.pack(side="right", padx=(0, 4))
        else:
            self.btn_fecha._fuente_base = ("Arial", 16, "normal", "roman")
            self.btn_fecha.configure(
                text=f" {self.placeholder}",
                text_color="#4B5563",
                font=fuente_escalada(16),
            )
            self.btn_limpiar.pack_forget()

        if self.on_change:
            self.on_change()

    def limpiar(self):
        self.set_fecha(None)

    def get(self):
        return self._fecha.strftime("%d/%m/%Y") if self._fecha else ""
