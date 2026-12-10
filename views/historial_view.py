import customtkinter as ctk
from tkinter import ttk, messagebox
from core.database import formatear_fecha, texto_a_fecha, armar_direccion, formatear_cantidad_productos
from core.excepciones import ValidacionError
from ui.widgets import SelectorFecha, ComboBuscable, TooltipTabla, vincular_busqueda_con_espera
from ui.iconos import obtener_icono, obtener_logo_alfa


class HistorialView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=88)
        header.pack(fill="x", side="top")

        self.icono_alfa = obtener_logo_alfa(209, 71)
        if self.icono_alfa is not None:
            ctk.CTkLabel(
                header,
                image=self.icono_alfa,
                text="   Historial de ventas",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=18)
        else:
            ctk.CTkLabel(
                header,
                image=obtener_icono("flame", "#F5B041", 28),
                text="  ALFA GAS      Historial de ventas",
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
        top_frame = ctk.CTkFrame(
            main_frame,
            fg_color="#EEF4F0",
            border_width=1.5,
            border_color="#B8CEBE",
            corner_radius=12
        )
        top_frame.pack(fill="x", padx=20, pady=(18, 12))

        ctk.CTkLabel(
            top_frame,
            text="Origen:",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(side="left", padx=(16, 8), pady=12)

        self.combo_origen = ComboBuscable(
            top_frame,
            values=["Todos", "WHATSAPP", "ADMIN"],
            width=185,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_origen.pack(side="left", padx=(0, 16), pady=12)

        ctk.CTkLabel(
            top_frame,
            text="Desde:",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(side="left", padx=(0, 6), pady=12)
        self.entry_desde = SelectorFecha(top_frame, placeholder="Desde", width=185, height=44, on_change=self.cargar_datos)
        self.entry_desde.pack(side="left", padx=(0, 14), pady=12)

        ctk.CTkLabel(
            top_frame,
            text="Hasta:",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(side="left", padx=(0, 6), pady=12)
        self.entry_hasta = SelectorFecha(top_frame, placeholder="Hasta", width=185, height=44, on_change=self.cargar_datos)
        self.entry_hasta.pack(side="left", padx=(0, 12), pady=12)

        ctk.CTkButton(
            top_frame,
            text=" Limpiar",
            image=obtener_icono("refresh", "#1E293B", 18),
            compound="left",
            width=116,
            height=44,
            fg_color="#F5CBA7",
            hover_color="#F0B27A",
            text_color="#1E293B",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self.limpiar_filtros
        ).pack(side="left", padx=(0, 10), pady=12)

        self.entry_busqueda = ctk.CTkEntry(
            top_frame,
            placeholder_text="Buscar folio o cliente...",
            width=265,
            height=44,
            font=("Arial", 16),
            fg_color="#FFFFFF",
            text_color="#111827",
            border_width=2,
            border_color="#214328",
            corner_radius=10
        )
        self.entry_busqueda.pack(side="right", padx=(10, 16), pady=12)
        vincular_busqueda_con_espera(self.entry_busqueda, self.cargar_datos)

        # Tabla
        tabla_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        tabla_frame.pack(fill="both", expand=True, padx=20, pady=(4, 18))

        scroll_y = ttk.Scrollbar(tabla_frame, orient="vertical")
        scroll_x = ttk.Scrollbar(tabla_frame, orient="horizontal")

        columnas = ("folio", "fecha", "cliente", "direccion", "cantidad", "origen", "monto")
        self.tabla = ttk.Treeview(
            tabla_frame,
            columns=columnas,
            show="headings",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set
        )
        scroll_y.config(command=self.tabla.yview)
        scroll_x.config(command=self.tabla.xview)

        encabezados = [
            "Folio", "Fecha entrega", "Cliente", "Dirección de entrega",
            "Cantidad surtida", "Origen", "Monto total"
        ]
        anchos = [115, 175, 210, 290, 165, 130, 150]
        for col, texto, ancho in zip(columnas, encabezados, anchos):
            self.tabla.heading(col, text=texto)
            self.tabla.column(col, anchor="center", width=ancho, minwidth=ancho)

        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        self.tabla.pack(side="left", fill="both", expand=True)

        TooltipTabla(self.tabla, ["direccion"])

    def _cerrar_sesion(self):
        self.controller.admin_actual = None
        self.controller.id_sucursal_actual = None
        self.controller.mostrar_pantalla("login")

    def limpiar_filtros(self):
        self.combo_origen.set("Todos")
        self.entry_desde.limpiar()
        self.entry_hasta.limpiar()
        self.entry_busqueda.delete(0, "end")
        self.cargar_datos()

    def cargar_datos(self):
        try:
            desde = texto_a_fecha(self.entry_desde.get())
            hasta = texto_a_fecha(self.entry_hasta.get())
        except (ValidacionError, ValueError):
            messagebox.showwarning("Fecha inválida", "Selecciona una fecha válida en el calendario.")
            return
        if desde and hasta and desde > hasta:
            messagebox.showwarning("Rango de fechas inválido", "La fecha 'Desde' no puede ser mayor que la fecha 'Hasta'.")
            return

        for item in self.tabla.get_children():
            self.tabla.delete(item)

        condiciones = ["p.estado_pedido = 'ENTREGADO'"]
        params = []

        if self.controller.id_sucursal_actual:
            condiciones.append("p.id_sucursal = %s")
            params.append(self.controller.id_sucursal_actual)

        origen_sel = self.combo_origen.get()
        if origen_sel and origen_sel != "Todos":
            condiciones.append("p.origen_pedido = %s")
            params.append(origen_sel)

        if desde:
            condiciones.append("DATE(COALESCE(p.fecha_entrega_real, p.fecha_registro)) >= %s")
            params.append(desde)
        if hasta:
            condiciones.append("DATE(COALESCE(p.fecha_entrega_real, p.fecha_registro)) <= %s")
            params.append(hasta)

        texto = self.entry_busqueda.get().strip()
        if texto:
            condiciones.append("(c.nombre_cliente LIKE %s OR p.folio LIKE %s)")
            like = f"%{texto}%"
            params.extend([like, like])

        where_sql = " AND ".join(condiciones)

        query = f"""
            SELECT
                p.folio,
                COALESCE(p.fecha_entrega_real, p.fecha_registro) AS fecha_venta,
                c.nombre_cliente,
                d.calle,
                d.num_exterior,
                d.num_interior,
                col.nombre_colonia,
                col.codigo_postal,
                m.nombre_municipio,
                ef.nombre_entidad_fede,
                COALESCE(SUM(CASE WHEN pr.tipo_producto = 'GAS_ESTACIONARIO' THEN dp.cantidad_litros ELSE 0 END), 0) AS total_litros,
                COALESCE(SUM(CASE WHEN pr.tipo_producto = 'CILINDRO_PORTATIL' THEN dp.cantidad_litros ELSE 0 END), 0) AS total_piezas,
                COALESCE(SUM(COALESCE(dp.subtotal, dp.cantidad_litros * COALESCE(dp.precio_unitario, pp.precio_producto))), 0) AS total_monto,
                p.origen_pedido
            FROM pedido p
            JOIN cliente c ON c.id_cliente = p.id_cliente
            JOIN direccion d ON d.id_direccion = p.id_direccion_entrega
            JOIN colonia col ON col.id_colonia = d.id_colonia
            JOIN municipio m ON m.id_municipio = col.id_municipio
            JOIN entidad_federativa ef ON ef.id_entidad_fede = m.id_entidad_fede
            JOIN detalle_pedido dp ON dp.id_pedido = p.id_pedido
            JOIN producto pr ON pr.id_producto = dp.id_producto
            LEFT JOIN precio_producto pp ON pp.id_precio = dp.id_precio
            WHERE {where_sql}
            GROUP BY p.id_pedido, p.folio, fecha_venta, c.nombre_cliente,
                     d.calle, d.num_exterior, d.num_interior, col.nombre_colonia,
                     col.codigo_postal, m.nombre_municipio, ef.nombre_entidad_fede, p.origen_pedido
            ORDER BY fecha_venta DESC, p.id_pedido DESC
        """

        for fila in self.controller.db.consultar(query, tuple(params)):
            cantidad_txt = formatear_cantidad_productos(fila["total_litros"], fila["total_piezas"])
            self.tabla.insert(
                "",
                "end",
                values=(
                    fila["folio"],
                    formatear_fecha(fila["fecha_venta"], "%d/%m/%Y %H:%M"),
                    fila["nombre_cliente"],
                    armar_direccion(fila),
                    cantidad_txt,
                    fila["origen_pedido"],
                    f"${float(fila['total_monto'] or 0):,.2f}",
                ),
            )

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"  {self.controller.admin_actual}")
        self.cargar_datos()