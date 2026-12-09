import os
import customtkinter as ctk
from PIL import Image
from iconos import obtener_icono, obtener_icono_menu


class MenuView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self._iconos = {
            clave: obtener_icono_menu(clave, tamano=84)
            for clave in ("clientes", "pedidos", "reportes", "alertas", "historial", "productos")
        }

        # Navbar superior
        header = ctk.CTkFrame(self, fg_color="#214328", corner_radius=0, height=88)
        header.pack(fill="x", side="top")

        ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "alfaGasIcono.png")
        if os.path.exists(ruta_icono):
            img_icono = Image.open(ruta_icono)
            self.icono_alfa = ctk.CTkImage(light_image=img_icono, dark_image=img_icono, size=(209, 71))
            ctk.CTkLabel(
                header,
                image=self.icono_alfa,
                text="   Menú de Administrador",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=18)
        else:
            ctk.CTkLabel(
                header,
                image=obtener_icono("flame", "#F5B041", 28),
                text="  ALFA GAS      Menú de Administrador",
                compound="left",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=22)

        # Controles a la derecha de la barra: Admin | Ajustes | Salir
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
            command=self.cerrar_sesion
        ).pack(side="right", padx=(5, 32))

        ctk.CTkButton(
            header,
            text=" Ajustes",
            image=obtener_icono("settings", "#214328", 20),
            compound="left",
            fg_color="#F8F9FA",
            text_color="#214328",
            hover_color="#E2E6EA",
            font=("Arial", 18, "bold"),
            width=148,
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

        # Contenedor principal responsivo
        card = ctk.CTkFrame(
            self,
            fg_color="#F8F9FA",
            corner_radius=24,
            border_width=1.5,
            border_color="#214328"
        )
        card.pack(fill="both", expand=True, padx=60, pady=40)

        ctk.CTkLabel(
            card,
            text="Selecciona un módulo para administrar",
            font=("Arial", 24, "bold"),
            text_color="#566573"
        ).pack(pady=(26, 8))

        grid_frame = ctk.CTkFrame(card, fg_color="transparent")
        grid_frame.pack(fill="both", expand=True, padx=45, pady=(10, 32))

        grid_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="menu_cols")
        grid_frame.grid_rowconfigure((0, 1), weight=1, uniform="menu_rows")

        botones = [
            ("Clientes", "clientes", 0, 0),
            ("Pedidos", "pedidos", 0, 1),
            ("Reportes\npor zona", "reportes", 0, 2),
            ("Alertas de\npredicción", "alertas", 1, 0),
            ("Historial\nde ventas", "historial", 1, 1),
            ("Productos", "productos", 1, 2)
        ]

        for texto, destino, fila, col in botones:
            btn = ctk.CTkButton(
                grid_frame,
                image=self._iconos[destino],
                text=texto,
                compound="top",
                fg_color="#FFFFFF",
                text_color="#214328",
                border_width=2.5,
                border_color="#214328",
                hover_color="#E9ECEF",
                font=("Arial", 27, "bold"),
                corner_radius=25,
                command=lambda d=destino: self.controller.mostrar_pantalla(d)
            )
            btn.grid(row=fila, column=col, padx=16, pady=16, sticky="nsew")

    def cerrar_sesion(self):
        """Limpia las variables de sesión y regresa al login."""
        self.controller.admin_actual = None
        self.controller.id_sucursal_actual = None
        self.controller.mostrar_pantalla("login")

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        if self.controller.admin_actual:
            self.lbl_admin.configure(text=f"  {self.controller.admin_actual}")