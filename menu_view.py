import os
import customtkinter as ctk
from PIL import Image, ImageDraw


def _crear_iconos_menu():
    """Genera íconos nítidos a color (86x86 px) para las tarjetas del menú."""
    iconos = {}
    tam_base = 256
    tam_final = (86, 86)

    def finalizar(img):
        return ctk.CTkImage(light_image=img, dark_image=img, size=tam_final)

    # 1. Clientes (dos siluetas en azul institucional)
    img = Image.new("RGBA", (tam_base, tam_base), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([128, 52, 192, 116], fill="#5DADE2")
    d.pieslice([104, 122, 224, 224], start=180, end=360, fill="#5DADE2")
    d.ellipse([54, 44, 126, 116], fill="#1F618D")
    d.pieslice([26, 122, 158, 232], start=180, end=360, fill="#1F618D")
    iconos["clientes"] = finalizar(img)

    # 2. Pedidos (caja de entrega en tonos ámbar/naranja)
    img = Image.new("RGBA", (tam_base, tam_base), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(128, 30), (222, 74), (128, 118), (34, 74)], fill="#F5B041")
    d.polygon([(34, 74), (128, 118), (128, 224), (34, 178)], fill="#E67E22")
    d.polygon([(222, 74), (128, 118), (128, 224), (222, 178)], fill="#CA6F1E")
    d.polygon([(80, 52), (176, 96), (156, 106), (60, 62)], fill="#FDEBD0")
    d.line([(128, 118), (128, 224)], fill="#A04000", width=5)
    iconos["pedidos"] = finalizar(img)

    # 3. Reportes por zona (gráfica de barras ascendente)
    img = Image.new("RGBA", (tam_base, tam_base), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([46, 134, 86, 208], radius=10, fill="#2980B9")
    d.rounded_rectangle([106, 94, 146, 208], radius=10, fill="#E67E22")
    d.rounded_rectangle([166, 48, 206, 208], radius=10, fill="#214328")
    d.line([(32, 212), (224, 212)], fill="#34495E", width=10)
    d.line([(34, 40), (34, 214)], fill="#34495E", width=10)
    iconos["reportes"] = finalizar(img)

    # 4. Alertas de predicción (triángulo de alerta rojo intenso)
    img = Image.new("RGBA", (tam_base, tam_base), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(128, 30), (228, 212), (28, 212)], fill="#C0392B")
    d.polygon([(128, 52), (210, 200), (46, 200)], fill="#E74C3C")
    d.rounded_rectangle([117, 94, 139, 156], radius=8, fill="#FFFFFF")
    d.ellipse([116, 168, 140, 192], fill="#FFFFFF")
    iconos["alertas"] = finalizar(img)

    # 5. Historial de ventas (comprobante con palomita verde)
    img = Image.new("RGBA", (tam_base, tam_base), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([46, 28, 186, 224], radius=18, fill="#ECF0F1", outline="#5D6D7E", width=7)
    d.rounded_rectangle([72, 62, 158, 76], radius=6, fill="#5D6D7E")
    d.rounded_rectangle([72, 98, 158, 112], radius=6, fill="#85929E")
    d.rounded_rectangle([72, 134, 128, 148], radius=6, fill="#85929E")
    d.ellipse([136, 138, 222, 224], fill="#27AE60", outline="#FFFFFF", width=6)
    d.line([(158, 182), (174, 198), (202, 164)], fill="#FFFFFF", width=11)
    iconos["historial"] = finalizar(img)

    # 6. Productos (tanque estacionario/cilindro verde + flama)
    img = Image.new("RGBA", (tam_base, tam_base), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([68, 32, 128, 56], radius=8, fill="#18321E")
    d.rectangle([90, 52, 106, 70], fill="#566573")
    d.rounded_rectangle([46, 66, 150, 214], radius=34, fill="#214328")
    d.rounded_rectangle([46, 116, 150, 142], radius=4, fill="#2E7D32")
    d.rounded_rectangle([58, 206, 138, 224], radius=8, fill="#18321E")
    # Flama de gas a la derecha
    d.polygon([(184, 88), (222, 154), (208, 208), (160, 208), (146, 154)], fill="#E67E22")
    d.polygon([(184, 126), (204, 166), (196, 202), (172, 202), (164, 166)], fill="#F4D03F")
    iconos["productos"] = finalizar(img)

    return iconos


class MenuView(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self._iconos = _crear_iconos_menu()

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
            command=self.cerrar_sesion
        ).pack(side="right", padx=(5, 32))

        ctk.CTkButton(
            header,
            text="⚙️ Ajustes",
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
            self.lbl_admin.configure(text=f"👤 {self.controller.admin_actual}")