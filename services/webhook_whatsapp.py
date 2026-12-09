"""Servidor Webhook Flask y Bot interactivo de pedidos WhatsApp para Alfa Gas."""

import re
import time
import threading
import traceback
from flask import Flask, request, jsonify
from core.database import BaseDatosLocal, armar_direccion
from core.excepciones import ValidacionError
from core.validaciones import (
    MAX_MONTO_PEDIDO,
    validar_calle,
    validar_cantidad_pedido,
    validar_nombre_persona,
    validar_numero_exterior,
    validar_referencias,
)
from services.whatsapp_service import WhatsAppService
from services.prediccion_service import ServicioPrediccionNaiveBayes


# Registro global de listeners para refrescar la app de escritorio en tiempo real
_CALLBACKS_EVENTOS = []
_CALLBACKS_LOCK = threading.Lock()


def registrar_callback_evento(callback):
    """Registra una función callback(tipo_evento, payload) invocada al recibir pedidos/respuestas."""
    with _CALLBACKS_LOCK:
        if callback not in _CALLBACKS_EVENTOS:
            _CALLBACKS_EVENTOS.append(callback)


def _notificar_evento(tipo_evento, payload=None):
    with _CALLBACKS_LOCK:
        callbacks = list(_CALLBACKS_EVENTOS)
    for cb in callbacks:
        try:
            cb(tipo_evento, payload or {})
        except Exception as e:
            print(f"[Webhook] Error ejecutando callback de UI ({tipo_evento}): {e}")


