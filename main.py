import importlib
import customtkinter as ctk
from tkinter import ttk
from core.database import BaseDatosLocal
from ui.widgets import ComboBuscable
from ui.config_ui import (
    aplicar_fuente_en_arbol,
    aplicar_fuente_global,
    cargar_config_ui,
    obtener_delta_fuente,
)
from services.webhook_whatsapp import (
    iniciar_webhook_en_segundo_plano,
    registrar_callback_evento,
)

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("green")

# Registro de vistas con carga diferida (lazy loading) para arranque instantáneo
_REGISTRO_VISTAS = {
    "login": ("views.login_view", "LoginView"),
    "menu": ("views.menu_view", "MenuView"),
    "clientes": ("views.clientes_view", "ClientesView"),
    "alertas": ("views.alertas_view", "AlertasView"),
    "pedidos": ("views.pedidos_view", "PedidosView"),
    "historial": ("views.historial_view", "HistorialView"),
    "reportes": ("views.reportes_view", "ReportesView"),
    "productos": ("views.productos_view", "ProductosView"),
    "ajustes": ("views.ajustes_view", "AjustesView"),
    "administradores": ("views.administradores_view", "AdministradoresView"),
}


class AlfaGasApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Alfa Gas - Sistema Administrativo")
        self.geometry("1280x820")
        self.minsize(1100, 720)
        self.configure(fg_color="#E9ECEF")
        self.after(0, lambda: self.state("zoomed"))

        # Variables de sesión y BD
        self.db = BaseDatosLocal()
        self.admin_actual = None
        self.id_sucursal_actual = None

        # Carga preferencia guardada de tamaño de fuente antes de construir las vistas
        cargar_config_ui()

        # Arranca el receptor del bot de WhatsApp en segundo plano (puerto 5000)
        registrar_callback_evento(self._al_recibir_evento_whatsapp)
        iniciar_webhook_en_segundo_plano(puerto=5000)

        self.configurar_estilo_tablas()

        self.contenedor = ctk.CTkFrame(self, fg_color="transparent")
        self.contenedor.pack(fill="both", expand=True)
        self.contenedor.grid_rowconfigure(0, weight=1)
        self.contenedor.grid_columnconfigure(0, weight=1)

        self.vistas = {}
        self._vista_actual = None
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

        # Aplica negrita automáticamente al renglón seleccionado en todas las tablas (O(1))
        self.bind_class("Treeview", "<<TreeviewSelect>>", self._al_seleccionar_fila_tabla, add="+")

    def _al_seleccionar_fila_tabla(self, event):
        tree = event.widget
        if not isinstance(tree, ttk.Treeview):
            return

        tam_tabla = max(10, 13 + obtener_delta_fuente())
        if getattr(tree, "_tam_tag_sel", None) != tam_tabla:
            tree.tag_configure("fila_seleccionada", font=("Arial", tam_tabla, "bold"))
            tree._tam_tag_sel = tam_tabla

        seleccionados = set(tree.selection())
        previos = getattr(tree, "_seleccion_previa", set())

        for item in previos - seleccionados:
            if tree.exists(item):
                tags = [t for t in tree.item(item, "tags") if t != "fila_seleccionada"]
                tree.item(item, tags=tags)

        for item in seleccionados - previos:
            if tree.exists(item):
                tags = list(tree.item(item, "tags"))
                if "fila_seleccionada" not in tags:
                    tags.append("fila_seleccionada")
                    tree.item(item, tags=tags)

        tree._seleccion_previa = seleccionados

    def _obtener_o_crear_vista(self, nombre_pantalla):
        vista = self.vistas.get(nombre_pantalla)
        if vista is not None:
            return vista

        spec = _REGISTRO_VISTAS.get(nombre_pantalla)
        if not spec:
            return None

        modulo_nombre, clase_nombre = spec
        modulo = importlib.import_module(modulo_nombre)
        clase_vista = getattr(modulo, clase_nombre)

        vista = clase_vista(parent=self.contenedor, controller=self)
        self.vistas[nombre_pantalla] = vista
        vista.grid(row=0, column=0, sticky="nsew")
        vista.grid_remove()

        if obtener_delta_fuente() != 0:
            aplicar_fuente_en_arbol(vista)
        return vista

    def mostrar_pantalla(self, nombre_pantalla):
        ComboBuscable.cerrar_todos()
        vista = self._obtener_o_crear_vista(nombre_pantalla)
        if vista is None:
            return

        if self._vista_actual is not None and self._vista_actual is not vista:
            self._vista_actual.grid_remove()

        self._vista_actual = vista
        vista.grid(row=0, column=0, sticky="nsew")
        vista.tkraise()

    def _al_recibir_evento_whatsapp(self, tipo_evento, _payload):
        """Programa el refresco seguro de las vistas cargadas en el hilo principal de Tkinter."""
        try:
            self.after(0, lambda t=tipo_evento: self._refrescar_vistas_por_evento(t))
        except Exception:
            pass

    def _refrescar_vistas_por_evento(self, tipo_evento):
        mapa = {
            "pedido_creado": ("pedidos", "alertas", "clientes"),
            "notificacion_actualizada": ("alertas",),
            "prediccion_actualizada": ("alertas", "clientes"),
            "cliente_actualizado": ("clientes",),
        }
        for clave in mapa.get(tipo_evento, ()):
            vista = self.vistas.get(clave)
            if vista is not None and vista is self._vista_actual and hasattr(vista, "cargar_datos"):
                try:
                    vista.cargar_datos()
                except Exception as e:
                    print(f"[UI] Error refrescando vista '{clave}': {e}")


if __name__ == "__main__":
    app = AlfaGasApp()
    app.mainloop()