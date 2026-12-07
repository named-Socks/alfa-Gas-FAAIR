import calendar
from datetime import date, datetime
import os
import customtkinter as ctk
from tkinter import ttk, messagebox
from PIL import Image
from database import formatear_fecha, ComboBuscable, centrar_modal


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
            nav, text="◀", width=34, height=30, fg_color="transparent",
            hover_color="#18321E", text_color="#FFFFFF", font=("Arial", 14, "bold"),
            command=self._mes_anterior
        ).pack(side="left", padx=6)

        self.lbl_mes = ctk.CTkLabel(
            nav, text="", font=("Arial", 14, "bold"), text_color="#FFFFFF"
        )
        self.lbl_mes.pack(side="left", expand=True)

        ctk.CTkButton(
            nav, text="▶", width=34, height=30, fg_color="transparent",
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
            text="💲 Registrar nuevo precio",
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
            text="📅",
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
            text="✕",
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
            text="📅",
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
        texto = self.entry_precio.get().strip().replace("$", "").replace(",", ".")
        try:
            valor = round(float(texto), 2)
        except ValueError:
            self.lbl_error.configure(text="Ingresa un precio numérico válido.")
            return
        if valor <= 0:
            self.lbl_error.configure(text="El precio debe ser mayor a $0.00.")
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
                text="🔥 ALFA GAS      Productos y precios",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=22)

        ctk.CTkButton(
            header,
            text="Salir 🚪",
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
            text="Menú 🏠",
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
            text="",
            font=("Arial", 22, "bold"),
            text_color="#FFFFFF"
        )
        self.lbl_admin.pack(side="right", padx=(12, 14))

        main_frame = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=15)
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
            values=["Solo precios vigentes", "Todo el historial"],
            width=240,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_vigencia.pack(side="left", padx=(0, 12), pady=12)

        self.combo_tipo = ComboBuscable(
            top_bar,
            values=["Todos los tipos", "GAS_ESTACIONARIO", "CILINDRO"],
            width=235,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_tipo.pack(side="left", padx=(0, 12), pady=12)

        self.entry_buscar = ctk.CTkEntry(
            top_bar,
            placeholder_text="🔍 Buscar producto o código...",
            width=260,
            height=44,
            font=("Arial", 16),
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
            text="💲 Actualizar precio",
            width=185,
            height=44,
            fg_color="#214328",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self._abrir_actualizar_precio
        ).pack(side="right", padx=(10, 16), pady=12)

        tabla_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        tabla_frame.pack(fill="both", expand=True, padx=20, pady=(4, 18))

        scroll_y = ttk.Scrollbar(tabla_frame, orient="vertical")
        scroll_x = ttk.Scrollbar(tabla_frame, orient="horizontal")

        columnas = ("codigo", "nombre", "tipo", "precio", "inicio", "fin", "admin")
        self.tabla = ttk.Treeview(
            tabla_frame,
            columns=columnas,
            show="headings",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set
        )
        scroll_y.config(command=self.tabla.yview)
        scroll_x.config(command=self.tabla.xview)

        encabezados = ["Código", "Producto", "Tipo", "Precio", "Vigente desde", "Vigente hasta", "Registró"]
        anchos = [110, 260, 185, 130, 155, 205, 180]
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
                    f["nombre_adm"] or "Sistema"
                )
            )

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"👤 {self.controller.admin_actual}")
        self.cargar_datos()