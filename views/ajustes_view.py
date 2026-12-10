import os
from datetime import datetime
import customtkinter as ctk
from tkinter import filedialog, messagebox
from core.excepciones import ValidacionError
from core.validaciones import (
    validar_api_version,
    validar_contrasena,
    validar_correo,
    validar_nombre_persona,
    validar_nombre_usuario,
    validar_phone_number_id,
    validar_telefono_10_digitos,
)
from ui.widgets import ComboBuscable, centrar_modal
from ui.config_ui import OPCIONES_FUENTE, obtener_clave_fuente
from ui.iconos import obtener_icono, obtener_logo_alfa
from services.whatsapp_service import WhatsAppService


class ModalCambiarContrasena(ctk.CTkToplevel):
    """Ventana emergente para actualizar la contraseña del administrador."""

    def __init__(self, parent, db, identificador_admin, texto_cuenta):
        super().__init__(parent)
        self.db = db
        self.identificador_admin = identificador_admin

        self.title("Seguridad de usuario - Alfa Gas")
        self.geometry("480x510")
        self.resizable(False, False)
        self.configure(fg_color="#F4F6F7")
        self.transient(parent.winfo_toplevel())
        self.bind("<Escape>", lambda _: self.destroy())

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=72)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            image=obtener_icono("lock", "#FFFFFF", 22),
            text="  Cambiar contraseña",
            compound="left",
            font=("Arial", 22, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=24)

        card = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#D5DBDB")
        card.pack(fill="both", expand=True, padx=20, pady=18)

        # Pie fijo antes del cuerpo desplazable para que nunca se recorten botones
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
            text="Guardar contraseña",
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
            wraplength=390,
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

        ctk.CTkLabel(
            body,
            text=f"Cuenta: {texto_cuenta}",
            font=("Arial", 16, "bold"),
            text_color="#214328"
        ).pack(anchor="w", padx=18, pady=(8, 10))

        self.entry_actual = self._crear_campo_password(body, "Contraseña actual")
        self.entry_nueva = self._crear_campo_password(body, "Nueva contraseña (mínimo 5 caracteres)")
        self.entry_confirmar = self._crear_campo_password(body, "Confirmar nueva contraseña")
        self.entry_confirmar.bind("<Return>", lambda _: self.guardar())

        self.after(60, self._centrar_y_enfocar)

    def _crear_campo_password(self, parent, etiqueta):
        ctk.CTkLabel(parent, text=etiqueta, font=("Arial", 16, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(10, 4)
        )
        fila = ctk.CTkFrame(parent, fg_color="transparent")
        fila.pack(fill="x", padx=18)

        entry = ctk.CTkEntry(
            fila,
            height=44,
            font=("Arial", 16),
            corner_radius=10,
            border_width=2,
            border_color="#214328",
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

    def _centrar_y_enfocar(self):
        centrar_modal(self, 480, 530, self.entry_actual)

    def guardar(self):
        actual = self.entry_actual.get()
        nueva = self.entry_nueva.get()
        confirmar = self.entry_confirmar.get()

        if not actual or not nueva or not confirmar:
            self.lbl_error.configure(text="Completa los tres campos antes de guardar.")
            return
        try:
            validar_contrasena(nueva, campo="nueva contraseña")
        except ValidacionError as e:
            self.lbl_error.configure(text=str(e))
            return
        if nueva != confirmar:
            self.lbl_error.configure(text="La nueva contraseña y su confirmación no coinciden.")
            return

        exito, mensaje = self.db.cambiar_contrasena_admin(self.identificador_admin, actual, nueva)
        if exito:
            self.destroy()
            messagebox.showinfo("Contraseña actualizada", mensaje)
        else:
            self.lbl_error.configure(text=mensaje)


class ModalAgregarAdministrador(ctk.CTkToplevel):
    """Ventana emergente para dar de alta administradores desde el Administrador General."""

    def __init__(self, parent, db):
        super().__init__(parent)
        self.db = db
        self._sucursales_map = {}

        self.title("Nuevo administrador - Alfa Gas")
        self.geometry("540x670")
        self.resizable(False, False)
        self.configure(fg_color="#F4F6F7")
        self.transient(parent.winfo_toplevel())
        self.bind("<Escape>", lambda _: self.destroy())

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=72)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            image=obtener_icono("plus", "#FFFFFF", 22),
            text="  Nuevo administrador",
            compound="left",
            font=("Arial", 22, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=24)

        card = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#D5DBDB")
        card.pack(fill="both", expand=True, padx=20, pady=16)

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
            text="Crear administrador",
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
            wraplength=450,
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
        self.entry_telefono = self._crear_input(body, "Teléfono", "Ej. 4491234567")
        self.entry_correo = self._crear_input(body, "Correo electrónico (opcional)", "Ej. carlos@alfagas.mx")

        ctk.CTkLabel(body, text="Sucursal asignada", font=("Arial", 16, "bold"), text_color="#1E293B").pack(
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

        self.entry_pass = self._crear_input(body, "Contraseña inicial (mínimo 5 caracteres)", "••••••••", oculto=True)

        self._cargar_sucursales()
        self.after(60, self._centrar)

    def _crear_input(self, parent, etiqueta, placeholder, oculto=False):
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
            placeholder_text=placeholder,
            show="•" if oculto else ""
        )
        entry.pack(fill="x", padx=18)
        return entry

    def _cargar_sucursales(self):
        sucursales = self.db.obtener_sucursales()
        self._sucursales_map = {"Todas las sucursales (Administrador General)": None}
        opciones = ["Todas las sucursales (Administrador General)"]
        for s in sucursales:
            etiq = f"{s['id_sucursal']} - {s['nombre_sucursal']}"
            self._sucursales_map[etiq] = s["id_sucursal"]
            opciones.append(etiq)
        self.combo_sucursal.configure(values=opciones)
        self.combo_sucursal.set(opciones[1] if len(opciones) > 1 else opciones[0])

    def _centrar(self):
        centrar_modal(self, 540, 690, self.entry_nombre)

    def guardar(self):
        suc_sel = self.combo_sucursal.get()
        try:
            nombre = validar_nombre_persona(self.entry_nombre.get(), campo="nombre completo")
            usuario = validar_nombre_usuario(self.entry_usuario.get())
            telefono = validar_telefono_10_digitos(self.entry_telefono.get(), campo="teléfono")
            correo = validar_correo(self.entry_correo.get(), obligatorio=False)
            contrasena = validar_contrasena(self.entry_pass.get(), campo="contraseña")
            if suc_sel not in self._sucursales_map:
                raise ValidacionError("Selecciona una sucursal válida de la lista.")
        except ValidacionError as e:
            self.lbl_error.configure(text=str(e))
            return

        self.lbl_error.configure(text="")

        ok, msg = self.db.crear_administrador(
            nombre, usuario, telefono, correo, contrasena, self._sucursales_map[suc_sel]
        )
        if ok:
            self.destroy()
            messagebox.showinfo("Administrador creado", msg)
        else:
            self.lbl_error.configure(text=msg)


class ModalConfigWhatsApp(ctk.CTkToplevel):
    """Ventana emergente para actualizar el Token de Meta, Phone Number ID y probar envío."""

    def __init__(self, parent, wa_service, on_guardado=None):
        super().__init__(parent)
        self.wa = wa_service
        self.on_guardado = on_guardado

        self.title("Configuración API WhatsApp - Alfa Gas")
        self.geometry("560x620")
        self.resizable(False, False)
        self.configure(fg_color="#F4F6F7")
        self.transient(parent.winfo_toplevel())
        self.bind("<Escape>", lambda _: self.destroy())

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=72)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            image=obtener_icono("phone", "#FFFFFF", 22),
            text="  Conexión WhatsApp Cloud API",
            compound="left",
            font=("Arial", 22, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=24)

        card = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#D5DBDB")
        card.pack(fill="both", expand=True, padx=20, pady=16)

        fila_botones = ctk.CTkFrame(card, fg_color="transparent")
        fila_botones.pack(fill="x", side="bottom", padx=24, pady=(6, 16))
        fila_botones.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            fila_botones,
            text=" Probar envío",
            image=obtener_icono("phone", "#214328", 18),
            compound="left",
            height=44,
            fg_color="#FFFFFF",
            text_color="#214328",
            border_width=2,
            border_color="#214328",
            hover_color="#E9ECEF",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self.probar_envio
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            fila_botones,
            text="Guardar cambios",
            height=44,
            fg_color="#214328",
            text_color="#FFFFFF",
            hover_color="#18321E",
            font=("Arial", 16, "bold"),
            corner_radius=10,
            command=self.guardar
        ).grid(row=0, column=1, padx=(6, 0), sticky="ew")

        body = ctk.CTkScrollableFrame(
            card,
            fg_color="transparent",
            scrollbar_button_color="#CBD5E1",
            scrollbar_button_hover_color="#94A3B8"
        )
        body.pack(fill="both", expand=True, padx=6, pady=(6, 0))

        cfg = self.wa.config
        self.entry_num_visible = self._crear_input(body, "Número de empresa / prueba", cfg.get("numero_visible", ""))
        self.entry_phone_id = self._crear_input(body, "Phone Number ID (Meta)", cfg.get("phone_number_id", ""))
        self.entry_token = self._crear_input(body, "Token de acceso (Meta)", cfg.get("access_token", ""))
        self.entry_api_version = self._crear_input(body, "Versión Graph API (ej. v25.0)", cfg.get("api_version", "v25.0"))
        self.entry_verify = self._crear_input(body, "Token de verificación Webhook", cfg.get("verify_token", "alfagas_verify_2026"))
        self.entry_plantilla = self._crear_input(
            body,
            "Nombre plantilla de recordatorio (Meta)",
            cfg.get("plantilla_recordatorio", "recordatorio_recarga_alfagas")
        )
        self.entry_idioma_tpl = self._crear_input(
            body,
            "Idioma de plantilla (ej. es_MX)",
            cfg.get("idioma_plantilla", "es_MX")
        )
        self.entry_prueba = self._crear_input(body, "Enviar mensaje de prueba a (10 dígitos)", cfg.get("telefono_prueba", ""))

        self.after(60, self._centrar)

    def _crear_input(self, parent, etiqueta, valor_inicial):
        ctk.CTkLabel(parent, text=etiqueta, font=("Arial", 15, "bold"), text_color="#1E293B").pack(
            anchor="w", padx=18, pady=(10, 4)
        )
        entry = ctk.CTkEntry(
            parent,
            height=42,
            font=("Arial", 15),
            corner_radius=10,
            border_width=2,
            border_color="#214328"
        )
        entry.pack(fill="x", padx=18)
        if valor_inicial:
            entry.insert(0, valor_inicial)
        return entry

    def _centrar(self):
        centrar_modal(self, 560, 620, self.entry_token)

    def _aplicar_en_memoria(self):
        nueva = dict(self.wa.config)
        nueva["numero_visible"] = self.entry_num_visible.get().strip()
        nueva["phone_number_id"] = self.entry_phone_id.get().strip()
        nueva["access_token"] = self.entry_token.get().strip()
        nueva["api_version"] = self.entry_api_version.get().strip() or "v25.0"
        nueva["verify_token"] = self.entry_verify.get().strip() or "alfagas_verify_2026"
        nueva["plantilla_recordatorio"] = self.entry_plantilla.get().strip() or "recordatorio_recarga_alfagas"
        nueva["idioma_plantilla"] = self.entry_idioma_tpl.get().strip() or "es_MX"
        nueva["telefono_prueba"] = self.entry_prueba.get().strip()
        self.wa.guardar_config(nueva)

    def _validar_campos(self, exigir_prueba=False):
        phone_id = validar_phone_number_id(self.entry_phone_id.get())
        token = self.entry_token.get().strip()
        if not token or any(c.isspace() for c in token):
            raise ValidacionError("El Token de acceso es obligatorio y no puede contener espacios.")
        api_version = validar_api_version(self.entry_api_version.get())
        destino_prueba = validar_telefono_10_digitos(
            self.entry_prueba.get(), campo="teléfono de prueba", obligatorio=exigir_prueba
        )
        return phone_id, token, api_version, destino_prueba

    def probar_envio(self):
        try:
            _, _, _, destino = self._validar_campos(exigir_prueba=True)
        except ValidacionError as e:
            messagebox.showwarning("Dato inválido", str(e))
            return
        self._aplicar_en_memoria()
        ok, msg, _ = self.wa.enviar_plantilla(destino, nombre_plantilla="hello_world", idioma="en_US")
        if ok:
            messagebox.showinfo(
                "WhatsApp enviado",
                f"Plantilla de prueba ('hello_world') enviada al {destino}.\n\n"
                "Tip: responde o escribe 'hola' al número +1 555 164 5165 para habilitar también mensajes de texto libre (ventana de 24 h)."
            )
        else:
            messagebox.showerror("Error de Meta", msg)

    def guardar(self):
        try:
            self._validar_campos(exigir_prueba=False)
        except ValidacionError as e:
            messagebox.showwarning("Dato inválido", str(e))
            return
        self._aplicar_en_memoria()
        if callable(self.on_guardado):
            self.on_guardado()
        self.destroy()
        messagebox.showinfo("Configuración guardada", "Los datos de conexión con WhatsApp fueron actualizados.")


