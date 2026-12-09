import os
import json
import re
import requests
from core.excepciones import ValidacionError, WhatsAppConfigError
from core.paths import CONFIG_DIR, WHATSAPP_CONFIG_PATH


class WhatsAppService:
    """Servicio POO para enviar mensajes mediante WhatsApp Cloud API (Meta)."""

    def __init__(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        self.ruta_config = WHATSAPP_CONFIG_PATH
        self.config = self._cargar_o_crear_config()

    def _cargar_o_crear_config(self):
        # El token NO se escribe aquí: se guarda solo en whatsapp_config.json
        # (que no debe subirse a GitHub) o desde la pantalla de Ajustes.
        config_default = {
            "phone_number_id": "1477027838828799",
            "numero_visible": "+1 555 164 5165",
            "access_token": "",
            "verify_token": "alfagas_verify_2026",
            "api_version": "v25.0",
            "puerto_webhook": 5000,
            "telefono_prueba": "",
            "plantilla_recordatorio": "recordatorio_recarga_alfagas",
            "idioma_plantilla": "es_MX"
        }
        if not os.path.exists(self.ruta_config):
            self.guardar_config(config_default)
            return config_default

        try:
            with open(self.ruta_config, "r", encoding="utf-8") as f:
                datos = json.load(f)
            for k, v in config_default.items():
                datos.setdefault(k, v)
            return datos
        except Exception:
            return config_default

    def guardar_config(self, nueva_config):
        self.config = nueva_config
        with open(self.ruta_config, "w", encoding="utf-8") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)

    def recargar_config(self):
        self.config = self._cargar_o_crear_config()

    @staticmethod
    def normalizar_10_digitos(telefono):
        """Extrae los últimos 10 dígitos para empatar con la columna varchar(10) de MySQL."""
        solo_digitos = re.sub(r"\D", "", str(telefono or ""))
        return solo_digitos[-10:] if len(solo_digitos) >= 10 else solo_digitos

    @staticmethod
    def formatear_para_meta(telefono):
        """Convierte un número mexicano de 10 dígitos (ej. 4492239955) al formato E.164 (524492239955)."""
        solo_digitos = re.sub(r"\D", "", str(telefono or ""))
        if len(solo_digitos) == 10:
            return f"52{solo_digitos}"
        if len(solo_digitos) == 13 and solo_digitos.startswith("521"):
            return f"52{solo_digitos[3:]}"
        return solo_digitos

    @staticmethod
    def _alternar_formato_mexico(destino_meta):
        """Devuelve el formato alterno de México (52 <-> 521) si aplica."""
        if len(destino_meta) == 12 and destino_meta.startswith("52"):
            return f"521{destino_meta[2:]}"
        if len(destino_meta) == 13 and destino_meta.startswith("521"):
            return f"52{destino_meta[3:]}"
        return None

    def validar_configuracion(self):
        """Valida la configuración de Meta y lanza WhatsAppConfigError si falta algún dato."""
        self.recargar_config()
        token = self.config.get("access_token", "").strip()
        phone_id = self.config.get("phone_number_id", "").strip()
        version = self.config.get("api_version", "v25.0").strip()

        if not token or not phone_id:
            raise WhatsAppConfigError("Falta configurar el Token de acceso o el Phone Number ID.")
        return token, phone_id, version

    def _enviar_payload(self, telefono_destino, payload):
        """Valida configuración/destino y envía el payload a WhatsApp Cloud API."""
        try:
            token, phone_id, version = self.validar_configuracion()
            destino_meta = self.formatear_para_meta(telefono_destino)
            if len(destino_meta) < 10:
                raise ValidacionError("El número de teléfono destino no es válido.")
        except WhatsAppConfigError as e:
            print(f"[WhatsApp] ERROR: {e}")
            return False, str(e), None
        except ValidacionError as e:
            print(f"[WhatsApp] ERROR: número destino no válido: {telefono_destino!r}")
            return False, str(e), None

        url = f"https://graph.facebook.com/{version}/{phone_id}/messages"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        destinos_intentar = [destino_meta]
        alterno = self._alternar_formato_mexico(destino_meta)
        if alterno:
            destinos_intentar.append(alterno)

        detalle = "No se pudo enviar el mensaje."
        for idx, destino_actual in enumerate(destinos_intentar):
            payload_final = dict(payload)
            payload_final["messaging_product"] = "whatsapp"
            payload_final["to"] = destino_actual

            print(f"[WhatsApp] Enviando ({payload_final.get('type')}) a {destino_actual} ...")
            try:
                resp = requests.post(url, headers=headers, json=payload_final, timeout=15)
                try:
                    data = resp.json()
                except ValueError:
                    data = {"respuesta_cruda": resp.text}

                # Log del resultado real de Meta (sin imprimir el token)
                print(f"[WhatsApp] to={destino_actual} status={resp.status_code} resp={data}")

                if resp.status_code in (200, 201):
                    msg_id = data.get("messages", [{}])[0].get("id")
                    return True, "Mensaje enviado correctamente.", msg_id

                err = data.get("error", {}) if isinstance(data, dict) else {}
                # Si Meta reporta 131030 y tenemos formato alterno de México (52 <-> 521), reintentar
                if err.get("code") == 131030 and idx + 1 < len(destinos_intentar):
                    continue

                detalle = err.get("message", str(data))
                if err.get("code") == 190:
                    detalle = "El Token temporal de Meta expiró (dura 24 h). Genera uno nuevo en Meta y actualízalo en Ajustes."
                elif err.get("code") == 131047:
                    detalle = "Pasaron más de 24 h desde el último mensaje del cliente. Pídele que escriba primero o envía una plantilla aprobada."
                elif err.get("code") == 131030:
                    detalle = "El número no está en la lista de destinatarios permitidos de Meta (modo de prueba)."
                elif err.get("code") == 132001:
                    detalle = "La plantilla de WhatsApp no existe o no está aprobada para ese idioma en Meta."
                return False, detalle, None
            except requests.RequestException as e:
                print(f"[WhatsApp] ERROR de conexión con Meta: {e}")
                return False, f"Error de conexión con Meta: {e}", None

        return False, detalle, None

    def enviar_texto(self, telefono_destino, mensaje):
        """Envía un mensaje de texto libre dentro de la ventana de 24 horas."""
        payload = {
            "type": "text",
            "text": {"body": mensaje}
        }
        return self._enviar_payload(telefono_destino, payload)

    def enviar_plantilla(self, telefono_destino, nombre_plantilla="hello_world", idioma="en_US", componentes=None):
        """Envía una plantilla aprobada por Meta (sirve fuera de la ventana de 24 horas)."""
        template_obj = {
            "name": nombre_plantilla,
            "language": {"code": idioma}
        }
        if componentes:
            template_obj["components"] = componentes

        payload = {
            "type": "template",
            "template": template_obj
        }
        return self._enviar_payload(telefono_destino, payload)

    def enviar_botones(self, telefono_destino, cuerpo, botones, encabezado=None, pie=None):
        """Envía un mensaje interactivo con hasta 3 botones de respuesta rápida (Reply Buttons).

        Args:
            telefono_destino: Teléfono del cliente (10 dígitos o E.164).
            cuerpo: Texto principal del mensaje (máx. 1024 caracteres).
            botones: Lista de tuplas (id_boton, titulo) o dicts {"id": ..., "title": ...}. Máx. 3 botones, título máx. 20 chars.
            encabezado: Texto opcional de encabezado (máx. 60 chars).
            pie: Texto opcional de pie de mensaje (máx. 60 chars).
        """
        lista_botones = []
        for item in botones[:3]:
            if isinstance(item, dict):
                btn_id = str(item["id"])[:256]
                btn_title = str(item["title"]).strip()[:20]
            else:
                btn_id = str(item[0])[:256]
                btn_title = str(item[1]).strip()[:20]
            lista_botones.append({
                "type": "reply",
                "reply": {
                    "id": btn_id,
                    "title": btn_title
                }
            })

        interactive_obj = {
            "type": "button",
            "body": {"text": str(cuerpo)[:1024]},
            "action": {"buttons": lista_botones}
        }
        if encabezado:
            interactive_obj["header"] = {"type": "text", "text": str(encabezado)[:60]}
        if pie:
            interactive_obj["footer"] = {"text": str(pie)[:60]}

        payload = {
            "type": "interactive",
            "interactive": interactive_obj
        }
        return self._enviar_payload(telefono_destino, payload)

    def enviar_lista(self, telefono_destino, cuerpo, texto_boton, secciones, encabezado=None, pie=None):
        """Envía un mensaje interactivo de Lista (hasta 10 filas totales repartidas en secciones).

        Args:
            telefono_destino: Teléfono del cliente.
            cuerpo: Texto principal del mensaje (máx. 1024 chars).
            texto_boton: Etiqueta del botón que abre la lista (máx. 20 chars).
            secciones: Lista de dicts {"title": "...", "rows": [{"id": "...", "title": "...", "description": "..."}]}.
            encabezado: Texto opcional de encabezado (máx. 60 chars).
            pie: Texto opcional de pie (máx. 60 chars).
        """
        secciones_limpias = []
        filas_restantes = 10
        for sec in secciones:
            if filas_restantes <= 0:
                break
            filas_sec = []
            for fila in sec.get("rows", []):
                if filas_restantes <= 0:
                    break
                row_obj = {
                    "id": str(fila["id"])[:200],
                    "title": str(fila["title"]).strip()[:24]
                }
                desc = str(fila.get("description") or "").strip()
                if desc:
                    row_obj["description"] = desc[:72]
                filas_sec.append(row_obj)
                filas_restantes -= 1
            if filas_sec:
                sec_obj = {"rows": filas_sec}
                titulo_sec = str(sec.get("title") or "").strip()
                if titulo_sec:
                    sec_obj["title"] = titulo_sec[:24]
                secciones_limpias.append(sec_obj)

        interactive_obj = {
            "type": "list",
            "body": {"text": str(cuerpo)[:1024]},
            "action": {
                "button": str(texto_boton).strip()[:20],
                "sections": secciones_limpias
            }
        }
        if encabezado:
            interactive_obj["header"] = {"type": "text", "text": str(encabezado)[:60]}
        if pie:
            interactive_obj["footer"] = {"text": str(pie)[:60]}

        payload = {
            "type": "interactive",
            "interactive": interactive_obj
        }
        return self._enviar_payload(telefono_destino, payload)

    def enviar_plantilla_recordatorio(self, telefono_destino, nombre_cliente, fecha_agotamiento, cantidad_sugerida):
        """Envía la plantilla configurada de recordatorio de recarga (fuera de 24 h).

        Parámetros del cuerpo de la plantilla:
            {{1}} = Nombre del cliente
            {{2}} = Fecha estimada de agotamiento
            {{3}} = Recarga sugerida (ej. '120 L de Gas LP Estacionario')
        """
        self.recargar_config()
        nombre_tpl = (self.config.get("plantilla_recordatorio") or "recordatorio_recarga_alfagas").strip()
        idioma = (self.config.get("idioma_plantilla") or "es_MX").strip()

        if nombre_tpl == "hello_world":
            return self.enviar_plantilla(telefono_destino, nombre_plantilla="hello_world", idioma="en_US")

        componentes = [
            {
                "type": "body",
                "parameters": [
                    {"type": "text", "text": str(nombre_cliente)[:60]},
                    {"type": "text", "text": str(fecha_agotamiento)[:40]},
                    {"type": "text", "text": str(cantidad_sugerida)[:80]},
                ]
            }
        ]
        return self.enviar_plantilla(
            telefono_destino,
            nombre_plantilla=nombre_tpl,
            idioma=idioma,
            componentes=componentes
        )

    def enviar_recordatorio_interactivo(self, telefono_destino, nombre_cliente, fecha_agotamiento, cantidad_sugerida):
        """Envía un recordatorio interactivo con botones rápidos (dentro de la ventana de 24 h)."""
        cuerpo = (
            f"¡Hola, *{nombre_cliente}*! 👋\n\n"
            f"Según tu consumo habitual en *Alfa Gas*, estimamos que tu gas podría agotarse "
            f"alrededor del *{fecha_agotamiento}*.\n"
            f"📦 Recarga sugerida: *{cantidad_sugerida}*\n\n"
            "¿Deseas programar tu pedido ahora?"
        )
        return self.enviar_botones(
            telefono_destino,
            cuerpo=cuerpo,
            botones=[
                ("rec_pedir_ahora", "Pedir ahora"),
                ("rec_ahora_no", "Ahora no"),
            ],
            encabezado="🔥 Recordatorio Alfa Gas",
            pie="Toca una opción para continuar"
        )
