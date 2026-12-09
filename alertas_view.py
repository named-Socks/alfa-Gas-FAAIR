import os
from datetime import date
import customtkinter as ctk
from tkinter import ttk, messagebox
from PIL import Image
from database import formatear_fecha, armar_direccion, ComboBuscable, TooltipTabla
from iconos import obtener_icono
from whatsapp_service import WhatsAppService


class AlertasView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.wa = WhatsAppService()
        self._predicciones_cache = {}

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=88)
        header.pack(fill="x", side="top")

        ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "alfaGasIcono.png")
        if os.path.exists(ruta_icono):
            img_icono = Image.open(ruta_icono)
            self.icono_alfa = ctk.CTkImage(light_image=img_icono, dark_image=img_icono, size=(209, 71))
            ctk.CTkLabel(
                header,
                image=self.icono_alfa,
                text="   Alertas de predicción",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=18)
        else:
            ctk.CTkLabel(
                header,
                image=obtener_icono("flame", "#F5B041", 28),
                text="  ALFA GAS      Alertas de predicción",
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
        barra = ctk.CTkFrame(
            main_frame,
            fg_color="#EEF4F0",
            border_width=1.5,
            border_color="#B8CEBE",
            corner_radius=12
        )
        barra.pack(fill="x", padx=20, pady=(18, 12))

        ctk.CTkLabel(
            barra,
            text="Urgencia:",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(side="left", padx=(16, 8), pady=12)

        self.combo_urgencia = ComboBuscable(
            barra,
            values=["Todas", "Crítica / Vencida", "Hoy", "Próximos 3 días", "En tiempo"],
            width=225,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_urgencia.pack(side="left", padx=(0, 14), pady=12)

        ctk.CTkLabel(
            barra,
            text="Último aviso:",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(side="left", padx=(0, 8), pady=12)

        self.combo_aviso = ComboBuscable(
            barra,
            values=["Todos los avisos", "SIN_ENVIAR", "ENVIADO", "ENTREGADO", "FALLIDO"],
            width=215,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_aviso.pack(side="left", padx=(0, 12), pady=12)

        ctk.CTkButton(
            barra,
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

        self.entry_buscar = ctk.CTkEntry(
            barra,
            placeholder_text="Buscar por cliente o teléfono...",
            width=290,
            height=44,
            font=("Arial", 16),
            fg_color="#FFFFFF",
            text_color="#111827",
            border_width=2,
            border_color="#214328",
            corner_radius=10
        )
        self.entry_buscar.pack(side="right", padx=(10, 16), pady=12)
        self.entry_buscar.bind("<KeyRelease>", lambda _: self.cargar_datos())

        # Barra de acciones WhatsApp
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
            text="Acciones de aviso:",
            font=("Arial", 16, "bold"),
            text_color="#1E293B"
        ).pack(side="left", padx=(16, 12), pady=10)

        ctk.CTkButton(
            accion_bar,
            text=" Enviar recordatorio WhatsApp",
            image=obtener_icono("phone", "#FFFFFF", 18),
            compound="left",
            fg_color="#214328",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 15, "bold"),
            height=42,
            corner_radius=10,
            command=self.enviar_recordatorio_whatsapp
        ).pack(side="left", padx=(0, 10), pady=10)

        ctk.CTkButton(
            accion_bar,
            text=" Enviar plantilla (fuera de 24 h)",
            image=obtener_icono("send", "#214328", 18),
            compound="left",
            fg_color="#FFFFFF",
            hover_color="#E9ECEF",
            text_color="#214328",
            border_width=2,
            border_color="#214328",
            font=("Arial", 15, "bold"),
            height=42,
            corner_radius=10,
            command=self.enviar_plantilla_whatsapp
        ).pack(side="left", padx=(0, 12), pady=10)

        # Tabla
        tabla_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        tabla_frame.pack(fill="both", expand=True, padx=20, pady=(4, 18))

        scroll_y = ttk.Scrollbar(tabla_frame, orient="vertical")
        scroll_x = ttk.Scrollbar(tabla_frame, orient="horizontal")

        columnas = ("id_pred", "cliente", "telefono", "direccion", "fecha_agot", "cantidad_est", "prob", "urgencia", "notif")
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
            "ID", "Cliente", "Teléfono", "Dirección",
            "Agotamiento est.", "Cantidad est.", "Probabilidad", "Prioridad", "Último aviso"
        ]
        anchos = [65, 200, 140, 270, 175, 145, 140, 165, 150]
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
        self.combo_urgencia.set("Todas")
        self.combo_aviso.set("Todos los avisos")
        self.entry_buscar.delete(0, "end")
        self.cargar_datos()

    def cargar_datos(self):
        for item in self.tabla.get_children():
            self.tabla.delete(item)
        self._predicciones_cache.clear()

        condiciones = ["pr.vigente = 1"]
        params = []
        if self.controller.id_sucursal_actual:
            condiciones.append("c.id_sucursal = %s")
            params.append(self.controller.id_sucursal_actual)

        busqueda = self.entry_buscar.get().strip()
        if busqueda:
            condiciones.append("(c.nombre_cliente LIKE %s OR c.telefono_whatsapp_cliente LIKE %s)")
            like = f"%{busqueda}%"
            params.extend([like, like])

        where_sql = " AND ".join(condiciones)

        query = f"""
            SELECT
                pr.id_prediccion,
                pr.id_cliente,
                c.nombre_cliente,
                c.telefono_whatsapp_cliente,
                d.calle,
                d.num_exterior,
                d.num_interior,
                col.nombre_colonia,
                col.codigo_postal,
                m.nombre_municipio,
                ef.nombre_entidad_fede,
                pr.fecha_estimada_agotamiento,
                pr.cantidad_estimada,
                pr.probabilidad,
                (
                    SELECT n.estado_envio
                    FROM notificacion n
                    WHERE n.id_prediccion = pr.id_prediccion
                    ORDER BY n.id_notificacion DESC
                    LIMIT 1
                ) AS estado_notif
            FROM prediccion pr
            JOIN cliente c ON c.id_cliente = pr.id_cliente
            LEFT JOIN direccion d ON d.id_cliente = c.id_cliente AND d.direccion_recurrente_cliente = 1
            LEFT JOIN colonia col ON col.id_colonia = d.id_colonia
            LEFT JOIN municipio m ON m.id_municipio = col.id_municipio
            LEFT JOIN entidad_federativa ef ON ef.id_entidad_fede = m.id_entidad_fede
            WHERE {where_sql}
            ORDER BY pr.fecha_estimada_agotamiento ASC
        """
        filas = self.controller.db.consultar(query, tuple(params))
        hoy = date.today()
        filtro_urg = self.combo_urgencia.get()
        filtro_aviso = self.combo_aviso.get()

        for f in filas:
            fecha_ag = f["fecha_estimada_agotamiento"]
            dias_restantes = (fecha_ag - hoy).days if fecha_ag else 99

            if dias_restantes < 0:
                urgencia = "Crítica / Vencida"
            elif dias_restantes == 0:
                urgencia = "Hoy"
            elif dias_restantes <= 3:
                urgencia = "Próximos 3 días"
            else:
                urgencia = "En tiempo"

            if filtro_urg and filtro_urg != "Todas" and urgencia != filtro_urg:
                continue

            estado_aviso = f["estado_notif"] or "SIN_ENVIAR"
            if filtro_aviso and filtro_aviso != "Todos los avisos" and estado_aviso != filtro_aviso:
                continue

            self._predicciones_cache[str(f["id_prediccion"])] = f
            cant_txt = f"{float(f['cantidad_estimada']):.0f} L" if f["cantidad_estimada"] else "—"
            prob_txt = f"{float(f['probabilidad']):.1f}%" if f["probabilidad"] is not None else "—"

            self.tabla.insert(
                "",
                "end",
                iid=str(f["id_prediccion"]),
                values=(
                    f["id_prediccion"],
                    f["nombre_cliente"],
                    f["telefono_whatsapp_cliente"],
                    armar_direccion(f),
                    formatear_fecha(fecha_ag),
                    cant_txt,
                    prob_txt,
                    urgencia,
                    estado_aviso,
                ),
            )

    def _registrar_notificacion_recordatorio(self, pred, enviado_ok):
        prev = self.controller.db.consultar(
            """
            SELECT id_notificacion, id_notificacion_origen, numero_intento
            FROM notificacion
            WHERE id_prediccion = %s
            ORDER BY id_notificacion DESC
            LIMIT 1
            """,
            (pred["id_prediccion"],)
        )
        if prev:
            id_origen = prev[0]["id_notificacion_origen"] or prev[0]["id_notificacion"]
            num_intento = int(prev[0]["numero_intento"] or 1) + 1
        else:
            id_origen = None
            num_intento = 1

        estado_envio = "ENVIADO" if enviado_ok else "FALLIDO"
        self.controller.db.ejecutar(
            """
            INSERT INTO notificacion (
                id_cliente, id_prediccion, tipo_notificacion,
                id_notificacion_origen, numero_intento,
                estado_envio, resultado_notificacion
            )
            VALUES (%s, %s, 'RECORDATORIO', %s, %s, %s, 'SIN_RESPUESTA')
            """,
            (pred["id_cliente"], pred["id_prediccion"], id_origen, num_intento, estado_envio)
        )

    def _obtener_prediccion_seleccionada(self):
        seleccion = self.tabla.selection()
        if not seleccion:
            messagebox.showwarning("Sin selección", "Primero selecciona una alerta en la tabla.")
            return None
        return self._predicciones_cache.get(seleccion[0])

    def enviar_recordatorio_whatsapp(self):
        pred = self._obtener_prediccion_seleccionada()
        if not pred:
            return

        nombre = pred["nombre_cliente"]
        telefono = pred["telefono_whatsapp_cliente"]
        fecha_txt = formatear_fecha(pred["fecha_estimada_agotamiento"])
        cant_txt = f"{float(pred['cantidad_estimada']):.0f} L" if pred.get("cantidad_estimada") else "tu recarga"

        if not messagebox.askyesno(
            "Confirmar envío",
            f"¿Enviar recordatorio por WhatsApp a {nombre} ({telefono})?"
        ):
            return

        mensaje = (
            f"¡Hola, *{nombre}*! 👋 Te saludamos de *Alfa Gas* 🔥\n\n"
            f"Según tu consumo habitual, estimamos que tu gas podría agotarse alrededor del *{fecha_txt}* "
            f"(recarga sugerida: *{cant_txt}*).\n\n"
            "¿Deseas programar tu pedido hoy? Responde *1* para hacer tu pedido por aquí mismo."
        )

        ok, msg, _ = self.wa.enviar_texto(telefono, mensaje)
        self._registrar_notificacion_recordatorio(pred, ok)
        self.cargar_datos()

        if ok:
            messagebox.showinfo("Recordatorio enviado", f"Se envió el recordatorio por WhatsApp a {nombre} ({telefono}).")
        else:
            messagebox.showerror("Error al enviar WhatsApp", msg)

    def enviar_plantilla_whatsapp(self):
        pred = self._obtener_prediccion_seleccionada()
        if not pred:
            return

        nombre = pred["nombre_cliente"]
        telefono = pred["telefono_whatsapp_cliente"]
        if not messagebox.askyesno(
            "Confirmar envío de plantilla",
            f"Se enviará la plantilla 'hello_world' a {nombre} ({telefono}) para abrir conversación.\n¿Continuar?"
        ):
            return

        ok, msg, _ = self.wa.enviar_plantilla(telefono, nombre_plantilla="hello_world", idioma="en_US")
        self._registrar_notificacion_recordatorio(pred, ok)
        self.cargar_datos()

        if ok:
            messagebox.showinfo("Plantilla enviada", f"Se envió la plantilla por WhatsApp a {nombre} ({telefono}).")
        else:
            messagebox.showerror("Error al enviar plantilla", msg)

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"  {self.controller.admin_actual}")
        self.cargar_datos()