import re
import customtkinter as ctk
from tkinter import ttk, messagebox
from core.database import armar_direccion
from core.excepciones import ValidacionError
from core.validaciones import MAX_LITROS_PEDIDO, MAX_PIEZAS_PEDIDO, validar_cantidad_pedido
from ui.widgets import ComboBuscable, TooltipTabla, centrar_modal, vincular_busqueda_con_espera
from ui.iconos import obtener_icono, obtener_logo_alfa
from services.whatsapp_service import WhatsAppService
from services.prediccion_service import ServicioPrediccionNaiveBayes


class ModalNuevoPedido(ctk.CTkToplevel):
    """Ventana emergente para registrar un pedido manual desde administración."""

    def __init__(self, parent, db, id_sucursal, al_guardar):
        super().__init__(parent)
        self.db = db
        self.wa = WhatsAppService()
        self.id_sucursal = id_sucursal
        self.al_guardar = al_guardar

        self._clientes_map = {}
        self._productos_map = {}
        self._precio_actual = 0.0

        self.title("Nuevo pedido - Alfa Gas")
        self.geometry("560x660")
        self.resizable(False, False)
        self.configure(fg_color="#F4F6F7")
        self.transient(parent.winfo_toplevel())
        self.bind("<Escape>", lambda _: self.destroy())

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=76)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            image=obtener_icono("plus", "#FFFFFF", 22),
            text="  Nuevo pedido manual",
            compound="left",
            font=("Arial", 24, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=24)

        card = ctk.CTkFrame(
            self,
            fg_color="#FFFFFF",
            corner_radius=12,
            border_width=1,
            border_color="#D5DBDB"
        )
        card.pack(fill="both", expand=True, padx=20, pady=18)

        # Pie fijo antes del cuerpo desplazable para evitar cortes en los botones
        fila_botones = ctk.CTkFrame(card, fg_color="transparent")
        fila_botones.pack(fill="x", side="bottom", padx=24, pady=(6, 18))
        fila_botones.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            fila_botones,
            text="Cancelar",
            height=44,
            fg_color="#FFFFFF",
            text_color="#1E293B",
            border_width=1.5,
            border_color="#94A3B8",
            hover_color="#E9ECEF",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self.destroy
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            fila_botones,
            text="Registrar pedido",
            height=44,
            fg_color="#214328",
            text_color="#FFFFFF",
            hover_color="#18321E",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self.guardar
        ).grid(row=0, column=1, padx=(6, 0), sticky="ew")

        self.lbl_error = ctk.CTkLabel(
            card,
            text="",
            font=("Arial", 14, "bold"),
            text_color="#C0392B",
            wraplength=460,
            justify="center"
        )
        self.lbl_error.pack(side="bottom", pady=(4, 2), padx=20)

        body = ctk.CTkScrollableFrame(
            card,
            fg_color="transparent",
            scrollbar_button_color="#CBD5E1",
            scrollbar_button_hover_color="#94A3B8"
        )
        body.pack(fill="both", expand=True, padx=6, pady=(6, 0))

        # Cliente (buscable al escribir nombre o teléfono)
        ctk.CTkLabel(body, text="Cliente (escribe nombre o teléfono)", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(8, 4)
        )
        self.combo_cliente = ComboBuscable(
            body,
            values=["Cargando clientes..."],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=self._al_cambiar_cliente
        )
        self.combo_cliente.pack(fill="x", padx=18)

        # Dirección de entrega
        ctk.CTkLabel(body, text="Dirección de entrega", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(12, 4)
        )
        self.lbl_direccion = ctk.CTkLabel(
            body,
            text="Selecciona un cliente para ver su dirección",
            font=("Arial", 15),
            text_color="#374151",
            fg_color="#F8F9FA",
            corner_radius=10,
            anchor="w",
            padx=12,
            pady=10,
            wraplength=440,
            justify="left"
        )
        self.lbl_direccion.pack(fill="x", padx=18)

        # Producto (buscable)
        ctk.CTkLabel(body, text="Producto", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(12, 4)
        )
        self.combo_producto = ComboBuscable(
            body,
            values=["Cargando productos..."],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=self._al_cambiar_producto
        )
        self.combo_producto.pack(fill="x", padx=18)

        # Cantidad + Estatus inicial
        fila_cant_est = ctk.CTkFrame(body, fg_color="transparent")
        fila_cant_est.pack(fill="x", padx=18, pady=(12, 0))
        fila_cant_est.grid_columnconfigure((0, 1), weight=1, uniform="cant_est")

        col_cant = ctk.CTkFrame(fila_cant_est, fg_color="transparent")
        col_cant.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        self.lbl_cantidad = ctk.CTkLabel(
            col_cant,
            text="Cantidad (litros)",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        )
        self.lbl_cantidad.pack(anchor="w", pady=(0, 4))
        self.entry_cantidad = ctk.CTkEntry(
            col_cant,
            height=44,
            font=("Arial", 16),
            placeholder_text="Ej. 120",
            corner_radius=10,
            border_width=2,
            border_color="#214328"
        )
        self.entry_cantidad.pack(fill="x")
        self.entry_cantidad.bind("<KeyRelease>", lambda _: self._recalcular_total())
        self.entry_cantidad.bind("<Return>", lambda _: self.guardar())

        col_est = ctk.CTkFrame(fila_cant_est, fg_color="transparent")
        col_est.grid(row=0, column=1, padx=(8, 0), sticky="ew")
        ctk.CTkLabel(
            col_est,
            text="Estatus inicial",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(anchor="w", pady=(0, 4))
        self.combo_estado = ComboBuscable(
            col_est,
            values=["REGISTRADO", "ENTREGADO"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15)
        )
        self.combo_estado.pack(fill="x")

        resumen_box = ctk.CTkFrame(body, fg_color="#EAFAF1", corner_radius=10)
        resumen_box.pack(fill="x", padx=18, pady=(16, 8))

        self.lbl_total = ctk.CTkLabel(
            resumen_box,
            text="Total estimado: $0.00",
            font=("Arial", 18, "bold"),
            text_color="#214328"
        )
        self.lbl_total.pack(pady=10)

        self._cargar_catalogos()
        self.after(60, self._centrar_y_enfocar)

    def _centrar_y_enfocar(self):
        centrar_modal(self, 560, 680, self.entry_cantidad)

    def _cargar_catalogos(self):
        sql_clientes = """
            SELECT
                c.id_cliente,
                c.id_sucursal,
                c.nombre_cliente,
                c.telefono_whatsapp_cliente,
                d.id_direccion,
                d.calle,
                d.num_exterior,
                d.num_interior,
                col.nombre_colonia,
                col.codigo_postal,
                m.nombre_municipio,
                ef.nombre_entidad_fede
            FROM cliente c
            INNER JOIN direccion d
                ON d.id_cliente = c.id_cliente AND d.direccion_recurrente_cliente = 1
            INNER JOIN colonia col ON d.id_colonia = col.id_colonia
            INNER JOIN municipio m ON col.id_municipio = m.id_municipio
            INNER JOIN entidad_federativa ef ON m.id_entidad_fede = ef.id_entidad_fede
            WHERE c.estado_cliente IN ('ACTIVO', 'PENDIENTE_REGISTRO')
              AND (%s IS NULL OR c.id_sucursal = %s)
            ORDER BY c.nombre_cliente ASC
        """
        clientes = self.db.consultar(sql_clientes, (self.id_sucursal, self.id_sucursal))
        self._clientes_map.clear()
        opciones_cli = []
        for c in clientes:
            etiqueta = f"{c['nombre_cliente']} ({c['telefono_whatsapp_cliente']})"
            self._clientes_map[etiqueta] = c
            opciones_cli.append(etiqueta)

        if opciones_cli:
            self.combo_cliente.configure(values=opciones_cli)
            self.combo_cliente.set(opciones_cli[0])
            self._al_cambiar_cliente(opciones_cli[0])
        else:
            self.combo_cliente.configure(values=["Sin clientes con dirección"])
            self.combo_cliente.set("Sin clientes con dirección")
            self.lbl_direccion.configure(text="Registra un cliente con dirección en el módulo Clientes primero.")

        sql_productos = """
            SELECT
                pr.id_producto,
                pr.nombre_producto,
                pr.tipo_producto,
                pp.id_precio,
                pp.precio_producto
            FROM producto pr
            LEFT JOIN precio_producto pp
                ON pp.id_producto = pr.id_producto
               AND pp.activo = 1
               AND pp.fecha_inicio <= CURDATE()
               AND (pp.fecha_fin IS NULL OR pp.fecha_fin >= CURDATE())
            WHERE pr.activo_producto = 1
            ORDER BY pr.id_producto ASC
        """
        productos = self.db.consultar(sql_productos)
        self._productos_map.clear()
        opciones_prod = []
        for p in productos:
            precio_val = float(p["precio_producto"] or 0)
            etiqueta = f"{p['nombre_producto']} (${precio_val:,.2f})"
            if etiqueta not in self._productos_map:
                self._productos_map[etiqueta] = p
                opciones_prod.append(etiqueta)

        if opciones_prod:
            self.combo_producto.configure(values=opciones_prod)
            self.combo_producto.set(opciones_prod[0])
            self._al_cambiar_producto(opciones_prod[0])
        else:
            self.combo_producto.configure(values=["Sin productos activos"])
            self.combo_producto.set("Sin productos activos")

    def _al_cambiar_cliente(self, seleccion):
        cli = self._clientes_map.get(seleccion)
        if cli:
            self.lbl_direccion.configure(text=armar_direccion(cli))

    def _al_cambiar_producto(self, seleccion):
        prod = self._productos_map.get(seleccion)
        if prod:
            self._precio_actual = float(prod["precio_producto"] or 0)
            es_gas = prod["tipo_producto"] == "GAS_ESTACIONARIO"
            unidad = "litros" if es_gas else "piezas"
            max_txt = f"máx. {MAX_LITROS_PEDIDO:,.0f}" if es_gas else f"máx. {MAX_PIEZAS_PEDIDO}"
            self.lbl_cantidad.configure(text=f"Cantidad ({unidad}, {max_txt})")
            self.entry_cantidad.configure(placeholder_text="Ej. 120" if es_gas else "Ej. 2")
            self._recalcular_total()

    def _recalcular_total(self):
        texto = self.entry_cantidad.get().strip()
        if not texto:
            self.lbl_error.configure(text="")
            self.lbl_total.configure(text="Total estimado: $0.00")
            return
        prod = self._productos_map.get(self.combo_producto.get())
        tipo_prod = prod["tipo_producto"] if prod else "GAS_ESTACIONARIO"
        try:
            cant = validar_cantidad_pedido(texto, tipo_prod, self._precio_actual)
            total = cant * self._precio_actual
            self.lbl_error.configure(text="")
            self.lbl_total.configure(text=f"Total estimado: ${total:,.2f}")
        except ValidacionError as e:
            self.lbl_error.configure(text=str(e))
            self.lbl_total.configure(text="Total estimado: $0.00")

    def _generar_siguiente_folio(self, cursor):
        cursor.execute("SELECT folio FROM pedido ORDER BY id_pedido DESC LIMIT 50")
        mayor = 0
        for (folio,) in cursor.fetchall():
            coincidencia = re.search(r"(\d+)$", str(folio or ""))
            if coincidencia:
                mayor = max(mayor, int(coincidencia.group(1)))
        return f"PED-{mayor + 1:04d}"

    def guardar(self):
        cli = self._clientes_map.get(self.combo_cliente.get())
        if not cli:
            self.lbl_error.configure(text="Selecciona un cliente válido con dirección registrada.")
            return

        prod = self._productos_map.get(self.combo_producto.get())
        if not prod or not prod.get("id_precio"):
            self.lbl_error.configure(text="Selecciona un producto que tenga precio vigente configurado.")
            return

        precio_unit = float(prod["precio_producto"])
        try:
            cantidad = validar_cantidad_pedido(
                self.entry_cantidad.get(), prod["tipo_producto"], precio_unit
            )
        except ValidacionError as e:
            self.lbl_error.configure(text=str(e))
            return

        estado = self.combo_estado.get()
        if estado not in ("REGISTRADO", "ENTREGADO"):
            self.lbl_error.configure(text="Selecciona un estatus inicial válido (REGISTRADO o ENTREGADO).")
            return
        self.lbl_error.configure(text="")

        conexion = self.db.conectar()
        if not conexion:
            self.lbl_error.configure(text="No se pudo conectar a la base de datos.")
            return

        cursor = conexion.cursor()
        try:
            folio = self._generar_siguiente_folio(cursor)
            id_suc = cli["id_sucursal"] or self.id_sucursal or 1

            if estado == "ENTREGADO":
                cursor.execute(
                    """
                    INSERT INTO pedido (
                        folio, id_cliente, id_sucursal, id_direccion_entrega,
                        estado_pedido, origen_pedido, fecha_entrega_real
                    )
                    VALUES (%s, %s, %s, %s, %s, 'ADMIN', NOW())
                    """,
                    (folio, cli["id_cliente"], id_suc, cli["id_direccion"], estado)
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO pedido (
                        folio, id_cliente, id_sucursal, id_direccion_entrega,
                        estado_pedido, origen_pedido
                    )
                    VALUES (%s, %s, %s, %s, %s, 'ADMIN')
                    """,
                    (folio, cli["id_cliente"], id_suc, cli["id_direccion"], estado)
                )

            id_pedido = cursor.lastrowid
            cursor.execute(
                """
                INSERT INTO detalle_pedido (
                    id_pedido, id_producto, id_precio, cantidad_litros, precio_unitario
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (id_pedido, prod["id_producto"], prod["id_precio"], cantidad, precio_unit)
            )

            conexion.commit()

            # Cerrar predicción vigente cumplida y recalcular probabilidad Naive Bayes
            try:
                ServicioPrediccionNaiveBayes(self.db).registrar_pedido_y_recalcular(
                    cli["id_cliente"], prod["id_producto"], id_pedido
                )
            except Exception as e_pred:
                print(f"[Pedidos] Error recalculando Naive Bayes al crear pedido: {e_pred}")

            aviso_wa = ""
            tel_cli = cli.get("telefono_whatsapp_cliente")
            if tel_cli:
                total = round(cantidad * precio_unit, 2)
                unidad = "L" if prod["tipo_producto"] == "GAS_ESTACIONARIO" else "pza(s)"
                texto_wa = (
                    f"🔥 *Alfa Gas — Pedido registrado*\n\n"
                    f"¡Hola, *{cli['nombre_cliente']}*! Tu pedido ha sido registrado en sistema.\n"
                    f"• *Folio:* `{folio}`\n"
                    f"• *Producto:* {prod['nombre_producto']} ({cantidad:g} {unidad})\n"
                    f"• *Total:* *${total:,.2f}*\n"
                    f"• *Estatus:* {estado}"
                )
                ok_wa, msg_wa, _ = self.wa.enviar_texto(tel_cli, texto_wa)
                self.db.ejecutar(
                    """
                    INSERT INTO notificacion (
                        id_cliente, id_pedido, tipo_notificacion, estado_envio, resultado_notificacion
                    )
                    VALUES (%s, %s, 'CONFIRMACION_PEDIDO', %s, 'SIN_RESPUESTA')
                    """,
                    (cli["id_cliente"], id_pedido, "ENVIADO" if ok_wa else "FALLIDO")
                )
                aviso_wa = (
                    "\n\n📲 Confirmación enviada por WhatsApp."
                    if ok_wa else f"\n\n⚠️ No se pudo enviar WhatsApp: {msg_wa}"
                )

            self.destroy()
            self.al_guardar()
            messagebox.showinfo(
                "Pedido registrado",
                f"El pedido {folio} para {cli['nombre_cliente']} se registró correctamente.{aviso_wa}"
            )
        except Exception as e:
            conexion.rollback()
            self.lbl_error.configure(text=f"Error al registrar pedido en MySQL: {e}")
        finally:
            cursor.close()
            conexion.close()


class PedidosView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.wa = WhatsAppService()
        self.pedidos_map = {}
        self._modal_nuevo = None

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=88)
        header.pack(fill="x", side="top")

        self.icono_alfa = obtener_logo_alfa(209, 71)
        if self.icono_alfa is not None:
            ctk.CTkLabel(
                header,
                image=self.icono_alfa,
                text="   Pedidos",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=18)
        else:
            ctk.CTkLabel(
                header,
                image=obtener_icono("flame", "#F5B041", 28),
                text="  ALFA GAS      Pedidos",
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
        top_bar.pack(fill="x", padx=20, pady=(18, 10))

        ctk.CTkLabel(
            top_bar,
            text="Filtros:",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(side="left", padx=(16, 10), pady=12)

        self.combo_estado = ComboBuscable(
            top_bar,
            values=["Todos los estados", "REGISTRADO", "ENTREGADO", "CANCELADO", "FALLIDO"],
            width=230,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_estado.pack(side="left", padx=(0, 10), pady=12)

        self.combo_origen = ComboBuscable(
            top_bar,
            values=["Todos los orígenes", "WHATSAPP", "ADMIN"],
            width=225,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_origen.pack(side="left", padx=(0, 10), pady=12)

        ctk.CTkButton(
            top_bar,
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
            top_bar,
            placeholder_text="Buscar por cliente o folio...",
            width=310,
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

        # Barra de acciones y precio vigente
        accion_bar = ctk.CTkFrame(
            main_frame,
            fg_color="#F8F9FA",
            border_width=1,
            border_color="#D5DBDB",
            corner_radius=12
        )
        accion_bar.pack(fill="x", padx=20, pady=(0, 10))

        ctk.CTkLabel(
            accion_bar,
            text="Cambiar estatus a:",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(side="left", padx=(16, 10), pady=10)

        self.combo_nuevo_estado = ComboBuscable(
            accion_bar,
            values=["ENTREGADO", "REGISTRADO", "CANCELADO", "FALLIDO"],
            width=200,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15)
        )
        self.combo_nuevo_estado.pack(side="left", padx=(0, 10), pady=10)

        ctk.CTkButton(
            accion_bar,
            text="Actualizar estatus ",
            image=obtener_icono("check", "#FFFFFF", 18),
            compound="right",
            fg_color="#214328",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 16, "bold"),
            height=44,
            corner_radius=10,
            command=self.cambiar_estatus_pedido
        ).pack(side="left", padx=(0, 16), pady=10)

        ctk.CTkButton(
            accion_bar,
            text=" Nuevo pedido",
            image=obtener_icono("plus", "#FFFFFF", 18),
            compound="left",
            fg_color="#214328",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 16, "bold"),
            height=44,
            corner_radius=10,
            command=self._abrir_modal_nuevo_pedido
        ).pack(side="right", padx=(10, 16), pady=10)

        precio_badge = ctk.CTkFrame(
            accion_bar,
            fg_color="#E8F5E9",
            border_width=2,
            border_color="#214328",
            corner_radius=10
        )
        precio_badge.pack(side="right", padx=(10, 8), pady=10)

        self.lbl_precio = ctk.CTkLabel(
            precio_badge,
            image=obtener_icono("dollar", "#214328", 18),
            compound="left",
            text=" Precio por litro: $00.00",
            font=("Arial", 17, "bold"),
            text_color="#18321E"
        )
        self.lbl_precio.pack(padx=14, pady=8)

        # Tabla con scrollbars
        tabla_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        tabla_frame.pack(fill="both", expand=True, padx=20, pady=(4, 18))

        scroll_y = ttk.Scrollbar(tabla_frame, orient="vertical")
        scroll_x = ttk.Scrollbar(tabla_frame, orient="horizontal")

        columnas = ("folio", "fecha", "cliente", "dir", "litros", "monto", "origen", "estatus")
        self.tabla = ttk.Treeview(
            tabla_frame,
            columns=columnas,
            show="headings",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set
        )
        scroll_y.config(command=self.tabla.yview)
        scroll_x.config(command=self.tabla.xview)

        encabezados = ["Folio", "Fecha / Hora", "Cliente", "Dirección de entrega", "Cantidad", "Monto total", "Origen", "Estatus"]
        anchos = [100, 155, 195, 290, 115, 120, 110, 125]

        for col, texto, ancho in zip(columnas, encabezados, anchos):
            self.tabla.heading(col, text=texto)
            self.tabla.column(col, anchor="center", width=ancho, minwidth=ancho)

        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        self.tabla.pack(side="left", fill="both", expand=True)

        TooltipTabla(self.tabla, ["dir"])

    def _cerrar_sesion(self):
        self.controller.admin_actual = None
        self.controller.id_sucursal_actual = None
        self.controller.mostrar_pantalla("login")

    def limpiar_filtros(self):
        self.combo_estado.set("Todos los estados")
        self.combo_origen.set("Todos los orígenes")
        self.entry_busqueda.delete(0, "end")
        self.cargar_datos()

    def _abrir_modal_nuevo_pedido(self):
        if self._modal_nuevo is not None and self._modal_nuevo.winfo_exists():
            self._modal_nuevo.focus()
            return

        self._modal_nuevo = ModalNuevoPedido(
            self,
            db=self.controller.db,
            id_sucursal=self.controller.id_sucursal_actual,
            al_guardar=self.cargar_datos
        )

    def cargar_datos(self):
        precio = self.controller.db.obtener_precio_vigente()
        self.lbl_precio.configure(
            text=f" Precio por litro: ${float(precio):.2f}" if precio is not None else " Precio por litro: sin definir"
        )

        for item in self.tabla.get_children():
            self.tabla.delete(item)
        self.pedidos_map.clear()

        sucursal = self.controller.id_sucursal_actual
        query = """
            SELECT
                p.id_pedido,
                p.folio,
                DATE_FORMAT(p.fecha_registro, '%d/%m/%Y %H:%i') AS fecha_fmt,
                c.nombre_cliente,
                d.calle, d.num_exterior, d.num_interior,
                col.nombre_colonia, col.codigo_postal,
                m.nombre_municipio, ef.nombre_entidad_fede,
                COALESCE(SUM(dp.cantidad_litros), 0) AS cantidad_total,
                MAX(pr.tipo_producto) AS tipo_producto,
                COALESCE(SUM(COALESCE(dp.subtotal, dp.cantidad_litros * COALESCE(dp.precio_unitario, pp.precio_producto))), 0) AS monto_total,
                p.origen_pedido,
                p.estado_pedido
            FROM pedido p
            INNER JOIN cliente c ON p.id_cliente = c.id_cliente
            INNER JOIN direccion d ON p.id_direccion_entrega = d.id_direccion
            INNER JOIN colonia col ON d.id_colonia = col.id_colonia
            INNER JOIN municipio m ON col.id_municipio = m.id_municipio
            INNER JOIN entidad_federativa ef ON m.id_entidad_fede = ef.id_entidad_fede
            INNER JOIN detalle_pedido dp ON p.id_pedido = dp.id_pedido
            INNER JOIN producto pr ON dp.id_producto = pr.id_producto
            LEFT JOIN precio_producto pp ON dp.id_precio = pp.id_precio
            WHERE (%s IS NULL OR p.id_sucursal = %s)
        """
        params = [sucursal, sucursal]

        estado = self.combo_estado.get()
        if estado and estado != "Todos los estados":
            query += " AND p.estado_pedido = %s"
            params.append(estado)

        origen = self.combo_origen.get()
        if origen and origen != "Todos los orígenes":
            query += " AND p.origen_pedido = %s"
            params.append(origen)

        texto = self.entry_busqueda.get().strip()
        if texto:
            query += " AND (c.nombre_cliente LIKE %s OR p.folio LIKE %s)"
            params += [f"%{texto}%", f"%{texto}%"]

        query += """
            GROUP BY p.id_pedido, p.folio, p.fecha_registro, c.nombre_cliente,
                     d.calle, d.num_exterior, d.num_interior, col.nombre_colonia,
                     col.codigo_postal, m.nombre_municipio, ef.nombre_entidad_fede,
                     p.origen_pedido, p.estado_pedido
            ORDER BY p.fecha_registro DESC
        """

        for fila in self.controller.db.consultar(query, params):
            unidad = "L" if fila["tipo_producto"] == "GAS_ESTACIONARIO" else "pzas"
            direccion_txt = armar_direccion(fila)
            item_id = self.tabla.insert("", "end", values=(
                fila["folio"],
                fila["fecha_fmt"],
                fila["nombre_cliente"],
                direccion_txt,
                f"{float(fila['cantidad_total']):.2f} {unidad}",
                f"${float(fila['monto_total']):,.2f}",
                fila["origen_pedido"],
                fila["estado_pedido"]
            ))
            self.pedidos_map[item_id] = fila["id_pedido"]

    def cambiar_estatus_pedido(self):
        seleccion = self.tabla.selection()
        if not seleccion:
            messagebox.showwarning("Sin selección", "Primero haz clic sobre un pedido en la tabla.")
            return

        id_pedido = self.pedidos_map.get(seleccion[0])
        nuevo_estado = self.combo_nuevo_estado.get()

        if nuevo_estado == "ENTREGADO":
            sql = "UPDATE pedido SET estado_pedido = %s, fecha_entrega_real = NOW() WHERE id_pedido = %s"
        else:
            sql = "UPDATE pedido SET estado_pedido = %s, fecha_entrega_real = NULL WHERE id_pedido = %s"

        self.controller.db.ejecutar(sql, (nuevo_estado, id_pedido))
        self.cargar_datos()

        aviso_wa = ""
        datos_ped = self.controller.db.consultar(
            """
            SELECT p.folio, c.id_cliente, c.nombre_cliente, c.telefono_whatsapp_cliente,
                   (SELECT dp.id_producto FROM detalle_pedido dp WHERE dp.id_pedido = p.id_pedido LIMIT 1) AS id_producto
            FROM pedido p
            JOIN cliente c ON c.id_cliente = p.id_cliente
            WHERE p.id_pedido = %s
            LIMIT 1
            """,
            (id_pedido,)
        )
        if datos_ped:
            d_ped = datos_ped[0]
            try:
                ServicioPrediccionNaiveBayes(self.controller.db).recalcular_para_cliente(
                    d_ped["id_cliente"], id_producto=d_ped.get("id_producto")
                )
            except Exception as e_pred:
                print(f"[Pedidos] Error recalculando Naive Bayes al cambiar estatus: {e_pred}")
        if datos_ped and datos_ped[0].get("telefono_whatsapp_cliente"):
            d = datos_ped[0]
            mensajes_estado = {
                "ENTREGADO": f"✅ ¡Hola, *{d['nombre_cliente']}*! Tu pedido *{d['folio']}* de *Alfa Gas* fue marcado como *ENTREGADO*. ¡Gracias por tu preferencia! 🔥",
                "CANCELADO": f"❌ Hola, *{d['nombre_cliente']}*. Te informamos que tu pedido *{d['folio']}* de *Alfa Gas* fue *CANCELADO*. Si deseas reagendarlo, escribe *1*.",
                "FALLIDO": f"⚠️ Hola, *{d['nombre_cliente']}*. No pudimos completar la entrega de tu pedido *{d['folio']}*. Responde a este mensaje para reprogramar.",
                "REGISTRADO": f"📋 Hola, *{d['nombre_cliente']}*. Tu pedido *{d['folio']}* de *Alfa Gas* se encuentra *REGISTRADO* y en programación de entrega."
            }
            texto_wa = mensajes_estado.get(
                nuevo_estado,
                f"📦 Hola, *{d['nombre_cliente']}*. Tu pedido *{d['folio']}* cambió a estatus: *{nuevo_estado}*."
            )
            ok_wa, msg_wa, _ = self.wa.enviar_texto(d["telefono_whatsapp_cliente"], texto_wa)
            self.controller.db.ejecutar(
                """
                INSERT INTO notificacion (
                    id_cliente, id_pedido, tipo_notificacion, estado_envio, resultado_notificacion
                )
                VALUES (%s, %s, 'CONFIRMACION_PEDIDO', %s, 'SIN_RESPUESTA')
                """,
                (d["id_cliente"], id_pedido, "ENVIADO" if ok_wa else "FALLIDO")
            )
            aviso_wa = (
                "\n\n📲 Se notificó al cliente por WhatsApp."
                if ok_wa else f"\n\n⚠️ No se pudo notificar por WhatsApp: {msg_wa}"
            )

        messagebox.showinfo("Actualizado", f"El pedido cambió a estatus: {nuevo_estado}{aviso_wa}")

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"  {self.controller.admin_actual}")
        self.cargar_datos()