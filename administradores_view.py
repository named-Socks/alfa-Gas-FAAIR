import os
import customtkinter as ctk
from tkinter import ttk, messagebox
from PIL import Image
from database import ComboBuscable, TooltipTabla, centrar_modal
from iconos import obtener_icono
from excepciones import ValidacionError
from validaciones import (
    validar_contrasena,
    validar_correo,
    validar_nombre_persona,
    validar_nombre_usuario,
    validar_telefono_10_digitos,
)


class ModalEditarAdministrador(ctk.CTkToplevel):
    """Ventana emergente para crear un administrador o editar uno existente."""

    def __init__(self, parent, db, datos_admin=None, id_adm_sesion=None, al_guardar=None):
        super().__init__(parent)
        self.db = db
        self.datos = datos_admin
        self.id_adm_sesion = id_adm_sesion
        self.al_guardar = al_guardar
        self._es_nuevo = datos_admin is None
        self._sucursales_map = {}

        # Proteger al Administrador General principal (id_adm=1) y a la sesión actual
        self._es_protegido = (
            not self._es_nuevo
            and (
                datos_admin["id_adm"] == 1
                or (id_adm_sesion is not None and datos_admin["id_adm"] == id_adm_sesion)
            )
        )

        titulo_win = "Nuevo administrador - Alfa Gas" if self._es_nuevo else "Editar administrador - Alfa Gas"
        self.title(titulo_win)
        self.geometry("560x710")
        self.resizable(False, False)
        self.configure(fg_color="#F4F6F7")
        self.transient(parent.winfo_toplevel())
        self.bind("<Escape>", lambda _: self.destroy())

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=72)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            image=obtener_icono("plus" if self._es_nuevo else "edit", "#FFFFFF", 22),
            text="  Nuevo administrador" if self._es_nuevo else f"  Editar administrador #{datos_admin['id_adm']}",
            compound="left",
            font=("Arial", 22, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=24)

        card = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#D5DBDB")
        card.pack(fill="both", expand=True, padx=20, pady=16)

        # Pie fijo (botones + error) antes del cuerpo desplazable para que nunca se recorten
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
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            fila_botones,
            text="Crear administrador" if self._es_nuevo else "Guardar cambios",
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
            wraplength=470,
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

        self.entry_nombre = self._crear_input(body, "Nombre completo", "Ej. Carlos Méndez")
        self.entry_usuario = self._crear_input(body, "Nombre de usuario (máx. 20 caracteres)", "Ej. cmendez")
        self.entry_telefono = self._crear_input(body, "Teléfono (10 dígitos)", "Ej. 4491234567")
        self.entry_correo = self._crear_input(body, "Correo electrónico (opcional)", "Ej. carlos@alfagas.mx")

        # Rol / Sucursal asignada
        ctk.CTkLabel(body, text="Sucursal asignada / Rol", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(10, 4)
        )
        self.combo_sucursal = ComboBuscable(
            body,
            values=["Cargando sucursales..."],
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15)
        )
        self.combo_sucursal.pack(fill="x", padx=18)

        # Estatus (solo visible al editar; al crear siempre inicia Activo)
        self.combo_estatus = None
        if not self._es_nuevo:
            ctk.CTkLabel(body, text="Estatus de la cuenta", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
                anchor="w", padx=18, pady=(10, 4)
            )
            if self._es_protegido:
                badge = ctk.CTkFrame(
                    body,
                    fg_color="#EEF4F0",
                    border_width=1.5,
                    border_color="#B8CEBE",
                    corner_radius=10,
                    height=44
                )
                badge.pack(fill="x", padx=18)
                badge.pack_propagate(False)
                ctk.CTkLabel(
                    badge,
                    image=obtener_icono("lock", "#214328", 17),
                    text="  Activo (cuenta protegida — no se puede desactivar ni reducir rol)",
                    compound="left",
                    font=("Arial", 14, "bold"),
                    text_color="#214328",
                    anchor="w"
                ).pack(fill="both", expand=True, padx=12)
            else:
                self.combo_estatus = ComboBuscable(
                    body,
                    values=["Activo", "Inactivo"],
                    height=44,
                    font=("Arial", 16),
                    dropdown_font=("Arial", 15)
                )
                self.combo_estatus.pack(fill="x", padx=18)

        # Contraseña (obligatoria al crear, opcional al editar para restablecer)
        etiqueta_pass = (
            "Contraseña inicial (mínimo 5 caracteres)"
            if self._es_nuevo
            else "Restablecer contraseña (opcional — deja vacío para conservar)"
        )
        self.entry_pass = self._crear_campo_password(body, etiqueta_pass)
        self.entry_pass.bind("<Return>", lambda _: self.guardar())

        self._cargar_sucursales_y_datos()
        self.after(60, self._centrar)

    def _crear_input(self, parent, etiqueta, placeholder):
        ctk.CTkLabel(parent, text=etiqueta, font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(10, 4)
        )
        entry = ctk.CTkEntry(
            parent,
            height=44,
            font=("Arial", 16),
            corner_radius=10,
            border_width=2,
            border_color="#214328",
            placeholder_text=placeholder
        )
        entry.pack(fill="x", padx=18)
        return entry

    def _crear_campo_password(self, parent, etiqueta):
        ctk.CTkLabel(parent, text=etiqueta, font=("Arial", 15, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(12, 4)
        )
        fila = ctk.CTkFrame(parent, fg_color="transparent")
        fila.pack(fill="x", padx=18, pady=(0, 8))

        entry = ctk.CTkEntry(
            fila,
            height=44,
            font=("Arial", 16),
            corner_radius=10,
            border_width=2,
            border_color="#214328",
            placeholder_text="••••••••" if self._es_nuevo else "Sin cambios",
            show="•"
        )
        entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        btn_ojo = ctk.CTkButton(
            fila,
            text="",
            image=obtener_icono("eye", "#1E293B", 20),
            width=44,
            height=44,
            font=("Arial", 16),
            corner_radius=10,
            fg_color="#E9ECEF",
            text_color="#1E293B",
            hover_color="#D5DBDB"
        )
        btn_ojo.configure(command=lambda e=entry, b=btn_ojo: self._alternar_visibilidad(e, b))
        btn_ojo.pack(side="right")
        return entry

    def _alternar_visibilidad(self, entry, boton):
        if entry.cget("show") == "•":
            entry.configure(show="")
            boton.configure(fg_color="#D5E8D4", image=obtener_icono("eye_off", "#214328", 20))
        else:
            entry.configure(show="•")
            boton.configure(fg_color="#E9ECEF", image=obtener_icono("eye", "#1E293B", 20))

    def _cargar_sucursales_y_datos(self):
        sucursales = self.db.obtener_sucursales()
        etiq_general = "Todas las sucursales (Administrador General)"
        self._sucursales_map = {etiq_general: None}
        opciones = [etiq_general]

        if not self._es_protegido:
            for s in sucursales:
                etiq = f"{s['id_sucursal']} - {s['nombre_sucursal']}"
                self._sucursales_map[etiq] = s["id_sucursal"]
                opciones.append(etiq)

        self.combo_sucursal.configure(values=opciones)

        if self._es_nuevo:
            self.combo_sucursal.set(opciones[1] if len(opciones) > 1 else opciones[0])
            return

        d = self.datos
        self.entry_nombre.insert(0, d.get("nombre_adm") or "")
        self.entry_usuario.insert(0, d.get("nombre_usuario_adm") or "")
        self.entry_telefono.insert(0, d.get("numero_adm") or "")
        self.entry_correo.insert(0, d.get("correo_adm") or "")

        id_suc = d.get("id_sucursal")
        if id_suc is None or self._es_protegido:
            self.combo_sucursal.set(etiq_general)
        else:
            etiqueta_match = next((k for k, v in self._sucursales_map.items() if v == id_suc), None)
            if etiqueta_match:
                self.combo_sucursal.set(etiqueta_match)
            else:
                # Si la sucursal asignada no estuviera activa, la incluimos para no perderla
                nombre_suc = d.get("nombre_sucursal") or f"Sucursal {id_suc}"
                etiq_extra = f"{id_suc} - {nombre_suc}"
                self._sucursales_map[etiq_extra] = id_suc
                opciones.append(etiq_extra)
                self.combo_sucursal.configure(values=opciones)
                self.combo_sucursal.set(etiq_extra)

        if self.combo_estatus is not None:
            self.combo_estatus.set("Activo" if int(d.get("activo_adm", 1)) == 1 else "Inactivo")

    def _centrar(self):
        alto = 680 if self._es_nuevo else 740
        centrar_modal(self, 560, alto, self.entry_nombre)

    def guardar(self):
        suc_sel = self.combo_sucursal.get()
        try:
            nombre = validar_nombre_persona(self.entry_nombre.get(), campo="nombre completo")
            usuario = validar_nombre_usuario(self.entry_usuario.get())
            telefono = validar_telefono_10_digitos(self.entry_telefono.get(), campo="teléfono")
            correo = validar_correo(self.entry_correo.get(), obligatorio=False)

            if suc_sel not in self._sucursales_map:
                raise ValidacionError("Selecciona una sucursal o rol válido de la lista.")

            contrasena_txt = self.entry_pass.get()
            if self._es_nuevo:
                contrasena_txt = validar_contrasena(contrasena_txt, campo="contraseña")
            elif contrasena_txt:
                contrasena_txt = validar_contrasena(contrasena_txt, campo="nueva contraseña")
        except ValidacionError as e:
            self.lbl_error.configure(text=str(e))
            return

        self.lbl_error.configure(text="")
        id_sucursal = self._sucursales_map[suc_sel]

        if self._es_nuevo:
            ok, msg = self.db.crear_administrador(
                nombre, usuario, telefono, correo, contrasena_txt, id_sucursal
            )
            if ok:
                self.destroy()
                if callable(self.al_guardar):
                    self.al_guardar()
                messagebox.showinfo("Administrador creado", msg)
            else:
                self.lbl_error.configure(text=msg)
            return

        if self._es_protegido:
            activo_val = 1
            id_sucursal = None
        else:
            est_sel = self.combo_estatus.get() if self.combo_estatus is not None else "Activo"
            activo_val = 1 if est_sel == "Activo" else 0

        ok, msg = self.db.actualizar_administrador(
            id_adm=self.datos["id_adm"],
            nombre_completo=nombre,
            nombre_usuario=usuario,
            telefono=telefono,
            correo=correo,
            id_sucursal=id_sucursal,
            activo_adm=activo_val,
            nueva_contrasena=contrasena_txt or None,
            id_adm_sesion=self.id_adm_sesion,
        )
        if ok:
            es_propia = (self.id_adm_sesion is not None and self.datos["id_adm"] == self.id_adm_sesion)
            self.destroy()
            if callable(self.al_guardar):
                self.al_guardar(nombre_propio_actualizado=nombre if es_propia else None)
            messagebox.showinfo("Administrador actualizado", msg)
        else:
            self.lbl_error.configure(text=msg)


class AdministradoresView(ctk.CTkFrame):
    """Pantalla exclusiva del Administrador General para gestionar administradores."""

    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self._admins_cache = {}
        self._modal = None
        self._id_adm_sesion = None

        # Encabezado institucional
        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=88)
        header.pack(fill="x", side="top")

        ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "alfaGasIcono.png")
        if os.path.exists(ruta_icono):
            img_icono = Image.open(ruta_icono)
            self.icono_alfa = ctk.CTkImage(light_image=img_icono, dark_image=img_icono, size=(209, 71))
            ctk.CTkLabel(
                header,
                image=self.icono_alfa,
                text="   Administradores",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=18)
        else:
            ctk.CTkLabel(
                header,
                image=obtener_icono("flame", "#F5B041", 28),
                text="  ALFA GAS      Administradores",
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
        ).pack(side="right", padx=(6, 5))

        ctk.CTkButton(
            header,
            text=" Ajustes",
            image=obtener_icono("settings", "#214328", 20),
            compound="left",
            fg_color="#F8F9FA",
            text_color="#214328",
            hover_color="#E2E6EA",
            font=("Arial", 18, "bold"),
            width=142,
            height=48,
            corner_radius=22,
            command=lambda: self.controller.mostrar_pantalla("ajustes")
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

        # Contenedor principal
        main_frame = ctk.CTkFrame(
            self,
            fg_color="#FFFFFF",
            corner_radius=15,
            border_width=1.5,
            border_color="#214328"
        )
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # Panel superior de filtros y acciones
        top_bar = ctk.CTkFrame(
            main_frame,
            fg_color="#EEF4F0",
            border_width=1.5,
            border_color="#B8CEBE",
            corner_radius=12
        )
        top_bar.pack(fill="x", padx=20, pady=(18, 12))

        # Fila 1: filtros y buscador
        fila_filtros = ctk.CTkFrame(top_bar, fg_color="transparent")
        fila_filtros.pack(fill="x", padx=16, pady=(12, 6))
        fila_filtros.grid_columnconfigure(2, weight=1)

        self.combo_estatus = ComboBuscable(
            fila_filtros,
            values=["Estatus: Todos", "Activo", "Inactivo"],
            width=185,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_estatus.grid(row=0, column=0, padx=(0, 8), sticky="w")

        self.combo_sucursal = ComboBuscable(
            fila_filtros,
            values=["Sucursal: Todas", "Administrador General"],
            width=260,
            height=44,
            font=("Arial", 16),
            dropdown_font=("Arial", 15),
            command=lambda _: self.cargar_datos()
        )
        self.combo_sucursal.grid(row=0, column=1, padx=(0, 8), sticky="w")

        self.entry_buscar = ctk.CTkEntry(
            fila_filtros,
            placeholder_text="Buscar por nombre, usuario, teléfono o correo...",
            height=44,
            font=("Arial", 15),
            fg_color="#FFFFFF",
            text_color="#111827",
            border_width=2,
            border_color="#214328",
            corner_radius=10
        )
        self.entry_buscar.grid(row=0, column=2, padx=(0, 8), sticky="ew")
        self.entry_buscar.bind("<KeyRelease>", lambda _: self.cargar_datos())

        ctk.CTkButton(
            fila_filtros,
            text=" Limpiar",
            image=obtener_icono("refresh", "#1E293B", 18),
            compound="left",
            width=118,
            height=44,
            fg_color="#F5CBA7",
            hover_color="#F0B27A",
            text_color="#1E293B",
            font=("Arial", 15, "bold"),
            corner_radius=10,
            command=self.limpiar_filtros
        ).grid(row=0, column=3, sticky="e")

        # Fila 2: resumen y botones de acción
        fila_acciones = ctk.CTkFrame(top_bar, fg_color="transparent")
        fila_acciones.pack(fill="x", padx=16, pady=(4, 12))

        self.lbl_resumen = ctk.CTkLabel(
            fila_acciones,
            text="Cargando administradores...",
            font=("Arial", 15, "bold"),
            text_color="#1E293B"
        )
        self.lbl_resumen.pack(side="left")

        ctk.CTkButton(
            fila_acciones,
            text=" Nuevo administrador",
            image=obtener_icono("plus", "#FFFFFF", 18),
            compound="left",
            width=215,
            height=44,
            fg_color="#214328",
            hover_color="#18321E",
            text_color="#FFFFFF",
            font=("Arial", 15, "bold"),
            corner_radius=10,
            command=self._abrir_nuevo_admin
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            fila_acciones,
            text=" Editar",
            image=obtener_icono("edit", "#FFFFFF", 18),
            compound="left",
            width=125,
            height=44,
            fg_color="#1E40AF",
            hover_color="#1E3A8A",
            text_color="#FFFFFF",
            font=("Arial", 15, "bold"),
            corner_radius=10,
            command=self._abrir_editar_seleccionado
        ).pack(side="right", padx=(8, 0))

        self.btn_estatus = ctk.CTkButton(
            fila_acciones,
            text=" Desactivar",
            image=obtener_icono("ban", "#FFFFFF", 18),
            compound="left",
            width=155,
            height=44,
            fg_color="#991B1B",
            hover_color="#7F1D1D",
            text_color="#FFFFFF",
            font=("Arial", 15, "bold"),
            corner_radius=10,
            command=self._alternar_estatus_seleccionado
        )
        self.btn_estatus.pack(side="right")

        # Tabla de administradores
        tabla_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        tabla_frame.pack(fill="both", expand=True, padx=20, pady=(4, 18))

        scroll_y = ttk.Scrollbar(tabla_frame, orient="vertical")
        scroll_x = ttk.Scrollbar(tabla_frame, orient="horizontal")

        columnas = ("id", "nombre", "usuario", "rol_sucursal", "telefono", "correo", "estatus", "accion")
        self._col_editar_id = f"#{len(columnas)}"
        self.tabla = ttk.Treeview(
            tabla_frame,
            columns=columnas,
            show="headings",
            selectmode="browse",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set
        )
        scroll_y.config(command=self.tabla.yview)
        scroll_x.config(command=self.tabla.xview)

        encabezados = [
            "ID", "Nombre completo", "Usuario", "Rol / Sucursal",
            "Teléfono", "Correo electrónico", "Estatus", "Acción"
        ]
        anchos = [60, 210, 145, 250, 130, 215, 110, 110]
        for col, texto, ancho in zip(columnas, encabezados, anchos):
            self.tabla.heading(col, text=texto)
            self.tabla.column(col, anchor="center", width=ancho, minwidth=ancho)

        self.tabla.tag_configure("inactivo", background="#FDF2F2", foreground="#991B1B")
        self.tabla.tag_configure("activo", background="#FFFFFF", foreground="#1C2833")

        self.tabla.bind("<<TreeviewSelect>>", self._al_seleccionar_fila)
        self.tabla.bind("<ButtonRelease-1>", self._al_clic_tabla)
        self.tabla.bind("<Double-1>", self._al_doble_clic_tabla)
        self.tabla.bind("<Motion>", self._al_mover_mouse_tabla)

        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        self.tabla.pack(side="left", fill="both", expand=True)

        TooltipTabla(self.tabla, ["rol_sucursal", "correo", "nombre"])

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
        if self.tabla.identify_region(event.x, event.y) != "cell":
            return
        if self.tabla.identify_column(event.x) == self._col_editar_id:
            iid = self.tabla.identify_row(event.y)
            if iid:
                self._abrir_editar_admin(iid)

    def _al_doble_clic_tabla(self, event):
        if self.tabla.identify_region(event.x, event.y) != "cell":
            return
        iid = self.tabla.identify_row(event.y)
        if iid:
            self._abrir_editar_admin(iid)

    def _al_seleccionar_fila(self, _event=None):
        sel = self.tabla.selection()
        if not sel:
            self.btn_estatus.configure(
                text=" Desactivar",
                image=obtener_icono("ban", "#FFFFFF", 18),
                fg_color="#991B1B",
                hover_color="#7F1D1D"
            )
            return

        fila = self._admins_cache.get(sel[0])
        if not fila:
            return
        if int(fila.get("activo_adm", 1)) == 1:
            self.btn_estatus.configure(
                text=" Desactivar",
                image=obtener_icono("ban", "#FFFFFF", 18),
                fg_color="#991B1B",
                hover_color="#7F1D1D"
            )
        else:
            self.btn_estatus.configure(
                text=" Activar",
                image=obtener_icono("check", "#FFFFFF", 18),
                fg_color="#1E7E34",
                hover_color="#145A23"
            )

    def _cargar_filtro_sucursales(self):
        sucursales = self.controller.db.obtener_sucursales()
        opciones = ["Sucursal: Todas", "Administrador General"] + [
            f"{s['id_sucursal']} - {s['nombre_sucursal']}" for s in sucursales
        ]
        valor_actual = self.combo_sucursal.get()
        self.combo_sucursal.configure(values=opciones)
        if valor_actual not in opciones:
            self.combo_sucursal.set("Sucursal: Todas")

    def limpiar_filtros(self):
        self.combo_estatus.set("Estatus: Todos")
        self.combo_sucursal.set("Sucursal: Todas")
        self.entry_buscar.delete(0, "end")
        self.cargar_datos()

    def _abrir_nuevo_admin(self):
        if self._modal is not None and self._modal.winfo_exists():
            self._modal.focus()
            return
        self._modal = ModalEditarAdministrador(
            self,
            db=self.controller.db,
            datos_admin=None,
            id_adm_sesion=self._id_adm_sesion,
            al_guardar=self._tras_guardar_admin
        )

    def _abrir_editar_seleccionado(self):
        sel = self.tabla.selection()
        if not sel:
            messagebox.showwarning(
                "Selecciona un administrador",
                "Haz clic sobre un administrador de la tabla para editar sus datos."
            )
            return
        self._abrir_editar_admin(sel[0])

    def _abrir_editar_admin(self, iid):
        datos = self._admins_cache.get(iid)
        if not datos:
            return
        if self._modal is not None and self._modal.winfo_exists():
            self._modal.focus()
            return
        self._modal = ModalEditarAdministrador(
            self,
            db=self.controller.db,
            datos_admin=datos,
            id_adm_sesion=self._id_adm_sesion,
            al_guardar=self._tras_guardar_admin
        )

    def _alternar_estatus_seleccionado(self):
        sel = self.tabla.selection()
        if not sel:
            messagebox.showwarning(
                "Selecciona un administrador",
                "Haz clic sobre un administrador de la tabla para cambiar su estatus."
            )
            return
        fila = self._admins_cache.get(sel[0])
        if not fila:
            return

        id_adm = fila["id_adm"]
        esta_activo = (int(fila.get("activo_adm", 1)) == 1)
        nuevo_estatus = 0 if esta_activo else 1

        if nuevo_estatus == 0 and (id_adm == 1 or id_adm == self._id_adm_sesion):
            messagebox.showwarning(
                "Cuenta protegida",
                "No es posible desactivar la cuenta del Administrador General principal ni tu propia sesión."
            )
            return

        accion_txt = "desactivar" if nuevo_estatus == 0 else "activar"
        detalle_txt = (
            "Al desactivar esta cuenta el administrador no podrá iniciar sesión hasta que vuelva a activarse."
            if nuevo_estatus == 0
            else "El administrador volverá a tener acceso al sistema con sus credenciales."
        )
        if not messagebox.askyesno(
            f"Confirmar {accion_txt} cuenta",
            f"¿Deseas {accion_txt} al administrador '{fila['nombre_adm']}' ({fila['nombre_usuario_adm']})?\n\n{detalle_txt}"
        ):
            return

        ok, msg = self.controller.db.cambiar_estatus_administrador(
            id_adm, nuevo_estatus, id_adm_sesion=self._id_adm_sesion
        )
        if ok:
            self.cargar_datos()
            messagebox.showinfo("Estatus actualizado", msg)
        else:
            messagebox.showerror("Error", msg)

    def _tras_guardar_admin(self, nombre_propio_actualizado=None):
        if nombre_propio_actualizado:
            self.controller.admin_actual = nombre_propio_actualizado
            self.lbl_admin.configure(text=f"  {nombre_propio_actualizado}")
        self._cargar_filtro_sucursales()
        self.cargar_datos()

    def cargar_datos(self):
        for item in self.tabla.get_children():
            self.tabla.delete(item)
        self._admins_cache.clear()

        filas = self.controller.db.obtener_administradores()
        filtro_est = self.combo_estatus.get()
        filtro_suc = self.combo_sucursal.get()
        busqueda = self.entry_buscar.get().strip().lower()

        total_activos = 0
        total_inactivos = 0
        mostrados = 0

        for f in filas:
            es_activo = (int(f.get("activo_adm", 1)) == 1)
            if es_activo:
                total_activos += 1
            else:
                total_inactivos += 1

            estatus_txt = "Activo" if es_activo else "Inactivo"
            if filtro_est in ("Activo", "Inactivo") and estatus_txt != filtro_est:
                continue

            if f["id_sucursal"] is None:
                rol_txt = "Administrador General (Todas)"
                suc_match = "Administrador General"
            else:
                nombre_suc = f.get("nombre_sucursal") or f"Sucursal #{f['id_sucursal']}"
                rol_txt = f"Sucursal: {nombre_suc}"
                suc_match = f"{f['id_sucursal']} - {nombre_suc}"

            if filtro_suc and filtro_suc != "Sucursal: Todas" and suc_match != filtro_suc:
                continue

            if busqueda:
                campos = (
                    f.get("nombre_adm") or "",
                    f.get("nombre_usuario_adm") or "",
                    f.get("numero_adm") or "",
                    f.get("correo_adm") or "",
                    rol_txt,
                )
                if not any(busqueda in str(c).lower() for c in campos):
                    continue

            iid = str(f["id_adm"])
            self._admins_cache[iid] = f
            mostrados += 1

            tag = "activo" if es_activo else "inactivo"
            self.tabla.insert(
                "",
                "end",
                iid=iid,
                tags=(tag,),
                values=(
                    f["id_adm"],
                    f["nombre_adm"],
                    f["nombre_usuario_adm"],
                    rol_txt,
                    f["numero_adm"] or "—",
                    f["correo_adm"] or "—",
                    "● Activo" if es_activo else "○ Inactivo",
                    "Editar",
                )
            )

        self.lbl_resumen.configure(
            text=f"Mostrando {mostrados} de {len(filas)} administrador(es)  •  Activos: {total_activos}  |  Inactivos: {total_inactivos}"
        )
        self._al_seleccionar_fila()

    def tkraise(self, *args, **kwargs):
        identificador = self.controller.admin_actual
        if not self.controller.db.es_admin_general(identificador):
            messagebox.showwarning(
                "Acceso restringido",
                "Solo el Administrador General puede gestionar las cuentas de administradores."
            )
            self.controller.mostrar_pantalla("ajustes")
            return

        super().tkraise(*args, **kwargs)
        info = self.controller.db.obtener_info_admin(identificador)
        self._id_adm_sesion = info["id_adm"] if info else None

        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"  {self.controller.admin_actual}")
        self._cargar_filtro_sucursales()
        self.cargar_datos()