class BotWhatsAppAlfaGas:
    """Máquina de estados interactiva conectada a faair_alfa_gas y Naive Bayes."""

    TTL_SESION_SEGUNDOS = 1800  # 30 minutos de inactividad

    def __init__(self):
        self.db = BaseDatosLocal()
        self.wa = WhatsAppService()
        self.prediccion = ServicioPrediccionNaiveBayes(self.db)
        self.sesiones = {}
        self._lock_sesiones = threading.Lock()

    # ------------------------------------------------------------------
    # Utilidades de sesión y consultas BD
    # ------------------------------------------------------------------
    def _obtener_sesion(self, tel_10):
        with self._lock_sesiones:
            sesion = self.sesiones.get(tel_10)
            if not sesion:
                return None
            if time.time() - sesion.get("_ts", 0) > self.TTL_SESION_SEGUNDOS:
                self.sesiones.pop(tel_10, None)
                return None
            sesion["_ts"] = time.time()
            return sesion

    def _guardar_sesion(self, tel_10, sesion):
        sesion["_ts"] = time.time()
        with self._lock_sesiones:
            self.sesiones[tel_10] = sesion

    def _limpiar_sesion(self, tel_10):
        with self._lock_sesiones:
            self.sesiones.pop(tel_10, None)

    def _obtener_cliente(self, tel_10):
        filas = self.db.consultar(
            """
            SELECT c.id_cliente, c.id_sucursal, c.nombre_cliente,
                   c.telefono_whatsapp_cliente, c.estado_cliente,
                   d.id_direccion, d.calle, d.num_exterior, d.num_interior,
                   d.referencias, col.nombre_colonia, col.codigo_postal,
                   m.nombre_municipio, ef.nombre_entidad_fede
            FROM cliente c
            LEFT JOIN direccion d
                ON d.id_cliente = c.id_cliente AND d.direccion_recurrente_cliente = 1
            LEFT JOIN colonia col ON col.id_colonia = d.id_colonia
            LEFT JOIN municipio m ON m.id_municipio = col.id_municipio
            LEFT JOIN entidad_federativa ef ON ef.id_entidad_fede = m.id_entidad_fede
            WHERE c.telefono_whatsapp_cliente = %s
            LIMIT 1
            """,
            (tel_10,)
        )
        return filas[0] if filas else None

    def _obtener_direcciones_cliente(self, id_cliente):
        return self.db.consultar(
            """
            SELECT d.id_direccion, d.direccion_recurrente_cliente,
                   d.calle, d.num_exterior, d.num_interior, d.referencias,
                   col.nombre_colonia, col.codigo_postal, m.nombre_municipio
            FROM direccion d
            JOIN colonia col ON col.id_colonia = d.id_colonia
            JOIN municipio m ON m.id_municipio = col.id_municipio
            WHERE d.id_cliente = %s
            ORDER BY d.direccion_recurrente_cliente DESC, d.id_direccion DESC
            LIMIT 8
            """,
            (id_cliente,)
        )

    def _obtener_municipios(self):
        return self.db.consultar(
            """
            SELECT m.id_municipio, m.nombre_municipio, ef.nombre_entidad_fede
            FROM municipio m
            JOIN entidad_federativa ef ON ef.id_entidad_fede = m.id_entidad_fede
            ORDER BY m.id_municipio ASC
            """
        )

    def _obtener_colonias(self, id_municipio=None):
        if id_municipio is not None:
            return self.db.consultar(
                """
                SELECT col.id_colonia, col.nombre_colonia, col.codigo_postal, m.nombre_municipio
                FROM colonia col
                JOIN municipio m ON m.id_municipio = col.id_municipio
                WHERE col.id_municipio = %s
                ORDER BY col.nombre_colonia ASC
                """,
                (id_municipio,)
            )
        return self.db.consultar(
            """
            SELECT col.id_colonia, col.nombre_colonia, col.codigo_postal, m.nombre_municipio
            FROM colonia col
            JOIN municipio m ON m.id_municipio = col.id_municipio
            ORDER BY m.id_municipio ASC, col.nombre_colonia ASC
            """
        )

    def _obtener_productos_vigentes(self):
        return self.db.consultar(
            """
            SELECT pr.id_producto, pr.codigo_producto, pr.nombre_producto,
                   pr.tipo_producto, pp.id_precio, pp.precio_producto
            FROM producto pr
            JOIN precio_producto pp
                ON pp.id_producto = pr.id_producto
               AND pp.activo = 1
               AND pp.fecha_inicio <= CURDATE()
               AND (pp.fecha_fin IS NULL OR pp.fecha_fin >= CURDATE())
            WHERE pr.activo_producto = 1
            ORDER BY pr.id_producto ASC
            """
        )

    def _obtener_prediccion_vigente(self, id_cliente):
        filas = self.db.consultar(
            """
            SELECT prd.id_prediccion, prd.id_producto, prd.cantidad_estimada,
                   prd.fecha_estimada_agotamiento, prd.probabilidad,
                   pr.codigo_producto, pr.nombre_producto, pr.tipo_producto,
                   pp.id_precio, pp.precio_producto
            FROM prediccion prd
            JOIN producto pr ON pr.id_producto = prd.id_producto AND pr.activo_producto = 1
            JOIN precio_producto pp
                ON pp.id_producto = pr.id_producto
               AND pp.activo = 1
               AND pp.fecha_inicio <= CURDATE()
               AND (pp.fecha_fin IS NULL OR pp.fecha_fin >= CURDATE())
            WHERE prd.id_cliente = %s AND prd.vigente = 1
            ORDER BY prd.fecha_estimada_agotamiento ASC, prd.id_prediccion DESC
            LIMIT 1
            """,
            (id_cliente,)
        )
        return filas[0] if filas else None

    def _generar_folio_siguiente(self):
        filas = self.db.consultar("SELECT folio FROM pedido ORDER BY id_pedido DESC LIMIT 50")
        mayor = 0
        for f in filas:
            m = re.search(r"(\d+)$", str(f.get("folio") or ""))
            if m:
                mayor = max(mayor, int(m.group(1)))
        num = mayor + 1
        while True:
            folio = f"PED-{num:04d}"
            existe = self.db.consultar("SELECT 1 FROM pedido WHERE folio = %s", (folio,))
            if not existe:
                return folio
            num += 1

    def _actualizar_resultado_recordatorio(self, id_cliente, resultado):
        """Marca el último recordatorio enviado al cliente como ACEPTO o RECHAZO."""
        self.db.ejecutar(
            """
            UPDATE notificacion n
            JOIN (
                SELECT id_notificacion
                FROM notificacion
                WHERE id_cliente = %s AND tipo_notificacion = 'RECORDATORIO'
                ORDER BY id_notificacion DESC
                LIMIT 1
            ) ult ON ult.id_notificacion = n.id_notificacion
            SET n.resultado_notificacion = %s
            """,
            (id_cliente, resultado)
        )
        _notificar_evento("notificacion_actualizada", {"id_cliente": id_cliente, "resultado": resultado})

    # ------------------------------------------------------------------
    # Helpers de envío interactivo
    # ------------------------------------------------------------------
    def _enviar_menu_principal(self, remitente, cliente, prefijo=""):
        dir_txt = armar_direccion(cliente) if cliente.get("calle") else "Sin dirección registrada"
        cuerpo = (
            f"{prefijo}"
            f"¡Hola, *{cliente['nombre_cliente']}*! 👋 Bienvenido a *Alfa Gas* 🔥\n"
            f"📍 Dirección actual: _{dir_txt}_\n\n"
            "Elige una opción con los botones:"
        )
        self.wa.enviar_botones(
            remitente,
            cuerpo=cuerpo,
            botones=[
                ("menu_pedir", "Hacer pedido"),
                ("menu_pedidos", "Mis pedidos"),
                ("menu_precios", "Ver precios"),
            ],
            encabezado="🔥 Alfa Gas",
            pie="Escribe 'direccion' para cambiar tu domicilio"
        )

    def _enviar_lista_productos(self, remitente, productos, prefijo=""):
        filas_gas = []
        filas_cil = []
        for idx, p in enumerate(productos, start=1):
            precio = float(p["precio_producto"])
            if p["tipo_producto"] == "GAS_ESTACIONARIO":
                filas_gas.append({
                    "id": f"prod_{p['id_producto']}",
                    "title": p["nombre_producto"][:24],
                    "description": f"${precio:,.2f} / litro — Pedir por litros o por monto ($)"
                })
            else:
                filas_cil.append({
                    "id": f"prod_{p['id_producto']}",
                    "title": p["nombre_producto"][:24],
                    "description": f"${precio:,.2f} por pieza — Entrega a domicilio"
                })

        secciones = []
        if filas_gas:
            secciones.append({"title": "Gas Estacionario", "rows": filas_gas})
        if filas_cil:
            secciones.append({"title": "Cilindros Portátiles", "rows": filas_cil})

        cuerpo = (
            f"{prefijo}"
            "🛒 *¿Qué producto deseas pedir hoy?*\n"
            "Precios vigentes actualizados al momento.\n"
            "Toca *Ver productos* para elegir:"
        )
        self.wa.enviar_lista(
            remitente,
            cuerpo=cuerpo,
            texto_boton="Ver productos",
            secciones=secciones,
            encabezado="Catálogo Alfa Gas 🔥",
            pie="Escribe 'cancelar' en cualquier momento"
        )

    def _enviar_selector_municipios(self, remitente, nombre, prefijo=""):
        municipios = self._obtener_municipios()
        if not municipios:
            self.wa.enviar_texto(remitente, "No hay municipios configurados en el sistema.")
            return []

        cuerpo = f"{prefijo}📍 Muy bien *{nombre}*, selecciona tu *municipio*:"
        if len(municipios) <= 3:
            botones = [(f"mun_{m['id_municipio']}", m["nombre_municipio"][:20]) for m in municipios]
            self.wa.enviar_botones(
                remitente,
                cuerpo=cuerpo,
                botones=botones,
                encabezado="📍 Selección de zona",
                pie="Paso 1 de 4"
            )
        else:
            filas = [
                {
                    "id": f"mun_{m['id_municipio']}",
                    "title": m["nombre_municipio"][:24],
                    "description": m["nombre_entidad_fede"][:72]
                }
                for m in municipios[:10]
            ]
            self.wa.enviar_lista(
                remitente,
                cuerpo=cuerpo,
                texto_boton="Elegir municipio",
                secciones=[{"title": "Municipios", "rows": filas}],
                encabezado="📍 Selección de zona",
                pie="Paso 1 de 4"
            )
        return municipios

    def _enviar_selector_colonias(self, remitente, id_municipio, nombre_municipio, pagina=0):
        colonias = self._obtener_colonias(id_municipio)
        if not colonias:
            self.wa.enviar_texto(remitente, f"No hay colonias registradas para {nombre_municipio}.")
            return []

        tam_pag = 9  # Deja 1 fila libre para "Ver más colonias" (límite Meta = 10)
        inicio = pagina * tam_pag
        subconjunto = colonias[inicio:inicio + tam_pag]
        hay_mas = (inicio + tam_pag) < len(colonias)

        filas = [
            {
                "id": f"col_{c['id_colonia']}",
                "title": c["nombre_colonia"][:24],
                "description": f"C.P. {c['codigo_postal']} — {c['nombre_municipio']}"
            }
            for c in subconjunto
        ]
        if hay_mas:
            filas.append({
                "id": f"col_pag_{pagina + 1}",
                "title": "Ver más colonias...",
                "description": "Mostrar las siguientes colonias disponibles"
            })

        self.wa.enviar_lista(
            remitente,
            cuerpo=f"📍 Selecciona tu *colonia* en *{nombre_municipio}*:",
            texto_boton="Ver colonias",
            secciones=[{"title": f"Colonias ({nombre_municipio})"[:24], "rows": filas}],
            encabezado="📍 Selección de colonia",
            pie="También puedes escribir el nombre de tu colonia"
        )
        return colonias

    def _enviar_confirmacion_direccion(self, remitente, tel_10, cliente, sesion):
        """Muestra la dirección actual del cliente antes de pedir método de pago."""
        if not cliente.get("id_direccion"):
            sesion["paso"] = "DIR_MUNICIPIO"
            sesion["municipios"] = self._enviar_selector_municipios(
                remitente,
                cliente["nombre_cliente"],
                prefijo="Primero necesitamos registrar tu dirección de entrega.\n\n"
            )
            self._guardar_sesion(tel_10, sesion)
            return

        sesion["id_direccion_entrega"] = cliente["id_direccion"]
        sesion["direccion_texto"] = armar_direccion(cliente)
        sesion["paso"] = "CONFIRMAR_DIRECCION"
        self._guardar_sesion(tel_10, sesion)

        prod = sesion["producto"]
        cant = sesion["cantidad"]
        precio = float(prod["precio_producto"])
        total = round(cant * precio, 2)
        unidad = "L" if prod["tipo_producto"] == "GAS_ESTACIONARIO" else "pza(s)"
        ref_txt = f"\n📝 Referencias: _{cliente['referencias']}_" if cliente.get("referencias") else ""

        cuerpo = (
            f"📦 *Producto:* {prod['nombre_producto']} ({cant:g} {unidad} — *${total:,.2f}*)\n\n"
            f"📍 *¿Entregamos en esta dirección?*\n"
            f"{sesion['direccion_texto']}{ref_txt}"
        )
        self.wa.enviar_botones(
            remitente,
            cuerpo=cuerpo,
            botones=[
                ("dir_confirmar", "Sí, entregar ahí"),
                ("dir_cambiar", "Cambiar dirección"),
                ("accion_cancelar", "Cancelar"),
            ],
            encabezado="📍 Confirmar dirección",
            pie="Si cambias dirección no perderás tu pedido"
        )

    def _enviar_selector_pago(self, remitente, tel_10, sesion):
        sesion["paso"] = "PAGO"
        self._guardar_sesion(tel_10, sesion)
        self.wa.enviar_botones(
            remitente,
            cuerpo="💳 *¿Cuál será tu método de pago al recibir?*",
            botones=[
                ("pago_efectivo", "Efectivo"),
                ("pago_tarjeta", "Tarjeta"),
                ("accion_cancelar", "Cancelar"),
            ],
            encabezado="Método de pago",
            pie="Selecciona una opción"
        )

    def _enviar_resumen_confirmacion(self, remitente, tel_10, sesion):
        sesion["paso"] = "CONFIRMAR"
        self._guardar_sesion(tel_10, sesion)

        prod = sesion["producto"]
        cant = sesion["cantidad"]
        precio = float(prod["precio_producto"])
        total = round(cant * precio, 2)
        unidad = "L" if prod["tipo_producto"] == "GAS_ESTACIONARIO" else "pza(s)"
        metodo = sesion["metodo_pago"]
        dir_txt = sesion["direccion_texto"]

        extra_monto = ""
        if sesion.get("monto_solicitado"):
            extra_monto = f" (equiv. a ${float(sesion['monto_solicitado']):,.2f})"

        cuerpo = (
            "📋 *RESUMEN DE TU PEDIDO*\n"
            "────────────────────\n"
            f"• *Producto:* {prod['nombre_producto']}\n"
            f"• *Cantidad:* {cant:g} {unidad}{extra_monto}\n"
            f"• *Precio unitario:* ${precio:,.2f}\n"
            f"• *Total estimado:* *${total:,.2f}*\n"
            f"• *Pago:* {metodo}\n"
            f"• *Entrega:* {dir_txt}\n"
            "────────────────────\n"
            "¿Confirmamos tu pedido?"
        )
        self.wa.enviar_botones(
            remitente,
            cuerpo=cuerpo,
            botones=[
                ("ped_confirmar", "Confirmar pedido"),
                ("ped_cancelar", "Cancelar"),
            ],
            encabezado="Confirmación Alfa Gas 🔥",
            pie="Recibirás tu folio al confirmar"
        )

    # ------------------------------------------------------------------
    # Punto de entrada principal del bot
    # ------------------------------------------------------------------
    def procesar_mensaje(self, remitente_raw, texto_raw, action_id=None):
        tel_10 = self.wa.normalizar_10_digitos(remitente_raw)
        texto = (texto_raw or "").strip()
        aid = (action_id or "").strip()
        if not tel_10 or (not texto and not aid):
            return

        cmd = texto.lower()

        # Comandos globales de salida/menú
        if aid in ("accion_cancelar", "menu_principal") or cmd in ("menu", "menú", "inicio", "cancelar", "salir", "0"):
            self._limpiar_sesion(tel_10)
            cliente = self._obtener_cliente(tel_10)
            if cliente and cliente["estado_cliente"] == "ACTIVO":
                prefijo = "❌ Operación cancelada.\n\n" if (aid == "accion_cancelar" or cmd == "cancelar") else ""
                self._enviar_menu_principal(remitente_raw, cliente, prefijo=prefijo)
                return

        cliente = self._obtener_cliente(tel_10)
        sesion = self._obtener_sesion(tel_10)

        # --------------------------------------------------------------
        # 1. FLUJO DE REGISTRO (Cliente nuevo, PENDIENTE_REGISTRO o registro en curso)
        # --------------------------------------------------------------
        if not cliente or cliente["estado_cliente"] == "PENDIENTE_REGISTRO" or (
            sesion and sesion.get("flujo") == "REGISTRO"
        ):
            self._manejar_registro(remitente_raw, tel_10, cliente, texto, aid)
            return

        if cliente["estado_cliente"] in ("INACTIVO", "BAJA"):
            self.wa.enviar_texto(
                remitente_raw,
                "Tu cuenta se encuentra inactiva actualmente. Comunícate con la sucursal de *Alfa Gas* para reactivarla."
            )
            return

        # --------------------------------------------------------------
        # 2. RESPUESTAS A RECORDATORIO (Botón interactivo o botón rápido de plantilla Meta)
        # --------------------------------------------------------------
        if aid == "rec_pedir_ahora" or cmd in ("pedir ahora", "sí, hacer pedido", "si, hacer pedido", "hacer pedido ahora"):
            self._limpiar_sesion(tel_10)
            self._manejar_recordatorio_aceptado(remitente_raw, tel_10, cliente)
            return

        if aid == "rec_ahora_no" or cmd in ("ahora no", "no gracias", "después", "despues"):
            self._limpiar_sesion(tel_10)
            self._actualizar_resultado_recordatorio(cliente["id_cliente"], "RECHAZO")
            try:
                self.prediccion.recalcular_para_cliente(cliente["id_cliente"])
                _notificar_evento("prediccion_actualizada", {"id_cliente": cliente["id_cliente"]})
            except Exception as e:
                print(f"[Bot] Error recalculando Naive Bayes tras RECHAZO: {e}")
            self.wa.enviar_texto(
                remitente_raw,
                f"¡Sin problema, *{cliente['nombre_cliente']}*! 👍\n"
                "Cuando necesites tu recarga de gas, solo escríbenos *hola* y con gusto te atendemos. 🔥"
            )
            return

        # --------------------------------------------------------------
        # 3. SIN SESIÓN ACTIVA: MENÚ PRINCIPAL
        # --------------------------------------------------------------
        if not sesion:
            if aid == "menu_pedir" or cmd in ("1", "pedir", "pedido", "hacer pedido", "gas", "comprar"):
                self._iniciar_flujo_pedido(remitente_raw, tel_10, cliente)
            elif aid == "menu_pedidos" or cmd in ("2", "pedidos", "mis pedidos", "historial", "estatus"):
                self._enviar_ultimos_pedidos(remitente_raw, cliente)
            elif aid == "menu_precios" or cmd in ("3", "precios", "ver precios", "precio"):
                self._enviar_precios(remitente_raw)
            elif aid == "menu_direccion" or cmd in ("4", "direccion", "dirección", "actualizar direccion", "actualizar dirección"):
                nueva_sesion = {
                    "flujo": "REGISTRO",
                    "paso": "MUNICIPIO",
                    "nombre": cliente["nombre_cliente"],
                    "solo_direccion": True,
                }
                nueva_sesion["municipios"] = self._enviar_selector_municipios(
                    remitente_raw, cliente["nombre_cliente"]
                )
                self._guardar_sesion(tel_10, nueva_sesion)
            else:
                self._enviar_menu_principal(remitente_raw, cliente)
            return

        # --------------------------------------------------------------
        # 4. SESIÓN ACTIVA DE PEDIDO
        # --------------------------------------------------------------
        if sesion.get("flujo") == "PEDIDO":
            self._manejar_pedido(remitente_raw, tel_10, cliente, texto, aid)
            return

        self._limpiar_sesion(tel_10)
        self._enviar_menu_principal(remitente_raw, cliente)

    # ------------------------------------------------------------------
    # Atajo inteligente desde recordatorio
    # ------------------------------------------------------------------
    def _manejar_recordatorio_aceptado(self, remitente, tel_10, cliente):
        self._actualizar_resultado_recordatorio(cliente["id_cliente"], "ACEPTO")
        pred = self._obtener_prediccion_vigente(cliente["id_cliente"])

        if pred and pred.get("cantidad_estimada") and float(pred["cantidad_estimada"]) > 0:
            cant = float(pred["cantidad_estimada"])
            if pred["tipo_producto"] != "GAS_ESTACIONARIO":
                cant = float(max(1, int(round(cant))))
            precio = float(pred["precio_producto"])
            total = round(cant * precio, 2)
            unidad = "L" if pred["tipo_producto"] == "GAS_ESTACIONARIO" else "pza(s)"

            sesion = {
                "flujo": "PEDIDO",
                "paso": "ATAJO_RECORDATORIO",
                "prediccion_sugerida": {
                    "id_producto": pred["id_producto"],
                    "codigo_producto": pred["codigo_producto"],
                    "nombre_producto": pred["nombre_producto"],
                    "tipo_producto": pred["tipo_producto"],
                    "id_precio": pred["id_precio"],
                    "precio_producto": precio,
                    "cantidad": cant,
                }
            }
            self._guardar_sesion(tel_10, sesion)

            cuerpo = (
                f"¡Excelente, *{cliente['nombre_cliente']}*! 🔥\n\n"
                "Según tu consumo habitual te proponemos esta recarga rápida:\n"
                f"• *Producto:* {pred['nombre_producto']}\n"
                f"• *Cantidad:* {cant:g} {unidad}\n"
                f"• *Total estimado:* *${total:,.2f}*\n\n"
                "¿Deseas pedir esta recarga o elegir otro producto/cantidad?"
            )
            self.wa.enviar_botones(
                remitente,
                cuerpo=cuerpo,
                botones=[
                    ("atajo_si", "Sí, pedir recarga"),
                    ("atajo_otro", "Elegir otro"),
                    ("accion_cancelar", "Cancelar"),
                ],
                encabezado="⚡ Pedido rápido Alfa Gas",
                pie="Toca una opción para continuar"
            )
            return

        # Si no hay predicción vigente con precio activo, abrir catálogo interactivo normal
        self._iniciar_flujo_pedido(remitente, tel_10, cliente, prefijo="¡Gracias por responder! ")

    def _iniciar_flujo_pedido(self, remitente, tel_10, cliente, prefijo=""):
        productos = self._obtener_productos_vigentes()
        if not productos:
            self.wa.enviar_texto(remitente, "Por el momento no hay productos con precio vigente configurados.")
            return

        sesion = {
            "flujo": "PEDIDO",
            "paso": "PRODUCTO",
            "productos": productos,
        }
        self._guardar_sesion(tel_10, sesion)
        self._enviar_lista_productos(remitente, productos, prefijo=prefijo)

    # ------------------------------------------------------------------
    # Flujo de registro / cambio independiente de dirección
    # ------------------------------------------------------------------
    def _manejar_registro(self, remitente, tel_10, cliente, texto, aid):
        sesion = self._obtener_sesion(tel_10)

        if not sesion:
            nombre_actual = cliente["nombre_cliente"] if cliente else ""
            if nombre_actual:
                nueva = {"flujo": "REGISTRO", "paso": "MUNICIPIO", "nombre": nombre_actual}
                nueva["municipios"] = self._enviar_selector_municipios(
                    remitente,
                    nombre_actual,
                    prefijo=f"¡Hola, *{nombre_actual}*! 👋 Falta completar tu dirección en *Alfa Gas* 🔥\n\n"
                )
                self._guardar_sesion(tel_10, nueva)
                return

            self._guardar_sesion(tel_10, {"flujo": "REGISTRO", "paso": "NOMBRE"})
            self.wa.enviar_texto(
                remitente,
                "¡Hola! Bienvenido a *Alfa Gas* 🔥\n"
                "Para darte de alta y tomar tus pedidos por WhatsApp, escribe por favor tu *nombre completo*:"
            )
            return

        paso = sesion.get("paso")

        if paso == "NOMBRE":
            try:
                nombre = validar_nombre_persona(texto, campo="nombre completo", permitir_numeros=True)
            except ValidacionError as e:
                self.wa.enviar_texto(remitente, f"⚠️ {e}\nEscribe tu *nombre completo*:")
                return
            sesion["nombre"] = nombre
            sesion["paso"] = "MUNICIPIO"
            sesion["municipios"] = self._enviar_selector_municipios(remitente, nombre)
            self._guardar_sesion(tel_10, sesion)
            return

        if paso == "MUNICIPIO":
            mun = self._resolver_municipio(sesion.get("municipios") or self._obtener_municipios(), texto, aid)
            if not mun:
                self.wa.enviar_texto(remitente, "Por favor selecciona tu municipio usando los botones o escribe su nombre:")
                return
            sesion["id_municipio"] = mun["id_municipio"]
            sesion["nombre_municipio"] = mun["nombre_municipio"]
            sesion["paso"] = "COLONIA"
            sesion["colonias"] = self._enviar_selector_colonias(
                remitente, mun["id_municipio"], mun["nombre_municipio"], pagina=0
            )
            self._guardar_sesion(tel_10, sesion)
            return

        if paso == "COLONIA":
            if aid.startswith("col_pag_"):
                pag = int(aid.replace("col_pag_", "") or 0)
                sesion["colonias"] = self._enviar_selector_colonias(
                    remitente, sesion["id_municipio"], sesion["nombre_municipio"], pagina=pag
                )
                self._guardar_sesion(tel_10, sesion)
                return

            col = self._resolver_colonia(
                sesion.get("colonias") or self._obtener_colonias(sesion.get("id_municipio")), texto, aid
            )
            if not col:
                self.wa.enviar_texto(
                    remitente,
                    "Selecciona una colonia de la lista o escribe su nombre exacto:"
                )
                return
            sesion["id_colonia"] = col["id_colonia"]
            sesion["nombre_colonia"] = col["nombre_colonia"]
            sesion["paso"] = "CALLE"
            self._guardar_sesion(tel_10, sesion)
            self.wa.enviar_texto(
                remitente,
                f"Colonia *{col['nombre_colonia']}* seleccionada ✅\n\n"
                "Ahora escribe el nombre de tu *calle* (Paso 3 de 4):"
            )
            return

        if paso == "CALLE":
            try:
                calle = validar_calle(texto)
            except ValidacionError as e:
                self.wa.enviar_texto(remitente, f"⚠️ {e}\nEscribe el nombre de tu *calle*:")
                return
            sesion["calle"] = calle
            sesion["paso"] = "NUM_EXT"
            self._guardar_sesion(tel_10, sesion)
            self.wa.enviar_texto(
                remitente,
                "Escribe el *número exterior* de tu domicilio (ej. `104`, `104-A` o `S/N`):"
            )
            return

        if paso == "NUM_EXT":
            try:
                num_ext = validar_numero_exterior(texto)
            except ValidacionError as e:
                self.wa.enviar_texto(remitente, f"⚠️ {e}\nEscribe tu *número exterior*:")
                return
            sesion["num_exterior"] = num_ext
            sesion["paso"] = "REFERENCIAS"
            self._guardar_sesion(tel_10, sesion)
            self.wa.enviar_botones(
                remitente,
                cuerpo=(
                    "Por último, escribe alguna *referencia* para ubicar tu domicilio "
                    "(ej. _portón café, frente al parque_) o toca *Sin referencias*:"
                ),
                botones=[("ref_ninguna", "Sin referencias")],
                pie="Paso 4 de 4"
            )
            return

        if paso == "REFERENCIAS":
            if aid == "ref_ninguna" or texto.lower() in ("ninguna", "no", "sin referencias", "-"):
                referencias = None
            else:
                try:
                    referencias = validar_referencias(texto)
                except ValidacionError as e:
                    self.wa.enviar_texto(remitente, f"⚠️ {e}")
                    return

            self._guardar_cliente_y_direccion(tel_10, cliente, sesion, referencias)
            self._limpiar_sesion(tel_10)
            cliente_act = self._obtener_cliente(tel_10)
            _notificar_evento("cliente_actualizado", {"id_cliente": cliente_act["id_cliente"]})
            self._enviar_menu_principal(
                remitente,
                cliente_act,
                prefijo="✅ *¡Dirección y registro guardados con éxito!*\n\n"
            )
            return

        self._limpiar_sesion(tel_10)
        self.wa.enviar_texto(remitente, "Escribe *hola* para volver al menú principal.")

    def _guardar_cliente_y_direccion(self, tel_10, cliente, sesion, referencias):
        nombre = sesion["nombre"]
        id_colonia = sesion["id_colonia"]
        calle = sesion["calle"]
        num_ext = sesion["num_exterior"]

        if cliente:
            id_cliente = cliente["id_cliente"]
            self.db.ejecutar(
                """
                UPDATE cliente
                SET nombre_cliente = %s, estado_cliente = 'ACTIVO', acepta_notificaciones = 1
                WHERE id_cliente = %s
                """,
                (nombre, id_cliente)
            )
            self.db.ejecutar(
                "UPDATE direccion SET direccion_recurrente_cliente = 0 WHERE id_cliente = %s",
                (id_cliente,)
            )
        else:
            id_cliente = self.db.ejecutar(
                """
                INSERT INTO cliente (
                    id_sucursal, nombre_cliente, telefono_whatsapp_cliente,
                    estado_cliente, acepta_notificaciones
                )
                VALUES (1, %s, %s, 'ACTIVO', 1)
                """,
                (nombre, tel_10)
            )

        id_direccion = self.db.ejecutar(
            """
            INSERT INTO direccion (
                id_colonia, id_cliente, direccion_recurrente_cliente,
                calle, num_exterior, referencias
            )
            VALUES (%s, %s, 1, %s, %s, %s)
            """,
            (id_colonia, id_cliente, calle, num_ext, referencias)
        )
        return id_cliente, id_direccion

    # ------------------------------------------------------------------
    # Flujo interactivo de levantamiento de pedido
    # ------------------------------------------------------------------
    def _manejar_pedido(self, remitente, tel_10, cliente, texto, aid):
        sesion = self._obtener_sesion(tel_10)
        if not sesion:
            self._enviar_menu_principal(remitente, cliente)
            return

        paso = sesion.get("paso")
        cmd = texto.lower()

        # --- Paso: Atajo inteligente desde recordatorio ---
        if paso == "ATAJO_RECORDATORIO":
            if aid == "atajo_si" or cmd in ("1", "si", "sí", "sí, pedir recarga", "si, pedir recarga"):
                sug = sesion["prediccion_sugerida"]
                sesion["producto"] = {
                    "id_producto": sug["id_producto"],
                    "codigo_producto": sug["codigo_producto"],
                    "nombre_producto": sug["nombre_producto"],
                    "tipo_producto": sug["tipo_producto"],
                    "id_precio": sug["id_precio"],
                    "precio_producto": sug["precio_producto"],
                }
                sesion["cantidad"] = sug["cantidad"]
                sesion["monto_solicitado"] = None
                self._enviar_confirmacion_direccion(remitente, tel_10, cliente, sesion)
                return

            if aid == "atajo_otro" or cmd in ("2", "otro", "elegir otro", "cambiar"):
                self._iniciar_flujo_pedido(remitente, tel_10, cliente)
                return

            self.wa.enviar_texto(remitente, "Toca *Sí, pedir recarga* o *Elegir otro* para continuar.")
            return

        # --- Paso: Selección de producto ---
        if paso == "PRODUCTO":
            productos = sesion.get("productos") or self._obtener_productos_vigentes()
            prod = self._resolver_producto(productos, texto, aid)
            if not prod:
                self.wa.enviar_texto(
                    remitente,
                    "Selecciona un producto de la lista *Ver productos* (o escribe su número)."
                )
                return

            sesion["producto"] = prod
            sesion["monto_solicitado"] = None
            precio = float(prod["precio_producto"])

            if prod["tipo_producto"] == "GAS_ESTACIONARIO":
                sesion["paso"] = "MODO_GAS"
                self._guardar_sesion(tel_10, sesion)
                self.wa.enviar_botones(
                    remitente,
                    cuerpo=(
                        f"Seleccionaste: *{prod['nombre_producto']}* (*${precio:,.2f} / litro*)\n\n"
                        "¿Cómo deseas indicar tu recarga?"
                    ),
                    botones=[
                        ("gas_modo_litros", "Por litros (L)"),
                        ("gas_modo_pesos", "Por monto ($)"),
                        ("accion_cancelar", "Cancelar"),
                    ],
                    encabezado="Cantidad de Gas LP",
                    pie="Puedes elegir litros o pesos"
                )
            else:
                sesion["paso"] = "CANTIDAD_CILINDRO"
                self._guardar_sesion(tel_10, sesion)
                self.wa.enviar_botones(
                    remitente,
                    cuerpo=(
                        f"Seleccionaste: *{prod['nombre_producto']}* (*${precio:,.2f} c/u*)\n\n"
                        "¿Cuántos cilindros necesitas? Toca una opción o *escribe el número*:"
                    ),
                    botones=[
                        ("cant_cil_1", "1 cilindro"),
                        ("cant_cil_2", "2 cilindros"),
                        ("cant_cil_otra", "Otra cantidad"),
                    ],
                    encabezado="Cantidad de cilindros",
                    pie="Máximo 100 piezas por pedido"
                )
            return

        # --- Paso: Elegir litros o pesos para Gas Estacionario ---
        if paso == "MODO_GAS":
            prod = sesion["producto"]
            precio = float(prod["precio_producto"])
            if aid == "gas_modo_litros" or cmd in ("1", "litros", "por litros", "por litros (l)"):
                sesion["paso"] = "CANTIDAD_GAS_LITROS"
                self._guardar_sesion(tel_10, sesion)
                self.wa.enviar_botones(
                    remitente,
                    cuerpo=(
                        f"⛽ *{prod['nombre_producto']}* (${precio:,.2f}/L)\n\n"
                        "Toca una cantidad frecuente o *escribe los litros exactos* que deseas (ej. `120`):"
                    ),
                    botones=[
                        ("gas_l_50", "50 litros"),
                        ("gas_l_100", "100 litros"),
                        ("gas_l_200", "200 litros"),
                    ],
                    encabezado="Cantidad en litros",
                    pie="También puedes escribir cualquier número"
                )
                return

            if aid == "gas_modo_pesos" or cmd in ("2", "pesos", "monto", "por monto", "por monto ($)", "$"):
                sesion["paso"] = "CANTIDAD_GAS_PESOS"
                self._guardar_sesion(tel_10, sesion)
                self.wa.enviar_botones(
                    remitente,
                    cuerpo=(
                        f"💵 *{prod['nombre_producto']}* (${precio:,.2f}/L)\n\n"
                        "Toca un monto sugerido o *escribe la cantidad en pesos* (ej. `750`).\n"
                        "Calcularemos los litros equivalentes automáticamente:"
                    ),
                    botones=[
                        ("gas_p_300", "$300 MXN"),
                        ("gas_p_500", "$500 MXN"),
                        ("gas_p_1000", "$1,000 MXN"),
                    ],
                    encabezado="Pedido por monto ($)",
                    pie="Escribe cualquier monto en pesos"
                )
                return

            self.wa.enviar_texto(remitente, "Toca *Por litros (L)* o *Por monto ($)* para continuar.")
            return

        # --- Paso: Cantidad Cilindros ---
        if paso == "CANTIDAD_CILINDRO":
            if aid == "cant_cil_otra" or cmd == "otra cantidad":
                self.wa.enviar_texto(
                    remitente,
                    "Escribe el número entero de *cilindros* que necesitas (por ejemplo: `3`):"
                )
                return

            mapa_cil = {"cant_cil_1": "1", "cant_cil_2": "2"}
            valor_txt = mapa_cil.get(aid, texto)
            prod = sesion["producto"]
            try:
                cantidad = validar_cantidad_pedido(valor_txt, prod["tipo_producto"], float(prod["precio_producto"]))
            except ValidacionError as e:
                self.wa.enviar_texto(remitente, f"⚠️ {e}")
                return

            sesion["cantidad"] = cantidad
            self._enviar_confirmacion_direccion(remitente, tel_10, cliente, sesion)
            return

        # --- Paso: Cantidad Gas Estacionario en Litros ---
        if paso == "CANTIDAD_GAS_LITROS":
            mapa_l = {"gas_l_50": "50", "gas_l_100": "100", "gas_l_200": "200"}
            valor_txt = mapa_l.get(aid, texto.replace(",", "."))
            # Permitir que escriba "100 litros" o "100 L"
            m_num = re.search(r"(\d+(?:\.\d+)?)", valor_txt)
            if m_num and aid not in mapa_l:
                valor_txt = m_num.group(1)

            prod = sesion["producto"]
            try:
                cantidad = validar_cantidad_pedido(valor_txt, "GAS_ESTACIONARIO", float(prod["precio_producto"]))
            except ValidacionError as e:
                self.wa.enviar_texto(remitente, f"⚠️ {e}")
                return

            sesion["cantidad"] = cantidad
            sesion["monto_solicitado"] = None
            self._enviar_confirmacion_direccion(remitente, tel_10, cliente, sesion)
            return

        # --- Paso: Cantidad Gas Estacionario en Pesos ($) ---
        if paso == "CANTIDAD_GAS_PESOS":
            mapa_p = {"gas_p_300": "300", "gas_p_500": "500", "gas_p_1000": "1000"}
            valor_txt = mapa_p.get(aid, texto.replace("$", "").replace(",", "").strip())
            m_num = re.search(r"(\d+(?:\.\d+)?)", valor_txt)
            if m_num and aid not in mapa_p:
                valor_txt = m_num.group(1)

            try:
                monto = round(float(valor_txt), 2)
                if monto <= 0 or monto > MAX_MONTO_PEDIDO:
                    raise ValueError
            except ValueError:
                self.wa.enviar_texto(
                    remitente,
                    f"⚠️ Ingresa un monto válido en pesos (mayor a $0 y máximo ${MAX_MONTO_PEDIDO:,.2f}, ej. `500`):"
                )
                return

            prod = sesion["producto"]
            precio = float(prod["precio_producto"])
            litros = round(monto / precio, 2)
            try:
                cantidad = validar_cantidad_pedido(str(litros), "GAS_ESTACIONARIO", precio)
            except ValidacionError as e:
                self.wa.enviar_texto(remitente, f"⚠️ {e}")
                return

            sesion["cantidad"] = cantidad
            sesion["monto_solicitado"] = monto
            self._enviar_confirmacion_direccion(remitente, tel_10, cliente, sesion)
            return

        # --- Paso: Confirmar o cambiar dirección sin perder el pedido ---
        if paso == "CONFIRMAR_DIRECCION":
            if aid == "dir_confirmar" or cmd in ("1", "si", "sí", "sí, entregar ahí", "si, entregar ahi", "confirmar"):
                self._enviar_selector_pago(remitente, tel_10, sesion)
                return

            if aid == "dir_cambiar" or cmd in ("2", "cambiar", "cambiar dirección", "cambiar direccion"):
                direcciones = self._obtener_direcciones_cliente(cliente["id_cliente"])
                if len(direcciones) > 1:
                    sesion["paso"] = "ELEGIR_DIRECCION_GUARDADA"
                    sesion["direcciones_guardadas"] = direcciones
                    self._guardar_sesion(tel_10, sesion)

                    filas = []
                    for d in direcciones[:9]:
                        etiqueta = f"{d['calle']} #{d['num_exterior']}"[:24]
                        desc = f"Col. {d['nombre_colonia']}, {d['nombre_municipio']}"[:72]
                        filas.append({"id": f"dir_usar_{d['id_direccion']}", "title": etiqueta, "description": desc})
                    filas.append({
                        "id": "dir_nueva",
                        "title": "Nueva dirección",
                        "description": "Registrar otro domicilio para esta entrega"
                    })
                    self.wa.enviar_lista(
                        remitente,
                        cuerpo="📍 Elige una de tus direcciones guardadas o registra una nueva:",
                        texto_boton="Ver direcciones",
                        secciones=[{"title": "Tus domicilios", "rows": filas}],
                        encabezado="Cambiar dirección"
                    )
                else:
                    sesion["paso"] = "DIR_MUNICIPIO"
                    sesion["municipios"] = self._enviar_selector_municipios(
                        remitente, cliente["nombre_cliente"], prefijo="Registremos la nueva dirección para tu pedido.\n\n"
                    )
                    self._guardar_sesion(tel_10, sesion)
                return

            self.wa.enviar_texto(remitente, "Toca *Sí, entregar ahí* o *Cambiar dirección*.")
            return

        # --- Paso: Elegir una dirección guardada o nueva ---
        if paso == "ELEGIR_DIRECCION_GUARDADA":
            if aid == "dir_nueva" or cmd in ("nueva", "nueva dirección", "nueva direccion"):
                sesion["paso"] = "DIR_MUNICIPIO"
                sesion["municipios"] = self._enviar_selector_municipios(
                    remitente, cliente["nombre_cliente"]
                )
                self._guardar_sesion(tel_10, sesion)
                return

            if aid.startswith("dir_usar_"):
                id_dir = int(aid.replace("dir_usar_", ""))
                elegida = next(
                    (d for d in sesion.get("direcciones_guardadas", []) if d["id_direccion"] == id_dir),
                    None
                )
                if elegida:
                    self.db.ejecutar(
                        "UPDATE direccion SET direccion_recurrente_cliente = 0 WHERE id_cliente = %s",
                        (cliente["id_cliente"],)
                    )
                    self.db.ejecutar(
                        "UPDATE direccion SET direccion_recurrente_cliente = 1 WHERE id_direccion = %s",
                        (id_dir,)
                    )
                    sesion["id_direccion_entrega"] = id_dir
                    sesion["direccion_texto"] = armar_direccion(elegida)
                    self._enviar_selector_pago(remitente, tel_10, sesion)
                    return

            self.wa.enviar_texto(remitente, "Selecciona una dirección de la lista *Ver direcciones*.")
            return

        # --- Sub-flujo inline: Nueva dirección dentro de un pedido ---
        if paso == "DIR_MUNICIPIO":
            mun = self._resolver_municipio(sesion.get("municipios") or self._obtener_municipios(), texto, aid)
            if not mun:
                self.wa.enviar_texto(remitente, "Selecciona tu municipio con los botones o escribe su nombre:")
                return
            sesion["dir_id_municipio"] = mun["id_municipio"]
            sesion["dir_nombre_municipio"] = mun["nombre_municipio"]
            sesion["paso"] = "DIR_COLONIA"
            sesion["colonias"] = self._enviar_selector_colonias(
                remitente, mun["id_municipio"], mun["nombre_municipio"], pagina=0
            )
            self._guardar_sesion(tel_10, sesion)
            return

        if paso == "DIR_COLONIA":
            if aid.startswith("col_pag_"):
                pag = int(aid.replace("col_pag_", "") or 0)
                sesion["colonias"] = self._enviar_selector_colonias(
                    remitente, sesion["dir_id_municipio"], sesion["dir_nombre_municipio"], pagina=pag
                )
                self._guardar_sesion(tel_10, sesion)
                return

            col = self._resolver_colonia(
                sesion.get("colonias") or self._obtener_colonias(sesion.get("dir_id_municipio")), texto, aid
            )
            if not col:
                self.wa.enviar_texto(remitente, "Selecciona tu colonia de la lista o escribe su nombre:")
                return
            sesion["dir_id_colonia"] = col["id_colonia"]
            sesion["dir_nombre_colonia"] = col["nombre_colonia"]
            sesion["paso"] = "DIR_CALLE"
            self._guardar_sesion(tel_10, sesion)
            self.wa.enviar_texto(
                remitente,
                f"Colonia *{col['nombre_colonia']}* seleccionada ✅\nEscribe el nombre de tu *calle*:"
            )
            return

        if paso == "DIR_CALLE":
            try:
                calle = validar_calle(texto)
            except ValidacionError as e:
                self.wa.enviar_texto(remitente, f"⚠️ {e}\nEscribe tu *calle*:")
                return
            sesion["dir_calle"] = calle
            sesion["paso"] = "DIR_NUM_EXT"
            self._guardar_sesion(tel_10, sesion)
            self.wa.enviar_texto(remitente, "Escribe el *número exterior* (ej. `104` o `S/N`):")
            return

        if paso == "DIR_NUM_EXT":
            try:
                num_ext = validar_numero_exterior(texto)
            except ValidacionError as e:
                self.wa.enviar_texto(remitente, f"⚠️ {e}\nEscribe tu *número exterior*:")
                return
            sesion["dir_num_ext"] = num_ext
            sesion["paso"] = "DIR_REFERENCIAS"
            self._guardar_sesion(tel_10, sesion)
            self.wa.enviar_botones(
                remitente,
                cuerpo="Escribe alguna *referencia* del domicilio o toca *Sin referencias*:",
                botones=[("ref_ninguna", "Sin referencias")]
            )
            return

        if paso == "DIR_REFERENCIAS":
            if aid == "ref_ninguna" or cmd in ("ninguna", "no", "sin referencias", "-"):
                referencias = None
            else:
                try:
                    referencias = validar_referencias(texto)
                except ValidacionError as e:
                    self.wa.enviar_texto(remitente, f"⚠️ {e}")
                    return

            self.db.ejecutar(
                "UPDATE direccion SET direccion_recurrente_cliente = 0 WHERE id_cliente = %s",
                (cliente["id_cliente"],)
            )
            id_dir = self.db.ejecutar(
                """
                INSERT INTO direccion (
                    id_colonia, id_cliente, direccion_recurrente_cliente,
                    calle, num_exterior, referencias
                )
                VALUES (%s, %s, 1, %s, %s, %s)
                """,
                (
                    sesion["dir_id_colonia"],
                    cliente["id_cliente"],
                    sesion["dir_calle"],
                    sesion["dir_num_ext"],
                    referencias
                )
            )
            sesion["id_direccion_entrega"] = id_dir
            sesion["direccion_texto"] = (
                f"{sesion['dir_calle']} #{sesion['dir_num_ext']}, "
                f"Col. {sesion['dir_nombre_colonia']}, {sesion['dir_nombre_municipio']}"
            )
            self._enviar_selector_pago(remitente, tel_10, sesion)
            return

        # --- Paso: Método de pago ---
        if paso == "PAGO":
            if aid == "pago_efectivo" or cmd in ("1", "efectivo"):
                metodo = "EFECTIVO"
            elif aid == "pago_tarjeta" or cmd in ("2", "tarjeta"):
                metodo = "TARJETA"
            else:
                self.wa.enviar_texto(remitente, "Selecciona *Efectivo* o *Tarjeta* con los botones.")
                return

            sesion["metodo_pago"] = metodo
            self._enviar_resumen_confirmacion(remitente, tel_10, sesion)
            return

        # --- Paso: Confirmación final y registro en MySQL + Naive Bayes ---
        if paso == "CONFIRMAR":
            if aid == "ped_cancelar" or cmd in ("2", "no", "cancelar"):
                self._limpiar_sesion(tel_10)
                self._enviar_menu_principal(remitente, cliente, prefijo="❌ Pedido cancelado.\n\n")
                return

            if aid != "ped_confirmar" and cmd not in ("1", "si", "sí", "confirmar", "confirmar pedido"):
                self.wa.enviar_texto(remitente, "Toca *Confirmar pedido* o *Cancelar*.")
                return

            self._registrar_pedido_confirmado(remitente, tel_10, cliente, sesion)
            return

        self._limpiar_sesion(tel_10)
        self._enviar_menu_principal(remitente, cliente)

    def _registrar_pedido_confirmado(self, remitente, tel_10, cliente, sesion):
        prod = sesion["producto"]
        cant = float(sesion["cantidad"])
        precio = float(prod["precio_producto"])
        metodo = sesion["metodo_pago"]
        id_dir = sesion.get("id_direccion_entrega") or cliente["id_direccion"]
        folio = self._generar_folio_siguiente()

        id_pedido = self.db.ejecutar(
            """
            INSERT INTO pedido (
                folio, id_cliente, id_sucursal, id_direccion_entrega,
                metodo_pago, estado_pedido, origen_pedido
            )
            VALUES (%s, %s, %s, %s, %s, 'REGISTRADO', 'WHATSAPP')
            """,
            (folio, cliente["id_cliente"], cliente["id_sucursal"], id_dir, metodo)
        )

        if not id_pedido:
            self._limpiar_sesion(tel_10)
            self.wa.enviar_texto(
                remitente,
                "⚠️ Ocurrió un problema al guardar tu pedido en sistema. Inténtalo de nuevo en un momento."
            )
            return

        self.db.ejecutar(
            """
            INSERT INTO detalle_pedido (
                id_pedido, id_producto, id_precio, cantidad_litros, precio_unitario
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            (id_pedido, prod["id_producto"], prod["id_precio"], cant, precio)
        )

        self.db.ejecutar(
            """
            INSERT INTO notificacion (
                id_cliente, id_pedido, tipo_notificacion, estado_envio, resultado_notificacion
            )
            VALUES (%s, %s, 'CONFIRMACION_PEDIDO', 'ENVIADO', 'ACEPTO')
            """,
            (cliente["id_cliente"], id_pedido)
        )

        # Cerrar predicción vigente cumplida y recalcular proyección con Naive Bayes
        try:
            self.prediccion.registrar_pedido_y_recalcular(
                cliente["id_cliente"], prod["id_producto"], id_pedido
            )
        except Exception as e:
            print(f"[Bot] Error actualizando predicción Naive Bayes: {e}")

        _notificar_evento("pedido_creado", {"id_pedido": id_pedido, "folio": folio})

        total = round(cant * precio, 2)
        unidad = "L" if prod["tipo_producto"] == "GAS_ESTACIONARIO" else "pza(s)"
        self._limpiar_sesion(tel_10)

        self.wa.enviar_texto(
            remitente,
            "🎉 *¡Tu pedido ha sido registrado!*\n\n"
            f"🧾 *Folio:* `{folio}`\n"
            f"📦 *Producto:* {prod['nombre_producto']} ({cant:g} {unidad})\n"
            f"💰 *Total:* *${total:,.2f}* ({metodo})\n"
            f"📍 *Entrega:* {sesion.get('direccion_texto', armar_direccion(cliente))}\n\n"
            "🚚 Nuestro equipo ya lo recibió en sistema y programará tu entrega.\n"
            "Escribe *hola* cuando necesites algo más. 🔥"
        )

    # ------------------------------------------------------------------
    # Consultas informativas y resolvedores
    # ------------------------------------------------------------------
    def _enviar_ultimos_pedidos(self, remitente, cliente):
        pedidos = self.db.consultar(
            """
            SELECT folio, total_pedido, estado_pedido,
                   DATE_FORMAT(fecha_registro, '%d/%m/%Y %H:%i') AS fecha
            FROM pedido
            WHERE id_cliente = %s
            ORDER BY id_pedido DESC
            LIMIT 4
            """,
            (cliente["id_cliente"],)
        )
        if not pedidos:
            cuerpo = "Aún no tienes pedidos registrados en *Alfa Gas*."
        else:
            lineas = ["📋 *Tus últimos pedidos en Alfa Gas:*\n"]
            for p in pedidos:
                lineas.append(
                    f"• *{p['folio']}* ({p['fecha']}) — *${float(p['total_pedido']):,.2f}* [{p['estado_pedido']}]"
                )
            cuerpo = "\n".join(lineas)

        self.wa.enviar_botones(
            remitente,
            cuerpo=cuerpo,
            botones=[
                ("menu_pedir", "Hacer pedido"),
                ("menu_principal", "Menú principal"),
            ]
        )

    def _enviar_precios(self, remitente):
        productos = self._obtener_productos_vigentes()
        if not productos:
            self.wa.enviar_texto(remitente, "No hay precios vigentes disponibles en este momento.")
            return
        lineas = ["💲 *Precios vigentes Alfa Gas:*\n"]
        for p in productos:
            unidad = "litro" if p["tipo_producto"] == "GAS_ESTACIONARIO" else "pieza"
            lineas.append(f"• {p['nombre_producto']}: *${float(p['precio_producto']):,.2f}* / {unidad}")

        self.wa.enviar_botones(
            remitente,
            cuerpo="\n".join(lineas),
            botones=[
                ("menu_pedir", "Hacer pedido"),
                ("menu_principal", "Menú principal"),
            ]
        )

    @staticmethod
    def _resolver_producto(productos, texto, aid):
        if aid.startswith("prod_"):
            try:
                pid = int(aid.replace("prod_", ""))
                for p in productos:
                    if p["id_producto"] == pid:
                        return p
            except ValueError:
                pass
        if texto.isdigit():
            idx = int(texto) - 1
            if 0 <= idx < len(productos):
                return productos[idx]
        t_low = texto.lower()
        for p in productos:
            if t_low and t_low in p["nombre_producto"].lower():
                return p
        return None

    @staticmethod
    def _resolver_municipio(municipios, texto, aid):
        if aid.startswith("mun_"):
            try:
                mid = int(aid.replace("mun_", ""))
                for m in municipios:
                    if m["id_municipio"] == mid:
                        return m
            except ValueError:
                pass
        if texto.isdigit():
            idx = int(texto) - 1
            if 0 <= idx < len(municipios):
                return municipios[idx]
        t_low = texto.lower()
        for m in municipios:
            if t_low and t_low in m["nombre_municipio"].lower():
                return m
        return None

    @staticmethod
    def _resolver_colonia(colonias, texto, aid):
        if aid.startswith("col_") and not aid.startswith("col_pag_"):
            try:
                cid = int(aid.replace("col_", ""))
                for c in colonias:
                    if c["id_colonia"] == cid:
                        return c
            except ValueError:
                pass
        if texto.isdigit():
            idx = int(texto) - 1
            if 0 <= idx < len(colonias):
                return colonias[idx]
        t_low = texto.lower()
        for c in colonias:
            if t_low and t_low in c["nombre_colonia"].lower():
                return c
        return None


def _extraer_entrada_mensaje(msg):
    """Extrae (texto, action_id) de mensajes de texto, botones interactivos, listas o botones de plantilla."""
    tipo = msg.get("type")
    if tipo == "text":
        return msg.get("text", {}).get("body", ""), None

    if tipo == "interactive":
        inter = msg.get("interactive", {})
        subtipo = inter.get("type")
        if subtipo == "button_reply":
            br = inter.get("button_reply", {})
            return br.get("title", ""), br.get("id", "")
        if subtipo == "list_reply":
            lr = inter.get("list_reply", {})
            return lr.get("title", ""), lr.get("id", "")

    if tipo == "button":
        # Respuesta a un botón rápido (Quick Reply) de una Plantilla aprobada de Meta
        btn = msg.get("button", {})
        texto = btn.get("text", "") or btn.get("payload", "")
        payload = btn.get("payload", "")
        return texto, payload if payload != texto else None

    return None, None


def _procesar_seguro(bot, remitente, cuerpo, action_id):
    """Corre el bot en un hilo y muestra en consola cualquier error que ocurra."""
    try:
        bot.procesar_mensaje(remitente, cuerpo, action_id=action_id)
    except Exception:
        print(f"[Bot] ERROR procesando mensaje de {remitente}:")
        traceback.print_exc()


def crear_servidor_flask():
    app = Flask(__name__)
    bot = BotWhatsAppAlfaGas()

    @app.route("/webhook", methods=["GET"])
    def verificar_webhook():
        bot.wa.recargar_config()
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge")

        if mode == "subscribe" and token == bot.wa.config.get("verify_token"):
            return challenge, 200
        return "Token de verificación inválido", 403

    @app.route("/webhook", methods=["POST"])
    def recibir_webhook():
        data = request.get_json(silent=True) or {}
        try:
            for entry in data.get("entry", []):
                for change in entry.get("changes", []):
                    value = change.get("value", {})

                    # 1. Actualización de estados de envío (sent / delivered / read / failed)
                    for st in value.get("statuses", []):
                        estado_raw = (st.get("status") or "").lower()
                        destinatario = st.get("recipient_id", "")
                        print(
                            f"[Webhook] estado={estado_raw} "
                            f"para={destinatario} errores={st.get('errors')}"
                        )
                        mapa_estados = {
                            "sent": "ENVIADO",
                            "delivered": "ENTREGADO",
                            "read": "LEIDO",
                            "failed": "FALLIDO"
                        }
                        estado_bd = mapa_estados.get(estado_raw)
                        tel_10 = bot.wa.normalizar_10_digitos(destinatario)
                        if estado_bd and tel_10:
                            try:
                                bot.db.ejecutar(
                                    """
                                    UPDATE notificacion n
                                    JOIN (
                                        SELECT n2.id_notificacion
                                        FROM notificacion n2
                                        JOIN cliente c ON c.id_cliente = n2.id_cliente
                                        WHERE c.telefono_whatsapp_cliente = %s
                                        ORDER BY n2.id_notificacion DESC
                                        LIMIT 1
                                    ) ult ON ult.id_notificacion = n.id_notificacion
                                    SET n.estado_envio = %s
                                    """,
                                    (tel_10, estado_bd)
                                )
                                _notificar_evento("notificacion_actualizada", {"telefono": tel_10, "estado": estado_bd})
                            except Exception as e_st:
                                print(f"[Webhook] Error actualizando estado de notificación: {e_st}")

                    # 2. Mensajes entrantes (texto, botones interactivos, listas y botones de plantilla)
                    for msg in value.get("messages", []):
                        remitente = msg.get("from", "")
                        tipo_msg = msg.get("type")
                        cuerpo, action_id = _extraer_entrada_mensaje(msg)

                        if cuerpo is not None or action_id is not None:
                            print(f"[Webhook] ({tipo_msg}) de {remitente}: texto={cuerpo!r} id={action_id!r}")
                            threading.Thread(
                                target=_procesar_seguro,
                                args=(bot, remitente, cuerpo, action_id),
                                daemon=True
                            ).start()
                        elif remitente:
                            print(f"[Webhook] mensaje no soportado ({tipo_msg}) de {remitente}")
                            threading.Thread(
                                target=bot.wa.enviar_texto,
                                args=(
                                    remitente,
                                    "Por el momento puedo atender texto y botones del menú 😊. Escribe *hola* para ver las opciones."
                                ),
                                daemon=True
                            ).start()
        except Exception as e:
            print(f"[Webhook WhatsApp] Error procesando evento: {e}")

        return jsonify({"status": "ok"}), 200

    return app


def iniciar_webhook_en_segundo_plano(puerto=5000):
    """Arranca Flask en un hilo daemon para no bloquear la interfaz CustomTkinter."""
    app = crear_servidor_flask()

    def _correr():
        try:
            app.run(host="0.0.0.0", port=puerto, debug=False, use_reloader=False)
        except OSError as e:
            print(f"[Webhook WhatsApp] No se pudo abrir el puerto {puerto}: {e}")

    hilo = threading.Thread(target=_correr, daemon=True)
    hilo.start()
    return hilo


if __name__ == "__main__":
    servidor = crear_servidor_flask()
    servidor.run(host="0.0.0.0", port=5000, debug=True)