class AjustesView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.wa = WhatsAppService()
        self._mostrar_token = False
        self._modal_pass = None
        self._modal_admin = None
        self._modal_wa = None

        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=88)
        header.pack(fill="x", side="top")

        self.icono_alfa = obtener_logo_alfa(209, 71)
        if self.icono_alfa is not None:
            ctk.CTkLabel(
                header,
                image=self.icono_alfa,
                text="   Configuración y ajustes",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=18)
        else:
            ctk.CTkLabel(
                header,
                image=obtener_icono("flame", "#F5B041", 28),
                text="  ALFA GAS      Configuración y ajustes",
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

        main_frame = ctk.CTkFrame(self, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=36, pady=(20, 18))

        for i in range(3):
            main_frame.grid_columnconfigure(i, weight=1, uniform="cards_ajustes")

        # Tarjeta 1: Conexión con WhatsApp
        card_wa = self._crear_tarjeta(main_frame, 0, "Conexión con WhatsApp", icono="phone")
        self.lbl_wa_info = ctk.CTkLabel(
            card_wa,
            text="",
            font=("Arial", 15),
            text_color="#1E293B",
            justify="center",
            wraplength=280
        )
        self.lbl_wa_info.pack(pady=(18, 8), padx=16)

        self.btn_ver_token = ctk.CTkButton(
            card_wa,
            text=" Mostrar token",
            image=obtener_icono("eye", "#1E293B", 16),
            compound="left",
            fg_color="#E9ECEF",
            text_color="#1E293B",
            hover_color="#D5DBDB",
            font=("Arial", 13, "bold"),
            height=32,
            width=155,
            corner_radius=8,
            command=self._alternar_token
        )
        self.btn_ver_token.pack(pady=(0, 8))

        ctk.CTkButton(
            card_wa,
            text=" Configurar API",
            image=obtener_icono("settings", "#214328", 18),
            compound="left",
            fg_color="#FFFFFF",
            text_color="#214328",
            border_width=2,
            border_color="#214328",
            hover_color="#E9ECEF",
            font=("Arial", 16, "bold"),
            height=42,
            corner_radius=10,
            command=self._abrir_config_wa
        ).pack(side="bottom", pady=16, padx=24, fill="x")

        ctk.CTkButton(
            card_wa,
            text=" Probar envío",
            image=obtener_icono("phone", "#FFFFFF", 18),
            compound="left",
            fg_color="#214328",
            text_color="#FFFFFF",
            hover_color="#18321E",
            font=("Arial", 16, "bold"),
            height=42,
            corner_radius=10,
            command=self._prueba_rapida_wa
        ).pack(side="bottom", pady=(0, 8), padx=24, fill="x")

        # Tarjeta 2: Seguridad de usuario
        card_seg = self._crear_tarjeta(main_frame, 1, "Seguridad de usuario", icono="lock")
        self.lbl_usuario_seg = ctk.CTkLabel(
            card_seg,
            text="Usuario: admin\n\nRol: Administrador",
            font=("Arial", 16),
            text_color="#1E293B",
            justify="center"
        )
        self.lbl_usuario_seg.pack(pady=(18, 8))

        self.btn_gestionar_admins = ctk.CTkButton(
            card_seg,
            text=" Gestionar administradores",
            image=obtener_icono("users", "#FFFFFF", 18),
            compound="left",
            fg_color="#214328",
            text_color="#FFFFFF",
            hover_color="#18321E",
            font=("Arial", 16, "bold"),
            height=42,
            corner_radius=10,
            command=lambda: self.controller.mostrar_pantalla("administradores")
        )

        self.btn_nuevo_admin = ctk.CTkButton(
            card_seg,
            text=" Nuevo administrador",
            image=obtener_icono("plus", "#FFFFFF", 18),
            compound="left",
            fg_color="#2E5E38",
            text_color="#FFFFFF",
            hover_color="#214328",
            font=("Arial", 16, "bold"),
            height=42,
            corner_radius=10,
            command=self._abrir_nuevo_admin
        )

        ctk.CTkButton(
            card_seg,
            text=" Cambiar contraseña",
            image=obtener_icono("lock", "#214328", 18),
            compound="left",
            fg_color="#FFFFFF",
            text_color="#214328",
            border_width=2,
            border_color="#214328",
            hover_color="#E9ECEF",
            font=("Arial", 16, "bold"),
            height=42,
            corner_radius=10,
            command=self._abrir_cambiar_pass
        ).pack(side="bottom", pady=16, padx=24, fill="x")

        # Tarjeta 3: Base de datos local
        card_bd = self._crear_tarjeta(main_frame, 2, "Base de datos local", icono="database")
        self.lbl_ultimo_respaldo = ctk.CTkLabel(
            card_bd,
            text="Último respaldo:\nSin respaldos aún",
            font=("Arial", 16),
            text_color="#1E293B",
            justify="center",
            wraplength=260
        )
        self.lbl_ultimo_respaldo.pack(pady=38)

        ctk.CTkButton(
            card_bd,
            text=" Guardar respaldo",
            image=obtener_icono("save", "#214328", 18),
            compound="left",
            fg_color="#FFFFFF",
            text_color="#214328",
            border_width=2,
            border_color="#214328",
            hover_color="#E9ECEF",
            font=("Arial", 16, "bold"),
            height=42,
            corner_radius=10,
            command=self.guardar_respaldo_manual
        ).pack(side="bottom", pady=16, padx=24, fill="x")

        # Tarjeta 4 (ancho completo): Apariencia y tamaño de fuente
        self._botones_fuente = {}
        self._crear_tarjeta_fuente(main_frame)

    def _cerrar_sesion(self):
        self.controller.admin_actual = None
        self.controller.id_sucursal_actual = None
        self.controller.mostrar_pantalla("login")

    def _crear_tarjeta(self, parent, columna, titulo, icono=None):
        card = ctk.CTkFrame(
            parent,
            fg_color="#FFFFFF",
            border_width=1.5,
            border_color="#CBD5E1",
            corner_radius=14,
            height=372
        )
        card.grid(row=0, column=columna, padx=16, pady=(10, 14), sticky="nsew")
        card.grid_propagate(False)

        card_header = ctk.CTkFrame(card, fg_color="#214328", corner_radius=0, height=52)
        card_header.pack(fill="x", side="top")
        card_header.pack_propagate(False)
        lbl_kwargs = {
            "text": f"  {titulo}" if icono else titulo,
            "font": ("Arial", 17, "bold"),
            "text_color": "#FFFFFF",
        }
        if icono:
            lbl_kwargs["image"] = obtener_icono(icono, "#FFFFFF", 19)
            lbl_kwargs["compound"] = "left"
        ctk.CTkLabel(card_header, **lbl_kwargs).pack(pady=12)
        return card

    def _crear_tarjeta_fuente(self, parent):
        card = ctk.CTkFrame(
            parent,
            fg_color="#FFFFFF",
            border_width=1.5,
            border_color="#CBD5E1",
            corner_radius=14,
            height=176
        )
        card.grid(row=1, column=0, columnspan=3, padx=16, pady=(2, 10), sticky="nsew")
        card.pack_propagate(False)

        card_header = ctk.CTkFrame(card, fg_color="#214328", corner_radius=0, height=48)
        card_header.pack(fill="x", side="top")
        card_header.pack_propagate(False)

        ctk.CTkLabel(
            card_header,
            image=obtener_icono("type", "#FFFFFF", 19),
            text="  Apariencia y tamaño de fuente",
            compound="left",
            font=("Arial", 17, "bold"),
            text_color="#FFFFFF"
        ).pack(side="left", padx=20, pady=10)

        ctk.CTkLabel(
            card_header,
            text="Se aplica a textos, íconos, modales y tablas sin alterar su estructura",
            font=("Arial", 13),
            text_color="#D5E8D4"
        ).pack(side="right", padx=20, pady=10)

        cuerpo = ctk.CTkFrame(card, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=22, pady=14)

        lado_izq = ctk.CTkFrame(cuerpo, fg_color="transparent")
        lado_izq.pack(side="left", fill="both", expand=True, padx=(0, 18))

        self.lbl_estado_fuente = ctk.CTkLabel(
            lado_izq,
            text="Tamaño actual: Normal (Estándar)",
            font=("Arial", 15, "bold"),
            text_color="#1E293B"
        )
        self.lbl_estado_fuente.pack(anchor="w", pady=(0, 10))

        fila_btns = ctk.CTkFrame(lado_izq, fg_color="transparent")
        fila_btns.pack(fill="x")

        for clave in ("pequena", "normal", "mediana", "grande"):
            info = OPCIONES_FUENTE[clave]
            btn = ctk.CTkButton(
                fila_btns,
                text=info["etiqueta"],
                width=126,
                height=42,
                corner_radius=10,
                border_width=2,
                font=("Arial", 15, "bold"),
                command=lambda c=clave: self._seleccionar_fuente(c)
            )
            btn._ignorar_escala_fuente = True
            btn.pack(side="left", padx=(0, 10))
            self._botones_fuente[clave] = btn

        btn_reset = ctk.CTkButton(
            fila_btns,
            text=" Restablecer",
            image=obtener_icono("refresh", "#1E293B", 16),
            compound="left",
            width=138,
            height=42,
            corner_radius=10,
            fg_color="#EEF4F0",
            hover_color="#DCE7DF",
            text_color="#1E293B",
            border_width=1.5,
            border_color="#B8CEBE",
            font=("Arial", 14, "bold"),
            command=lambda: self._seleccionar_fuente("normal")
        )
        btn_reset._ignorar_escala_fuente = True
        btn_reset.pack(side="left", padx=(6, 0))

        # Caja de vista previa fija (no altera la estructura al cambiar la fuente)
        preview = ctk.CTkFrame(
            cuerpo,
            fg_color="#F8FAFC",
            border_width=1.5,
            border_color="#CBD5E1",
            corner_radius=10,
            width=360,
            height=96
        )
        preview.pack(side="right", fill="y")
        preview.pack_propagate(False)

        ctk.CTkLabel(
            preview,
            text="Vista previa de lectura",
            font=("Arial", 15, "bold"),
            text_color="#214328"
        ).pack(anchor="w", padx=14, pady=(10, 2))

        ctk.CTkLabel(
            preview,
            text="Cliente: Juan Pérez  |  Pedido #AG-1042",
            font=("Arial", 13),
            text_color="#334155"
        ).pack(anchor="w", padx=14, pady=(0, 2))

        ctk.CTkLabel(
            preview,
            text="Tabla: 45.0 L  •  ENTREGADO  •  $895.50",
            font=("Arial", 13, "bold"),
            text_color="#1E293B"
        ).pack(anchor="w", padx=14, pady=(0, 8))

        self._refrescar_selector_fuente()

    def _seleccionar_fuente(self, clave):
        self.controller.cambiar_tamano_fuente(clave)
        self._refrescar_selector_fuente()

    def _refrescar_selector_fuente(self):
        actual = obtener_clave_fuente()
        info = OPCIONES_FUENTE[actual]
        self.lbl_estado_fuente.configure(text=f"Tamaño actual: {info['etiqueta']} — {info['descripcion']}")
        for clave, btn in self._botones_fuente.items():
            if clave == actual:
                btn.configure(
                    fg_color="#214328",
                    text_color="#FFFFFF",
                    border_color="#214328",
                    hover_color="#18321E"
                )
            else:
                btn.configure(
                    fg_color="#FFFFFF",
                    text_color="#214328",
                    border_color="#214328",
                    hover_color="#EEF4F0"
                )

    def _alternar_token(self):
        self._mostrar_token = not self._mostrar_token
        if self._mostrar_token:
            self.btn_ver_token.configure(text=" Ocultar token", image=obtener_icono("eye_off", "#1E293B", 16))
        else:
            self.btn_ver_token.configure(text=" Mostrar token", image=obtener_icono("eye", "#1E293B", 16))
        self._refrescar_tarjeta_wa()

    def _refrescar_tarjeta_wa(self):
        self.wa.recargar_config()
        cfg = self.wa.config
        token = cfg.get("access_token", "")
        token_txt = f"{token[:18]}...{token[-6:]}" if (self._mostrar_token and len(token) > 24) else "[****************]"
        self.lbl_wa_info.configure(
            text=(
                f"Número: {cfg.get('numero_visible', '+1 555 164 5165')}\n"
                f"ID Teléfono: {cfg.get('phone_number_id', '')}\n"
                f"Plantilla: {cfg.get('plantilla_recordatorio', 'recordatorio_recarga_alfagas')} ({cfg.get('idioma_plantilla', 'es_MX')})\n"
                f"Token API:\n{token_txt}"
            )
        )

    def _prueba_rapida_wa(self):
        self.wa.recargar_config()
        destino = self.wa.config.get("telefono_prueba", "").strip()
        if not destino:
            messagebox.showwarning(
                "Falta número de prueba",
                "Configura primero el número de prueba en 'Configurar WhatsApp'."
            )
            self._abrir_config_wa()
            return
        ok, msg, _ = self.wa.enviar_plantilla(destino, nombre_plantilla="hello_world", idioma="en_US")
        if ok:
            messagebox.showinfo(
                "WhatsApp enviado",
                f"Plantilla de prueba ('hello_world') enviada al {destino}."
            )
        else:
            messagebox.showerror("Error al enviar", msg)

    def _abrir_config_wa(self):
        if self._modal_wa is not None and self._modal_wa.winfo_exists():
            self._modal_wa.focus()
            return
        self._modal_wa = ModalConfigWhatsApp(self, self.wa, on_guardado=self._refrescar_tarjeta_wa)

    def _actualizar_datos_pantalla(self):
        self._refrescar_tarjeta_wa()

        identificador = self.controller.admin_actual or "admin"
        info = self.controller.db.obtener_info_admin(identificador)
        usuario_mostrar = info["nombre_usuario_adm"] if info else identificador
        es_general = self.controller.db.es_admin_general(identificador)
        rol_txt = "Administrador General" if es_general else "Administrador de Sucursal"

        self.lbl_usuario_seg.configure(text=f"Usuario: {usuario_mostrar}\n\nRol: {rol_txt}")

        self.btn_nuevo_admin.pack_forget()
        self.btn_gestionar_admins.pack_forget()
        if es_general:
            self.btn_nuevo_admin.pack(side="bottom", pady=(0, 10), padx=24, fill="x")
            self.btn_gestionar_admins.pack(side="bottom", pady=(0, 10), padx=24, fill="x")

        fecha_respaldo = self.controller.db.obtener_fecha_ultimo_respaldo()
        self.lbl_ultimo_respaldo.configure(
            text=f"Último respaldo:\n{fecha_respaldo}" if fecha_respaldo else "Último respaldo:\nSin respaldos aún"
        )

    def _abrir_cambiar_pass(self):
        if self._modal_pass is not None and self._modal_pass.winfo_exists():
            self._modal_pass.focus()
            return
        identificador = self.controller.admin_actual or "admin"
        self._modal_pass = ModalCambiarContrasena(self, self.controller.db, identificador, identificador)

    def _abrir_nuevo_admin(self):
        if self._modal_admin is not None and self._modal_admin.winfo_exists():
            self._modal_admin.focus()
            return
        self._modal_admin = ModalAgregarAdministrador(self, self.controller.db)

    def guardar_respaldo_manual(self):
        nombre_sugerido = f"respaldo_alfagas_{datetime.now().strftime('%Y%m%d_%H%M')}.sql"
        ruta = filedialog.asksaveasfilename(
            title="Guardar respaldo de Base de Datos",
            initialdir=self.controller.db.carpeta_respaldos,
            initialfile=nombre_sugerido,
            defaultextension=".sql",
            filetypes=[("Archivo SQL", "*.sql")]
        )
        if not ruta:
            return

        exito, resultado = self.controller.db.generar_respaldo(ruta)
        if exito:
            self._actualizar_datos_pantalla()
            messagebox.showinfo("Respaldo exitoso", f"Copia de seguridad guardada en:\n{resultado}")
        else:
            messagebox.showerror("Error al respaldar", resultado)

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"  {self.controller.admin_actual}")
        self._actualizar_datos_pantalla()
        self._refrescar_selector_fuente()