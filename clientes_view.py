import os
import customtkinter as ctk
from tkinter import ttk, messagebox
from PIL import Image
from database import formatear_fecha, armar_direccion, ComboBuscable, TooltipTabla, centrar_modal
from iconos import obtener_icono
from excepciones import ValidacionError
from validaciones import (
    validar_calle,
    validar_nombre_persona,
    validar_numero_exterior,
    validar_numero_interior,
    validar_referencias,
    validar_telefono_10_digitos,
)


class ModalEditarCliente(ctk.CTkToplevel):
    """Ventana emergente para registrar un cliente nuevo o editar uno existente."""

    def __init__(self, parent, db, id_sucursal, datos_cliente, al_guardar):
        super().__init__(parent)
        self.db = db
        self.id_sucursal = id_sucursal
        self.datos = datos_cliente
        self.al_guardar = al_guardar
        self._es_nuevo = datos_cliente is None

        self._estados_map = {}
        self._municipios_map = {}
        self._colonias_map = {}

        titulo_win = "Nuevo cliente - Alfa Gas" if self._es_nuevo else "Editar cliente - Alfa Gas"
        self.title(titulo_win)
        self.geometry("620x740")
        self.resizable(False, False)
        self.configure(fg_color="#F4F6F7")
        self.transient(parent.winfo_toplevel())
        self.bind("<Escape>", lambda _: self.destroy())

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=74)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            image=obtener_icono("plus" if self._es_nuevo else "edit", "#FFFFFF", 22),
            text="  Registrar nuevo cliente" if self._es_nuevo else f"  Editar cliente #{datos_cliente['id_cliente']}",
            compound="left",
            font=("Arial", 22, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=24)

        card = ctk.CTkFrame(
            self,
            fg_color="#FFFFFF",
            corner_radius=12,
            border_width=1,
            border_color="#D5DBDB"
        )
        card.pack(fill="both", expand=True, padx=20, pady=16)

        # Pie fijo (botones y mensaje de error) antes del cuerpo desplazable para que nunca se corte
        fila_botones = ctk.CTkFrame(card, fg_color="transparent")
        fila_botones.pack(fill="x", side="bottom", padx=24, pady=(6, 16))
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
        ).grid(row=0, column=0, padx=(0, 8), sticky="ew")

        ctk.CTkButton(
            fila_botones,
            text="Guardar cliente",
            height=44,
            fg_color="#214328",
            text_color="#FFFFFF",
            hover_color="#18321E",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self.guardar
        ).grid(row=0, column=1, padx=(8, 0), sticky="ew")

        self.lbl_error = ctk.CTkLabel(
            card,
            text="",
            font=("Arial", 14, "bold"),
            text_color="#C0392B",
            wraplength=520,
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

        # Nombre completo
        ctk.CTkLabel(body, text="Nombre del cliente", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(8, 4)
        )
        self.entry_nombre = ctk.CTkEntry(
            body, height=44, font=("Arial", 16), corner_radius=10,
            border_width=2, border_color="#214328", placeholder_text="Nombre completo"
        )
        self.entry_nombre.pack(fill="x", padx=18)

        # Teléfono + Estatus del cliente
        fila_tel_est = ctk.CTkFrame(body, fg_color="transparent")
        fila_tel_est.pack(fill="x", padx=18, pady=(12, 0))
        fila_tel_est.grid_columnconfigure((0, 1), weight=1, uniform="tel_est")

        col_tel = ctk.CTkFrame(fila_tel_est, fg_color="transparent")
        col_tel.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        ctk.CTkLabel(col_tel, text="Teléfono WhatsApp", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", pady=(0, 4)
        )
        self.entry_telefono = ctk.CTkEntry(
            col_tel, height=44, font=("Arial", 16), corner_radius=10,
            border_width=2, border_color="#214328", placeholder_text="Ej. 4491234567"
        )
        self.entry_telefono.pack(fill="x")

        col_est = ctk.CTkFrame(fila_tel_est, fg_color="transparent")
        col_est.grid(row=0, column=1, padx=(8, 0), sticky="ew")
        ctk.CTkLabel(col_est, text="Estatus", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", pady=(0, 4)
        )
        self.combo_estado_cli = ComboBuscable(
            col_est,
            values=["ACTIVO", "PENDIENTE_REGISTRO", "INACTIVO", "BAJA"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15)
        )
        self.combo_estado_cli.pack(fill="x")

        # Estado + Municipio (con búsqueda al escribir)
        fila_geo1 = ctk.CTkFrame(body, fg_color="transparent")
        fila_geo1.pack(fill="x", padx=18, pady=(12, 0))
        fila_geo1.grid_columnconfigure((0, 1), weight=1, uniform="geo1")

        col_ent = ctk.CTkFrame(fila_geo1, fg_color="transparent")
        col_ent.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        ctk.CTkLabel(col_ent, text="Estado", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", pady=(0, 4)
        )
        self.combo_entidad = ComboBuscable(
            col_ent,
            values=["Cargando..."],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=self._al_cambiar_entidad
        )
        self.combo_entidad.pack(fill="x")

        col_mun = ctk.CTkFrame(fila_geo1, fg_color="transparent")
        col_mun.grid(row=0, column=1, padx=(8, 0), sticky="ew")
        ctk.CTkLabel(col_mun, text="Municipio / Ciudad", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", pady=(0, 4)
        )
        self.combo_municipio = ComboBuscable(
            col_mun,
            values=["Cargando..."],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=self._al_cambiar_municipio
        )
        self.combo_municipio.pack(fill="x")

        # Colonia (con búsqueda al escribir)
        ctk.CTkLabel(body, text="Colonia", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(12, 4)
        )
        self.combo_colonia = ComboBuscable(
            body,
            values=["Cargando..."],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15)
        )
        self.combo_colonia.pack(fill="x", padx=18)

        # Calle + Núm exterior + Núm interior
        fila_calle = ctk.CTkFrame(body, fg_color="transparent")
        fila_calle.pack(fill="x", padx=18, pady=(12, 0))
        fila_calle.grid_columnconfigure(0, weight=3)
        fila_calle.grid_columnconfigure(1, weight=1)
        fila_calle.grid_columnconfigure(2, weight=1)

        c0 = ctk.CTkFrame(fila_calle, fg_color="transparent")
        c0.grid(row=0, column=0, padx=(0, 6), sticky="ew")
        ctk.CTkLabel(c0, text="Calle", font=("Arial", 16, "bold"), text_color="#1E293B").pack(anchor="w", pady=(0, 4))
        self.entry_calle = ctk.CTkEntry(
            c0, height=44, font=("Arial", 16), corner_radius=10,
            border_width=2, border_color="#214328", placeholder_text="Nombre de la calle"
        )
        self.entry_calle.pack(fill="x")

        c1 = ctk.CTkFrame(fila_calle, fg_color="transparent")
        c1.grid(row=0, column=1, padx=6, sticky="ew")
        ctk.CTkLabel(c1, text="Núm. Ext.", font=("Arial", 16, "bold"), text_color="#1E293B").pack(anchor="w", pady=(0, 4))
        self.entry_num_ext = ctk.CTkEntry(
            c1, height=44, font=("Arial", 16), corner_radius=10,
            border_width=2, border_color="#214328", placeholder_text="123"
        )
        self.entry_num_ext.pack(fill="x")

        c2 = ctk.CTkFrame(fila_calle, fg_color="transparent")
        c2.grid(row=0, column=2, padx=(6, 0), sticky="ew")
        ctk.CTkLabel(c2, text="Núm. Int.", font=("Arial", 16, "bold"), text_color="#1E293B").pack(anchor="w", pady=(0, 4))
        self.entry_num_int = ctk.CTkEntry(
            c2, height=44, font=("Arial", 16), corner_radius=10,
            border_width=2, border_color="#214328", placeholder_text="Opc."
        )
        self.entry_num_int.pack(fill="x")

        # Referencias
        ctk.CTkLabel(body, text="Referencias (opcional)", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(12, 4)
        )
        self.entry_ref = ctk.CTkEntry(
            body, height=44, font=("Arial", 16), corner_radius=10,
            border_width=2, border_color="#214328", placeholder_text="Color de fachada, entre calles..."
        )
        self.entry_ref.pack(fill="x", padx=18, pady=(0, 10))

        self._cargar_catalogos_y_datos()
        self.after(60, self._centrar_y_enfocar)

    def _centrar_y_enfocar(self):
        centrar_modal(self, 620, 760, self.entry_nombre)

    def _cargar_catalogos_y_datos(self):
        estados = self.db.consultar(
            "SELECT id_entidad_fede, nombre_entidad_fede FROM entidad_federativa ORDER BY nombre_entidad_fede"
        )
        self._estados_map = {e["nombre_entidad_fede"]: e["id_entidad_fede"] for e in estados}
        nombres_est = list(self._estados_map.keys())
        self.combo_entidad.configure(values=nombres_est)

        if self._es_nuevo:
            self.combo_estado_cli.set("ACTIVO")
            if nombres_est:
                self.combo_entidad.set(nombres_est[0])
                self._al_cambiar_entidad(nombres_est[0])
            return

        d = self.datos
        self.entry_nombre.insert(0, d.get("nombre_cliente") or "")
        self.entry_telefono.insert(0, d.get("telefono_whatsapp_cliente") or "")
        self.combo_estado_cli.set(d.get("estado_cliente") or "ACTIVO")
        self.entry_calle.insert(0, d.get("calle") or "")
        self.entry_num_ext.insert(0, d.get("num_exterior") or "")
        self.entry_num_int.insert(0, d.get("num_interior") or "")
        self.entry_ref.insert(0, d.get("referencias") or "")

        ent_actual = d.get("nombre_entidad_fede")
        if ent_actual and ent_actual in self._estados_map:
            self.combo_entidad.set(ent_actual)
            self._al_cambiar_entidad(ent_actual, mun_pre=d.get("nombre_municipio"), col_pre=d.get("nombre_colonia"))
        elif nombres_est:
            self.combo_entidad.set(nombres_est[0])
            self._al_cambiar_entidad(nombres_est[0])

    def _al_cambiar_entidad(self, nombre_ent, mun_pre=None, col_pre=None):
        id_ent = self._estados_map.get(nombre_ent)
        if not id_ent:
            return
        muns = self.db.consultar(
            "SELECT id_municipio, nombre_municipio FROM municipio WHERE id_entidad_fede = %s ORDER BY nombre_municipio",
            (id_ent,)
        )
        self._municipios_map = {m["nombre_municipio"]: m["id_municipio"] for m in muns}
        nombres_mun = list(self._municipios_map.keys())
        self.combo_municipio.configure(values=nombres_mun)

        elegido = mun_pre if (mun_pre and mun_pre in self._municipios_map) else (nombres_mun[0] if nombres_mun else "")
        self.combo_municipio.set(elegido)
        if elegido:
            self._al_cambiar_municipio(elegido, col_pre=col_pre)
        else:
            self._colonias_map.clear()
            self.combo_colonia.configure(values=[])
            self.combo_colonia.set("")

    def _al_cambiar_municipio(self, nombre_mun, col_pre=None):
        id_mun = self._municipios_map.get(nombre_mun)
        if not id_mun:
            return
        cols = self.db.consultar(
            "SELECT id_colonia, nombre_colonia FROM colonia WHERE id_municipio = %s ORDER BY nombre_colonia",
            (id_mun,)
        )
        self._colonias_map = {c["nombre_colonia"]: c["id_colonia"] for c in cols}
        nombres_col = list(self._colonias_map.keys())
        self.combo_colonia.configure(values=nombres_col)

        elegida = col_pre if (col_pre and col_pre in self._colonias_map) else (nombres_col[0] if nombres_col else "")
        self.combo_colonia.set(elegida)

    def guardar(self):
        estado_cli = self.combo_estado_cli.get().strip() or "ACTIVO"
        nombre_col = self.combo_colonia.get().strip()
        id_colonia = self._colonias_map.get(nombre_col)

        try:
            nombre = validar_nombre_persona(
                self.entry_nombre.get(), campo="nombre del cliente", max_len=150, permitir_numeros=True
            )
            telefono = validar_telefono_10_digitos(self.entry_telefono.get(), campo="teléfono WhatsApp")
            if estado_cli not in ("ACTIVO", "PENDIENTE_REGISTRO", "INACTIVO", "BAJA"):
                raise ValidacionError("Selecciona un estatus de cliente válido.")
            if not id_colonia:
                raise ValidacionError("Selecciona una colonia válida de la lista.")
            calle = validar_calle(self.entry_calle.get())
            num_ext = validar_numero_exterior(self.entry_num_ext.get())
            num_int = validar_numero_interior(self.entry_num_int.get())
            referencias = validar_referencias(self.entry_ref.get())
        except ValidacionError as e:
            self.lbl_error.configure(text=str(e))
            return

        self.lbl_error.configure(text="")

        conexion = self.db.conectar()
        if not conexion:
            self.lbl_error.configure(text="No se pudo conectar a la base de datos.")
            return

        cursor = conexion.cursor()
        try:
            if self._es_nuevo:
                id_suc = self.id_sucursal or 1
                cursor.execute(
                    """
                    INSERT INTO cliente (
                        id_sucursal, nombre_cliente, telefono_whatsapp_cliente, estado_cliente
                    )
                    VALUES (%s, %s, %s, %s)
                    """,
                    (id_suc, nombre, telefono, estado_cli)
                )
                id_cliente = cursor.lastrowid
                cursor.execute(
                    """
                    INSERT INTO direccion (
                        id_cliente, id_colonia, calle, num_exterior,
                        num_interior, referencias, direccion_recurrente_cliente
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, 1)
                    """,
                    (id_cliente, id_colonia, calle, num_ext, num_int, referencias)
                )
                msg = f"El cliente '{nombre}' se registró correctamente."
            else:
                id_cliente = self.datos["id_cliente"]
                id_direccion = self.datos.get("id_direccion")
                cursor.execute(
                    """
                    UPDATE cliente
                    SET nombre_cliente = %s,
                        telefono_whatsapp_cliente = %s,
                        estado_cliente = %s
                    WHERE id_cliente = %s
                    """,
                    (nombre, telefono, estado_cli, id_cliente)
                )
                if id_direccion:
                    cursor.execute(
                        """
                        UPDATE direccion
                        SET id_colonia = %s,
                            calle = %s,
                            num_exterior = %s,
                            num_interior = %s,
                            referencias = %s
                        WHERE id_direccion = %s
                        """,
                        (id_colonia, calle, num_ext, num_int, referencias, id_direccion)
                    )
                else:
                    cursor.execute(
                        """
                        INSERT INTO direccion (
                            id_cliente, id_colonia, calle, num_exterior,
                            num_interior, referencias, direccion_recurrente_cliente
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, 1)
                        """,
                        (id_cliente, id_colonia, calle, num_ext, num_int, referencias)
                    )
                msg = f"Los datos de '{nombre}' se actualizaron correctamente."

            conexion.commit()
            self.destroy()
            self.al_guardar()
            messagebox.showinfo("Guardado exitoso", msg)
        except Exception as e:
            conexion.rollback()
            self.lbl_error.configure(text=f"Error al guardar en MySQL: {e}")
        finally:
            cursor.close()
            conexion.close()


