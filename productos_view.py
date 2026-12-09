import calendar
from datetime import date, datetime
import os
import customtkinter as ctk
from tkinter import ttk, messagebox
from PIL import Image
from database import formatear_fecha, ComboBuscable, centrar_modal
from iconos import obtener_icono
from excepciones import ValidacionError
from validaciones import (
    validar_capacidad_kg,
    validar_codigo_producto,
    validar_nombre_producto,
    validar_precio_producto,
)


class _MiniCalendario(ctk.CTkToplevel):
    """Calendario emergente ligero compatible con ventanas modales."""

    MESES = [
        "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
    ]

    def __init__(self, master, fecha_base, al_seleccionar):
        super().__init__(master)
        self.al_seleccionar = al_seleccionar
        self.anio = fecha_base.year
        self.mes = fecha_base.month

        self.title("Seleccionar fecha")
        self.geometry("300x295")
        self.resizable(False, False)
        self.configure(fg_color="#FFFFFF")
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.bind("<Escape>", lambda _: self._cerrar())

        nav = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=44)
        nav.pack(fill="x")
        nav.pack_propagate(False)

        ctk.CTkButton(
            nav, text="", image=obtener_icono("chevron_left", "#FFFFFF", 16),
            width=34, height=30, fg_color="transparent",
            hover_color="#18321E", text_color="#FFFFFF", font=("Arial", 14, "bold"),
            command=self._mes_anterior
        ).pack(side="left", padx=6)

        self.lbl_mes = ctk.CTkLabel(
            nav, text="", font=("Arial", 14, "bold"), text_color="#FFFFFF"
        )
        self.lbl_mes.pack(side="left", expand=True)

        ctk.CTkButton(
            nav, text="", image=obtener_icono("chevron_right", "#FFFFFF", 16),
            width=34, height=30, fg_color="transparent",
            hover_color="#18321E", text_color="#FFFFFF", font=("Arial", 14, "bold"),
            command=self._mes_siguiente
        ).pack(side="right", padx=6)

        self.grid_dias = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_dias.pack(fill="both", expand=True, padx=10, pady=8)

        self._dibujar_dias()
        self.after(30, self._posicionar)

    def _posicionar(self):
        self.update_idletasks()
        x = self.master.winfo_rootx() + (self.master.winfo_width() - self.winfo_width()) // 2
        y = self.master.winfo_rooty() + (self.master.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.grab_set()

    def _cerrar(self):
        if self.master and self.master.winfo_exists():
            self.master.grab_set()
        self.destroy()

    def _mes_anterior(self):
        if self.mes == 1:
            self.mes = 12
            self.anio -= 1
        else:
            self.mes -= 1
        self._dibujar_dias()

    def _mes_siguiente(self):
        if self.mes == 12:
            self.mes = 1
            self.anio += 1
        else:
            self.mes += 1
        self._dibujar_dias()

    def _dibujar_dias(self):
        for w in self.grid_dias.winfo_children():
            w.destroy()

        self.lbl_mes.configure(text=f"{self.MESES[self.mes - 1]} {self.anio}")
        for col, nombre in enumerate(["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"]):
            self.grid_dias.grid_columnconfigure(col, weight=1)
            ctk.CTkLabel(
                self.grid_dias, text=nombre, font=("Arial", 12, "bold"), text_color="#4B5563"
            ).grid(row=0, column=col, pady=(0, 4))

        hoy = date.today()
        for fila_idx, semana in enumerate(calendar.monthcalendar(self.anio, self.mes), start=1):
            for col_idx, dia in enumerate(semana):
                if dia == 0:
                    continue
                fecha_celda = date(self.anio, self.mes, dia)
                es_hoy = (fecha_celda == hoy)
                ctk.CTkButton(
                    self.grid_dias,
                    text=str(dia),
                    width=34,
                    height=30,
                    corner_radius=6,
                    fg_color="#E8F5E9" if es_hoy else "#F8F9FA",
                    hover_color="#214328",
                    text_color="#1E293B",
                    font=("Arial", 12, "bold" if es_hoy else "normal"),
                    command=lambda f=fecha_celda: self._elegir(f)
                ).grid(row=fila_idx, column=col_idx, padx=2, pady=2)

    def _elegir(self, fecha_elegida):
        self.al_seleccionar(fecha_elegida)
        self._cerrar()


class ModalActualizarPrecio(ctk.CTkToplevel):
    """Ventana emergente para registrar un nuevo precio con fecha de inicio y fin."""

    def __init__(self, parent, db, producto, nombre_admin, al_guardar):
        super().__init__(parent)
        self.db = db
        self.producto = producto
        self.nombre_admin = nombre_admin
        self.al_guardar = al_guardar

        self.title("Actualizar precio - Alfa Gas")
        self.geometry("490x560")
        self.resizable(False, False)
        self.configure(fg_color="#F4F6F7")
        self.transient(parent.winfo_toplevel())
        self.bind("<Escape>", lambda _: self.destroy())

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=66)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            image=obtener_icono("dollar", "#FFFFFF", 22),
            text="  Registrar nuevo precio",
            compound="left",
            font=("Arial", 21, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=24)

        card = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#D5DBDB")
        card.pack(fill="both", expand=True, padx=20, pady=16)

        # Pie fijo antes del cuerpo desplazable para que los botones nunca se corten
        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.pack(fill="x", side="bottom", padx=24, pady=(6, 16))
        btns.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            btns,
            text="Cancelar",
            height=44,
            fg_color="#FFFFFF",
            text_color="#1E293B",
            border_width=1.5,
            border_color="#94A3B8",
            hover_color="#E9ECEF",
            font=("Arial", 15, "bold"),
            corner_radius=10,
            command=self.destroy
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            btns,
            text="Guardar precio",
            height=44,
            fg_color="#214328",
            text_color="#FFFFFF",
            hover_color="#18321E",
            font=("Arial", 15, "bold"),
            corner_radius=10,
            command=self.guardar
        ).grid(row=0, column=1, padx=(6, 0), sticky="ew")

        self.lbl_error = ctk.CTkLabel(
            card, text="", font=("Arial", 13, "bold"), text_color="#C0392B", wraplength=390, justify="center"
        )
        self.lbl_error.pack(side="bottom", pady=(4, 2), padx=20)

        body = ctk.CTkScrollableFrame(
            card,
            fg_color="transparent",
            scrollbar_button_color="#CBD5E1",
            scrollbar_button_hover_color="#94A3B8"
        )
        body.pack(fill="both", expand=True, padx=6, pady=(6, 0))

        ctk.CTkLabel(
            body,
            text=f"Producto: {producto['nombre_producto']}",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(anchor="w", padx=18, pady=(8, 4))

        precio_act = float(producto["precio_producto"] or 0)
        ctk.CTkLabel(
            body,
            text=f"Precio vigente actual: ${precio_act:,.2f}",
            font=("Arial", 14),
            text_color="#4B5563"
        ).pack(anchor="w", padx=18, pady=(0, 12))

        # Nuevo precio
        ctk.CTkLabel(
            body,
            text="Nuevo precio ($ MXN) *",
            font=("Arial", 15, "bold"),
            text_color="#1E293B"
        ).pack(anchor="w", padx=18, pady=(0, 4))

        self.entry_precio = ctk.CTkEntry(
            body,
            height=42,
            font=("Arial", 15),
            corner_radius=10,
            border_width=2,
            border_color="#214328",
            placeholder_text="Ej. 220.00"
        )
        self.entry_precio.pack(fill="x", padx=18)
        self.entry_precio.bind("<Return>", lambda _: self.guardar())

        # Fecha de inicio
        ctk.CTkLabel(
            body,
            text="Fecha de inicio (DD/MM/AAAA) *",
            font=("Arial", 15, "bold"),
            text_color="#1E293B"
        ).pack(anchor="w", padx=18, pady=(12, 4))

        fila_inicio = ctk.CTkFrame(body, fg_color="transparent")
        fila_inicio.pack(fill="x", padx=18)

        self.entry_inicio = ctk.CTkEntry(
            fila_inicio,
            height=42,
            font=("Arial", 15),
            corner_radius=10,
            border_width=1.5,
            border_color="#94A3B8",
            placeholder_text="DD/MM/AAAA"
        )
        self.entry_inicio.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.entry_inicio.insert(0, date.today().strftime("%d/%m/%Y"))

        ctk.CTkButton(
            fila_inicio,
            text="",
            image=obtener_icono("calendar", "#214328", 18),
            width=46,
            height=42,
            fg_color="#EEF4F0",
            hover_color="#D5E5DA",
            text_color="#214328",
            border_width=1.5,
            border_color="#214328",
            font=("Arial", 16),
            corner_radius=10,
            command=lambda: self._abrir_calendario(self.entry_inicio)
        ).pack(side="right")

        # Fecha de fin
        ctk.CTkLabel(
            body,
            text="Fecha de fin (opcional — vacío = vigente)",
            font=("Arial", 15, "bold"),
            text_color="#1E293B"
        ).pack(anchor="w", padx=18, pady=(12, 4))

        fila_fin = ctk.CTkFrame(body, fg_color="transparent")
        fila_fin.pack(fill="x", padx=18, pady=(0, 10))

        self.entry_fin = ctk.CTkEntry(
            fila_fin,
            height=42,
            font=("Arial", 15),
            corner_radius=10,
            border_width=1.5,
            border_color="#94A3B8",
            placeholder_text="Sin fecha de fin (Vigente)"
        )
        self.entry_fin.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            fila_fin,
            text="",
            image=obtener_icono("close", "#C0392B", 15),
            width=40,
            height=42,
            fg_color="#F8F9FA",
            hover_color="#FADBD8",
            text_color="#C0392B",
            border_width=1.5,
            border_color="#CBD5E1",
            font=("Arial", 14, "bold"),
            corner_radius=10,
            command=lambda: self.entry_fin.delete(0, "end")
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            fila_fin,
            text="",
            image=obtener_icono("calendar", "#214328", 18),
            width=46,
            height=42,
            fg_color="#EEF4F0",
            hover_color="#D5E5DA",
            text_color="#214328",
            border_width=1.5,
            border_color="#214328",
            font=("Arial", 16),
            corner_radius=10,
            command=lambda: self._abrir_calendario(self.entry_fin)
        ).pack(side="right")

        self.after(60, self._centrar)

    @staticmethod
    def _parsear_fecha(texto):
        t = texto.strip()
        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(t, fmt).date()
            except ValueError:
                continue
        return None

    def _abrir_calendario(self, entry_destino):
        fecha_actual = self._parsear_fecha(entry_destino.get()) or date.today()

        def poner_fecha(f):
            entry_destino.delete(0, "end")
            entry_destino.insert(0, f.strftime("%d/%m/%Y"))

        _MiniCalendario(self, fecha_actual, poner_fecha)

    def _centrar(self):
        centrar_modal(self, 490, 580, self.entry_precio)

    def guardar(self):
        tipo_prod = self.producto.get("tipo_producto", "CILINDRO_PORTATIL")
        try:
            valor = validar_precio_producto(self.entry_precio.get(), tipo_producto=tipo_prod)
        except ValidacionError as e:
            self.lbl_error.configure(text=str(e))
            return

        f_inicio = self._parsear_fecha(self.entry_inicio.get())
        if not f_inicio:
            self.lbl_error.configure(text="Ingresa una fecha de inicio válida (DD/MM/AAAA).")
            return

        txt_fin = self.entry_fin.get().strip()
        f_fin = None
        if txt_fin:
            f_fin = self._parsear_fecha(txt_fin)
            if not f_fin:
                self.lbl_error.configure(text="La fecha de fin no es válida (DD/MM/AAAA).")
                return
            if f_fin < f_inicio:
                self.lbl_error.configure(text="La fecha de fin no puede ser anterior a la de inicio.")
                return

        self.lbl_error.configure(text="")

        ok, msg = self.db.registrar_precio_producto(
            self.producto["id_producto"],
            valor,
            nombre_admin=self.nombre_admin,
            fecha_inicio=f_inicio.strftime("%Y-%m-%d"),
            fecha_fin=f_fin.strftime("%Y-%m-%d") if f_fin else None
        )
        if ok:
            self.destroy()
            self.al_guardar()
            messagebox.showinfo("Precio actualizado", msg)
        else:
            self.lbl_error.configure(text=msg)


