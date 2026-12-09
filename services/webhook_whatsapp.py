import threading
import traceback
from flask import Flask, request, jsonify
from core.database import BaseDatosLocal
from services.whatsapp_service import WhatsAppService


class BotWhatsAppAlfaGas:
    """Máquina de estados conversacional conectada a faair_alfa_gas."""

    def __init__(self):
        self.db = BaseDatosLocal()
        self.wa = WhatsAppService()
        self.sesiones = {}

    def _obtener_cliente(self, tel_10):
        filas = self.db.consultar(
            """
            SELECT c.id_cliente, c.id_sucursal, c.nombre_cliente,
                   c.telefono_whatsapp_cliente, c.estado_cliente,
                   d.id_direccion, d.calle, d.num_exterior, d.num_interior,
                   d.referencias, col.nombre_colonia, m.nombre_municipio
            FROM cliente c
            LEFT JOIN direccion d
                ON d.id_cliente = c.id_cliente AND d.direccion_recurrente_cliente = 1
            LEFT JOIN colonia col ON col.id_colonia = d.id_colonia
            LEFT JOIN municipio m ON m.id_municipio = col.id_municipio
            WHERE c.telefono_whatsapp_cliente = %s
            LIMIT 1
            """,
            (tel_10,)
        )
        return filas[0] if filas else None

    def _obtener_colonias(self):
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

    def _generar_folio_siguiente(self):
        res = self.db.consultar("SELECT COALESCE(MAX(id_pedido), 0) + 1 AS sig FROM pedido")
        num = int(res[0]["sig"]) if res else 1
        while True:
            folio = f"PED-{num:04d}"
            existe = self.db.consultar("SELECT 1 FROM pedido WHERE folio = %s", (folio,))
            if not existe:
                return folio
            num += 1

    def _menu_principal_texto(self, cliente):
        dir_txt = "Sin dirección registrada"
        if cliente.get("calle"):
            dir_txt = f"{cliente['calle']} #{cliente['num_exterior']}, Col. {cliente['nombre_colonia']}"
        return (
            f"¡Hola, *{cliente['nombre_cliente']}*! 👋 Bienvenido a *Alfa Gas* 🔥\n"
            f"📍 Dirección registrada: _{dir_txt}_\n\n"
            "Escribe el número de la opción que deseas:\n"
            "*1.* 🛒 Hacer un pedido de gas\n"
            "*2.* 📋 Ver mis últimos pedidos\n"
            "*3.* 💲 Consultar precios vigentes\n"
            "*4.* 📍 Actualizar mi dirección"
        )

    def procesar_mensaje(self, remitente_raw, texto_raw):
        tel_10 = self.wa.normalizar_10_digitos(remitente_raw)
        texto = (texto_raw or "").strip()
        if not tel_10 or not texto:
            return

        cmd = texto.lower()
        if cmd in ("menu", "menú", "inicio", "cancelar", "salir", "0"):
            self.sesiones.pop(tel_10, None)

        cliente = self._obtener_cliente(tel_10)
        estado_sesion = self.sesiones.get(tel_10)

        # --------------------------------------------------------------
        # 1. FLUJO DE REGISTRO (Cliente nuevo, PENDIENTE_REGISTRO o cambio de dirección)
        # --------------------------------------------------------------
        if not cliente or cliente["estado_cliente"] == "PENDIENTE_REGISTRO" or (
            estado_sesion and estado_sesion.get("flujo") == "REGISTRO"
        ):
            respuesta = self._manejar_registro(tel_10, cliente, texto)
            self.wa.enviar_texto(remitente_raw, respuesta)
            return

        if cliente["estado_cliente"] in ("INACTIVO", "BAJA"):
            self.wa.enviar_texto(
                remitente_raw,
                "Tu cuenta se encuentra inactiva actualmente. Comunícate con la sucursal de *Alfa Gas* para reactivarla."
            )
            return

        # --------------------------------------------------------------
        # 2. SI NO HAY FLUJO ACTIVO, INTERPRETAR MENÚ PRINCIPAL
        # --------------------------------------------------------------
        if not estado_sesion:
            if cmd in ("1", "pedir", "pedido", "gas", "comprar"):
                if not cliente.get("id_direccion"):
                    self.sesiones[tel_10] = {"flujo": "REGISTRO", "paso": "COLONIA", "nombre": cliente["nombre_cliente"]}
                    respuesta = self._texto_lista_colonias(cliente["nombre_cliente"])
                else:
                    productos = self._obtener_productos_vigentes()
                    if not productos:
                        respuesta = "Por el momento no hay productos con precio vigente configurados."
                    else:
                        self.sesiones[tel_10] = {
                            "flujo": "PEDIDO",
                            "paso": "PRODUCTO",
                            "productos": productos
                        }
                        lineas = ["🛒 *¿Qué producto deseas pedir hoy?*\n"]
                        for idx, p in enumerate(productos, start=1):
                            unidad = "litro" if p["tipo_producto"] == "GAS_ESTACIONARIO" else "pza"
                            lineas.append(f"*{idx}.* {p['nombre_producto']} — *${float(p['precio_producto']):.2f}* / {unidad}")
                        lineas.append("\nResponde con el *número* del producto (o escribe *0* para volver).")
                        respuesta = "\n".join(lineas)
            elif cmd in ("2", "pedidos", "historial", "estatus"):
                respuesta = self._consultar_ultimos_pedidos(cliente["id_cliente"])
            elif cmd in ("3", "precios", "precio"):
                respuesta = self._consultar_precios_texto()
            elif cmd in ("4", "direccion", "dirección"):
                self.sesiones[tel_10] = {
                    "flujo": "REGISTRO",
                    "paso": "COLONIA",
                    "nombre": cliente["nombre_cliente"],
                    "solo_direccion": True
                }
                respuesta = self._texto_lista_colonias(cliente["nombre_cliente"])
            else:
                respuesta = self._menu_principal_texto(cliente)

            self.wa.enviar_texto(remitente_raw, respuesta)
            return

        # --------------------------------------------------------------
        # 3. FLUJO DE CREACIÓN DE PEDIDO
        # --------------------------------------------------------------
        if estado_sesion.get("flujo") == "PEDIDO":
            respuesta = self._manejar_pedido(tel_10, cliente, texto)
            self.wa.enviar_texto(remitente_raw, respuesta)

    def _texto_lista_colonias(self, nombre):
        colonias = self._obtener_colonias()
        lineas = [f"📍 Muy bien *{nombre}*, selecciona tu *colonia* escribiendo su número:\n"]
        for idx, c in enumerate(colonias, start=1):
            lineas.append(f"*{idx}.* {c['nombre_colonia']} ({c['nombre_municipio']}, CP {c['codigo_postal']})")
        return "\n".join(lineas)

    def _manejar_registro(self, tel_10, cliente, texto):
        sesion = self.sesiones.get(tel_10)

        if not sesion:
            nombre_actual = cliente["nombre_cliente"] if cliente else ""
            if nombre_actual:
                self.sesiones[tel_10] = {"flujo": "REGISTRO", "paso": "COLONIA", "nombre": nombre_actual}
                return (
                    f"¡Hola, *{nombre_actual}*! 👋 Vemos que aún falta completar tu dirección en *Alfa Gas* 🔥\n\n"
                    + self._texto_lista_colonias(nombre_actual)
                )
            self.sesiones[tel_10] = {"flujo": "REGISTRO", "paso": "NOMBRE"}
            return (
                "¡Hola! Bienvenido a *Alfa Gas* 🔥\n"
                "Para darte de alta y tomar tus pedidos por WhatsApp, dime por favor tu *nombre completo*:"
            )

        paso = sesion.get("paso")

        if paso == "NOMBRE":
            if len(texto) < 3:
                return "Por favor escribe tu nombre completo (mínimo 3 letras):"
            sesion["nombre"] = texto
            sesion["paso"] = "COLONIA"
            return self._texto_lista_colonias(texto)

        if paso == "COLONIA":
            colonias = self._obtener_colonias()
            if not texto.isdigit() or not (1 <= int(texto) <= len(colonias)):
                return f"Por favor responde únicamente con un número del *1* al *{len(colonias)}*."
            col_elegida = colonias[int(texto) - 1]
            sesion["id_colonia"] = col_elegida["id_colonia"]
            sesion["nombre_colonia"] = col_elegida["nombre_colonia"]
            sesion["paso"] = "CALLE"
            return f"Colonia *{col_elegida['nombre_colonia']}* seleccionada ✅\n\nAhora escribe el nombre de tu *calle*:"

        if paso == "CALLE":
            if len(texto) < 2:
                return "Escribe el nombre de tu calle por favor:"
            sesion["calle"] = texto
            sesion["paso"] = "NUM_EXT"
            return "Escribe el *número exterior* de tu domicilio (ej. `104` o `S/N`):"

        if paso == "NUM_EXT":
            sesion["num_exterior"] = texto[:10]
            sesion["paso"] = "REFERENCIAS"
            return "Por último, escribe alguna *referencia* para ubicar tu domicilio (ej. _portón café, frente al parque_) o escribe *ninguna*:"

        if paso == "REFERENCIAS":
            referencias = None if texto.lower() in ("ninguna", "no", "sin referencias", "-") else texto[:255]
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
                    INSERT INTO cliente (id_sucursal, nombre_cliente, telefono_whatsapp_cliente, estado_cliente, acepta_notificaciones)
                    VALUES (1, %s, %s, 'ACTIVO', 1)
                    """,
                    (nombre, tel_10)
                )

            self.db.ejecutar(
                """
                INSERT INTO direccion (id_colonia, id_cliente, direccion_recurrente_cliente, calle, num_exterior, referencias)
                VALUES (%s, %s, 1, %s, %s, %s)
                """,
                (id_colonia, id_cliente, calle, num_ext, referencias)
            )

            self.sesiones.pop(tel_10, None)
            cliente_actualizado = self._obtener_cliente(tel_10)
            return (
                "✅ *¡Registro completado con éxito!*\n\n"
                + self._menu_principal_texto(cliente_actualizado)
            )

        self.sesiones.pop(tel_10, None)
        return "Escribe *hola* para volver al menú principal."

    def _manejar_pedido(self, tel_10, cliente, texto):
        sesion = self.sesiones[tel_10]
        paso = sesion.get("paso")

        if paso == "PRODUCTO":
            productos = sesion["productos"]
            if not texto.isdigit() or not (1 <= int(texto) <= len(productos)):
                return f"Elige una opción válida del *1* al *{len(productos)}* (o escribe *0* para cancelar):"
            prod = productos[int(texto) - 1]
            sesion["producto"] = prod
            sesion["paso"] = "CANTIDAD"
            if prod["tipo_producto"] == "GAS_ESTACIONARIO":
                return (
                    f"Seleccionaste: *{prod['nombre_producto']}* (${float(prod['precio_producto']):.2f}/L)\n\n"
                    "¿Cuántos *litros* deseas pedir? (Escribe solo el número, por ejemplo: `100`):"
                )
            return (
                f"Seleccionaste: *{prod['nombre_producto']}* (${float(prod['precio_producto']):.2f} c/u)\n\n"
                "¿Cuántos *cilindros* necesitas? (Escribe solo el número, por ejemplo: `1`):"
            )

        if paso == "CANTIDAD":
            try:
                cantidad = round(float(texto.replace(",", ".")), 2)
            except ValueError:
                return "Por favor escribe una cantidad numérica válida (ejemplo: `80` o `1`):"

            if cantidad <= 0 or cantidad > 5000:
                return "Ingresa una cantidad mayor a 0 y menor a 5,000:"

            sesion["cantidad"] = cantidad
            sesion["paso"] = "PAGO"
            return (
                "💳 ¿Cuál será tu *método de pago*?\n\n"
                "*1.* 💵 Efectivo\n"
                "*2.* 💳 Tarjeta"
            )

        if paso == "PAGO":
            if texto.lower() in ("1", "efectivo"):
                metodo = "EFECTIVO"
            elif texto.lower() in ("2", "tarjeta"):
                metodo = "TARJETA"
            else:
                return "Responde *1* para Efectivo o *2* para Tarjeta:"

            sesion["metodo_pago"] = metodo
            sesion["paso"] = "CONFIRMAR"

            prod = sesion["producto"]
            cant = sesion["cantidad"]
            precio = float(prod["precio_producto"])
            total = round(cant * precio, 2)
            unidad = "L" if prod["tipo_producto"] == "GAS_ESTACIONARIO" else "pza(s)"
            dir_txt = f"{cliente['calle']} #{cliente['num_exterior']}, Col. {cliente['nombre_colonia']}"

            return (
                "📋 *RESUMEN DE TU PEDIDO*\n"
                "────────────────────\n"
                f"• *Producto:* {prod['nombre_producto']}\n"
                f"• *Cantidad:* {cant:g} {unidad}\n"
                f"• *Precio unitario:* ${precio:.2f}\n"
                f"• *Total estimado:* *${total:,.2f}*\n"
                f"• *Método de pago:* {metodo}\n"
                f"• *Entrega en:* {dir_txt}\n"
                "────────────────────\n"
                "Responde *1* para *Confirmar pedido ✅* o *2* para *Cancelar ❌*:"
            )

        if paso == "CONFIRMAR":
            if texto.lower() in ("2", "no", "cancelar"):
                self.sesiones.pop(tel_10, None)
                return "❌ Pedido cancelado.\n\n" + self._menu_principal_texto(cliente)

            if texto.lower() not in ("1", "si", "sí", "confirmar"):
                return "Responde *1* para Confirmar tu pedido o *2* para Cancelarlo:"

            prod = sesion["producto"]
            cant = sesion["cantidad"]
            precio = float(prod["precio_producto"])
            metodo = sesion["metodo_pago"]
            folio = self._generar_folio_siguiente()

            id_pedido = self.db.ejecutar(
                """
                INSERT INTO pedido (
                    folio, id_cliente, id_sucursal, id_direccion_entrega,
                    metodo_pago, estado_pedido, origen_pedido
                )
                VALUES (%s, %s, %s, %s, %s, 'REGISTRADO', 'WHATSAPP')
                """,
                (folio, cliente["id_cliente"], cliente["id_sucursal"], cliente["id_direccion"], metodo)
            )

            if not id_pedido:
                self.sesiones.pop(tel_10, None)
                return "⚠️ Ocurrió un problema al guardar tu pedido. Inténtalo de nuevo en un momento."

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

            total = round(cant * precio, 2)
            self.sesiones.pop(tel_10, None)
            return (
                "🎉 *¡Tu pedido ha sido registrado!*\n\n"
                f"🧾 *Folio:* `{folio}`\n"
                f"💰 *Total:* *${total:,.2f}* ({metodo})\n"
                "🚚 Nuestro equipo ya lo recibió en sistema y lo enviará a tu domicilio.\n\n"
                "Escribe *hola* cuando necesites algo más."
            )

        self.sesiones.pop(tel_10, None)
        return self._menu_principal_texto(cliente)

    def _consultar_ultimos_pedidos(self, id_cliente):
        pedidos = self.db.consultar(
            """
            SELECT folio, total_pedido, estado_pedido,
                   DATE_FORMAT(fecha_registro, '%d/%m/%Y %H:%i') AS fecha
            FROM pedido
            WHERE id_cliente = %s
            ORDER BY id_pedido DESC
            LIMIT 4
            """,
            (id_cliente,)
        )
        if not pedidos:
            return "Aún no tienes pedidos registrados.\n\nEscribe *1* para hacer tu primer pedido."

        lineas = ["📋 *Tus últimos pedidos en Alfa Gas:*\n"]
        for p in pedidos:
            lineas.append(
                f"• *{p['folio']}* ({p['fecha']}) — *${float(p['total_pedido']):,.2f}* [{p['estado_pedido']}]"
            )
        lineas.append("\nEscribe *1* para hacer un nuevo pedido o *hola* para volver al menú.")
        return "\n".join(lineas)

    def _consultar_precios_texto(self):
        productos = self._obtener_productos_vigentes()
        if not productos:
            return "No hay precios vigentes disponibles en este momento."
        lineas = ["💲 *Precios vigentes Alfa Gas:*\n"]
        for p in productos:
            unidad = "litro" if p["tipo_producto"] == "GAS_ESTACIONARIO" else "pieza"
            lineas.append(f"• {p['nombre_producto']}: *${float(p['precio_producto']):.2f}* / {unidad}")
        lineas.append("\nEscribe *1* si deseas hacer un pedido.")
        return "\n".join(lineas)


def _procesar_seguro(bot, remitente, cuerpo):
    """Corre el bot en un hilo y muestra en consola cualquier error que ocurra."""
    try:
        bot.procesar_mensaje(remitente, cuerpo)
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
                            except Exception as e_st:
                                print(f"[Webhook] Error actualizando estado de notificación: {e_st}")
                    for msg in value.get("messages", []):
                        remitente = msg.get("from", "")
                        tipo_msg = msg.get("type")
                        if tipo_msg == "text":
                            cuerpo = msg.get("text", {}).get("body", "")
                            print(f"[Webhook] mensaje de {remitente}: {cuerpo}")
                            threading.Thread(
                                target=_procesar_seguro,
                                args=(bot, remitente, cuerpo),
                                daemon=True
                            ).start()
                        elif remitente:
                            print(f"[Webhook] mensaje no texto ({tipo_msg}) de {remitente}")
                            threading.Thread(
                                target=bot.wa.enviar_texto,
                                args=(
                                    remitente,
                                    "Por el momento solo puedo leer mensajes de texto 😊. Escribe *hola* para ver el menú principal."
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