"""Motor de predicción de agotamiento y probabilidad de recompra usando Naive Bayes.

Implementación en Python puro (Gaussiano + Categórico con suavizado de Laplace)
conectada directamente a la base de datos MySQL `faair_alfa_gas`.
"""

import math
from datetime import date, datetime, timedelta
from core.database import BaseDatosLocal


class ModeloNaiveBayesRecompra:
    """Clasificador Naive Bayes híbrido (Gaussiano + Categórico) para probabilidad de recompra.

    Estima P(RECOMPRA_PROXIMA = 1 | características_cliente) usando:
      - Variables continuas (distribución Gaussiana):
          * ratio_ciclo: días transcurridos / promedio_dias_consumo
          * regularidad: consistencia del intervalo de consumo (0..1)
          * volumen_pedidos: historial normalizado de pedidos (0..1)
      - Variables categóricas (suavizado de Laplace alpha=1.0):
          * respuesta_recordatorio: 'ACEPTO', 'RECHAZO', 'SIN_RESPUESTA'
          * tasa_cumplimiento: 'ALTA', 'MEDIA', 'BAJA'
          * origen_frecuente: 'WHATSAPP', 'ADMIN'
    """

    FEATURES_CONTINUAS = ("ratio_ciclo", "regularidad", "volumen_pedidos")
    FEATURES_CATEGORICAS = {
        "respuesta_recordatorio": ("ACEPTO", "RECHAZO", "SIN_RESPUESTA"),
        "tasa_cumplimiento": ("ALTA", "MEDIA", "BAJA"),
        "origen_frecuente": ("WHATSAPP", "ADMIN"),
    }

    # Priors débiles de dominio para evitar probabilidades degeneradas cuando la BD tiene pocos datos
    _PRIORS_DOMINIO = [
        # Clase 1: Cliente próximo o listo para recomprar
        ({"ratio_ciclo": 1.05, "regularidad": 0.85, "volumen_pedidos": 0.40,
          "respuesta_recordatorio": "ACEPTO", "tasa_cumplimiento": "ALTA", "origen_frecuente": "WHATSAPP"}, 1),
        ({"ratio_ciclo": 0.90, "regularidad": 0.75, "volumen_pedidos": 0.30,
          "respuesta_recordatorio": "SIN_RESPUESTA", "tasa_cumplimiento": "ALTA", "origen_frecuente": "WHATSAPP"}, 1),
        ({"ratio_ciclo": 1.25, "regularidad": 0.80, "volumen_pedidos": 0.50,
          "respuesta_recordatorio": "ACEPTO", "tasa_cumplimiento": "ALTA", "origen_frecuente": "ADMIN"}, 1),
        ({"ratio_ciclo": 0.80, "regularidad": 0.70, "volumen_pedidos": 0.30,
          "respuesta_recordatorio": "SIN_RESPUESTA", "tasa_cumplimiento": "MEDIA", "origen_frecuente": "WHATSAPP"}, 1),
        # Clase 0: Cliente aún lejos de agotamiento o con baja probabilidad inmediata
        ({"ratio_ciclo": 0.20, "regularidad": 0.70, "volumen_pedidos": 0.20,
          "respuesta_recordatorio": "SIN_RESPUESTA", "tasa_cumplimiento": "ALTA", "origen_frecuente": "ADMIN"}, 0),
        ({"ratio_ciclo": 0.35, "regularidad": 0.50, "volumen_pedidos": 0.20,
          "respuesta_recordatorio": "RECHAZO", "tasa_cumplimiento": "MEDIA", "origen_frecuente": "WHATSAPP"}, 0),
        ({"ratio_ciclo": 0.50, "regularidad": 0.40, "volumen_pedidos": 0.10,
          "respuesta_recordatorio": "RECHAZO", "tasa_cumplimiento": "BAJA", "origen_frecuente": "ADMIN"}, 0),
        ({"ratio_ciclo": 0.15, "regularidad": 0.60, "volumen_pedidos": 0.30,
          "respuesta_recordatorio": "SIN_RESPUESTA", "tasa_cumplimiento": "MEDIA", "origen_frecuente": "WHATSAPP"}, 0),
    ]

    def __init__(self, alpha=1.0, var_min=0.14):
        self.alpha = float(alpha)
        self.var_min = float(var_min)
        self.priors = {0: 0.5, 1: 0.5}
        self.stats_continuas = {0: {}, 1: {}}
        self.probs_categoricas = {0: {}, 1: {}}
        self.total_muestras = 0

    def entrenar(self, muestras_reales):
        """Entrena los parámetros de Naive Bayes combinando muestras reales de BD + priors débiles."""
        dataset = list(self._PRIORS_DOMINIO) + list(muestras_reales or [])
        self.total_muestras = len(muestras_reales or [])

        por_clase = {0: [], 1: []}
        for features, etiqueta in dataset:
            clase = 1 if int(etiqueta) == 1 else 0
            por_clase[clase].append(features)

        total = len(dataset)
        for clase in (0, 1):
            filas = por_clase[clase]
            n_c = len(filas)
            # Prior de clase con suavizado de Laplace
            self.priors[clase] = (n_c + self.alpha) / (total + 2.0 * self.alpha)

            # Parámetros Gaussianos (media y varianza) para variables continuas
            self.stats_continuas[clase] = {}
            for feat in self.FEATURES_CONTINUAS:
                valores = [float(f.get(feat, 0.0)) for f in filas]
                media = sum(valores) / len(valores) if valores else 0.5
                if len(valores) > 1:
                    varianza = sum((v - media) ** 2 for v in valores) / len(valores)
                else:
                    varianza = self.var_min
                self.stats_continuas[clase][feat] = (media, max(varianza, self.var_min))

            # Probabilidades condicionales con suavizado de Laplace para categóricas
            self.probs_categoricas[clase] = {}
            for feat, dominio in self.FEATURES_CATEGORICAS.items():
                k = len(dominio)
                conteos = {val: 0 for val in dominio}
                for f in filas:
                    val = f.get(feat)
                    if val in conteos:
                        conteos[val] += 1
                self.probs_categoricas[clase][feat] = {
                    val: (conteos[val] + self.alpha) / (n_c + self.alpha * k)
                    for val in dominio
                }

    @staticmethod
    def _log_gaussiana(x, media, varianza):
        return -0.5 * math.log(2.0 * math.pi * varianza) - ((x - media) ** 2) / (2.0 * varianza)

    def predecir_probabilidad(self, features):
        """Devuelve la probabilidad posterior P(RECOMPRA=1 | x) en porcentaje (5.00 .. 98.50)."""
        log_scores = {}
        for clase in (0, 1):
            score = math.log(max(self.priors[clase], 1e-9))

            for feat in self.FEATURES_CONTINUAS:
                media, varianza = self.stats_continuas[clase][feat]
                # Acotar ratio_ciclo extremo para evitar que la cola Gaussiana invierta la curva
                val = float(features.get(feat, media))
                if feat == "ratio_ciclo":
                    val = max(0.0, min(val, 1.85))
                score += self._log_gaussiana(val, media, varianza)

            for feat, dominio in self.FEATURES_CATEGORICAS.items():
                val = features.get(feat)
                tabla_p = self.probs_categoricas[clase][feat]
                prob_cat = tabla_p.get(val, 1.0 / len(dominio))
                score += math.log(max(prob_cat, 1e-9))

            log_scores[clase] = score

        # Softmax estable (log-sum-exp)
        m = max(log_scores[0], log_scores[1])
        exp_1 = math.exp(log_scores[1] - m)
        exp_0 = math.exp(log_scores[0] - m)
        prob = (exp_1 / (exp_1 + exp_0)) * 100.0
        return round(max(5.0, min(98.5, prob)), 2)