class ClientesView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self._clientes_cache = {}
        self._modal_editar = None

        # Barra superior verde
        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=88)
        header.pack(fill="x", side="top")

        ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "alfaGasIcono.png")
        if os.path.exists(ruta_icono):
            img_icono = Image.open(ruta_icono)
            self.icono_alfa = ctk.CTkImage(light_image=img_icono, dark_image=img_icono, size=(209, 71))
            ctk.CTkLabel(
                header,
                image=self.icono_alfa,
                text="   Clientes y predicciones",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=18)
        else:
            ctk.CTkLabel(
                header,
                image=obtener_icono("flame", "#F5B041", 28),
                text="  ALFA GAS      Clientes y predicciones",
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

        # Contenedor blanco principal
        main_frame = ctk.CTkFrame(
            self,
            fg_color="#FFFFFF",
            corner_radius=15,
            border_width=1.5,
            border_color="#214328"
        )
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # Panel uniforme de filtros y acciones
        panel_filtros = ctk.CTkFrame(
            main_frame,
            fg_color="#EEF4F0",
            border_width=1.5,
            border_color="#B8CEBE",
            corner_radius=12
        )
        panel_filtros.pack(fill="x", padx=20, pady=(18, 10))

        # Fila 1: 4 filtros desplegables buscables proporcionales
        fila1 = ctk.CTkFrame(panel_filtros, fg_color="transparent")
        fila1.pack(fill="x", padx=14, pady=(12, 6))
        fila1.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="cli_f1")

        self.combo_estado_cli = ComboBuscable(
            fila1,
            values=["Estatus: Todos", "ACTIVO", "PENDIENTE_REGISTRO", "INACTIVO", "BAJA"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_estado_cli.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self.combo_historial = ComboBuscable(
            fila1,
            values=["Historial: Todos", "Con predicción", "Sin historial"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_historial.grid(row=0, column=1, padx=6, sticky="ew")

        self.combo_entidad = ComboBuscable(
            fila1,
            values=["Estado: Todos"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=self._al_cambiar_entidad_filtro
        )
        self.combo_entidad.grid(row=0, column=2, padx=6, sticky="ew")

        self.combo_municipio = ComboBuscable(
            fila1,
            values=["Ciudad: Todas"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=self._al_cambiar_municipio_filtro
        )
        self.combo_municipio.grid(row=0, column=3, padx=(6, 0), sticky="ew")

        # Fila 2: Colonia, Calle, Buscador, Limpiar y Nuevo cliente
        fila2 = ctk.CTkFrame(panel_filtros, fg_color="transparent")
        fila2.pack(fill="x", padx=14, pady=(6, 12))
        fila2.grid_columnconfigure(0, weight=2, uniform="cli_f2")
        fila2.grid_columnconfigure(1, weight=2, uniform="cli_f2")
        fila2.grid_columnconfigure(2, weight=3)

        self.combo_colonia = ComboBuscable(
            fila2,
            values=["Colonia: Todas"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=self._al_cambiar_colonia_filtro
        )
        self.combo_colonia.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self.combo_calle = ComboBuscable(
            fila2,
            values=["Calle: Todas"],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_calle.grid(row=0, column=1, padx=6, sticky="ew")

        self.entry_buscar = ctk.CTkEntry(
            fila2,
            placeholder_text="Buscar nombre o teléfono...",
            height=44,
            font=("Arial", 16),
            fg_color="#FFFFFF",
            text_color="#111827",
            border_width=2,
            border_color="#214328",
            corner_radius=10
        )
        self.entry_buscar.grid(row=0, column=2, padx=6, sticky="ew")
        self.entry_buscar.bind("<KeyRelease>", lambda _: self.cargar_datos())

        ctk.CTkButton(
            fila2,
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
        ).grid(row=0, column=3, padx=6)

        ctk.CTkButton(
            fila2,
            text=" Nuevo cliente",
            image=obtener_icono("plus", "#FFFFFF", 18),
            compound="left",
            width=170,
            height=44,
            fg_color="#214328",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self._abrir_nuevo_cliente
        ).grid(row=0, column=4, padx=(6, 0))

        # Contenedor de tabla
        tabla_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        tabla_frame.pack(fill="both", expand=True, padx=20, pady=(6, 18))

        scroll_y = ttk.Scrollbar(tabla_frame, orient="vertical")
        scroll_x = ttk.Scrollbar(tabla_frame, orient="horizontal")

        columnas = ("id", "nombre", "telefono", "direccion", "frecuencia", "ultima", "proxima", "estatus", "accion")
        self._col_editar_id = f"#{len(columnas)}"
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
            "ID", "Nombre del cliente", "Teléfono", "Dirección vigente",
            "Frecuencia", "Último pedido", "Próximo estimado", "Estatus", "Acción"
        ]
        anchos = [65, 210, 135, 275, 130, 140, 160, 195, 115]
        for col, texto, ancho in zip(columnas, encabezados, anchos):
            self.tabla.heading(col, text=texto)
            self.tabla.column(col, anchor="center", width=ancho, minwidth=ancho)

        self.tabla.bind("<ButtonRelease-1>", self._al_clic_tabla)
        self.tabla.bind("<Double-1>", self._al_doble_clic_tabla)
        self.tabla.bind("<Motion>", self._al_mover_mouse_tabla)

        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        self.tabla.pack(side="left", fill="both", expand=True)

        TooltipTabla(self.tabla, ["direccion"])

    def _cerrar_sesion(self):
        self.controller.admin_actual = None
        self.controller.id_sucursal_actual = None
        self.controller.mostrar_pantalla("login")

    def _al_mover_mouse_tabla(self, event):
        region = self.tabla.identify_region(event.x, event.y)
        col = self.tabla.identify_column(event.x)
        if region == "cell" and col == self._col_editar_id:
            self.tabla.configure(cursor="hand2")
        else:
            self.tabla.configure(cursor="")

    def _al_clic_tabla(self, event):
        region = self.tabla.identify_region(event.x, event.y)
        if region != "cell":
            return
        col = self.tabla.identify_column(event.x)
        if col == self._col_editar_id:
            iid = self.tabla.identify_row(event.y)
            if iid:
                self._abrir_editar_cliente(iid)

    def _al_doble_clic_tabla(self, event):
        if self.tabla.identify_region(event.x, event.y) != "cell":
            return
        iid = self.tabla.identify_row(event.y)
        if iid:
            self._abrir_editar_cliente(iid)

    def _cargar_filtros_zona(self):
        estados = self.controller.db.consultar(
            "SELECT DISTINCT nombre_entidad_fede FROM entidad_federativa ORDER BY nombre_entidad_fede"
        )
        self.combo_entidad.configure(values=["Estado: Todos"] + [e["nombre_entidad_fede"] for e in estados])
        self._actualizar_municipios_filtro()
        self._actualizar_colonias_filtro()
        self._actualizar_calles_filtro()

    def _al_cambiar_entidad_filtro(self, _val):
        self.combo_municipio.set("Ciudad: Todas")
        self.combo_colonia.set("Colonia: Todas")
        self.combo_calle.set("Calle: Todas")
        self._actualizar_municipios_filtro()
        self._actualizar_colonias_filtro()
        self._actualizar_calles_filtro()
        self.cargar_datos()

    def _al_cambiar_municipio_filtro(self, _val):
        self.combo_colonia.set("Colonia: Todas")
        self.combo_calle.set("Calle: Todas")
        self._actualizar_colonias_filtro()
        self._actualizar_calles_filtro()
        self.cargar_datos()

    def _al_cambiar_colonia_filtro(self, _val):
        self.combo_calle.set("Calle: Todas")
        self._actualizar_calles_filtro()
        self.cargar_datos()

    def _actualizar_municipios_filtro(self):
        ent = self.combo_entidad.get()
        if ent and ent != "Estado: Todos":
            filas = self.controller.db.consultar(
                """
                SELECT DISTINCT m.nombre_municipio
                FROM municipio m
                JOIN entidad_federativa ef ON ef.id_entidad_fede = m.id_entidad_fede
                WHERE ef.nombre_entidad_fede = %s
                ORDER BY m.nombre_municipio
                """,
                (ent,)
            )
        else:
            filas = self.controller.db.consultar("SELECT DISTINCT nombre_municipio FROM municipio ORDER BY nombre_municipio")
        self.combo_municipio.configure(values=["Ciudad: Todas"] + [f["nombre_municipio"] for f in filas])

    def _actualizar_colonias_filtro(self):
        mun = self.combo_municipio.get()
        if mun and mun != "Ciudad: Todas":
            filas = self.controller.db.consultar(
                """
                SELECT DISTINCT col.nombre_colonia
                FROM colonia col
                JOIN municipio m ON m.id_municipio = col.id_municipio
                WHERE m.nombre_municipio = %s
                ORDER BY col.nombre_colonia
                """,
                (mun,)
            )
        else:
            filas = self.controller.db.consultar("SELECT DISTINCT nombre_colonia FROM colonia ORDER BY nombre_colonia")
        self.combo_colonia.configure(values=["Colonia: Todas"] + [f["nombre_colonia"] for f in filas])

    def _actualizar_calles_filtro(self):
        col = self.combo_colonia.get()
        if col and col != "Colonia: Todas":
            filas = self.controller.db.consultar(
                """
                SELECT DISTINCT d.calle
                FROM direccion d
                JOIN colonia c ON c.id_colonia = d.id_colonia
                WHERE c.nombre_colonia = %s AND d.calle IS NOT NULL AND d.calle <> ''
                ORDER BY d.calle
                """,
                (col,)
            )
        else:
            filas = self.controller.db.consultar(
                "SELECT DISTINCT calle FROM direccion WHERE calle IS NOT NULL AND calle <> '' ORDER BY calle"
            )
        self.combo_calle.configure(values=["Calle: Todas"] + [f["calle"] for f in filas])

    def limpiar_filtros(self):
        self.combo_estado_cli.set("Estatus: Todos")
        self.combo_historial.set("Historial: Todos")
        self.combo_entidad.set("Estado: Todos")
        self.combo_municipio.set("Ciudad: Todas")
        self.combo_colonia.set("Colonia: Todas")
        self.combo_calle.set("Calle: Todas")
        self.entry_buscar.delete(0, "end")
        self._cargar_filtros_zona()
        self.cargar_datos()

    def _abrir_nuevo_cliente(self):
        if self._modal_editar is not None and self._modal_editar.winfo_exists():
            self._modal_editar.focus()
            return
        self._modal_editar = ModalEditarCliente(
            self,
            db=self.controller.db,
            id_sucursal=self.controller.id_sucursal_actual,
            datos_cliente=None,
            al_guardar=self._tras_guardar_cliente
        )

    def _abrir_editar_cliente(self, iid):
        datos = self._clientes_cache.get(iid)
        if not datos:
            return
        if self._modal_editar is not None and self._modal_editar.winfo_exists():
            self._modal_editar.focus()
            return
        self._modal_editar = ModalEditarCliente(
            self,
            db=self.controller.db,
            id_sucursal=self.controller.id_sucursal_actual,
            datos_cliente=datos,
            al_guardar=self._tras_guardar_cliente
        )

    def _tras_guardar_cliente(self):
        self._actualizar_calles_filtro()
        self.cargar_datos()

    def cargar_datos(self):
        for item in self.tabla.get_children():
            self.tabla.delete(item)
        self._clientes_cache.clear()

        condiciones = ["1=1"]
        params = []

        if self.controller.id_sucursal_actual:
            condiciones.append("c.id_sucursal = %s")
            params.append(self.controller.id_sucursal_actual)

        estado_sel = self.combo_estado_cli.get()
        if estado_sel and estado_sel != "Estatus: Todos":
            condiciones.append("c.estado_cliente = %s")
            params.append(estado_sel)

        hist_sel = self.combo_historial.get()
        if hist_sel == "Con predicción":
            condiciones.append("p.promedio_dias_consumo IS NOT NULL")
        elif hist_sel == "Sin historial":
            condiciones.append("p.promedio_dias_consumo IS NULL")

        ent_sel = self.combo_entidad.get()
        if ent_sel and ent_sel != "Estado: Todos":
            condiciones.append("ef.nombre_entidad_fede = %s")
            params.append(ent_sel)

        mun_sel = self.combo_municipio.get()
        if mun_sel and mun_sel != "Ciudad: Todas":
            condiciones.append("m.nombre_municipio = %s")
            params.append(mun_sel)

        col_sel = self.combo_colonia.get()
        if col_sel and col_sel != "Colonia: Todas":
            condiciones.append("col.nombre_colonia = %s")
            params.append(col_sel)

        calle_sel = self.combo_calle.get()
        if calle_sel and calle_sel != "Calle: Todas":
            condiciones.append("d.calle = %s")
            params.append(calle_sel)

        busqueda = self.entry_buscar.get().strip()
        if busqueda:
            condiciones.append("(c.nombre_cliente LIKE %s OR c.telefono_whatsapp_cliente LIKE %s)")
            like = f"%{busqueda}%"
            params.extend([like, like])

        where_sql = " AND ".join(condiciones)

        query = f"""
            SELECT
                c.id_cliente,
                c.nombre_cliente,
                c.telefono_whatsapp_cliente,
                c.estado_cliente,
                d.id_direccion,
                d.calle,
                d.num_exterior,
                d.num_interior,
                d.referencias,
                col.nombre_colonia,
                col.codigo_postal,
                m.nombre_municipio,
                ef.nombre_entidad_fede,
                p.promedio_dias_consumo,
                p.fecha_ultimo_ped,
                p.fecha_estimada_agotamiento
            FROM cliente c
            LEFT JOIN direccion d
                ON d.id_cliente = c.id_cliente AND d.direccion_recurrente_cliente = 1
            LEFT JOIN colonia col
                ON col.id_colonia = d.id_colonia
            LEFT JOIN municipio m
                ON m.id_municipio = col.id_municipio
            LEFT JOIN entidad_federativa ef
                ON ef.id_entidad_fede = m.id_entidad_fede
            LEFT JOIN prediccion p
                ON p.id_cliente = c.id_cliente AND p.vigente = 1
            WHERE {where_sql}
            ORDER BY c.id_cliente ASC
        """
        filas = self.controller.db.consultar(query, tuple(params))

        for f in filas:
            iid = str(f["id_cliente"])
            self._clientes_cache[iid] = f
            direccion_txt = armar_direccion(f)
            frec_txt = f"Cada {float(f['promedio_dias_consumo']):.0f} d" if f["promedio_dias_consumo"] else "Sin historial"
            self.tabla.insert(
                "",
                "end",
                iid=iid,
                values=(
                    f["id_cliente"],
                    f["nombre_cliente"],
                    f["telefono_whatsapp_cliente"],
                    direccion_txt,
                    frec_txt,
                    formatear_fecha(f["fecha_ultimo_ped"]),
                    formatear_fecha(f["fecha_estimada_agotamiento"]),
                    f["estado_cliente"],
                    "Editar",
                ),
            )

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"  {self.controller.admin_actual}")
        self._cargar_filtros_zona()
        self.cargar_datos()