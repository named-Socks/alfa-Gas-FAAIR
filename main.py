import importlib
import os
import sys

# En ejecutables Windows sin consola (--windowed), stdout/stderr son None y Flask/print fallarían
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import customtkinter as ctk
from tkinter import ttk
from core.database import BaseDatosLocal
from core.paths import ICON_PATH
from ui.widgets import ComboBuscable
from ui.config_ui import (
    aplicar_fuente_en_arbol,
    aplicar_fuente_global,
    cargar_config_ui,
    obtener_clave_fuente,
    obtener_delta_fuente,
    pausar_redibujo,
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
        try:
            self.attributes("-alpha", 0.0)
        except Exception:
            pass

        self.title("Alfa Gas - Sistema Administrativo")
        if os.path.exists(ICON_PATH):
            try:
                self.iconbitmap(ICON_PATH)
            except Exception:
                pass
        self.geometry("1280x820")
        self.minsize(1100, 720)
        self.configure(fg_color="#E9ECEF")
        self._ultima_geom = None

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

        self.contenedor = ctk.CTkFrame(self, fg_color="#E9ECEF", corner_radius=0)
        self.contenedor.pack(fill="both", expand=True)
        self.contenedor.grid_rowconfigure(0, weight=1)
        self.contenedor.grid_columnconfigure(0, weight=1)

        self.vistas = {}
        self._vista_actual = None
        self.mostrar_pantalla("login")

        self.bind("<Configure>", self._al_redimensionar_ventana)
        self.update_idletasks()
        try:
            self.state("zoomed")
        except Exception:
            pass
        self.after(20, self._mostrar_ventana_inicial)

    def _mostrar_ventana_inicial(self):
        try:
            if self.state() != "zoomed":
                self.state("zoomed")
            self.attributes("-alpha", 1.0)
        except Exception:
            pass

    def _al_redimensionar_ventana(self, event):
        if event.widget is not self:
            return
        geom = (event.x, event.y, event.width, event.height)
        if self._ultima_geom is not None and geom != self._ultima_geom:
            ComboBuscable.cerrar_todos()
        self._ultima_geom = geom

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
        try:
            if vista.cget("fg_color") == "transparent":
                vista.configure(fg_color="#E9ECEF")
        except Exception:
            pass
        self.vistas[nombre_pantalla] = vista

        if obtener_delta_fuente() != 0:
            aplicar_fuente_en_arbol(vista)
        vista._clave_fuente_aplicada = obtener_clave_fuente()
        return vista

    def mostrar_pantalla(self, nombre_pantalla):
        ComboBuscable.cerrar_todos()
        vista = self._obtener_o_crear_vista(nombre_pantalla)
        if vista is None:
            return

        clave_actual = obtener_clave_fuente()
        if getattr(vista, "_clave_fuente_aplicada", None) != clave_actual:
            aplicar_fuente_en_arbol(vista)
            vista._clave_fuente_aplicada = clave_actual

        vista_anterior = self._vista_actual
        if vista_anterior is vista:
            vista.tkraise()
            return

        with pausar_redibujo(self):
            self._vista_actual = vista
            vista.grid(row=0, column=0, sticky="nsew")
            vista.tkraise()
            if vista_anterior is not None:
                vista_anterior.grid_remove()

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