class ServicioPrediccionNaiveBayes:
    """Orquesta extracción de historial MySQL, entrenamiento Naive Bayes y escritura en `prediccion`."""

    DIAS_CONSUMO_DEFAULT = 10.0
    DIAS_ANTICIPACION_RECORDATORIO = 2

    def __init__(self, db=None):
        self.db = db or BaseDatosLocal()

    @staticmethod
    def _a_fecha(valor):
        if isinstance(valor, datetime):
            return valor.date()
        if isinstance(valor, date):
            return valor
        if isinstance(valor, str):
            try:
                return datetime.strptime(valor[:10], "%Y-%m-%d").date()
            except ValueError:
                return date.today()
        return date.today()

    def _cargar_datos_historicos(self):
        """Obtiene historial de pedidos y notificaciones desde MySQL en consultas compactas."""
        pedidos = self.db.consultar(
            """
            SELECT
                p.id_pedido,
                p.id_cliente,
                c.id_sucursal,
                c.estado_cliente,
                dp.id_producto,
                dp.cantidad_litros,
                p.estado_pedido,
                p.origen_pedido,
                COALESCE(p.fecha_entrega_real, p.fecha_registro) AS fecha_efectiva
            FROM pedido p
            JOIN cliente c ON c.id_cliente = p.id_cliente
            JOIN detalle_pedido dp ON dp.id_pedido = p.id_pedido
            ORDER BY p.id_cliente ASC, dp.id_producto ASC, fecha_efectiva ASC, p.id_pedido ASC
            """
        )

        notifs = self.db.consultar(
            """
            SELECT id_cliente, resultado_notificacion, fecha_creacion
            FROM notificacion
            WHERE tipo_notificacion = 'RECORDATORIO'
            ORDER BY fecha_creacion DESC, id_notificacion DESC
            """
        )
        return pedidos, notifs

    def _resumir_comportamiento_clientes(self, pedidos, notifs):
        """Calcula métricas agregadas por cliente (cumplimiento, canal y respuesta a recordatorios)."""
        stats_cli = {}
        for p in pedidos:
            cid = p["id_cliente"]
            st = stats_cli.setdefault(cid, {
                "total": 0, "validos": 0, "whatsapp": 0, "ultimo_resultado": "SIN_RESPUESTA"
            })
            st["total"] += 1
            if p["estado_pedido"] in ("ENTREGADO", "REGISTRADO"):
                st["validos"] += 1
            if p["origen_pedido"] == "WHATSAPP":
                st["whatsapp"] += 1

        vistos_notif = set()
        for n in notifs:
            cid = n["id_cliente"]
            res = n.get("resultado_notificacion") or "SIN_RESPUESTA"
            if cid not in vistos_notif and res in ("ACEPTO", "RECHAZO", "SIN_RESPUESTA"):
                st = stats_cli.setdefault(cid, {
                    "total": 0, "validos": 0, "whatsapp": 0, "ultimo_resultado": "SIN_RESPUESTA"
                })
                st["ultimo_resultado"] = res
                vistos_notif.add(cid)

        return stats_cli

    @staticmethod
    def _categorizar_cliente(st_cli):
        total = max(st_cli.get("total", 0), 1)
        tasa = st_cli.get("validos", 0) / total
        if tasa >= 0.80:
            cat_cumpl = "ALTA"
        elif tasa >= 0.50:
            cat_cumpl = "MEDIA"
        else:
            cat_cumpl = "BAJA"

        origen = "WHATSAPP" if st_cli.get("whatsapp", 0) >= (total / 2.0) else "ADMIN"
        resp = st_cli.get("ultimo_resultado", "SIN_RESPUESTA")
        if resp not in ("ACEPTO", "RECHAZO", "SIN_RESPUESTA"):
            resp = "SIN_RESPUESTA"
        return resp, cat_cumpl, origen

    def _construir_series_y_entrenar(self, pedidos, notifs):
        """Agrupa pedidos válidos por (cliente, producto) y entrena el modelo Naive Bayes."""
        stats_cli = self._resumir_comportamiento_clientes(pedidos, notifs)

        series = {}
        for p in pedidos:
            if p["estado_pedido"] not in ("ENTREGADO", "REGISTRADO"):
                continue
            clave = (p["id_cliente"], p["id_producto"])
            series.setdefault(clave, []).append(p)

        # Calcular promedio global de días entre pedidos para clientes con 1 solo pedido
        todos_intervalos = []
        for lista in series.values():
            fechas = [self._a_fecha(x["fecha_efectiva"]) for x in lista]
            for i in range(1, len(fechas)):
                diff = (fechas[i] - fechas[i - 1]).days
                if diff >= 1:
                    todos_intervalos.append(float(diff))

        promedio_global = (
            sum(todos_intervalos) / len(todos_intervalos)
            if todos_intervalos
            else self.DIAS_CONSUMO_DEFAULT
        )
        promedio_global = max(3.0, min(60.0, promedio_global))

        # Construir muestras de entrenamiento a partir de eventos históricos reales
        muestras = []
        for (cid, _pid), lista in series.items():
            fechas = [self._a_fecha(x["fecha_efectiva"]) for x in lista]
            intervalos = [
                max(1.0, float((fechas[i] - fechas[i - 1]).days))
                for i in range(1, len(fechas))
                if (fechas[i] - fechas[i - 1]).days >= 1
            ]
            prom_cli = sum(intervalos) / len(intervalos) if intervalos else promedio_global
            if len(intervalos) >= 2:
                var_int = sum((d - prom_cli) ** 2 for d in intervalos) / len(intervalos)
                cv = math.sqrt(var_int) / max(prom_cli, 1.0)
                reg = 1.0 / (1.0 + cv)
            else:
                reg = 0.65

            vol = min(len(lista), 10) / 10.0
            resp, cat_cumpl, origen = self._categorizar_cliente(stats_cli.get(cid, {}))

            for diff in intervalos:
                ratio_real = diff / max(prom_cli, 1.0)
                # Muestra positiva en el punto real de recompra
                muestras.append((
                    {
                        "ratio_ciclo": ratio_real,
                        "regularidad": reg,
                        "volumen_pedidos": vol,
                        "respuesta_recordatorio": resp,
                        "tasa_cumplimiento": cat_cumpl,
                        "origen_frecuente": origen,
                    },
                    1
                ))
                # Muestra negativa al inicio del ciclo (lejos del agotamiento)
                muestras.append((
                    {
                        "ratio_ciclo": min(0.35, ratio_real * 0.25),
                        "regularidad": reg,
                        "volumen_pedidos": vol,
                        "respuesta_recordatorio": "SIN_RESPUESTA",
                        "tasa_cumplimiento": cat_cumpl,
                        "origen_frecuente": origen,
                    },
                    0
                ))

        # Reforzar entrenamiento con respuestas explícitas a recordatorios (ACEPTO / RECHAZO)
        for n in notifs:
            res = n.get("resultado_notificacion")
            if res not in ("ACEPTO", "RECHAZO"):
                continue
            cid = n["id_cliente"]
            resp, cat_cumpl, origen = self._categorizar_cliente(stats_cli.get(cid, {}))
            muestras.append((
                {
                    "ratio_ciclo": 1.0 if res == "ACEPTO" else 0.45,
                    "regularidad": 0.75 if res == "ACEPTO" else 0.50,
                    "volumen_pedidos": 0.40,
                    "respuesta_recordatorio": res,
                    "tasa_cumplimiento": cat_cumpl,
                    "origen_frecuente": origen,
                },
                1 if res == "ACEPTO" else 0
            ))

        modelo = ModeloNaiveBayesRecompra()
        modelo.entrenar(muestras)
        return modelo, series, stats_cli, promedio_global

    def _calcular_fila_prediccion(self, cid, pid, lista_pedidos, modelo, stats_cli, promedio_global):
        """Calcula todos los campos de `prediccion` para un par (id_cliente, id_producto)."""
        fechas = [self._a_fecha(x["fecha_efectiva"]) for x in lista_pedidos]
        cantidades = [float(x["cantidad_litros"]) for x in lista_pedidos if x.get("cantidad_litros")]

        intervalos = [
            float((fechas[i] - fechas[i - 1]).days)
            for i in range(1, len(fechas))
            if (fechas[i] - fechas[i - 1]).days >= 1
        ]

        if intervalos:
            prom_dias = sum(intervalos) / len(intervalos)
        else:
            prom_dias = promedio_global
        prom_dias = round(max(2.0, min(90.0, prom_dias)), 2)

        if len(intervalos) >= 2:
            var_int = sum((d - prom_dias) ** 2 for d in intervalos) / len(intervalos)
            cv = math.sqrt(var_int) / max(prom_dias, 1.0)
            regularidad = 1.0 / (1.0 + cv)
        elif len(intervalos) == 1:
            regularidad = 0.72
        else:
            regularidad = 0.55

        fecha_ultimo = fechas[-1]
        dias_ciclo_int = max(1, int(round(prom_dias)))
        fecha_agot = fecha_ultimo + timedelta(days=dias_ciclo_int)
        fecha_rec = fecha_agot - timedelta(days=self.DIAS_ANTICIPACION_RECORDATORIO)
        if fecha_rec < fecha_ultimo:
            fecha_rec = fecha_ultimo

        # Cantidad estimada: promedio ponderado de los últimos 5 pedidos (más peso a los recientes)
        ultimas_cant = cantidades[-5:]
        if ultimas_cant:
            pesos = list(range(1, len(ultimas_cant) + 1))
            cant_est = round(
                sum(c * w for c, w in zip(ultimas_cant, pesos)) / sum(pesos),
                2
            )
        else:
            cant_est = 100.00

        hoy = date.today()
        dias_transcurridos = max(0, (hoy - fecha_ultimo).days)
        ratio_ciclo = dias_transcurridos / max(prom_dias, 1.0)
        volumen = min(len(lista_pedidos), 10) / 10.0

        resp, cat_cumpl, origen = self._categorizar_cliente(stats_cli.get(cid, {}))
        features = {
            "ratio_ciclo": ratio_ciclo,
            "regularidad": regularidad,
            "volumen_pedidos": volumen,
            "respuesta_recordatorio": resp,
            "tasa_cumplimiento": cat_cumpl,
            "origen_frecuente": origen,
        }
        probabilidad = modelo.predecir_probabilidad(features)

        return {
            "id_cliente": cid,
            "id_producto": pid,
            "cantidad_pedidos_base": min(127, len(lista_pedidos)),
            "promedio_dias_consumo": prom_dias,
            "fecha_ultimo_ped": fecha_ultimo,
            "fecha_estimada_agotamiento": fecha_agot,
            "fecha_recordatorio": fecha_rec,
            "cantidad_estimada": cant_est,
            "probabilidad": probabilidad,
        }

    def _guardar_o_actualizar_vigente(self, datos):
        """Actualiza la predicción vigente de (cliente, producto) o inserta una nueva."""
        existente = self.db.consultar(
            """
            SELECT id_prediccion
            FROM prediccion
            WHERE id_cliente = %s AND id_producto = %s AND vigente = 1
            ORDER BY id_prediccion DESC
            LIMIT 1
            """,
            (datos["id_cliente"], datos["id_producto"])
        )
        if existente:
            id_pred = existente[0]["id_prediccion"]
            self.db.ejecutar(
                """
                UPDATE prediccion
                SET fecha_calculo = NOW(),
                    cantidad_pedidos_base = %s,
                    promedio_dias_consumo = %s,
                    fecha_ultimo_ped = %s,
                    fecha_estimada_agotamiento = %s,
                    fecha_recordatorio = %s,
                    cantidad_estimada = %s,
                    probabilidad = %s
                WHERE id_prediccion = %s
                """,
                (
                    datos["cantidad_pedidos_base"],
                    datos["promedio_dias_consumo"],
                    datos["fecha_ultimo_ped"],
                    datos["fecha_estimada_agotamiento"],
                    datos["fecha_recordatorio"],
                    datos["cantidad_estimada"],
                    datos["probabilidad"],
                    id_pred,
                )
            )
            return id_pred

        return self.db.ejecutar(
            """
            INSERT INTO prediccion (
                id_cliente, id_producto, fecha_calculo, cantidad_pedidos_base,
                promedio_dias_consumo, fecha_ultimo_ped, fecha_estimada_agotamiento,
                fecha_recordatorio, cantidad_estimada, probabilidad, vigente
            )
            VALUES (%s, %s, NOW(), %s, %s, %s, %s, %s, %s, %s, 1)
            """,
            (
                datos["id_cliente"],
                datos["id_producto"],
                datos["cantidad_pedidos_base"],
                datos["promedio_dias_consumo"],
                datos["fecha_ultimo_ped"],
                datos["fecha_estimada_agotamiento"],
                datos["fecha_recordatorio"],
                datos["cantidad_estimada"],
                datos["probabilidad"],
            )
        )

    def cerrar_prediccion_por_pedido(self, id_cliente, id_producto, id_pedido, fecha_pedido=None):
        """Marca como cumplida (vigente=0) la predicción activa cuando el cliente realiza un pedido."""
        fecha_ped = self._a_fecha(fecha_pedido or date.today())
        activas = self.db.consultar(
            """
            SELECT id_prediccion, fecha_estimada_agotamiento
            FROM prediccion
            WHERE id_cliente = %s AND id_producto = %s AND vigente = 1
            ORDER BY id_prediccion DESC
            LIMIT 1
            """,
            (id_cliente, id_producto)
        )
        if not activas:
            return False

        pred = activas[0]
        fecha_est = self._a_fecha(pred["fecha_estimada_agotamiento"])
        dias_diff = max(-32000, min(32000, (fecha_ped - fecha_est).days))

        self.db.ejecutar(
            """
            UPDATE prediccion
            SET vigente = 0,
                id_pedido_resultado = %s,
                dias_diferecia = %s
            WHERE id_prediccion = %s
            """,
            (id_pedido, dias_diff, pred["id_prediccion"])
        )
        return True

    def recalcular_para_cliente(self, id_cliente, id_producto=None):
        """Entrena Naive Bayes y recalcula la(s) predicción(es) vigente(s) de un cliente."""
        pedidos, notifs = self._cargar_datos_historicos()
        modelo, series, stats_cli, prom_global = self._construir_series_y_entrenar(pedidos, notifs)

        actualizados = []
        for (cid, pid), lista in series.items():
            if cid != id_cliente:
                continue
            if id_producto is not None and pid != id_producto:
                continue
            datos = self._calcular_fila_prediccion(cid, pid, lista, modelo, stats_cli, prom_global)
            self._guardar_o_actualizar_vigente(datos)
            actualizados.append(datos)

        return actualizados

    def registrar_pedido_y_recalcular(self, id_cliente, id_producto, id_pedido, fecha_pedido=None):
        """Cierra la predicción previa cumplida y genera la nueva proyección Naive Bayes."""
        self.cerrar_prediccion_por_pedido(id_cliente, id_producto, id_pedido, fecha_pedido=fecha_pedido)
        return self.recalcular_para_cliente(id_cliente, id_producto=id_producto)

    def recalcular_todas(self, id_sucursal=None):
        """Entrena Naive Bayes con toda la BD y recalcula las predicciones de clientes activos."""
        pedidos, notifs = self._cargar_datos_historicos()
        modelo, series, stats_cli, prom_global = self._construir_series_y_entrenar(pedidos, notifs)

        actualizados = 0
        suma_prob = 0.0
        for (cid, pid), lista in series.items():
            ultimo = lista[-1]
            if ultimo.get("estado_cliente") in ("INACTIVO", "BAJA"):
                continue
            if id_sucursal is not None and ultimo.get("id_sucursal") != id_sucursal:
                continue
            datos = self._calcular_fila_prediccion(cid, pid, lista, modelo, stats_cli, prom_global)
            self._guardar_o_actualizar_vigente(datos)
            actualizados += 1
            suma_prob += datos["probabilidad"]

        prob_media = round(suma_prob / actualizados, 1) if actualizados else 0.0
        return {
            "predicciones_actualizadas": actualizados,
            "muestras_entrenamiento": modelo.total_muestras,
            "probabilidad_promedio": prob_media,
        }
