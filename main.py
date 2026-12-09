import customtkinter as ctk
from tkinter import ttk
from database import BaseDatosLocal, ComboBuscable
from login_view import LoginView
from menu_view import MenuView
from clientes_view import ClientesView
from alertas_view import AlertasView
from pedidos_view import PedidosView
from historial_view import HistorialView
from reportes_view import ReportesView
from productos_view import ProductosView
from ajustes_view import AjustesView
from administradores_view import AdministradoresView
from webhook_whatsapp import iniciar_webhook_en_segundo_plano
from config_ui import (
    aplicar_fuente_global,
    cargar_config_ui,
    obtener_delta_fuente,
)

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("green")


class AlfaGasApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Alfa Gas - Sistema Administrativo")
        self.geometry("1280x820")
        self.minsize(1100, 720)
        self.configure(fg_color="#E9ECEF")

        # Variables de sesión y BD
        self.db = BaseDatosLocal()
        self.admin_actual = None
        self.id_sucursal_actual = None

        # Carga preferencia guardada de tamaño de fuente antes de construir las vistas
        cargar_config_ui()

        # Arranca el receptor del bot de WhatsApp en segundo plano (puerto 5000)
        iniciar_webhook_en_segundo_plano(puerto=5000)

        self.configurar_estilo_tablas()

        self.contenedor = ctk.CTkFrame(self, fg_color="transparent")
        self.contenedor.pack(fill="both", expand=True)

        self.vistas = {}
        self.registrar_vistas()
        aplicar_fuente_global(self)
        self.mostrar_pantalla("login")

    def cambiar_tamano_fuente(self, clave):
        """Aplica y guarda el tamaño de fuente sin alterar la estructura ni las tablas."""
        aplicar_fuente_global(self, clave)

    def configurar_estilo_tablas(self):
        style = ttk.Style()
        style.theme_use("clam")
        tam_tabla = max(10, 13 + obtener_delta_fuente())
        style.configure(
            "Treeview",
            font=("Arial", tam_tabla),
            rowheight=44,
            background="#FFFFFF",
            foreground="#1C2833",
            fieldbackground="#FFFFFF",
            borderwidth=0
        )
        style.configure(
            "Treeview.Heading",
            font=("Arial", tam_tabla, "bold"),
            background="#214328",
            foreground="#FFFFFF",
            padding=(10, 12),
            borderwidth=1,
            relief="solid"
        )
        style.map(
            "Treeview",
            background=[("selected", "#C8E6C9")],
            foreground=[("selected", "#111827")]
        )
        style.map("Treeview.Heading", background=[("active", "#18321E")])

        # Aplica negrita automáticamente al renglón seleccionado en todas las tablas
        self.bind_class("Treeview", "<<TreeviewSelect>>", self._al_seleccionar_fila_tabla, add="+")

    def _al_seleccionar_fila_tabla(self, event):
        tree = event.widget
        if not isinstance(tree, ttk.Treeview):
            return

        tam_tabla = max(10, 13 + obtener_delta_fuente())
        tree.tag_configure("fila_seleccionada", font=("Arial", tam_tabla, "bold"))
        seleccionados = set(tree.selection())

        def actualizar_nodos(padre=""):
            for item in tree.get_children(padre):
                tags = list(tree.item(item, "tags"))
                tiene_tag = "fila_seleccionada" in tags
                if item in seleccionados and not tiene_tag:
                    tags.append("fila_seleccionada")
                    tree.item(item, tags=tags)
                elif item not in seleccionados and tiene_tag:
                    tags.remove("fila_seleccionada")
                    tree.item(item, tags=tags)
                actualizar_nodos(item)

        actualizar_nodos()

    def registrar_vistas(self):
        clases_vistas = {
            "login": LoginView,
            "menu": MenuView,
            "clientes": ClientesView,
            "alertas": AlertasView,
            "pedidos": PedidosView,
            "historial": HistorialView,
            "reportes": ReportesView,
            "productos": ProductosView,
            "ajustes": AjustesView,
            "administradores": AdministradoresView
        }
        for nombre, ClaseVista in clases_vistas.items():
            vista = ClaseVista(parent=self.contenedor, controller=self)
            self.vistas[nombre] = vista
            vista.grid(row=0, column=0, sticky="nsew")
            vista.grid_remove()

        self.contenedor.grid_rowconfigure(0, weight=1)
        self.contenedor.grid_columnconfigure(0, weight=1)

    def mostrar_pantalla(self, nombre_pantalla):
        ComboBuscable.cerrar_todos()
        vista = self.vistas.get(nombre_pantalla)
        if vista:
            for nombre, otra in self.vistas.items():
                if nombre != nombre_pantalla:
                    otra.grid_remove()
            vista.grid(row=0, column=0, sticky="nsew")
            vista.tkraise()


if __name__ == "__main__":
    app = AlfaGasApp()
    app.mainloop()