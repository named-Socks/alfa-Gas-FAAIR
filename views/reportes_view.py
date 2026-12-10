import csv
import customtkinter as ctk
from tkinter import ttk, messagebox, filedialog
from core.database import texto_a_fecha, formatear_fecha
from core.excepciones import ValidacionError
from ui.widgets import SelectorFecha, ComboBuscable
from ui.iconos import obtener_icono, obtener_logo_alfa
from ui.filtros_zona import ControladorFiltrosZona


class ReportesView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.datos_actuales = []

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=88)
        header.pack(fill="x", side="top")

        self.icono_alfa = obtener_logo_alfa(209, 71)
        if self.icono_alfa is not None:
            ctk.CTkLabel(
                header,
                image=self.icono_alfa,
                text="   Reportes de ventas por zona",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=18)
        else:
            ctk.CTkLabel(
                header,
                image=obtener_icono("flame", "#F5B041", 28),
                text="  ALFA GAS      Reportes de ventas por zona",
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

        # Panel de filtros rápidos por zona y fechas (tipografía uniforme Arial 16 / 44 px)
        panel_filtros = ctk.CTkFrame(
            main_frame,
            fg_color="#EEF4F0",
            border_width=1.5,
            border_color="#B8CEBE",
            corner_radius=12
        )
        panel_filtros.pack(fill="x", padx=20, pady=(16, 10))

        encabezado_filtros = ctk.CTkFrame(panel_filtros, fg_color="transparent")
        encabezado_filtros.pack(fill="x", padx=16, pady=(10, 4))

        ctk.CTkLabel(
            encabezado_filtros,
            text="Filtros rápidos por zona",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(side="left")

        self.lbl_precio = ctk.CTkLabel(
            encabezado_filtros,
            text="Precio por litro: $00.00",
            font=("Arial", 16, "bold"),
            text_color="#214328"
        )
        self.lbl_precio.pack(side="right")

        # Fila 1: Estado, Ciudad, Colonia, Calle (con búsqueda al escribir y flecha blanca)
        fila_zona = ctk.CTkFrame(panel_filtros, fg_color="transparent")
        fila_zona.pack(fill="x", padx=16, pady=(4, 6))
        fila_zona.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="rep_zona")

        self.combo_estado = ComboBuscable(
            fila_zona,
            values=["Estado: Todos"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
        )
        self.combo_estado.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self.combo_municipio = ComboBuscable(
            fila_zona,
            values=["Ciudad: Todas"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
        )
        self.combo_municipio.grid(row=0, column=1, padx=6, sticky="ew")

        self.combo_colonia = ComboBuscable(
            fila_zona,
            values=["Colonia: Todas"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
        )
        self.combo_colonia.grid(row=0, column=2, padx=6, sticky="ew")

        self.combo_calle = ComboBuscable(
            fila_zona,
            values=["Calle: Todas"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
        )
        self.combo_calle.grid(row=0, column=3, padx=(6, 0), sticky="ew")

        self.filtros_zona = ControladorFiltrosZona(
            db=self.controller.db,
            combo_estado=self.combo_estado,
            combo_municipio=self.combo_municipio,
            combo_colonia=self.combo_colonia,
            combo_calle=self.combo_calle,
            on_change=self.cargar_datos,
        )

        # Fila 2: Desde, Hasta, Origen, Filtrar, Limpiar, Exportar CSV
        fila_fechas = ctk.CTkFrame(panel_filtros, fg_color="transparent")
        fila_fechas.pack(fill="x", padx=16, pady=(4, 12))

        ctk.CTkLabel(fila_fechas, text="Desde:", font=("Arial", 16, "bold"), text_color="#1E293B").pack(side="left", padx=(0, 6))
        self.entry_desde = SelectorFecha(fila_fechas, placeholder="Desde", width=180, height=44, on_change=self.cargar_datos)
        self.entry_desde.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(fila_fechas, text="Hasta:", font=("Arial", 16, "bold"), text_color="#1E293B").pack(side="left", padx=(0, 6))
        self.entry_hasta = SelectorFecha(fila_fechas, placeholder="Hasta", width=180, height=44, on_change=self.cargar_datos)
        self.entry_hasta.pack(side="left", padx=(0, 12))

        self.combo_origen = ComboBuscable(
            fila_fechas,
            values=["Todos los orígenes", "WHATSAPP", "ADMIN"],
            width=215,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_origen.pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            fila_fechas,
            text=" Filtrar",
            image=obtener_icono("search", "#18321E", 18),
            compound="left",
            width=114,
            height=44,
            fg_color="#ABEBC6",
            hover_color="#82E0AA",
            text_color="#18321E",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self.cargar_datos
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            fila_fechas,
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
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            fila_fechas,
            text="Exportar CSV ",
            image=obtener_icono("download", "#FFFFFF", 18),
            compound="right",
            width=170,
            height=44,
            fg_color="#214328",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self.exportar_csv
        ).pack(side="right")

        # Tarjetas KPI de totales
        kpi_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        kpi_frame.pack(fill="x", padx=20, pady=(4, 10))

        self.lbl_total_pedidos = self._crear_tarjeta_kpi(kpi_frame, "Total de Pedidos", "0")
        self.lbl_total_litros = self._crear_tarjeta_kpi(kpi_frame, "Litros Vendidos (Gas)", "0.00 L")
        self.lbl_total_cilindros = self._crear_tarjeta_kpi(kpi_frame, "Cilindros Vendidos", "0 pzas")
        self.lbl_total_ingresos = self._crear_tarjeta_kpi(kpi_frame, "Total de Ingresos", "$0.00")

        # Tabla
        tabla_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        tabla_frame.pack(fill="both", expand=True, padx=20, pady=(4, 18))

        scroll_y = ttk.Scrollbar(tabla_frame, orient="vertical")
        scroll_x = ttk.Scrollbar(tabla_frame, orient="horizontal")

        columnas = ("estado", "municipio", "colonia", "calle", "pedidos", "litros", "cilindros", "ingresos", "ultima")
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
            "Estado", "Ciudad / Municipio", "Colonia", "Calle",
            "Pedidos", "Litros (Gas)", "Cilindros (pzas)", "Total Ingresos", "Última venta"
        ]
        anchos = [135, 155, 185, 210, 85, 125, 125, 145, 125]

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

    def _crear_tarjeta_kpi(self, parent, titulo, valor_inicial):
        card = ctk.CTkFrame(parent, fg_color="#FDEDEC", corner_radius=12, border_width=1.5, border_color="#F5B7B1")
        card.pack(side="left", fill="x", expand=True, padx=8)
        ctk.CTkLabel(card, text=titulo, font=("Arial", 15, "bold"), text_color="#641E16").pack(pady=(10, 2))
        lbl_val = ctk.CTkLabel(card, text=valor_inicial, font=("Arial", 24, "bold"), text_color="#922B21")
        lbl_val.pack(pady=(0, 10))
        return lbl_val

    def _cargar_filtros_zona(self):
        self.filtros_zona.recargar()

    def limpiar_filtros(self):
        self.entry_desde.limpiar()
        self.entry_hasta.limpiar()
        self.combo_origen.set("Todos los orígenes")
        self.filtros_zona.limpiar(notificar=False)
        self.cargar_datos()

    def cargar_datos(self):
        try:
            desde = texto_a_fecha(self.entry_desde.get())
            hasta = texto_a_fecha(self.entry_hasta.get())
        except (ValidacionError, ValueError):
            messagebox.showwarning("Fecha inválida", "Usa el formato dd/mm/aaaa.")
            return
        if desde and hasta and desde > hasta:
            messagebox.showwarning("Rango de fechas inválido", "La fecha 'Desde' no puede ser mayor que la fecha 'Hasta'.")
            return

        precio = self.controller.db.obtener_precio_vigente()
        self.lbl_precio.configure(
            text=f"Precio por litro: ${float(precio):.2f}" if precio is not None else "Precio por litro: sin definir"
        )

        for item in self.tabla.get_children():
            self.tabla.delete(item)
        self.datos_actuales.clear()

        sucursal = self.controller.id_sucursal_actual
        query = """
            SELECT
                ef.nombre_entidad_fede AS estado,
                m.nombre_municipio AS municipio,
                col.nombre_colonia AS colonia,
                d.calle AS calle,
                COUNT(DISTINCT p.id_pedido) AS total_pedidos,
                COALESCE(SUM(CASE WHEN pr.tipo_producto = 'GAS_ESTACIONARIO' THEN dp.cantidad_litros ELSE 0 END), 0) AS total_litros,
                COALESCE(SUM(CASE WHEN pr.tipo_producto = 'CILINDRO_PORTATIL' THEN dp.cantidad_litros ELSE 0 END), 0) AS total_piezas,
                COALESCE(SUM(COALESCE(dp.subtotal, dp.cantidad_litros * COALESCE(dp.precio_unitario, pp.precio_producto))), 0) AS total_ingresos,
                MAX(DATE(COALESCE(p.fecha_entrega_real, p.fecha_registro))) AS ultima_venta
            FROM pedido p
            INNER JOIN direccion d ON p.id_direccion_entrega = d.id_direccion
            INNER JOIN colonia col ON d.id_colonia = col.id_colonia
            INNER JOIN municipio m ON col.id_municipio = m.id_municipio
            INNER JOIN entidad_federativa ef ON m.id_entidad_fede = ef.id_entidad_fede
            INNER JOIN detalle_pedido dp ON p.id_pedido = dp.id_pedido
            INNER JOIN producto pr ON dp.id_producto = pr.id_producto
            LEFT JOIN precio_producto pp ON dp.id_precio = pp.id_precio
            WHERE p.estado_pedido = 'ENTREGADO'
              AND (%s IS NULL OR p.id_sucursal = %s)
        """
        params = [sucursal, sucursal]

        est = self.combo_estado.get()
        if est and est != "Estado: Todos":
            query += " AND ef.nombre_entidad_fede = %s"
            params.append(est)

        mun = self.combo_municipio.get()
        if mun and mun != "Ciudad: Todas":
            query += " AND m.nombre_municipio = %s"
            params.append(mun)

        colonia = self.combo_colonia.get()
        if colonia and colonia != "Colonia: Todas":
            query += " AND col.nombre_colonia = %s"
            params.append(colonia)

        calle = self.combo_calle.get()
        if calle and calle != "Calle: Todas":
            query += " AND d.calle = %s"
            params.append(calle)

        origen = self.combo_origen.get()
        if origen and origen != "Todos los orígenes":
            query += " AND p.origen_pedido = %s"
            params.append(origen)

        if desde:
            query += " AND DATE(COALESCE(p.fecha_entrega_real, p.fecha_registro)) >= %s"
            params.append(desde)
        if hasta:
            query += " AND DATE(COALESCE(p.fecha_entrega_real, p.fecha_registro)) <= %s"
            params.append(hasta)

        query += """
            GROUP BY ef.nombre_entidad_fede, m.nombre_municipio, col.nombre_colonia, d.calle
            ORDER BY total_ingresos DESC
        """

        filas = self.controller.db.consultar(query, params)
        suma_pedidos = 0
        suma_litros = 0.0
        suma_piezas = 0
        suma_ingresos = 0.0

        for fila in filas:
            litros = float(fila["total_litros"] or 0)
            piezas = int(round(float(fila["total_piezas"] or 0)))
            ing = float(fila["total_ingresos"] or 0)
            ped = int(fila["total_pedidos"] or 0)

            suma_pedidos += ped
            suma_litros += litros
            suma_piezas += piezas
            suma_ingresos += ing

            registro = (
                fila["estado"],
                fila["municipio"],
                fila["colonia"],
                fila["calle"] or "—",
                ped,
                f"{litros:,.2f} L" if litros > 0 else "0.00 L",
                f"{piezas:,} pzas" if piezas != 1 else "1 pza",
                f"${ing:,.2f}",
                formatear_fecha(fila["ultima_venta"])
            )
            self.datos_actuales.append(registro)
            self.tabla.insert("", "end", values=registro)

        self.lbl_total_pedidos.configure(text=str(suma_pedidos))
        self.lbl_total_litros.configure(text=f"{suma_litros:,.2f} L")
        self.lbl_total_cilindros.configure(text=f"{suma_piezas:,} {'pza' if suma_piezas == 1 else 'pzas'}")
        self.lbl_total_ingresos.configure(text=f"${suma_ingresos:,.2f}")

    def exportar_csv(self):
        if not self.datos_actuales:
            messagebox.showinfo("Sin datos", "No hay registros para exportar.")
            return
        ruta = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if ruta:
            with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "Estado", "Ciudad", "Colonia", "Calle",
                    "Pedidos", "Litros (Gas)", "Cilindros (pzas)", "Total Ingresos", "Última venta"
                ])
                writer.writerows(self.datos_actuales)
            messagebox.showinfo("Exportado", "Reporte guardado correctamente.")

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"  {self.controller.admin_actual}")
        self._cargar_filtros_zona()
        self.cargar_datos()