class ModalNuevoProducto(ctk.CTkToplevel):
    """Ventana emergente para dar de alta un producto y opcionalmente su precio inicial."""

    def __init__(self, parent, db, nombre_admin, al_guardar):
        super().__init__(parent)
        self.db = db
        self.nombre_admin = nombre_admin
        self.al_guardar = al_guardar

        self.title("Nuevo producto - Alfa Gas")
        self.geometry("510x670")
        self.resizable(False, False)
        self.configure(fg_color="#F4F6F7")
        self.transient(parent.winfo_toplevel())
        self.bind("<Escape>", lambda _: self.destroy())

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=64)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            image=obtener_icono("plus", "#FFFFFF", 22),
            text="  Registrar nuevo producto",
            compound="left",
            font=("Arial", 21, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=24)

        card = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#D5DBDB")
        card.pack(fill="both", expand=True, padx=18, pady=14)

        footer = ctk.CTkFrame(card, fg_color="transparent")
        footer.pack(fill="x", side="bottom", padx=18, pady=(0, 14))

        self.lbl_error = ctk.CTkLabel(footer, text="", font=("Arial", 13, "bold"), text_color="#C0392B", wraplength=430)
        self.lbl_error.pack(anchor="w", pady=(0, 8))

        btns = ctk.CTkFrame(footer, fg_color="transparent")
        btns.pack(fill="x")
        ctk.CTkButton(
            btns, text="Cancelar", height=42, fg_color="#E5E7EB", hover_color="#D1D5DB",
            text_color="#1E293B", font=("Arial", 15, "bold"), corner_radius=10, command=self.destroy
        ).pack(side="left", expand=True, fill="x", padx=(0, 8))
        ctk.CTkButton(
            btns, text=" Guardar producto", image=obtener_icono("save", "#FFFFFF", 18), compound="left",
            height=42, fg_color="#214328", hover_color="#18321E",
            text_color="#FFFFFF", font=("Arial", 15, "bold"), corner_radius=10, command=self.guardar
        ).pack(side="right", expand=True, fill="x", padx=(8, 0))

        body = ctk.CTkScrollableFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=10, pady=(10, 6))

        # Código y Capacidad en una fila
        fila_cod = ctk.CTkFrame(body, fg_color="transparent")
        fila_cod.pack(fill="x", padx=8, pady=(4, 6))

        col_cod = ctk.CTkFrame(fila_cod, fg_color="transparent")
        col_cod.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkLabel(col_cod, text="Código (máx. 8):", font=("Arial", 14, "bold"), text_color="#1E293B").pack(anchor="w")
        self.entry_codigo = ctk.CTkEntry(
            col_cod, height=40, font=("Arial", 14), corner_radius=8,
            border_width=1.5, border_color="#94A3B8", placeholder_text="Ej: CIL-50"
        )
        self.entry_codigo.pack(fill="x", pady=(4, 0))

        col_cap = ctk.CTkFrame(fila_cod, fg_color="transparent")
        col_cap.pack(side="right", fill="x", expand=True, padx=(8, 0))
        ctk.CTkLabel(col_cap, text="Capacidad (kg):", font=("Arial", 14, "bold"), text_color="#1E293B").pack(anchor="w")
        self.entry_capacidad = ctk.CTkEntry(
            col_cap, height=40, font=("Arial", 14), corner_radius=8,
            border_width=1.5, border_color="#94A3B8", placeholder_text="Ej: 50"
        )
        self.entry_capacidad.pack(fill="x", pady=(4, 0))

        ctk.CTkLabel(body, text="Nombre del producto:", font=("Arial", 14, "bold"), text_color="#1E293B").pack(anchor="w", padx=8, pady=(6, 4))
        self.entry_nombre = ctk.CTkEntry(
            body, height=40, font=("Arial", 14), corner_radius=8,
            border_width=1.5, border_color="#94A3B8", placeholder_text="Ej: Cilindro Gas LP 50 kg"
        )
        self.entry_nombre.pack(fill="x", padx=8, pady=(0, 8))

        ctk.CTkLabel(body, text="Tipo de producto:", font=("Arial", 14, "bold"), text_color="#1E293B").pack(anchor="w", padx=8, pady=(4, 4))
        self.combo_tipo = ctk.CTkOptionMenu(
            body,
            values=["CILINDRO_PORTATIL", "GAS_ESTACIONARIO"],
            height=40,
            font=("Arial", 14),
            fg_color="#EEF4F0",
            button_color="#214328",
            button_hover_color="#18321E",
            text_color="#1E293B",
            command=self._al_cambiar_tipo
        )
        self.combo_tipo.set("CILINDRO_PORTATIL")
        self.combo_tipo.pack(fill="x", padx=8, pady=(0, 10))

        ctk.CTkLabel(
            body, text="Precio inicial ($) — opcional:", font=("Arial", 14, "bold"), text_color="#1E293B"
        ).pack(anchor="w", padx=8, pady=(6, 4))
        self.entry_precio = ctk.CTkEntry(
            body, height=40, font=("Arial", 14), corner_radius=8,
            border_width=1.5, border_color="#94A3B8", placeholder_text="Ej: 436.00 (dejar vacío si aún no tiene)"
        )
        self.entry_precio.pack(fill="x", padx=8, pady=(0, 8))

        ctk.CTkLabel(body, text="Fecha de inicio (si registras precio):", font=("Arial", 14, "bold"), text_color="#1E293B").pack(anchor="w", padx=8, pady=(4, 4))
        fila_ini = ctk.CTkFrame(body, fg_color="transparent")
        fila_ini.pack(fill="x", padx=8, pady=(0, 8))
        self.entry_inicio = ctk.CTkEntry(
            fila_ini, height=40, font=("Arial", 14), corner_radius=8,
            border_width=1.5, border_color="#94A3B8", placeholder_text="DD/MM/AAAA"
        )
        self.entry_inicio.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.entry_inicio.insert(0, date.today().strftime("%d/%m/%Y"))
        ctk.CTkButton(
            fila_ini, text="", image=obtener_icono("calendar", "#214328", 18), width=44, height=40,
            fg_color="#EEF4F0", hover_color="#D5E5DA",
            text_color="#214328", border_width=1.5, border_color="#214328", corner_radius=8,
            command=lambda: self._abrir_calendario(self.entry_inicio)
        ).pack(side="right")

        ctk.CTkLabel(body, text="Fecha de fin (opcional — vacío = vigente):", font=("Arial", 14, "bold"), text_color="#1E293B").pack(anchor="w", padx=8, pady=(4, 4))
        fila_fin = ctk.CTkFrame(body, fg_color="transparent")
        fila_fin.pack(fill="x", padx=8, pady=(0, 8))
        self.entry_fin = ctk.CTkEntry(
            fila_fin, height=40, font=("Arial", 14), corner_radius=8,
            border_width=1.5, border_color="#94A3B8", placeholder_text="Sin fecha de fin (Vigente)"
        )
        self.entry_fin.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(
            fila_fin, text="", image=obtener_icono("close", "#C0392B", 15), width=38, height=40,
            fg_color="#F8F9FA", hover_color="#FADBD8",
            text_color="#C0392B", border_width=1.5, border_color="#CBD5E1", corner_radius=8,
            command=lambda: self.entry_fin.delete(0, "end")
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            fila_fin, text="", image=obtener_icono("calendar", "#214328", 18), width=44, height=40,
            fg_color="#EEF4F0", hover_color="#D5E5DA",
            text_color="#214328", border_width=1.5, border_color="#214328", corner_radius=8,
            command=lambda: self._abrir_calendario(self.entry_fin)
        ).pack(side="right")

        self.after(60, lambda: centrar_modal(self, 510, 670, self.entry_codigo))

    def _al_cambiar_tipo(self, tipo):
        if tipo == "GAS_ESTACIONARIO":
            self.entry_capacidad.delete(0, "end")
            self.entry_capacidad.configure(state="disabled", placeholder_text="No aplica")
        else:
            self.entry_capacidad.configure(state="normal", placeholder_text="Ej: 50")

    def _abrir_calendario(self, entry_destino):
        fecha_actual = ModalActualizarPrecio._parsear_fecha(entry_destino.get()) or date.today()

        def poner_fecha(f):
            entry_destino.delete(0, "end")
            entry_destino.insert(0, f.strftime("%d/%m/%Y"))

        _MiniCalendario(self, fecha_actual, poner_fecha)

    def guardar(self):
        tipo = self.combo_tipo.get()
        capacidad = None
        precio_inicial = None
        f_inicio = None
        f_fin = None

        try:
            codigo = validar_codigo_producto(self.entry_codigo.get())
            nombre = validar_nombre_producto(self.entry_nombre.get())
            if tipo not in ("CILINDRO_PORTATIL", "GAS_ESTACIONARIO"):
                raise ValidacionError("Selecciona un tipo de producto válido.")

            if tipo == "CILINDRO_PORTATIL":
                capacidad = validar_capacidad_kg(self.entry_capacidad.get())

            txt_precio = self.entry_precio.get().strip()
            if txt_precio:
                precio_inicial = validar_precio_producto(txt_precio, tipo_producto=tipo)
                f_inicio = ModalActualizarPrecio._parsear_fecha(self.entry_inicio.get())
                if not f_inicio:
                    raise ValidacionError("Ingresa una fecha de inicio válida (DD/MM/AAAA).")
                txt_fin = self.entry_fin.get().strip()
                if txt_fin:
                    f_fin = ModalActualizarPrecio._parsear_fecha(txt_fin)
                    if not f_fin:
                        raise ValidacionError("La fecha de fin no es válida (DD/MM/AAAA).")
                    if f_fin < f_inicio:
                        raise ValidacionError("La fecha de fin no puede ser anterior a la de inicio.")
        except ValidacionError as e:
            self.lbl_error.configure(text=str(e))
            return

        self.lbl_error.configure(text="")

        ok, msg = self.db.crear_producto(
            codigo_producto=codigo,
            nombre_producto=nombre,
            tipo_producto=tipo,
            capacidad_kg=capacidad,
            precio_inicial=precio_inicial,
            fecha_inicio=f_inicio.strftime("%Y-%m-%d") if f_inicio else None,
            fecha_fin=f_fin.strftime("%Y-%m-%d") if f_fin else None,
            nombre_admin=self.nombre_admin
        )
        if ok:
            self.destroy()
            self.al_guardar()
            messagebox.showinfo("Producto registrado", msg)
        else:
            self.lbl_error.configure(text=msg)


