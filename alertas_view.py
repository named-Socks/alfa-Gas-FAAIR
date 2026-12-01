import os
from datetime import date
import customtkinter as ctk
from tkinter import ttk
from PIL import Image
from database import formatear_fecha, armar_direccion, ComboBuscable, TooltipTabla


class AlertasView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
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
                text="🔥 ALFA GAS      Alertas de predicción",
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
            text="🔄 Limpiar",
            width=110,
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
            placeholder_text="🔍 Buscar por cliente o teléfono...",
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

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"👤 {self.controller.admin_actual}")
        self.cargar_datos()