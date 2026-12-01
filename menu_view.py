import os
import customtkinter as ctk
from PIL import Image


class MenuView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller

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
                text="🔥 ALFA GAS      Menú de Administrador",
                font=("Arial", 28, "bold"),
                text_color="#FFFFFF"
            ).pack(side="left", padx=35, pady=22)

        # Controles a la derecha de la barra: 👤 Admin | ⚙️ Ajustes | Salir 🚪
        ctk.CTkButton(
            header,
            text="Salir",
            fg_color="#FFFFFF",
            text_color="#C0392B",
            border_width=2,
            border_color="#C0392B",
            hover_color="#FADBD8",
            font=("Arial", 18, "bold"),
            width=135,
            height=48,
            corner_radius=22,
            command=self.cerrar_sesion
        ).pack(side="right", padx=(8, 35))

        ctk.CTkButton(
            header,
            text="⚙️ Ajustes",
            fg_color="#F8F9FA",
            text_color="#214328",
            hover_color="#E2E6EA",
            font=("Arial", 18, "bold"),
            width=150,
            height=48,
            corner_radius=22,
            command=lambda: self.controller.mostrar_pantalla("ajustes")
        ).pack(side="right", padx=8)

        self.lbl_admin = ctk.CTkLabel(
            header,
            text="",
            font=("Arial", 22, "bold"),
            text_color="#FFFFFF"
        )
        self.lbl_admin.pack(side="right", padx=(12, 16))

        # Contenedor principal responsivo
        card = ctk.CTkFrame(self, fg_color="#F8F9FA", corner_radius=24)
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
            ("👥\nClientes", "clientes", 0, 0),
            ("📦\nPedidos", "pedidos", 0, 1),
            ("📊\nReportes\npor zona", "reportes", 0, 2),
            ("🚨\nAlertas de\npredicción", "alertas", 1, 0),
            ("🧾\nHistorial\nde ventas", "historial", 1, 1),
            ("🛢️🔥\nProductos", "productos", 1, 2)
        ]

        for texto, destino, fila, col in botones:
            btn = ctk.CTkButton(
                grid_frame,
                text=texto,
                fg_color="#FFFFFF",
                text_color="#214328",
                border_width=2.5,
                border_color="#214328",
                hover_color="#E9ECEF",
                font=("Arial", 30, "bold"),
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
            self.lbl_admin.configure(text=f"👤 {self.controller.admin_actual}")