class ProductosView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self._filas_cache = {}
        self._modal = None

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=88)
        header.pack(fill="x", side="top")

        ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "alfaGasIcono.png")
        if os.path.exists(ruta_icono):
            img_icono = Image.open(ruta_icono)
            self.icono_alfa = ctk.CTkImage(light_image=img_icono, dark_image=img_icono, size=(209, 71))
            ctk.CTkLabel(
                header,
                image=self.icono_alfa,
                text="   Productos y precios",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=18)
        else:
            ctk.CTkLabel(
                header,
                image=obtener_icono("flame", "#F5B041", 28),
                text="  ALFA GAS      Productos y precios",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=22)

        ctk.CTkButton(
            header,
            text="Salir ",
            image=obtener_icono("logout", "#C0392B", 20),
            compound="right",
            fg_color="#FFFFFF",
            text_color="#C0392B",
            border_width=2,
            border_color="#C0392B",
            hover_color="#FADBD8",
            font=("Arial", 18, "bold"),
            width=128,
            height=48,
            corner_radius=22,
            command=self._cerrar_sesion
        ).pack(side="right", padx=(5, 32))

        ctk.CTkButton(
            header,
            text="Menú ",
            image=obtener_icono("home", "#214328", 20),
            compound="right",
            fg_color="#F8F9FA",
            text_color="#214328",
            hover_color="#E2E6EA",
            font=("Arial", 18, "bold"),
            width=142,
            height=48,
            corner_radius=22,
            command=lambda: self.controller.mostrar_pantalla("menu")
        ).pack(side="right", padx=(10, 5))

        self.lbl_admin = ctk.CTkLabel(
            header,
            image=obtener_icono("user", "#FFFFFF", 20),
            compound="left",
            text="",
            font=("Arial", 22, "bold"),
            text_color="#FFFFFF"
        )
        self.lbl_admin.pack(side="right", padx=(12, 14))

        main_frame = ctk.CTkFrame(
            self,
            fg_color="#FFFFFF",
            corner_radius=15,
            border_width=1.5,
            border_color="#214328"
        )
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # Panel uniforme de filtros
        top_bar = ctk.CTkFrame(
            main_frame,
            fg_color="#EEF4F0",
            border_width=1.5,
            border_color="#B8CEBE",
            corner_radius=12
        )
        top_bar.pack(fill="x", padx=20, pady=(18, 12))

        ctk.CTkLabel(top_bar, text="Mostrar:", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            side="left", padx=(16, 8), pady=12
        )

        self.combo_vigencia = ComboBuscable(
            top_bar,
            values=["Solo precios activos", "Todo el historial"],
            width=225,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_vigencia.pack(side="left", padx=(0, 10), pady=12)

        self.combo_tipo = ComboBuscable(
            top_bar,
            values=["Todos los tipos", "GAS_ESTACIONARIO", "CILINDRO_PORTATIL"],
            width=235,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_tipo.pack(side="left", padx=(0, 10), pady=12)

        self.entry_buscar = ctk.CTkEntry(
            top_bar,
            placeholder_text="Buscar producto o código...",
            width=230,
            height=44,
            font=("Arial", 15),
            fg_color="#FFFFFF",
            text_color="#111827",
            border_width=2,
            border_color="#214328",
            corner_radius=10
        )
        self.entry_buscar.pack(side="left", padx=(0, 10), pady=12)
        self.entry_buscar.bind("<KeyRelease>", lambda _: self.cargar_datos())

        ctk.CTkButton(
            top_bar,
            text=" Nuevo producto",
            image=obtener_icono("plus", "#FFFFFF", 18),
            compound="left",
            width=172,
            height=44,
            fg_color="#1E40AF",
            hover_color="#1E3A8A",
            text_color="#FFFFFF",
            font=("Arial", 15, "bold"),
            corner_radius=10,
            command=self._abrir_nuevo_producto
        ).pack(side="right", padx=(6, 16), pady=12)

        ctk.CTkButton(
            top_bar,
            text=" Desactivar",
            image=obtener_icono("ban", "#FFFFFF", 18),
            compound="left",
            width=136,
            height=44,
            fg_color="#991B1B",
            hover_color="#7F1D1D",
            text_color="#FFFFFF",
            font=("Arial", 15, "bold"),
            corner_radius=10,
            command=self._desactivar_precio_seleccionado
        ).pack(side="right", padx=(6, 0), pady=12)

        ctk.CTkButton(
            top_bar,
            text=" Actualizar precio",
            image=obtener_icono("dollar", "#FFFFFF", 18),
            compound="left",
            width=182,
            height=44,
            fg_color="#214328",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 15, "bold"),
            corner_radius=10,
            command=self._abrir_actualizar_precio
        ).pack(side="right", padx=(6, 0), pady=12)

        tabla_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        tabla_frame.pack(fill="both", expand=True, padx=20, pady=(4, 18))

        scroll_y = ttk.Scrollbar(tabla_frame, orient="vertical")
        scroll_x = ttk.Scrollbar(tabla_frame, orient="horizontal")

        columnas = ("codigo", "nombre", "tipo", "precio", "inicio", "fin", "estado", "admin")
        self.tabla = ttk.Treeview(
            tabla_frame,
            columns=columnas,
            show="headings",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set
        )
        scroll_y.config(command=self.tabla.yview)
        scroll_x.config(command=self.tabla.xview)

        encabezados = ["Código", "Producto", "Tipo", "Precio", "Vigente desde", "Vigente hasta", "Estado", "Registró"]
        anchos = [100, 240, 175, 115, 140, 185, 105, 160]
        for col, texto, ancho in zip(columnas, encabezados, anchos):
            self.tabla.heading(col, text=texto)
            self.tabla.column(col, anchor="center", width=ancho, minwidth=ancho)

        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        self.tabla.pack(side="left", fill="both", expand=True)

    def _cerrar_sesion(self):
        self.controller.admin_actual = None
        self.controller.id_sucursal_actual = None
        self.controller.mostrar_pantalla("login")

    def _abrir_nuevo_producto(self):
        if self._modal is not None and self._modal.winfo_exists():
            self._modal.focus()
            return
        self._modal = ModalNuevoProducto(
            self,
            db=self.controller.db,
            nombre_admin=self.controller.admin_actual,
            al_guardar=self.cargar_datos
        )

    def _desactivar_precio_seleccionado(self):
        sel = self.tabla.selection()
        if not sel:
            messagebox.showwarning("Selecciona un precio", "Haz clic sobre un precio activo en la tabla para desactivarlo.")
            return
        fila = self._filas_cache.get(sel[0])
        if not fila or not fila.get("id_precio"):
            messagebox.showwarning("Sin precio", "El producto seleccionado no tiene un registro de precio.")
            return
        if fila.get("activo") != 1:
            messagebox.showinfo("Precio inactivo", "Este registro de precio ya se encuentra inactivo.")
            return
        if not messagebox.askyesno(
            "Confirmar desactivación",
            f"¿Deseas marcar como inactivo el precio ${float(fila['precio_producto']):,.2f} de '{fila['nombre_producto']}'?"
        ):
            return
        ok, msg = self.controller.db.desactivar_precio_producto(fila["id_precio"])
        if ok:
            self.cargar_datos()
            messagebox.showinfo("Precio desactivado", msg)
        else:
            messagebox.showerror("Error", msg)

    def _abrir_actualizar_precio(self):
        sel = self.tabla.selection()
        if not sel:
            messagebox.showwarning("Selecciona un producto", "Haz clic sobre un producto en la tabla para actualizar su precio.")
            return
        fila = self._filas_cache.get(sel[0])
        if not fila:
            return
        if self._modal is not None and self._modal.winfo_exists():
            self._modal.focus()
            return
        self._modal = ModalActualizarPrecio(
            self,
            db=self.controller.db,
            producto=fila,
            nombre_admin=self.controller.admin_actual,
            al_guardar=self.cargar_datos
        )

    def cargar_datos(self):
        for item in self.tabla.get_children():
            self.tabla.delete(item)
        self._filas_cache.clear()

        solo_vig = (self.combo_vigencia.get() != "Todo el historial")
        tipo_filtro = self.combo_tipo.get()
        busqueda = self.entry_buscar.get().strip().lower()

        filas = self.controller.db.obtener_productos_y_precios(solo_vigentes=solo_vig)
        for idx, f in enumerate(filas):
            if tipo_filtro and tipo_filtro != "Todos los tipos" and f["tipo_producto"] != tipo_filtro:
                continue
            if busqueda:
                cod = (f["codigo_producto"] or "").lower()
                nom = (f["nombre_producto"] or "").lower()
                if busqueda not in cod and busqueda not in nom:
                    continue

            iid = f"prod_{idx}"
            self._filas_cache[iid] = f
            precio_txt = f"${float(f['precio_producto']):,.2f}" if f["precio_producto"] is not None else "Sin precio"
            fin_txt = "Fecha actual (Vigente)" if f["fecha_fin"] is None and f["id_precio"] else formatear_fecha(f["fecha_fin"])
            if not f["id_precio"]:
                estado_txt = "Sin precio"
            elif f.get("activo") == 1:
                estado_txt = "Activo"
            else:
                estado_txt = "Inactivo"

            self.tabla.insert(
                "",
                "end",
                iid=iid,
                values=(
                    f["codigo_producto"],
                    f["nombre_producto"],
                    f["tipo_producto"],
                    precio_txt,
                    formatear_fecha(f["fecha_inicio"]),
                    fin_txt,
                    estado_txt,
                    f["nombre_adm"] or "Sistema"
                )
            )

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"  {self.controller.admin_actual}")
        self.cargar_datos()